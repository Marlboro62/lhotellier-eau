"""Dernières données connues, gardées sur disque pour les pannes du portail."""
from __future__ import annotations

from dataclasses import asdict
from datetime import date, datetime
from typing import Any

from .api import Bill, LhotellierData, MeterRead

# Seules les informations utiles aux capteurs sont écrites (ni adresse, ni dates du contrat)
_SUBSCRIPTION_KEYS = ("reference", "mode_paiement", "compteur")


def dump(data: LhotellierData, updated: datetime) -> dict[str, Any]:
    """Données au format JSON."""
    return {
        "updated": updated.isoformat(),
        "subscription": {k: data.subscription.get(k) for k in _SUBSCRIPTION_KEYS},
        "bills": [{**asdict(b), "date": b.date.isoformat()} for b in data.bills],
        "reads": [{**asdict(r), "date": r.date.isoformat()} for r in data.reads],
        "yearly": [list(y) for y in data.yearly],
    }


def load(raw: Any) -> tuple[LhotellierData, datetime] | None:
    """Relit les données ; None si elles sont absentes ou illisibles."""
    try:
        data = LhotellierData(
            subscription=dict(raw["subscription"]),
            bills=[Bill(**{**b, "date": date.fromisoformat(b["date"])}) for b in raw["bills"]],
            reads=[MeterRead(**{**r, "date": datetime.fromisoformat(r["date"])}) for r in raw["reads"]],
            yearly=[(str(y), float(v)) for y, v in raw["yearly"]],
        )
        return data, datetime.fromisoformat(raw["updated"])
    except (KeyError, TypeError, ValueError):
        return None
