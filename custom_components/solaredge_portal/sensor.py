"""Sensors for SolarEdge Portal."""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from homeassistant.components.sensor import (
    SensorDeviceClass, SensorEntity, SensorEntityDescription, SensorStateClass,
)
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import EntityCategory, UnitOfEnergy, UnitOfPower
from homeassistant.core import HomeAssistant
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import DOMAIN
from .coordinator import SolarEdgePortalCoordinator


def _energy(key: str, name: str, sc: SensorStateClass) -> SensorEntityDescription:
    return SensorEntityDescription(
        key=key, name=name, device_class=SensorDeviceClass.ENERGY,
        native_unit_of_measurement=UnitOfEnergy.KILO_WATT_HOUR, state_class=sc,
    )


SENSORS: tuple[SensorEntityDescription, ...] = (
    SensorEntityDescription(
        key="current_power_w", name="Moc bieżąca", device_class=SensorDeviceClass.POWER,
        native_unit_of_measurement=UnitOfPower.WATT, state_class=SensorStateClass.MEASUREMENT,
    ),
    _energy("energy_today_kwh", "Energia dziś", SensorStateClass.TOTAL_INCREASING),
    # Wczoraj/miesiąc/rok resetują się okresowo, nie nadają się do panelu Energia -> bez state_class total
    _energy("energy_yesterday_kwh", "Energia wczoraj", SensorStateClass.MEASUREMENT),
    _energy("energy_month_kwh", "Energia miesiąc", SensorStateClass.TOTAL_INCREASING),
    _energy("energy_year_kwh", "Energia rok", SensorStateClass.TOTAL_INCREASING),
    _energy("energy_lifetime_kwh", "Energia łącznie", SensorStateClass.TOTAL_INCREASING),
    SensorEntityDescription(key="status", name="Status instalacji", icon="mdi:solar-power"),
    SensorEntityDescription(key="optimizer_count", name="Liczba optymalizatorów", icon="mdi:solar-panel", entity_category=EntityCategory.DIAGNOSTIC),
    SensorEntityDescription(key="alerts", name="Alerty", icon="mdi:alert-outline", state_class=SensorStateClass.MEASUREMENT),
)


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry, async_add_entities: AddEntitiesCallback) -> None:
    coordinator, _ = hass.data[DOMAIN][entry.entry_id]
    entities: list[SensorEntity] = [SiteSensor(coordinator, d) for d in SENSORS]
    async_add_entities(entities)


class SiteSensor(CoordinatorEntity[SolarEdgePortalCoordinator], SensorEntity):
    _attr_has_entity_name = True

    def __init__(self, coordinator: SolarEdgePortalCoordinator, description: SensorEntityDescription) -> None:
        super().__init__(coordinator)
        self.entity_description = description
        self._attr_unique_id = f"{coordinator.site_id}_{description.key}"
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, coordinator.site_id)}, name=f"SolarEdge {coordinator.site_id}",
            manufacturer="SolarEdge",
        )

    @property
    def native_value(self) -> Any:
        return (self.coordinator.data or {}).get(self.entity_description.key)

    @property
    def available(self) -> bool:
        return super().available and self.entity_description.key in (self.coordinator.data or {})
