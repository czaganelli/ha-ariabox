"""Per-slave consecutive Modbus read failures, throttled for HA logs."""


class ModbusFailureTracker:
    """Track failed read operations without affecting entity availability."""

    def __init__(self):
        self.consecutive = {}

    def failure(self, slave):
        count = self.consecutive.get(slave, 0) + 1
        self.consecutive[slave] = count
        return count, (count in (1, 5, 10, 25, 50) or count % 100 == 0)

    def success(self, slave):
        return self.consecutive.pop(slave, 0)
