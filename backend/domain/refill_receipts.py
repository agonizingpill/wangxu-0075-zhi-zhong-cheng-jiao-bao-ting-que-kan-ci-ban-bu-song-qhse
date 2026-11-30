"""Record exactly the replacement actually accepted from its assigned run."""
from core.errors import DomainError
from domain.editions import kiosk


def accept(conn,code,issue,paper,actor):
    kiosk(conn,code,lock=True)
    packed = conn.execute(
        """
        SELECT d.packed_by,v.departure FROM refill_dispatches d
        JOIN morning_manifest m ON m.serial=d.original_serial JOIN refill_vans v ON v.code=d.van
        WHERE d.replacement_serial=%s AND m.kiosk=%s AND m.edition=%s
        """, (paper.replacement_serial,code,issue),
    ).fetchone()
    if not packed:
        raise DomainError(409, "Accept only a replacement actually dispatched for this edition and kiosk")
    if paper.received_at < packed["departure"]:
        raise DomainError(409, "Counter acknowledgment cannot precede the refill van's departure")
    if actor == packed["packed_by"]:
        raise DomainError(409, "Depot packer and kiosk acknowledgment must be independent")
    return conn.execute(
        """
        INSERT INTO refill_receipts(replacement_serial,acceptance_ref,received_at,checked_by)
        VALUES(%s,%s,%s,%s) RETURNING *
        """, (paper.replacement_serial,paper.acceptance_ref,paper.received_at,actor),
    ).fetchone()
