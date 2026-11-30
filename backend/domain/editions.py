"""Resolve kiosk counter, edition identity and morning readout."""
from core.errors import DomainError


def kiosk(conn, code, lock=False):
    query = "SELECT * FROM news_kiosks WHERE code=%s"
    if lock:
        query += " FOR UPDATE"
    item = conn.execute(query, (code,)).fetchone()
    if not item:
        raise DomainError(404, "News kiosk not found")
    return item


def edition(conn, code):
    item = conn.execute("SELECT * FROM press_editions WHERE code=%s", (code,)).fetchone()
    if not item:
        raise DomainError(404, "Publication edition not found")
    return item


def morning(conn, code, issue):
    return conn.execute(
        """
        SELECT m.*,r.serial IS NOT NULL AS morning_received,
               s.original_serial IS NOT NULL AS shortage,d.replacement_serial,d.van,
               a.acceptance_ref,a.received_at AS refill_received_at
        FROM morning_manifest m LEFT JOIN morning_received r ON r.serial=m.serial
        LEFT JOIN kiosk_shortages s ON s.original_serial=m.serial
        LEFT JOIN refill_dispatches d ON d.original_serial=m.serial
        LEFT JOIN refill_receipts a ON a.replacement_serial=d.replacement_serial
        WHERE m.kiosk=%s AND m.edition=%s ORDER BY m.serial
        """, (code,issue),
    ).fetchall()


def acknowledged(conn, code, issue):
    return conn.execute(
        "SELECT * FROM morning_acknowledgements WHERE kiosk=%s AND edition=%s", (code,issue),
    ).fetchone()
