"""Home Assistant shared Modbus connection for native Ariabox climate models.

Available in Home Assistant 2026.9+. Do not use for the YAML extra_modbus
driver, which keeps its existing PyModbus pathway.
"""

from modbus_connection import ModbusTcpParams
from homeassistant.components.modbus import async_get_unit

from .shared_modbus_compat import SharedUnitClient


def make_shared_client(hass, entry):
    """Acquire one unit for every slave accessed by this Ariabox device."""
    data = entry.data
    legacy = data.get("model", "current") == "legacy"
    ids = {int(data["slave"])}
    ids.update(
        int(data.get(f"fan_slave_{index}", index if legacy else 10 + index))
        for index in range(1, int(data.get("fan_count", 0)) + 1)
    )
    if legacy:
        ids.add(int(data.get("pressure_slave", 4)))
        ids.add(int(data.get("meter_slave", 5)))

    params = ModbusTcpParams(host=data["host"], port=int(data["port"]))
    units = {address: async_get_unit(hass, entry, params, address) for address in ids}
    for unit in units.values():
        unit.require_timeout(float(data.get("timeout", 3)))
        if legacy:
            unit.set_message_spacing(int(data.get("rs485_gap_ms", 150)) / 1000)
    return SharedUnitClient(units)
