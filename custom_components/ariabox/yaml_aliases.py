"""Safe compatibility aliases for Ariabox extra_modbus YAML.

Only translates alternative input spellings to the established internal schema.
Never changes the unique ID generation algorithm in extra_modbus.py.
"""
from collections.abc import Mapping


def normalize_entity_aliases(value):
    """Accept Modbus-style unique_id/input_type while preserving original keys.

    id and unique_id are interchangeable *only as input field names*: the
    resulting HA entity unique_id remains host/port/kind/id scoped.
    Conflicting duplicates fail explicitly rather than choosing a silent winner.
    """
    if not isinstance(value, Mapping):
        return value

    result = dict(value)
    for alias, canonical in (("unique_id", "id"), ("input_type", "register")):
        if alias not in result:
            continue
        supplied = result.pop(alias)
        if canonical in result and result[canonical] != supplied:
            raise ValueError(
                f"Conflicting extra_modbus values for {canonical} and {alias}"
            )
        result[canonical] = supplied
    return result
