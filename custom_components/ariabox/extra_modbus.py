"""Generic, YAML-defined Modbus devices sharing the Ariabox TCP gateway pool."""

import logging
import struct
import time
from datetime import timedelta

from homeassistant.components.binary_sensor import BinarySensorEntity
from homeassistant.components.sensor import SensorEntity
from homeassistant.components.switch import SwitchEntity
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.update_coordinator import (
    CoordinatorEntity,
    DataUpdateCoordinator,
    UpdateFailed,
)
from homeassistant.util import slugify

from .const import DOMAIN
from .coordinator import Gateway
from .extra_modbus_diagnostics import ModbusFailureTracker

_LOGGER = logging.getLogger(__name__)
KINDS = (
    ("sensors", "sensor"),
    ("binary_sensors", "binary_sensor"),
    ("switches", "switch"),
)


def iter_definitions(data):
    """Provide stable keys for every YAML entity."""
    for collection, kind in KINDS:
        for definition in data.get(collection, []):
            yield f"{kind}:{definition['id']}", kind, definition


def decode_registers(registers, data_type, word_order="big"):
    """Decode 16- and 32-bit register values; Modbus words are big endian."""
    if data_type in ("int32", "uint32", "float32"):
        if len(registers) != 2:
            raise ValueError("Two registers required")
        if word_order == "little":
            registers = list(reversed(registers))
    elif len(registers) != 1:
        raise ValueError("One register required")
    fmt = {
        "uint16": "H",
        "int16": "h",
        "uint32": "I",
        "int32": "i",
        "float32": "f",
    }[data_type]
    payload = b"".join(int(word).to_bytes(2, "big") for word in registers)
    return struct.unpack(">" + fmt, payload)[0]


class ExtraModbusCoordinator(DataUpdateCoordinator):
    """Poll YAML entities on the same connection/lock as native Ariabox units."""

    def __init__(self, hass, entry):
        self.entry = entry
        data = entry.data
        self.gateway_key = (data["host"].lower(), data["port"])
        self.pool = hass.data.setdefault("ariabox_gateways", {})
        if self.gateway_key not in self.pool:
            self.pool[self.gateway_key] = Gateway(data)
        self.gateway = self.pool[self.gateway_key]
        self.gateway.users += 1
        self.client = self.gateway.client
        self.lock = self.gateway.lock
        self.definitions = list(iter_definitions(data))
        self.poll_times = {}
        self.request_gap_ms = int(data.get("request_gap_ms", 150))
        self.diagnostics = ModbusFailureTracker()
        self._tcp_connected = None
        intervals = [
            definition.get("scan_interval", data.get("scan_interval", 30))
            for _, _, definition in self.definitions
        ]
        super().__init__(
            hass,
            _LOGGER,
            name=entry.title,
            update_interval=timedelta(seconds=min(intervals or [30])),
        )

    def close(self):
        self.gateway.users -= 1
        if not self.gateway.users:
            self.client.close()
            self.pool.pop(self.gateway_key, None)

    async def _connect(self):
        """Share the existing TCP connection and report gateway transitions."""
        try:
            if not self.client.connected and not await self.client.connect():
                raise UpdateFailed("Gateway Modbus TCP non raggiungibile")
        except Exception:
            if self._tcp_connected is not False:
                _LOGGER.warning(
                    "extra_modbus gateway %s:%s: connessione TCP non disponibile",
                    *self.gateway_key,
                )
            self._tcp_connected = False
            raise
        if self._tcp_connected is not True:
            _LOGGER.info(
                "extra_modbus gateway %s:%s: connessione TCP attiva",
                *self.gateway_key,
            )
        self._tcp_connected = True

    async def _request(self, method, *args, **kwargs):
        """Pace all extra_modbus requests while holding the gateway lock.

        The shared pacer also coordinates with Legacy on the same host:port;
        PyModbus remains responsible for TCP transaction IDs and late frames.
        """
        return await self.gateway.legacy_pacer.run(
            lambda: method(*args, **kwargs), self.request_gap_ms
        )

    async def _read_value(self, kind, definition):
        address = definition["address"]
        slave = definition.get("slave", self.entry.data.get("slave", 1))
        register = definition["register"]
        if register in ("coil", "discrete"):
            read = (
                self.client.read_coils
                if register == "coil"
                else self.client.read_discrete_inputs
            )
            response = await self._request(read, address, count=1, device_id=slave)
            if response.isError() or not response.bits:
                raise UpdateFailed(f"Errore bit {slave}:{address}: {response}")
            return int(response.bits[0])

        data_type = definition.get("data_type", "uint16")
        count = 2 if data_type in ("uint32", "int32", "float32") else 1
        read = (
            self.client.read_input_registers
            if register == "input"
            else self.client.read_holding_registers
        )
        response = await self._request(read, address, count=count, device_id=slave)
        if response.isError() or len(response.registers) < count:
            raise UpdateFailed(f"Errore registro {slave}:{address}: {response}")
        return decode_registers(
            response.registers[:count],
            data_type,
            definition.get("word_order", "big"),
        )

    async def _async_update_data(self):
        now = time.monotonic()
        result = dict(self.data or {})
        async with self.lock:
            await self._connect()
            for key, kind, definition in self.definitions:
                interval = definition.get(
                    "scan_interval", self.entry.data.get("scan_interval", 30)
                )
                if now - self.poll_times.get(key, float("-inf")) < interval:
                    continue
                self.poll_times[key] = now
                slave = definition.get("slave", self.entry.data.get("slave", 1))
                try:
                    result[key] = await self._read_value(kind, definition)
                except Exception as exc:
                    result.pop(key, None)
                    count, warning = self.diagnostics.failure(slave)
                    logger = _LOGGER.warning if warning else _LOGGER.debug
                    logger(
                        "extra_modbus %s:%s slave=%s entity=%s register=%s "
                        "addr=%s failures=%s tcp_connected=%s: %s",
                        self.entry.data["host"],
                        self.entry.data["port"],
                        slave,
                        key,
                        definition["register"],
                        definition["address"],
                        count,
                        self.client.connected,
                        exc,
                    )
                else:
                    recovered = self.diagnostics.success(slave)
                    if recovered:
                        _LOGGER.info(
                            "extra_modbus %s:%s slave=%s: lettura recuperata "
                            "dopo %s errori consecutivi",
                            self.entry.data["host"],
                            self.entry.data["port"],
                            slave,
                            recovered,
                        )
        return result

    async def write_switch(self, key, definition, enabled):
        """Write and read back only an explicitly configured output."""
        value = definition["on_value"] if enabled else definition["off_value"]
        slave = definition.get("slave", self.entry.data.get("slave", 1))
        address = definition["address"]
        async with self.lock:
            await self._connect()
            if definition["register"] == "coil":
                response = await self._request(
                    self.client.write_coil, address, bool(value), device_id=slave
                )
            else:
                response = await self._request(
                    self.client.write_register, address, int(value), device_id=slave
                )
            if response.isError():
                raise RuntimeError(f"Scrittura Modbus fallita: {response}")
            confirmed = await self._read_value("switch", definition)
            updated = dict(self.data or {})
            updated[key] = confirmed
            self.poll_times[key] = time.monotonic()
            self.async_set_updated_data(updated)
            if confirmed != value:
                raise RuntimeError(
                    f"Scrittura Modbus non confermata: {value}, letto {confirmed}"
                )


