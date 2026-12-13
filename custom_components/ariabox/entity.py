from homeassistant.util import slugify
from homeassistant.helpers.update_coordinator import CoordinatorEntity
from homeassistant.helpers.device_registry import DeviceInfo
from .const import DOMAIN
from .legacy_names import legacy_target_id


class AriaboxEntity(CoordinatorEntity):
    _attr_has_entity_name = True

    def __init__(self, coordinator, entry, key):
        super().__init__(coordinator)
        self._attr_unique_id = f"{entry.entry_id}_{key}"
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, entry.entry_id)},
            name=entry.title,
            manufacturer="Ariabox",
            model="Modbus TCP",
        )

        self._legacy_suggested_object_id = None
        if coordinator.legacy and key == "climate":
            # Preserve the original climate.ariabox_XX naming policy.
            self._attr_suggested_object_id = slugify(entry.title)
        if coordinator.legacy and entry.data.get("legacy_names", True):
            target = legacy_target_id("sensor", slugify(entry.title), key)
            if target:
                # With has_entity_name=True Home Assistant prepends the device
                # name, yielding e.g. sensor.ariabox_09_pressione instead of
                # sensor.pressione_ariabox_09.
                self._attr_has_entity_name = False
                self._legacy_suggested_object_id = target.split(".", 1)[1]

    @property
    def suggested_object_id(self):
        """HA 2026+ obtains this via a property, not _attr_suggested_object_id."""
        return self._legacy_suggested_object_id or super().suggested_object_id
