"""Spend van capacity on named missing originals while allocating unique copies."""
from core.errors import DomainError
from domain.editions import edition,kiosk,morning
from domain.refill_forecasts import scoped_job


def van(conn,code,lock=False):
    q = "SELECT * FROM refill_vans WHERE code=%s"
    if lock:
        q += " FOR UPDATE"
    result = conn.execute(q, (code,)).fetchone()
    if not result:
        raise DomainError(404, "Next-edition refill van not found")
    return result


def issue(conn,code,period,van_code,body,actor):
    counter, current = kiosk(conn,code,lock=True), edition(conn,period)
    trip = van(conn,van_code,lock=True)
    if trip["service_route"] != counter["service_route"] or trip["service_day"] != current["publication_day"]:
        raise DomainError(409, "Refill van must serve this kiosk route and edition day")
    scoped_job(conn,body.forecast_job,code,period)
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
    reserved = conn.execute("SELECT COUNT(*) AS n FROM refill_dispatches WHERE van=%s", (van_code,)).fetchone()["n"]
    if reserved + len(copies) > trip["copy_capacity"]:
        raise DomainError(409, "Van has insufficient physical copy capacity")
    for item in body.copies:
        conn.execute(
            """
            INSERT INTO refill_dispatches(original_serial,replacement_serial,van,forecast_job,packed_by)
            VALUES(%s,%s,%s,%s,%s)
            """, (item.original_serial,item.replacement_serial,van_code,body.forecast_job,actor),
        )
    return {"van":van_code,"packed":len(copies),"remaining_capacity":trip["copy_capacity"]-reserved-len(copies),
            "unpacked_after_dispatch":len(open_serials)-len(copies)}