class ExtraModbusEntity(CoordinatorEntity):
    """Common identity and availability for YAML-defined entities."""

    _attr_has_entity_name = True

    def __init__(self, coordinator, entry, key, definition, kind):
        super().__init__(coordinator)
        self.definition = definition
        self.key = key
        host = entry.data["host"].lower()
        port = entry.data["port"]
        self._attr_unique_id = f"extra_{host}_{port}_{kind}_{definition['id']}"
        self._attr_name = definition["name"]
        self._attr_suggested_object_id = slugify(
            f"{entry.title}_{definition['name']}"
        )
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, f"extra:{host}:{port}")},
            name=entry.title,
            manufacturer="Modbus",
            model="TCP Gateway",
        )

    @property
    def available(self):
        return (
            super().available
            and self.coordinator.data is not None
            and self.key in self.coordinator.data
        )


class ExtraSensor(ExtraModbusEntity, SensorEntity):
    def __init__(self, coordinator, entry, key, definition):
        super().__init__(coordinator, entry, key, definition, "sensor")
        self._attr_native_unit_of_measurement = definition.get("unit_of_measurement")
        self._attr_device_class = definition.get("device_class")
        self._attr_state_class = definition.get("state_class")

    @property
    def native_value(self):
        if not self.available:
            return None
        raw = self.coordinator.data[self.key]
        value = raw * self.definition["scale"] + self.definition["offset"]
        return round(value, self.definition["precision"])


class ExtraBinarySensor(ExtraModbusEntity, BinarySensorEntity):
    def __init__(self, coordinator, entry, key, definition):
        super().__init__(coordinator, entry, key, definition, "binary_sensor")
        self._attr_device_class = definition.get("device_class")

    @property
    def is_on(self):
        if not self.available:
            return None
        return self.coordinator.data[self.key] == self.definition["on_value"]


class ExtraSwitch(ExtraModbusEntity, SwitchEntity):
    def __init__(self, coordinator, entry, key, definition):
        super().__init__(coordinator, entry, key, definition, "switch")

    @property
    def is_on(self):
        if not self.available:
            return None
        return self.coordinator.data[self.key] == self.definition["on_value"]

    async def async_turn_on(self, **kwargs):
        await self.coordinator.write_switch(self.key, self.definition, True)

    async def async_turn_off(self, **kwargs):
        await self.coordinator.write_switch(self.key, self.definition, False)
