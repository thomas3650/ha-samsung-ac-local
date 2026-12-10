"""Entity helpers shared by the Samsung AC Local platforms."""

from typing import TYPE_CHECKING

from homeassistant.core import callback
from homeassistant.helpers.entity import Entity, EntityDescription

if TYPE_CHECKING:
    from collections.abc import Callable, Iterable

    from homeassistant.helpers.entity_platform import AddEntitiesCallback

    from .data import SamsungACConfigEntry


def add_supported_entities[D: EntityDescription](
    entry: SamsungACConfigEntry,
    async_add_entities: AddEntitiesCallback,
    descriptions: Iterable[D],
    status_attr: Callable[[D], str],
    create: Callable[[D], Entity],
) -> None:
    """
    Add each entity once the unit has reported a value for its status field.

    Units differ in what they serve: a resource the unit answers with 4.04,
    or a field it leaves out, would otherwise give an entity that stays
    unknown for good. The listener keeps watching, so an entity whose first
    read failed is added on the first poll that has a value.
    """
    coordinator = entry.runtime_data.coordinator
    pending = list(descriptions)

    @callback
    def _add_supported() -> None:
        status = coordinator.data
        if status is None or not pending:
            return
        ready = [
            d for d in pending if getattr(status, status_attr(d), None) is not None
        ]
        if not ready:
            return
        for description in ready:
            pending.remove(description)
        async_add_entities(create(description) for description in ready)

    _add_supported()
    entry.async_on_unload(coordinator.async_add_listener(_add_supported))
