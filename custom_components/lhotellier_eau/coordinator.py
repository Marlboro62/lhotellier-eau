"""Coordinateur de mise à jour L'Hotellier Eau."""
from __future__ import annotations

from datetime import datetime
import logging
from typing import Any

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import ConfigEntryAuthFailed
from homeassistant.helpers.storage import Store
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed
from homeassistant.util import dt as dt_util

from . import cache
from .api import LhotellierApi, LhotellierApiError, LhotellierAuthError, LhotellierData
from .const import DOMAIN, RETRY_INTERVAL, UPDATE_INTERVAL
from .statistics import async_import_history

_LOGGER = logging.getLogger(__name__)

type LhotellierConfigEntry = ConfigEntry[LhotellierCoordinator]


def cache_store(hass: HomeAssistant, entry_id: str) -> Store[dict[str, Any]]:
    """Fichier des dernières données connues d'un abonnement."""
    return Store(hass, 1, f"{DOMAIN}.{entry_id}", private=True)


class LhotellierCoordinator(DataUpdateCoordinator[LhotellierData]):
    config_entry: LhotellierConfigEntry

    def __init__(self, hass: HomeAssistant, entry: LhotellierConfigEntry, api: LhotellierApi) -> None:
        super().__init__(
            hass,
            _LOGGER,
            config_entry=entry,
            name=DOMAIN,
            update_interval=UPDATE_INTERVAL,
        )
        self.api = api
        self.last_success: datetime | None = None
        self._store = cache_store(hass, entry.entry_id)

    async def async_load_cache(self) -> bool:
        """Reprend les dernières données connues ; False s'il n'y en a pas."""
        cached = cache.load(await self._store.async_load())
        if cached is None:
            return False
        self.data, self.last_success = cached
        return True

    async def _async_update_data(self) -> LhotellierData:
        try:
            data = await self.api.fetch_all()
        except LhotellierAuthError as err:
            raise ConfigEntryAuthFailed(str(err)) from err
        except LhotellierApiError as err:
            # Sans données à afficher, Home Assistant garde ses propres délais, plus courts
            retry = RETRY_INTERVAL.total_seconds() if self.data else None
            raise UpdateFailed(str(err), retry_after=retry) from err
        # Anciens relevés et factures dans les statistiques longue durée (tableau Énergie)
        async_import_history(self.hass, str(self.config_entry.unique_id), data)
        self.last_success = dt_util.utcnow()
        await self._store.async_save(cache.dump(data, self.last_success))
        return data
