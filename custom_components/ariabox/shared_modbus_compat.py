"""PyModbus-shaped adapter over Home Assistant's shared ModbusUnit handles.

The adapter intentionally preserves FC16 for Ariabox climate writes. Each
unit's underlying connection is owned by Home Assistant's Modbus manager.
"""


class ModbusReply:
    def __init__(self, *, registers=None, bits=None):
        self.registers = registers
        self.bits = bits

    def isError(self):
        return False


class SharedUnitClient:
    """Expose the subset of PyModbus used by the Ariabox climate coordinator."""

    def __init__(self, units):
        self.units = units

    @property
    def connected(self):
        return any(unit.connected for unit in self.units.values())

    async def connect(self):
        # The HA connection manager connects lazily on the first request.
        return True

    def close(self):
        # HA owns the connection and releases it on config entry unload.
        pass

    def _unit(self, device_id):
        return self.units[device_id]

    async def read_holding_registers(self, address, *, count, device_id):
        registers = await self._unit(device_id).read_holding_registers(address, count)
        return ModbusReply(registers=registers)

    async def read_input_registers(self, address, *, count, device_id):
        registers = await self._unit(device_id).read_input_registers(address, count)
        return ModbusReply(registers=registers)

    async def read_coils(self, address, *, count, device_id):
        bits = await self._unit(device_id).read_coils(address, count)
        return ModbusReply(bits=bits)

    async def write_registers(self, address, values, *, device_id):
        await self._unit(device_id).write_registers(address, values)
        return ModbusReply()

    async def write_register(self, address, value, *, device_id):
        await self._unit(device_id).write_register(address, value)
        return ModbusReply()

    async def write_coil(self, address, value, *, device_id):
        await self._unit(device_id).write_coil(address, value)
        return ModbusReply()
