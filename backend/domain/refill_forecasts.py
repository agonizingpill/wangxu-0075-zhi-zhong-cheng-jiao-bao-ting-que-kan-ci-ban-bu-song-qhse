"""Create a dated forecast and record actual still-unpacked shortages alongside it."""
from core.errors import DomainError
from core.jobs import enqueue
from domain.editions import acknowledged,edition,kiosk,morning
from domain.weekday_quantiles import estimate


def add_history(conn,code,data):
    kiosk(conn,code,lock=True)
    return conn.execute(
        """
        INSERT INTO archived_shortages(kiosk,service_day,arrival_block,missing_count)
        VALUES (%s,%s,%s,%s) RETURNING *
        """, (code,data.service_day,data.arrival_block,data.missing_count),
    ).fetchone()


def request(conn,code,issue):
    kiosk(conn,code)
    edition(conn,issue)
    if not acknowledged(conn,code,issue):
        raise DomainError(409, "No verified morning count for this kiosk edition")
    return enqueue(conn,"estimate_kiosk_shortfall",{"kiosk":code,"edition":issue})


def analyze(conn,code,issue):
    kiosk(conn,code)
    target = edition(conn,issue)
    series = conn.execute(
        """
        SELECT service_day,arrival_block,missing_count FROM archived_shortages
        WHERE kiosk=%s AND service_day<%s ORDER BY service_day DESC,arrival_block LIMIT 180
        """, (code,target["publication_day"]),
    ).fetchall()
    report = estimate(series,target["publication_day"],target["arrival_block"])
    unresolved = sum(row["shortage"] and row["replacement_serial"] is None for row in morning(conn,code,issue))
    return {"kiosk":code,"edition":issue,"confirmed_unpacked":unresolved,
            "forecast_reserve":min(unresolved,report["q90"]),**report}


def scoped_job(conn,job_id,code,issue):
    job = conn.execute("SELECT kind,status,result FROM jobs WHERE id=%s", (job_id,)).fetchone()
    if not job or job["kind"] != "estimate_kiosk_shortfall" or job["status"] != "succeeded":
        raise DomainError(409, "A completed refill estimate is required for the cargo docket")
    if (job["result"]["kiosk"],job["result"]["edition"]) != (code,issue):
        raise DomainError(409, "Refill estimate belongs to a different kiosk or edition")
