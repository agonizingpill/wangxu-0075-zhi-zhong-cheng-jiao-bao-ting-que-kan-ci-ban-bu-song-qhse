"""Lock the morning receipt list and reject any shortage for a recorded original."""
from core.errors import DomainError
from domain.editions import acknowledged,edition,kiosk,morning


def confirm(conn, code, issue, form, actor):
    kiosk(conn,code,lock=True)
    edition(conn,issue)
    expected = {row["serial"] for row in morning(conn,code,issue)}
    received = set(form.received_serials)
    if not expected or not received <= expected or len(received) != len(form.received_serials):
        raise DomainError(409, "Morning count must list distinct serials from this kiosk edition's crate")
    record = conn.execute(
        """
        INSERT INTO morning_acknowledgements(kiosk,edition,count_ref,actual_count,acknowledged_by)
        VALUES (%s,%s,%s,%s,%s) RETURNING *
        """, (code,issue,form.count_ref,len(received),actor),
    ).fetchone()
    with conn.cursor() as cursor:
        cursor.executemany("INSERT INTO morning_received(serial) VALUES(%s)", [(serial,) for serial in sorted(received)])
    return record


def report(conn,code,issue,missing,actor):
    kiosk(conn,code,lock=True)
    if acknowledged(conn,code,issue) is None:
        raise DomainError(409, "Acknowledge the physical morning crate before declaring a missing copy")
    record = next((row for row in morning(conn,code,issue) if row["serial"] == missing.original_serial),None)
    if not record:
        raise DomainError(409, "Shortage must cite an original from this exact kiosk and issue")
    if record["morning_received"]:
        raise DomainError(409, "Morning receipt already acknowledges this copy")
    return conn.execute(
        """
        INSERT INTO kiosk_shortages(original_serial,report_ref,reported_by) VALUES(%s,%s,%s) RETURNING *
        """, (missing.original_serial,missing.report_ref,actor),
    ).fetchone()
