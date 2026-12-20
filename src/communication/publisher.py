
import json
import os
import time
import logging
import threading

import paho.mqtt.client as mqtt


logger = logging.getLogger(__name__)


# ==========================================
# MQTT CONFIGURATION
# ==========================================

CONNECTION_TIMEOUT = 10

SHUTDOWN_TIMEOUT = 5

MAX_QUEUED_MESSAGES = 1000

MQTT_QOS = 1


class MQTTPublisher:

    def __init__(self, host=None, port=None):

        self.host = host or os.getenv(
            "MQTT_HOST",
            "localhost"
        )

        self.port = (
            port if port is not None
            else int(os.getenv("MQTT_PORT", "1883"))
        )

        if not 1 <= self.port <= 65535:

            raise ValueError("Invalid MQTT port")

        self.connected = threading.Event()

        self.started = False

        self.pending_messages = []

        self.client = mqtt.Client(
            mqtt.CallbackAPIVersion.VERSION2,
            client_id=os.getenv(
                "MQTT_PUBLISHER_ID",
                "factory-publisher"
            )
        )

        self.client.on_connect = self.on_connect

        self.client.on_disconnect = self.on_disconnect

        self.client.reconnect_delay_set(
            min_delay=1,
            max_delay=30
        )

        self.client.max_queued_messages_set(
            MAX_QUEUED_MESSAGES
        )

    # ==========================================
    # CONNECTION CALLBACK
    # ==========================================

    def on_connect(
        self, client, userdata, flags,
        reason_code, properties
    ):

        if reason_code == 0:

            self.connected.set()

            logger.info(
                "Publisher connected to MQTT broker"
            )

        else:

            self.connected.clear()

            logger.error(
                "MQTT connection failed: %s",
                reason_code
            )

    # ==========================================
    # DISCONNECTION CALLBACK
    # ==========================================

    def on_disconnect(
        self, client, userdata, flags,
        reason_code, properties
    ):

        self.connected.clear()

        if reason_code == 0:

            logger.info(
                "Publisher disconnected normally"
            )

        else:

            logger.warning(
                "Publisher connection lost: %s",
                reason_code
            )

    # ==========================================
    # CONNECT TO MQTT BROKER
    # ==========================================

    def connect(self):

        if self.started:

            return

        self.connected.clear()

        logger.info(
            "Connecting to MQTT at %s:%s",
            self.host,
            self.port
        )

        self.client.connect_async(
            self.host,
            self.port,
            60
        )

        result = self.client.loop_start()

        if result != mqtt.MQTT_ERR_SUCCESS:

            raise ConnectionError(
                f"MQTT loop startup failed: {result}"
            )

        self.started = True

        if not self.connected.wait(
            timeout=CONNECTION_TIMEOUT
        ):

            self.disconnect()

            raise ConnectionError(
                "MQTT connection timed out"
            )

    # ==========================================
    # CLEAN ACKNOWLEDGED MESSAGES
    # ==========================================

    def clean_pending_messages(self):

        self.pending_messages = [

            message

            for message in self.pending_messages

            if not message.is_published()
        ]

    # ==========================================
    # PUBLISH MACHINE TELEMETRY
    # ==========================================

    def publish(self, telemetry):

        self.clean_pending_messages()

        if not self.connected.is_set():

            logger.warning(
                "Broker unavailable. Telemetry skipped."
            )

            return False

        try:

            machine_id = telemetry["machine_id"]

            if (
                not isinstance(machine_id, str)
                or not machine_id.strip()
                or any(
                    char in machine_id
                    for char in ("/", "+", "#", "\x00")
                )
            ):

                raise ValueError(
                    "Invalid MQTT machine ID"
                )

            topic = (
                f"factory/machines/"
                f"{machine_id}/telemetry"
            )

            payload = json.dumps(
                telemetry,
                allow_nan=False
            )

        except (KeyError, TypeError, ValueError):

            logger.exception(
                "Invalid telemetry payload"
            )

            return False

        if (
            len(self.pending_messages)
            >= MAX_QUEUED_MESSAGES
        ):

            logger.warning(
                "Pending MQTT message limit reached"
            )

            return False

        result = self.client.publish(

            topic,

            payload,

            qos=MQTT_QOS,

            retain=False
        )

        if result.rc == mqtt.MQTT_ERR_SUCCESS:

            self.pending_messages.append(
                result
            )

            logger.debug(
                "Queued: %s",
                topic
            )

            return True

        logger.error(
            "Publishing failed: %s",
            result.rc
        )

        return False

    # ==========================================
    # WAIT FOR PENDING MQTT ACKNOWLEDGEMENTS
    # ==========================================

    def flush_pending_messages(
        self,
        timeout=SHUTDOWN_TIMEOUT
    ):

        self.clean_pending_messages()

        deadline = time.monotonic() + timeout

        for message in self.pending_messages:

            remaining = (
                deadline - time.monotonic()
            )

            if remaining <= 0:

                break

            try:

                message.wait_for_publish(
                    timeout=remaining
                )

            except (RuntimeError, ValueError):

                logger.warning(
                    "Unable to confirm MQTT publication"
                )

        self.clean_pending_messages()

        remaining_count = len(
            self.pending_messages
        )

        if remaining_count > 0:

            logger.warning(
                "%s MQTT messages remain unconfirmed",
                remaining_count
            )

        else:

            logger.info(
                "All tracked MQTT messages acknowledged"
            )

        return remaining_count == 0

    # ==========================================
    # DISCONNECT PUBLISHER
    # ==========================================

    def disconnect(self):

        if not self.started:

            self.connected.clear()

            return

        try:

            # Keep the MQTT network loop running
            # while waiting for acknowledgements.

            self.flush_pending_messages()

        finally:

            self.connected.clear()

            try:

                self.client.disconnect()

            finally:

                try:

                    self.client.loop_stop()

                finally:

                    self.started = False

                    self.pending_messages.clear()

                    logger.info(
                        "MQTT publisher stopped"
                    )
