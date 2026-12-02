"""Expose edition manifests, identified gaps, next-route packing and arrivals."""
from fastapi import APIRouter,Depends

from core.access import allow
from core.db import transaction
from domain import editions,morning_differences,refill_forecasts,refill_receipts,van_dispatch,van_reservations
from domain.contracts import AcceptInput,DispatchInput,MissingInput,MorningInput,RunningHistory

router = APIRouter(tags=["报亭缺刊与次班补发"])


@router.get("/delivery-schedule")
def schedule(_actor=Depends(allow())):
    with transaction() as c:
        return {"kiosks":c.execute("SELECT * FROM news_kiosks ORDER BY code LIMIT 100").fetchall(),
                "editions":c.execute("SELECT * FROM press_editions ORDER BY publication_day DESC LIMIT 50").fetchall(),
                "vans":c.execute("SELECT * FROM refill_vans ORDER BY departure LIMIT 100").fetchall()}


@router.get("/kiosks/{code}/editions/{issue}")
def docket(code: str,issue: str,_actor=Depends(allow())):
    with transaction() as c:
        c.execute("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ READ ONLY")
        editions.kiosk(c,code)
        return {"edition":editions.edition(c,issue),"morning":editions.acknowledged(c,code,issue),
                "copies":editions.morning(c,code,issue)}


@router.post("/kiosks/{code}/editions/{issue}/morning",status_code=201)
def morning(code: str,issue: str,body: MorningInput,actor=Depends(allow("operator","admin"))):
    with transaction() as c:
        return morning_differences.confirm(c,code,issue,body,actor["username"])


@router.post("/kiosks/{code}/editions/{issue}/shortages",status_code=201)
def missing(code: str,issue: str,body: MissingInput,actor=Depends(allow("operator","admin"))):
    with transaction() as c:
        return morning_differences.report(c,code,issue,body,actor["username"])


@router.post("/kiosks/{code}/shortage-history",status_code=201)
def history(code: str,body: RunningHistory,_actor=Depends(allow("admin"))):
    with transaction() as c:
        return refill_forecasts.add_history(c,code,body)


@router.post("/kiosks/{code}/editions/{issue}/forecast",status_code=202)
def forecast(code: str,issue: str,_actor=Depends(allow("operator","admin"))):
    with transaction() as c:
        return refill_forecasts.request(c,code,issue)


@router.get("/kiosks/{code}/editions/{issue}/vans/{van}/reservation")
def reservation(code: str,issue: str,van: str,_actor=Depends(allow())):
    with transaction() as c:
        return van_reservations.lookup(c,code,issue,van)


@router.post("/kiosks/{code}/editions/{issue}/vans/{van}/dispatch",status_code=201)
def dispatch(code: str,issue: str,van: str,body: DispatchInput,actor=Depends(allow("admin"))):
    with transaction() as c:
        return van_dispatch.issue(c,code,issue,van,body,actor["username"])


@router.post("/kiosks/{code}/editions/{issue}/refill-receipts",status_code=201)
def accept(code: str,issue: str,body: AcceptInput,actor=Depends(allow("operator","admin"))):
    with transaction() as c:
        return refill_receipts.accept(c,code,issue,body,actor["username"])
