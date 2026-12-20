
import json
import asyncio
import logging
import os

from datetime import datetime, timezone
from concurrent.futures import CancelledError

import paho.mqtt.client as mqtt

from pydantic import ValidationError
from sqlalchemy.exc import IntegrityError

from src.database.database import SessionLocal
from src.database.models import Telemetry
from src.backend.schemas import TelemetrySchema
from src.backend.websocket_manager import manager
from src.alerts.service import alert_service


logger = logging.getLogger(__name__)


# ==========================================
# MQTT CONFIGURATION
# ==========================================

TELEMETRY_TOPIC = "factory/machines/+/telemetry"

MQTT_QOS = 1

MQTT_KEEPALIVE = 60

MAX_PAYLOAD_BYTES = 65536

MAX_FUTURE_SECONDS = 5


# ==========================================
# MQTT BACKEND SERVICE
# ==========================================

class MQTTService:

    def __init__(self):

        self.event_loop = None

        self.host = os.getenv(
            "MQTT_HOST",
            "localhost"
        )

        self.port = int(
            os.getenv("MQTT_PORT", "1883")
        )

        if not 1 <= self.port <= 65535:

            raise ValueError(
                "Invalid MQTT port"
            )

        self.connected = False

        self.started = False

        self.subscription_mid = None

        self.client = mqtt.Client(

            mqtt.CallbackAPIVersion.VERSION2,

            client_id=os.getenv(
                "MQTT_BACKEND_ID",
                "factory-backend"
            )
        )

        self.client.on_connect = self.on_connect

        self.client.on_message = self.on_message

        self.client.on_disconnect = self.on_disconnect

        self.client.on_subscribe = self.on_subscribe

        self.client.reconnect_delay_set(
            min_delay=1,
            max_delay=30
        )

    # ==========================================
    # MQTT CONNECTION
    # ==========================================

    def on_connect(
        self,
        client,
        userdata,
        flags,
        reason_code,
        properties
    ):

        self.connected = False

        self.subscription_mid = None

        if reason_code != 0:

            logger.error(
                "MQTT connection failed: %s",
                reason_code
            )

            return

        logger.info(
            "Backend connected to MQTT broker"
        )

        result, mid = client.subscribe(

            TELEMETRY_TOPIC,

            qos=MQTT_QOS
        )

        if result != mqtt.MQTT_ERR_SUCCESS:

            logger.error(
                "MQTT subscription failed: %s",
                result
            )

            return

        self.subscription_mid = mid

    # ==========================================
    # MQTT SUBSCRIPTION CONFIRMATION
    # ==========================================

    def on_subscribe(
        self,
        client,
        userdata,
        mid,
        reason_code_list,
        properties
    ):

        if mid != self.subscription_mid:

            return

        if (
            not reason_code_list
            or any(
                code.is_failure
                for code in reason_code_list
            )
        ):

            self.connected = False

            logger.error(
                "Broker rejected telemetry subscription"
            )

            return

        self.connected = True

        logger.info(
            "MQTT telemetry subscription active: %s",
            TELEMETRY_TOPIC
        )

    # ==========================================
    # MQTT DISCONNECTION
    # ==========================================

    def on_disconnect(
        self,
        client,
        userdata,
        disconnect_flags,
        reason_code,
        properties
    ):

        self.connected = False

        self.subscription_mid = None

        if reason_code == 0:

            logger.info(
                "MQTT disconnected normally"
            )

        else:

            logger.warning(
                "MQTT connection lost: %s",
                reason_code
            )

    # ==========================================
    # TIMESTAMP VALIDATION
    # ==========================================

    @staticmethod
    def parse_timestamp(timestamp):

        if isinstance(timestamp, datetime):

            parsed = timestamp

        else:

            parsed = datetime.fromisoformat(
                timestamp.replace("Z", "+00:00")
            )

        if parsed.tzinfo is None:

            raise ValueError(
                "Telemetry timestamp must include timezone"
            )

        return parsed.astimezone(timezone.utc)

    # ==========================================
    # MQTT TOPIC VALIDATION
    # ==========================================

    @staticmethod
    def validate_topic(topic, machine_id):

        parts = topic.split("/")

        if (
            len(parts) != 4
            or parts[0] != "factory"
            or parts[1] != "machines"
            or parts[3] != "telemetry"
        ):

            raise ValueError(
                f"Invalid telemetry topic: {topic}"
            )

        if parts[2] != machine_id:

            raise ValueError(
                "MQTT topic machine ID does not "
                "match telemetry machine ID"
            )

    # ==========================================
    # DECODE AND VALIDATE TELEMETRY
    # ==========================================

    def decode_telemetry(self, message):

        if len(message.payload) > MAX_PAYLOAD_BYTES:

            raise ValueError(
                "Telemetry payload exceeds size limit"
            )

        payload = json.loads(
            message.payload.decode("utf-8")
        )

        validated = TelemetrySchema.model_validate(
            payload
        )

        data = validated.model_dump(
            mode="json"
        )

        self.validate_topic(

            message.topic,

            data["machine_id"]
        )

        recorded_time = self.parse_timestamp(
            data["timestamp"]
        )

        current_time = datetime.now(
            timezone.utc
        )

        future_seconds = (
            recorded_time - current_time
        ).total_seconds()

        if future_seconds > MAX_FUTURE_SECONDS:

            raise ValueError(
                "Telemetry timestamp is too far "
                "in the future"
            )

        return data

    # ==========================================
    # TELEMETRY ORDER VALIDATION
    # ==========================================

    def is_new_reading(self, db, data):

        latest = (

            db.query(Telemetry.timestamp)

            .filter(
                Telemetry.machine_id
                == data["machine_id"]
            )

            .order_by(
                Telemetry.id.desc()
            )

            .first()
        )

        if latest is None:

            return True

        incoming_time = self.parse_timestamp(
            data["timestamp"]
        )

        latest_time = self.parse_timestamp(
            latest[0]
        )

        if incoming_time <= latest_time:

            logger.debug(
                "Duplicate or older telemetry ignored "
                "| Machine: %s | Timestamp: %s",

                data["machine_id"],

                data["timestamp"]
            )

            return False

        return True

    # ==========================================
    # WEBSOCKET ERROR HANDLING
    # ==========================================

    def handle_broadcast_result(self, future):

        try:

            future.result()

        except CancelledError:

            logger.debug(
                "WebSocket broadcast cancelled"
            )

        except Exception:

            logger.exception(
                "WebSocket broadcast failed"
            )

    # ==========================================
    # WEBSOCKET BROADCAST
    # ==========================================

    def broadcast_telemetry(self, data):

        loop = self.event_loop

        if (
            loop is None
            or not loop.is_running()
            or loop.is_closed()
        ):

            return

        coroutine = manager.broadcast(data)

        try:

            future = asyncio.run_coroutine_threadsafe(

                coroutine,

                loop
            )

            future.add_done_callback(
                self.handle_broadcast_result
            )

        except RuntimeError:

            coroutine.close()

            logger.warning(
                "WebSocket event loop unavailable"
            )

    # ==========================================
    # ALERT PROCESSING SUMMARY
    # ==========================================

    def log_alert_result(
        self,
        machine_id,
        result
    ):

        if result is None:

            return

        if result.get("created", 0) > 0:

            logger.warning(
                "Machine %s | New alerts: %s",

                machine_id,

                result["created"]
            )

        if result.get("updated", 0) > 0:

            logger.debug(
                "Machine %s | Updated alerts: %s",

                machine_id,

                result["updated"]
            )

        if result.get("resolved", 0) > 0:

            logger.info(
                "Machine %s | Resolved alerts: %s",

                machine_id,

                result["resolved"]
            )

    # ==========================================
    # DATABASE TELEMETRY INGESTION
    # ==========================================

    def store_telemetry(self, data):

        db = SessionLocal()

        alert_result = None

        try:

            # Reject duplicate and out-of-order data.

            if not self.is_new_reading(db, data):

                return False

            # ==================================
            # STORE TELEMETRY
            # ==================================

            record = Telemetry(**data)

            db.add(record)

            # Validate database constraints before
            # executing alert intelligence.

            db.flush()

            # ==================================
            # INTELLIGENT ALERT PROCESSING
            # ==================================

            try:

                # A savepoint isolates alert failures
                # from valid telemetry ingestion.

                with db.begin_nested():

                    alert_result = (
                        alert_service.process_telemetry(

                            db,

                            data
                        )
                    )

                    db.flush()

            except Exception:

                alert_result = None

                logger.exception(
                    "Alert processing failed for %s",

                    data["machine_id"]
                )

            # ==================================
            # COMMIT DATABASE TRANSACTION
            # ==================================

            db.commit()

            logger.debug(
                "Stored telemetry: %s",

                data["machine_id"]
            )

        except IntegrityError:

            db.rollback()

            logger.warning(
                "Conflicting telemetry ignored "
                "for machine %s",

                data["machine_id"]
            )

            return False

        except Exception:

            db.rollback()

            logger.exception(
                "Database ingestion failed for %s",

                data["machine_id"]
            )

            return False

        finally:

            db.close()

        # Log successful alert changes only
        # after the transaction has committed.

        self.log_alert_result(

            data["machine_id"],

            alert_result
        )

        return True

    # ==========================================
    # MQTT MESSAGE CALLBACK
    # ==========================================

    def on_message(
        self,
        client,
        userdata,
        message
    ):

        # ==================================
        # VALIDATE INCOMING MESSAGE
        # ==================================

        try:

            data = self.decode_telemetry(
                message
            )

        except (
            ValidationError,
            ValueError,
            TypeError,
            AttributeError,
            OverflowError
        ) as error:

            logger.warning(
                "Invalid telemetry received: %s",

                error
            )

            return

        # ==================================
        # PERSIST VALID TELEMETRY
        # ==================================

        try:

            stored = self.store_telemetry(
                data
            )

        except Exception:

            logger.exception(
                "Unexpected telemetry ingestion failure"
            )

            return

        if not stored:

            return

        # ==================================
        # STREAM COMMITTED TELEMETRY
        # ==================================

        self.broadcast_telemetry(data)

    # ==========================================
    # START MQTT SERVICE
    # ==========================================

    def start(self, event_loop):

        if self.started:

            logger.warning(
                "MQTT service already started"
            )

            return

        self.event_loop = event_loop

        self.connected = False

        logger.info(
            "Connecting to MQTT at %s:%s",

            self.host,

            self.port
        )

        try:

            self.client.connect_async(

                self.host,

                self.port,

                MQTT_KEEPALIVE
            )

            result = self.client.loop_start()

            if result != mqtt.MQTT_ERR_SUCCESS:

                raise RuntimeError(
                    f"MQTT loop startup failed: {result}"
                )

            self.started = True

        except Exception:

            self.event_loop = None

            self.connected = False

            self.started = False

            logger.exception(
                "MQTT service startup failed"
            )

            raise

    # ==========================================
    # STOP MQTT SERVICE
    # ==========================================

    def stop(self):

        self.event_loop = None

        self.connected = False

        if not self.started:

            return

        try:

            self.client.disconnect()

        finally:

            try:

                self.client.loop_stop()

            finally:

                self.connected = False

                self.started = False

                self.subscription_mid = None

                logger.info(
                    "MQTT service stopped"
                )


# ==========================================
# GLOBAL MQTT SERVICE INSTANCE
# ==========================================

mqtt_service = MQTTService()
