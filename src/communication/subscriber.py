
import json
import os

import paho.mqtt.client as mqtt

from pydantic import ValidationError

from src.backend.schemas import TelemetrySchema


MQTT_HOST = os.getenv(
    "MQTT_HOST",
    "localhost"
)

MQTT_PORT = int(
    os.getenv("MQTT_PORT", "1883")
)

MQTT_TOPIC = "factory/machines/+/telemetry"


# ==========================================
# CONNECTION CALLBACK
# ==========================================

def on_connect(
    client, userdata, flags,
    reason_code, properties
):

    if reason_code == 0:

        print("Subscriber connected to MQTT broker")

        client.subscribe(
            MQTT_TOPIC,
            qos=1
        )

        print("Listening for factory telemetry...")

    else:

        print("Connection failed:", reason_code)


# ==========================================
# DISCONNECTION CALLBACK
# ==========================================

def on_disconnect(
    client, userdata, flags,
    reason_code, properties
):

    print("Subscriber disconnected:", reason_code)


# ==========================================
# TELEMETRY MONITORING
# ==========================================

def on_message(client, userdata, message):

    try:

        payload = json.loads(
            message.payload.decode("utf-8")
        )

        validated = TelemetrySchema.model_validate(
            payload
        )

        telemetry = validated.model_dump(
            mode="json"
        )

        print("\n" + "=" * 60)

        print("Topic:", message.topic)

        print("Timestamp:", telemetry["timestamp"])

        print("Machine ID:", telemetry["machine_id"])

        print("Machine:", telemetry["machine_name"])

        # Sensor readings
        print("\n--- SENSOR TELEMETRY ---")

        print(
            "Temperature:",
            telemetry["temperature"],
            "°C"
        )

        print(
            "Vibration:",
            telemetry["vibration"],
            "mm/s"
        )

        print("RPM:", telemetry["rpm"])

        print(
            "Power:",
            telemetry["power_kw"],
            "kW"
        )

        # Machine condition
        print("\n--- MACHINE CONDITION ---")

        print("Status:", telemetry["status"])

        print(
            "Degradation:",
            round(telemetry["degradation"] * 100, 2),
            "%"
        )

        print(
            "Operating Cycles:",
            telemetry["operating_cycles"]
        )

        print(
            "Fault:",
            telemetry["fault"] or "None"
        )

        # Production analytics
        print("\n--- PRODUCTION TELEMETRY ---")

        if telemetry["planned_seconds"] > 0:

            print(
                "Planned Time:",
                telemetry["planned_seconds"],
                "seconds"
            )

            print(
                "Running Time:",
                telemetry["running_seconds"],
                "seconds"
            )

            print(
                "Total Units:",
                telemetry["total_units"]
            )

            print(
                "Good Units:",
                telemetry["good_units"]
            )

            print(
                "Rejected Units:",
                telemetry["total_units"]
                - telemetry["good_units"]
            )

            print(
                "Ideal Units:",
                telemetry["ideal_units"]
            )

            print(
                "Energy:",
                telemetry["energy_kwh"],
                "kWh"
            )

        else:

            print("Production data unavailable")

        print("=" * 60)

    except (
        ValueError,
        TypeError,
        ValidationError
    ) as error:

        print("Invalid telemetry:", error)


# ==========================================
# START SUBSCRIBER
# ==========================================

def main():

    client = mqtt.Client(
        mqtt.CallbackAPIVersion.VERSION2,
        client_id=os.getenv(
            "MQTT_SUBSCRIBER_ID",
            "factory-subscriber"
        )
    )

    client.on_connect = on_connect

    client.on_message = on_message

    client.on_disconnect = on_disconnect

    client.reconnect_delay_set(
        min_delay=1,
        max_delay=30
    )

    print("Smart Factory MQTT Monitor")

    print(
        f"Connecting to {MQTT_HOST}:{MQTT_PORT}"
    )

    try:

        client.connect_async(
            MQTT_HOST,
            MQTT_PORT,
            60
        )

        client.loop_forever(
            retry_first_connection=True
        )

    except KeyboardInterrupt:

        print("\nStopping subscriber...")

    finally:

        client.disconnect()

        print("Subscriber stopped")


if __name__ == "__main__":

    main()
