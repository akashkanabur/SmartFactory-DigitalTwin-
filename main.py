
import os
import math
import time
import random
import logging

from src.simulation.factory import Factory
from src.communication.publisher import MQTTPublisher


# ==========================================
# LOGGING CONFIGURATION
# ==========================================

logging.basicConfig(
    level=logging.INFO,
    format=(
        "%(asctime)s | "
        "%(levelname)s | "
        "%(message)s"
    ),
    datefmt="%H:%M:%S"
)

logger = logging.getLogger(__name__)


# ==========================================
# SIMULATION CONFIGURATION
# ==========================================

def load_configuration():

    try:

        interval = float(
            os.getenv("SIMULATION_INTERVAL", "2")
        )

        max_cycles = int(
            os.getenv("MAX_SIMULATION_CYCLES", "0")
        )

        repeat_value = os.getenv(
            "REPEAT_FAULT_SCENARIOS",
            "false"
        ).strip().lower()

        seed_value = os.getenv("SIMULATION_SEED")

        seed = (
            int(seed_value)
            if seed_value is not None
            else None
        )

    except ValueError as error:

        raise ValueError(
            "Invalid simulation configuration"
        ) from error

    if not math.isfinite(interval) or interval <= 0:

        raise ValueError(
            "SIMULATION_INTERVAL must be "
            "a finite positive number"
        )

    if max_cycles < 0:

        raise ValueError(
            "MAX_SIMULATION_CYCLES cannot be negative"
        )

    if repeat_value not in (
        "true", "false", "1", "0", "yes", "no"
    ):

        raise ValueError(
            "Invalid REPEAT_FAULT_SCENARIOS value"
        )

    repeat_faults = repeat_value in (
        "true", "1", "yes"
    )

    return interval, max_cycles, repeat_faults, seed


# ==========================================
# AUTOMATIC FAULT SCENARIOS
# ==========================================

FAULT_EVENTS = {

    5: ("M002", "BEARING_FAULT"),

    20: ("M001", "OVERHEATING"),

    35: ("M005", "OVERLOAD"),

    50: ("M004", "BEARING_FAULT"),

    65: ("M003", "OVERLOAD")
}


REPAIR_EVENTS = {

    15: "M002",

    30: "M001",

    45: "M005",

    60: "M004",

    75: "M003"
}


SCENARIO_LENGTH = 100


# ==========================================
# VALIDATE SIMULATION SCENARIOS
# ==========================================

def validate_scenarios(factory):

    for machine_id, fault_type in FAULT_EVENTS.values():

        factory.get_machine(machine_id)

    for machine_id in REPAIR_EVENTS.values():

        factory.get_machine(machine_id)


# ==========================================
# PROCESS SIMULATION EVENTS
# ==========================================

def process_events(
    factory,
    cycle,
    repeat_faults=False
):

    scenario_cycle = cycle

    if repeat_faults:

        scenario_cycle = (
            (cycle - 1) % SCENARIO_LENGTH
        ) + 1

    # Inject scheduled machine faults.

    if scenario_cycle in FAULT_EVENTS:

        machine_id, fault_type = (
            FAULT_EVENTS[scenario_cycle]
        )

        factory.inject_fault(
            machine_id,
            fault_type
        )

        logger.warning(
            "FAULT INJECTED | Cycle %s | %s | %s",
            cycle,
            machine_id,
            fault_type
        )

    # Perform scheduled maintenance.

    if scenario_cycle in REPAIR_EVENTS:

        machine_id = REPAIR_EVENTS[scenario_cycle]

        factory.repair_machine(machine_id)

        logger.info(
            "MAINTENANCE COMPLETED | Cycle %s | %s",
            cycle,
            machine_id
        )


# ==========================================
# SIMULATION SUMMARY
# ==========================================

