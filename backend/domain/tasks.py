"""Dispatch kiosk count-quantile inference."""
from core.errors import DomainError
from domain.refill_forecasts import analyze


def run(conn,kind,payload):
    if kind != "estimate_kiosk_shortfall":
        raise DomainError(422,"Unknown news kiosk forecast")
    return analyze(conn,payload["kiosk"],payload["edition"])
