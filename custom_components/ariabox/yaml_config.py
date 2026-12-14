"""Validation for optional generic Modbus gateway definitions in YAML."""

import voluptuous as vol

from homeassistant.helpers import config_validation as cv

from .const import DOMAIN
from .yaml_aliases import normalize_entity_aliases


def bounded_int(low, high):
    return vol.All(vol.Coerce(int), vol.Range(min=low, max=high))


SENSOR_SCHEMA = vol.All(
    normalize_entity_aliases,
    vol.Schema(
    {
        vol.Required("id"): cv.slug,
        vol.Required("name"): cv.string,
        vol.Required("address"): bounded_int(0, 65535),
        vol.Optional("slave"): bounded_int(1, 247),
        vol.Optional("register", default="holding"): vol.In(["holding", "input"]),
        vol.Optional("data_type", default="uint16"): vol.In(
            ["uint16", "int16", "uint32", "int32", "float32"]
        ),
        vol.Optional("word_order", default="big"): vol.In(["big", "little"]),
        vol.Optional("scale", default=1): vol.Coerce(float),
        vol.Optional("offset", default=0): vol.Coerce(float),
        vol.Optional("precision", default=2): bounded_int(0, 8),
        vol.Optional("scan_interval"): bounded_int(5, 3600),
        vol.Optional("unit_of_measurement"): cv.string,
        vol.Optional("device_class"): cv.string,
        vol.Optional("state_class"): vol.In(
            ["measurement", "total", "total_increasing"]
        ),
    }
    ),
)

BINARY_SENSOR_SCHEMA = vol.All(
    normalize_entity_aliases,
    vol.Schema(
    {
        vol.Required("id"): cv.slug,
        vol.Required("name"): cv.string,
        vol.Required("address"): bounded_int(0, 65535),
        vol.Optional("slave"): bounded_int(1, 247),
        vol.Optional("register", default="coil"): vol.In(
            ["coil", "discrete", "holding", "input"]
        ),
        vol.Optional("on_value", default=1): bounded_int(0, 65535),
        vol.Optional("scan_interval"): bounded_int(5, 3600),
        vol.Optional("device_class"): cv.string,
    }
    ),
)

SWITCH_SCHEMA = vol.All(
    normalize_entity_aliases,
    vol.Schema(
    {
        vol.Required("id"): cv.slug,
        vol.Required("name"): cv.string,
        vol.Required("address"): bounded_int(0, 65535),
        vol.Optional("slave"): bounded_int(1, 247),
        vol.Optional("register", default="coil"): vol.In(["coil", "holding"]),
        vol.Optional("on_value", default=1): bounded_int(0, 65535),
        vol.Optional("off_value", default=0): bounded_int(0, 65535),
        vol.Optional("scan_interval"): bounded_int(5, 3600),
    }
    ),
)


def validate_gateway(gateway):
    if not any(gateway.get(group) for group in ("sensors", "binary_sensors", "switches")):
        raise vol.Invalid("At least one generic Modbus entity is required")
    for group in ("sensors", "binary_sensors", "switches"):
        ids = [item["id"] for item in gateway.get(group, [])]
        if len(ids) != len(set(ids)):
            raise vol.Invalid(f"Duplicate IDs in {group}")
    for switch in gateway.get("switches", []):
        if switch["register"] == "coil" and (
            switch["on_value"] != 1 or switch["off_value"] != 0
        ):
            raise vol.Invalid("Coil switches require on_value: 1 and off_value: 0")
        if switch["on_value"] == switch["off_value"]:
            raise vol.Invalid("Switch on_value and off_value must differ")
    return gateway


GATEWAY_SCHEMA = vol.All(
    vol.Schema(
        {
            vol.Required("host"): vol.All(cv.string, vol.Length(min=1)),
            vol.Optional("port", default=8899): bounded_int(1, 65535),
            vol.Optional("name", default="Generic Modbus"): cv.string,
            vol.Optional("slave", default=1): bounded_int(1, 247),
            vol.Optional("scan_interval", default=30): bounded_int(5, 3600),
            vol.Optional("timeout", default=3): bounded_int(1, 30),
            vol.Optional("retries", default=0): bounded_int(0, 3),
            vol.Optional("request_gap_ms", default=150): bounded_int(0, 1000),
            vol.Optional("sensors", default=list): [SENSOR_SCHEMA],
            vol.Optional("binary_sensors", default=list): [BINARY_SENSOR_SCHEMA],
            vol.Optional("switches", default=list): [SWITCH_SCHEMA],
        }
    ),
    validate_gateway,
)


def validate_gateways(gateways):
    keys = [(item["host"].lower(), item["port"]) for item in gateways]
    if len(set(keys)) != len(keys):
        raise vol.Invalid("Combine definitions using the same host and port")
    return gateways


CONFIG_SCHEMA = vol.Schema(
    {
        vol.Optional(DOMAIN): vol.Schema(
            {
                vol.Optional("extra_modbus", default=list): vol.All(
                    cv.ensure_list, [GATEWAY_SCHEMA], validate_gateways
                )
            }
        )
    },
    extra=vol.ALLOW_EXTRA,
)
