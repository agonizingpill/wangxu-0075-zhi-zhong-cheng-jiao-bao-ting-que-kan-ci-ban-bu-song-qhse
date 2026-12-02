"""Reserve first-run van space for same-route kiosks whose morning count is pending."""
from math import ceil

from core.errors import DomainError
from domain.editions import edition,kiosk

MINIMUM_COMPLETE_DAYS = 6
MAXIMUM_SAMPLE_DAYS = 12


def lock_route(conn, route, issue):
    """Serialise against morning confirmation by locking each route kiosk in code order."""
    codes = [
        row["code"]
        for row in conn.execute(
            """
            SELECT k.code FROM news_kiosks k
            WHERE k.service_route=%s
              AND EXISTS (SELECT 1 FROM morning_manifest m WHERE m.kiosk=k.code AND m.edition=%s)
            ORDER BY k.code
            """, (route, issue),
        )
    ]
    for code in codes:
        conn.execute("SELECT 1 FROM news_kiosks WHERE code=%s FOR UPDATE", (code,))
    return codes


def waiting_kiosks(conn, route, issue):
    """Kiosks owing this issue on the route that have not yet submitted a morning count."""
    return [
        row["code"]
        for row in conn.execute(
            """
            SELECT k.code FROM news_kiosks k
            WHERE k.service_route=%s
              AND EXISTS (SELECT 1 FROM morning_manifest m WHERE m.kiosk=k.code AND m.edition=%s)
              AND NOT EXISTS (SELECT 1 FROM morning_acknowledgements a WHERE a.kiosk=k.code AND a.edition=%s)
            ORDER BY k.code
            """, (route, issue, issue),
        )
    ]


def _decision(conn, pending, target):
    rows = conn.execute(
        """
        SELECT kiosk,service_day,arrival_block,missing_count
        FROM archived_shortages
        WHERE kiosk=ANY(%s) AND service_day<%s
        ORDER BY service_day DESC, arrival_block
        """, (pending, target["publication_day"]),
    ).fetchall()
    observed = {}
    for row in rows:
        # Explicit zeros count as recorded; a day missing any kiosk is incomplete and skipped.
        if row["arrival_block"] != target["arrival_block"]:
            continue
        observed.setdefault(row["service_day"], {})[row["kiosk"]] = row["missing_count"]
    complete = sorted(
        (day for day, counts in observed.items() if len(counts) == len(pending)),
        reverse=True,
    )
    if len(complete) < MINIMUM_COMPLETE_DAYS:
        raise DomainError(409, "Route needs six complete earlier days before refill slots can be reserved; defer loading")
    sample = complete[:MAXIMUM_SAMPLE_DAYS]
    totals = sorted(sum(observed[day][kiosk] for kiosk in pending) for day in sample)
    return {"reserved_kiosks": pending, "reserved_slots": totals[ceil(.9 * len(totals)) - 1],
            "sample_days": sample}


def reserve(conn, van_code, route, issue, job):
    """Derive and persist the empty slots this van must keep for still-uncounted kiosks."""
    pending = waiting_kiosks(conn, route, issue)
    decision = ({"reserved_kiosks": [], "reserved_slots": 0, "sample_days": []}
                if not pending else _decision(conn, pending, edition(conn, issue)))
    conn.execute(
        """
        INSERT INTO refill_reservations(van,edition,kiosks,slots,sample_days,forecast_job,updated_at)
        VALUES (%s,%s,%s::text[],%s,%s::date[],%s,now())
        ON CONFLICT(van,edition) DO UPDATE SET kiosks=EXCLUDED.kiosks, slots=EXCLUDED.slots,
            sample_days=EXCLUDED.sample_days, forecast_job=EXCLUDED.forecast_job, updated_at=now()
        """, (van_code, issue, decision["reserved_kiosks"], decision["reserved_slots"],
              decision["sample_days"], job),
    )
    return decision


def stored(conn, van_code, issue):
    row = conn.execute(
        "SELECT kiosks,slots,sample_days FROM refill_reservations WHERE van=%s AND edition=%s",
        (van_code, issue),
    ).fetchone()
    if row is None:
        return {"reserved_kiosks": [], "reserved_slots": 0, "sample_days": []}
    return {"reserved_kiosks": row["kiosks"] or [], "reserved_slots": row["slots"],
            "sample_days": row["sample_days"] or []}


def lookup(conn, kiosk_code, issue, van_code):
    counter = kiosk(conn, kiosk_code)
    target = edition(conn, issue)
    trip = conn.execute("SELECT * FROM refill_vans WHERE code=%s", (van_code,)).fetchone()
    if trip is None:
        raise DomainError(404, "Next-edition refill van not found")
    if trip["service_route"] != counter["service_route"] or trip["service_day"] != target["publication_day"]:
        raise DomainError(409, "Refill van must serve this kiosk route and edition day")
    row = conn.execute(
        """
        SELECT kiosks,slots,sample_days,forecast_job,updated_at
        FROM refill_reservations WHERE van=%s AND edition=%s
        """, (van_code, issue),
    ).fetchone()
    if row is None:
        raise DomainError(404, "No refill slots were reserved for this van and edition")
    return {"van": van_code, "edition": issue, "reserved_kiosks": row["kiosks"] or [],
            "reserved_slots": row["slots"], "sample_days": row["sample_days"] or [],
            "forecast_job": row["forecast_job"], "recorded_at": row["updated_at"]}
