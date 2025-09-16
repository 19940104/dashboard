from fastapi import APIRouter, Query
from datetime import datetime
from app.services.stats_service import get_kpis, get_trend, get_weekly_stats, get_factory_stats, get_user_table

router = APIRouter(prefix="/api", tags=["api"])

def _parse_dt(s: str | None):
    if not s:
        return None
    return datetime.fromisoformat(s)

@router.get("/kpis")
def api_kpis(date_from: str | None = Query(None), date_to: str | None = Query(None)):
    return get_kpis(_parse_dt(date_from), _parse_dt(date_to))

@router.get("/trend")
def api_trend(date_from: str | None = Query(None), date_to: str | None = Query(None)):
    return get_trend(_parse_dt(date_from), _parse_dt(date_to))

@router.get("/weekly")
def api_weekly(date_from: str | None = Query(None), date_to: str | None = Query(None)):
    return get_weekly_stats(_parse_dt(date_from), _parse_dt(date_to))

@router.get("/factory")
def api_factory():
    return get_factory_stats()

@router.get("/users")
def api_users():
    return get_user_table()
