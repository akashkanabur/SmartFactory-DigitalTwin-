
import json
from pathlib import Path

from src.simulation.machine import Machine
from src.analytics.production import generate_production


BASE_DIR = Path(__file__).resolve().parents[2]

CONFIG_PATH = BASE_DIR / "config" / "machines.json"


class Factory:

    def __init__(self):

        with open(CONFIG_PATH, encoding="utf-8") as file:
            machine_configs = json.load(file)

        self.machines = {}

        for config in machine_configs:

            machine_id = config["machine_id"]

            if machine_id in self.machines:
                raise ValueError(
                    f"Duplicate machine ID: {machine_id}"
                )

            self.machines[machine_id] = Machine(config)

        if not self.machines:
            raise ValueError("No machines configured")

    def generate_all_telemetry(self, interval_seconds=2):

        telemetry = []

        for machine in self.machines.values():

            reading = machine.generate_telemetry()

            production = generate_production(
                reading,
                machine.base_rpm,
                interval_seconds=interval_seconds
            )

            reading.update(production)

            telemetry.append(reading)

        return telemetry

    def get_machine(self, machine_id):

        if machine_id not in self.machines:
            raise ValueError(
                f"Unknown machine: {machine_id}"
            )

        return self.machines[machine_id]

    def inject_fault(self, machine_id, fault_type):

        self.get_machine(machine_id).inject_fault(fault_type)

    def repair_machine(self, machine_id):

        self.get_machine(machine_id).repair()

    def repair_all_machines(self):

        for machine in self.machines.values():
            machine.repair()

    @property
    def machine_count(self):

        return len(self.machines)