def print_summary(
    factory,
    cycle,
    generated_records,
    queued_records,
    failed_records,
    overrun_cycles,
    start_time
):

    duration = time.monotonic() - start_time

    queue_success_rate = (
        queued_records / generated_records * 100
        if generated_records > 0
        else 0.0
    )

    generation_rate = (
        generated_records / duration
        if duration > 0
        else 0.0
    )

    print("\n" + "=" * 60)

    print("FACTORY SIMULATION SUMMARY")

    print("=" * 60)

    print("Total cycles:", cycle)

    print("Generated records:", generated_records)

    print("MQTT records queued:", queued_records)

    print("Failed or skipped records:", failed_records)

    print(
        "MQTT queue success rate:",
        f"{queue_success_rate:.2f}%"
    )

    print(
        "Average generation rate:",
        f"{generation_rate:.2f} records/sec"
    )

    print("Timing overrun cycles:", overrun_cycles)

    print(
        "Simulation duration:",
        f"{duration:.2f} seconds"
    )

    print("\nMachine maintenance summary:")

    for machine in factory.machines.values():

        print(
            f"{machine.machine_id} | "
            f"{machine.name} | "
            f"Repairs: {machine.maintenance_count} | "
            f"Final degradation: "
            f"{machine.degradation * 100:.2f}%"
        )

    print("\nFactory simulation stopped")

    print("=" * 60)


# ==========================================
# MAIN FACTORY SIMULATION
# ==========================================

def main():

    (
        simulation_interval,
        max_cycles,
        repeat_faults,
        seed
    ) = load_configuration()

    if seed is not None:

        random.seed(seed)

        logger.info(
            "Simulation random seed: %s",
            seed
        )

    factory = Factory()

    validate_scenarios(factory)

    publisher = MQTTPublisher()

    cycle = 0

    generated_records = 0

    queued_records = 0

    failed_records = 0

    overrun_cycles = 0

    start_time = time.monotonic()

    print("=" * 60)

    print("SMART FACTORY INTELLIGENCE SYSTEM")

    print("Industrial IoT Simulation")

    print("=" * 60)

    logger.info(
        "Machines initialized: %s",
        factory.machine_count
    )

    logger.info(
        "Simulation interval: %s seconds",
        simulation_interval
    )

    logger.info(
        "Maximum cycles: %s",
        max_cycles if max_cycles else "Unlimited"
    )

    logger.info(
        "Repeat fault scenarios: %s",
        repeat_faults
    )

    try:

        # Connect to MQTT broker.

        publisher.connect()

        logger.info(
            "Factory simulation started"
        )

        while True:

            cycle_start = time.monotonic()

            cycle += 1

            # ==================================
            # PROCESS FAULTS AND REPAIRS
            # ==================================

            process_events(
                factory,
                cycle,
                repeat_faults
            )

            # ==================================
            # GENERATE FACTORY TELEMETRY
            # ==================================

            telemetry = factory.generate_all_telemetry(
                interval_seconds=simulation_interval
            )

            generated_records += len(telemetry)

            cycle_queued = 0

            cycle_failed = 0

            # ==================================
            # PUBLISH MACHINE TELEMETRY
            # ==================================

            for machine in telemetry:

                success = publisher.publish(machine)

                if success:

                    queued_records += 1

                    cycle_queued += 1

                else:

                    failed_records += 1

                    cycle_failed += 1

            # ==================================
            # SIMULATED MACHINE CONDITIONS
            # ==================================

            statuses = [

                machine["status"]

                for machine in telemetry
            ]

            logger.info(
                "Cycle %s | "
                "Normal: %s | "
                "Warning: %s | "
                "Critical: %s | "
                "Queued: %s | "
                "Failed: %s",

                cycle,

                statuses.count("NORMAL"),

                statuses.count("WARNING"),

                statuses.count("CRITICAL"),

                cycle_queued,

                cycle_failed
            )

            # ==================================
            # OPTIONAL TEST COMPLETION
            # ==================================

            if max_cycles and cycle >= max_cycles:

                logger.info(
                    "Configured maximum cycles reached"
                )

                break

            # ==================================
            # SIMULATION TIMING
            # ==================================

            elapsed = (
                time.monotonic() - cycle_start
            )

            remaining = (
                simulation_interval - elapsed
            )

            if remaining > 0:

                time.sleep(remaining)

            else:

                overrun_cycles += 1

                logger.warning(
                    "Simulation timing overrun: %.3f seconds",
                    elapsed - simulation_interval
                )

    except KeyboardInterrupt:

        logger.info(
            "Simulation stopped by user"
        )

    except Exception:

        logger.exception(
            "Factory simulation encountered an error"
        )

        raise

    finally:

        try:

            publisher.disconnect()

        except Exception:

            logger.exception(
                "MQTT disconnection failed"
            )

        print_summary(
            factory,
            cycle,
            generated_records,
            queued_records,
            failed_records,
            overrun_cycles,
            start_time
        )


# ==========================================
# APPLICATION ENTRY POINT
# ==========================================

if __name__ == "__main__":

    main()
