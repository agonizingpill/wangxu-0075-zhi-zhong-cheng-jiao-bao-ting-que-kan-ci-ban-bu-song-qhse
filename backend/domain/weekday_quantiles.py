"""Fit a rolling count quantile with explicit same-kiosk backoff."""
from hashlib import sha256
from math import ceil
import json

from core.errors import DomainError


def estimate(rows, today, block):
    if rows:
        weekday = today.isoweekday()
        choices = (
            ("weekday_and_block", [row for row in rows if row["service_day"].isoweekday() == weekday and row["arrival_block"] == block]),
            ("kiosk_block", [row for row in rows if row["arrival_block"] == block]),
            ("kiosk_all_blocks", rows),
        )
        for pooled, records in choices:
            if len(records) >= 6:
                window = records[:12]
                counts = sorted(row["missing_count"] for row in window)
                return {
                    "method": "rolling_pooled_count_quantiles", "pool_level": pooled,
                    "days": len(window), "q50": counts[ceil(.5 * len(counts)) - 1],
                    "q90": counts[ceil(.9 * len(counts)) - 1],
                    "history_sha256": sha256(json.dumps(window,default=str,sort_keys=True).encode()).hexdigest(),
                }
    raise DomainError(409, "Kiosk needs six observed earlier windows, including explicit zeros")
