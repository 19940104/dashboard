# app/routers/dashboard.py
from fastapi import APIRouter, Request
from fastapi.responses import HTMLResponse
from fastapi.templating import Jinja2Templates
from time import time

from app.services.stats_service import (
    get_kpis, get_trend, get_weekly_stats, get_factory_stats, get_user_table,
    resolve_range, get_dept_usage
)
from app.services.promo_service import get_funnel_stats

router = APIRouter()
templates = Jinja2Templates(directory="app/templates")

_TTL_SEC = 120
_cache = {}

def _get_or_set(key: str, func):
    now = time()
    hit = _cache.get(key)
    if hit and now - hit[0] < _TTL_SEC:
        return hit[1]
    val = func()
    _cache[key] = (now, val)
    return val

@router.get("/", response_class=HTMLResponse)
def dashboard(request: Request):
    # 原首頁（保留）
    kpis   = _get_or_set("kpis",   lambda: get_kpis())
    trend  = _get_or_set("trend",  lambda: get_trend())
    weekly = _get_or_set("weekly", lambda: get_weekly_stats())
    factory= _get_or_set("factory",lambda: get_factory_stats())
    users  = _get_or_set("users",  lambda: get_user_table())[:50]
    return templates.TemplateResponse("dashboard.html", {
        "request": request,
        "kpis": kpis,
        "trend": trend,
        "weekly": weekly,
        "factory": factory,
        "users": users,
    })

@router.get("/screen", response_class=HTMLResponse)
def screen(request: Request, range: str | None = None, date_from: str | None = None, date_to: str | None = None):
    """
    科技感大屏（單頁）：KPI + 趨勢 + 部門/廠別 + 漏斗
    支援 ?range=today/7d/month/quarter/year 或 ?date_from=YYYY-MM-DD&date_to=YYYY-MM-DD
    """
    start, end = resolve_range(range, date_from, date_to)

    kpis   = get_kpis(start, end)
    trend  = get_trend(start, end)
    factory= get_factory_stats()
    dept   = get_dept_usage(start, end, top_n=10)
    funnel = get_funnel_stats(range=None, date_from=start, date_to=end)

    return templates.TemplateResponse("screen.html", {
        "request": request,
        "kpis": kpis,
        "trend": trend,
        "factory": factory,
        "dept": dept,
        "funnel": funnel,
        "period": {"from": start.strftime("%Y-%m-%d"), "to": end.strftime("%Y-%m-%d")}
    })
