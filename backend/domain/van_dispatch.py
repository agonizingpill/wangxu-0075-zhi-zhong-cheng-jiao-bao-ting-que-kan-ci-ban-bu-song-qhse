"""Spend van capacity on named missing originals while keeping room for still-uncounted kiosks."""
from core.errors import DomainError
from domain.editions import edition,kiosk,morning
from domain.refill_forecasts import scoped_job
from domain.van_reservations import lock_route,reserve,stored


def van(conn,code,lock=False):
    q = "SELECT * FROM refill_vans WHERE code=%s"
    if lock:
        q += " FOR UPDATE"
    result = conn.execute(q, (code,)).fetchone()
    if not result:
        raise DomainError(404, "Next-edition refill van not found")
    return result


def _replay(conn,van_code,body):
    rows = conn.execute(
        "SELECT original_serial,replacement_serial FROM refill_dispatches WHERE van=%s AND forecast_job=%s",
        (van_code,body.forecast_job),
    ).fetchall()
    packed = {row["original_serial"]:row["replacement_serial"] for row in rows}
    if len(rows) != len(body.copies) or not all(packed.get(part.original_serial) == part.replacement_serial for part in body.copies):
        return None
    return rows


def issue(conn,code,period,van_code,body,actor):
    counter, current = kiosk(conn,code), edition(conn,period)
    trip = van(conn,van_code,lock=True)
    if trip["service_route"] != counter["service_route"] or trip["service_day"] != current["publication_day"]:
        raise DomainError(409, "Refill van must serve this kiosk route and edition day")
    scoped_job(conn,body.forecast_job,code,period)
    replay = _replay(conn,van_code,body)
    if replay is not None:
        kept = stored(conn,van_code,period)
        packed = conn.execute("SELECT COUNT(*) AS n FROM refill_dispatches WHERE van=%s", (van_code,)).fetchone()["n"]
        return {"van":van_code,"packed":0,"already_packed":len(replay),
                "remaining_capacity":trip["copy_capacity"]-packed-kept["reserved_slots"],"replayed":True, **kept}
    # Serialise with morning confirmation before reading who is still uncounted.
    lock_route(conn,trip["service_route"],period)
    copies = {part.replacement_serial for part in body.copies}
    originals = {part.original_serial for part in body.copies}
    if len(copies) != len(body.copies) or len(originals) != len(body.copies):
        raise DomainError(409, "Cargo cannot repeat a replacement copy or original shortage")
    open_serials = {row["serial"] for row in morning(conn,code,period) if row["shortage"] and row["replacement_serial"] is None}
    if not originals <= open_serials:
        raise DomainError(409, "Each cargo line must target a still-unpacked original shortage")
    already_used = conn.execute(
        """
        SELECT serial FROM morning_manifest WHERE serial=ANY(%s)
        UNION ALL SELECT replacement_serial FROM refill_dispatches WHERE replacement_serial=ANY(%s)
        LIMIT 1
        """, (list(copies),list(copies)),
    ).fetchone()
    if already_used:
        raise DomainError(409, "Replacement cannot be an original copy or a previously allocated replacement")
    kept = reserve(conn,van_code,trip["service_route"],period,body.forecast_job)
    packed = conn.execute("SELECT COUNT(*) AS n FROM refill_dispatches WHERE van=%s", (van_code,)).fetchone()["n"]
    if packed + len(copies) + kept["reserved_slots"] > trip["copy_capacity"]:
        raise DomainError(409, f"Van must keep {kept['reserved_slots']} slots for uncounted route kiosks; insufficient physical copy capacity")
    for item in body.copies:
        conn.execute(
            """
            INSERT INTO refill_dispatches(original_serial,replacement_serial,van,forecast_job,packed_by)
            VALUES(%s,%s,%s,%s,%s)
            """, (item.original_serial,item.replacement_serial,van_code,body.forecast_job,actor),
        )
    return {"van":van_code,"packed":len(copies), **kept,
            "remaining_capacity":trip["copy_capacity"]-packed-len(copies)-kept["reserved_slots"],
            "unpacked_after_dispatch":len(open_serials)-len(copies),"replayed":False}
