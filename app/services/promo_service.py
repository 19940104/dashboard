# app/services/promo_service.py
"""
漏斗分析：
  可觸達（名冊）→ 已安裝（Device）→ 登入（期間）→ 有發訊息（期間）→ 回訪（≥2日活）→ 重度（期間≥N則）
  - 支援 range token 或明確日期
  - 回傳 stages / rates / by_factory
"""

from __future__ import annotations
import pandas as pd
from datetime import datetime, timedelta, timezone
from typing import Dict, Set
from app.core.config import get_settings
from app.core.db import query_df
from app.services.stats_service import get_all_data, resolve_range

S = get_settings()
TZ = timezone(timedelta(hours=8))
FUNNEL_DAYS = S.FUNNEL_DAYS
FUNNEL_POWER_MSGS = S.FUNNEL_POWER_MSGS

def _emp_col(df_users: pd.DataFrame) -> str:
    return "工號" if "工號" in df_users.columns else "EmpId"

def get_funnel_stats(range: str | None = None,
                     date_from: datetime | str | None = None,
                     date_to: datetime | str | None = None) -> Dict:
    # 解析日期
    if isinstance(date_from, str) or isinstance(date_to, str):
        date_from, date_to = resolve_range(None, str(date_from), str(date_to))
    elif date_from is None or date_to is None:
        # 若沒傳，使用 range；range 也沒傳 → 預設近 FUNNEL_DAYS
        if not range:
            range = f"{FUNNEL_DAYS}d"
        date_from, date_to = resolve_range(range, None, None)

    # 基底名冊（含廠別）
    raw = get_all_data()
    users_df: pd.DataFrame = raw["users"].copy()
    emp_col = _emp_col(users_df)
    if "廠別" not in users_df.columns:
        users_df["廠別"] = ""
    users_df[emp_col] = users_df[emp_col].astype(str)
    population_ids: Set[str] = set(users_df[emp_col].dropna())

    # 已安裝（Device）
    df_installed = query_df("SELECT DISTINCT EmpId FROM UTLife_DeviceInfoList WITH (NOLOCK)")
    installed_ids = set(df_installed["EmpId"].dropna().astype(str))

    # 登入（期間）
    df_active = query_df(
        f"""
        SELECT {S.APP_LOGIN_USER_COL} AS EmpId, CAST({S.APP_LOGIN_AT_COL} AS DATE) AS D
        FROM {S.APP_LOGIN_TABLE} WITH (NOLOCK)
        WHERE {S.APP_LOGIN_AT_COL} >= ? AND {S.APP_LOGIN_AT_COL} <= ?
        """,
        (date_from, date_to),
    )
    if not df_active.empty:
        df_active["EmpId"] = df_active["EmpId"].astype(str)
        active_ids = set(df_active["EmpId"].dropna())
        df_days = df_active.groupby("EmpId")["D"].nunique().reset_index(name="Days")
        returning_ids = set(df_days.loc[df_days["Days"] >= 2, "EmpId"])
    else:
        active_ids = set()
        returning_ids = set()

    # 發訊息（期間）與重度
    df_msg = query_df(
        f"""
        SELECT {S.APP_MSG_USER_COL} AS EmpId, COUNT(*) AS Cnt
        FROM {S.APP_MSG_TABLE} WITH (NOLOCK)
        WHERE {S.APP_MSG_AT_COL} >= ? AND {S.APP_MSG_AT_COL} <= ?
        GROUP BY {S.APP_MSG_USER_COL}
        """,
        (date_from, date_to),
    )
    if not df_msg.empty:
        df_msg["EmpId"] = df_msg["EmpId"].astype(str)
        senders_ids = set(df_msg["EmpId"])
        power_ids = set(df_msg.loc[df_msg["Cnt"] >= FUNNEL_POWER_MSGS, "EmpId"])
    else:
        senders_ids = set()
        power_ids = set()

    # 計數（以母體交集，避免混入非名冊）
    pop = len(population_ids)
    installed = len(population_ids & installed_ids)
    active = len(population_ids & active_ids)
    senders = len(population_ids & senders_ids)
    returning = len(population_ids & returning_ids)
    power = len(population_ids & power_ids)

    # by factory
    emp2fac = dict(zip(users_df[emp_col], users_df["廠別"]))
    factories = [f for f in users_df["廠別"].dropna().unique().tolist() if f != ""]
    sets = {
        "population": population_ids,
        "installed": population_ids & installed_ids,
        "active": population_ids & active_ids,
        "senders": population_ids & senders_ids,
        "returning": population_ids & returning_ids,
        "power": population_ids & power_ids,
    }
    by_factory = []
    for f in sorted(factories):
        row = {"factory": f}
        for k, sset in sets.items():
            row[k] = sum(1 for eid in sset if emp2fac.get(eid) == f)
        by_factory.append(row)

    def pct(a, b):
        b = max(1, b)
        return round(a * 100.0 / b, 2)

    stages = [
        {"key":"population","label":"可觸達（名冊）","count":pop},
        {"key":"installed","label":"已安裝（Device）","count":installed},
        {"key":"active","label":"登入（期間）","count":active},
        {"key":"senders","label":"有發訊息","count":senders},
        {"key":"returning","label":"回訪（≥2日活）","count":returning},
        {"key":"power","label":f"重度（≥{FUNNEL_POWER_MSGS}則）","count":power},
    ]
    rates = [
        {"from":"可觸達","to":"已安裝","rate": pct(installed, pop)},
        {"from":"已安裝","to":"登入","rate": pct(active, installed)},
        {"from":"登入","to":"有發訊息","rate": pct(senders, active)},
        {"from":"有發訊息","to":"回訪","rate": pct(returning, senders)},
        {"from":"有發訊息","to":"重度","rate": pct(power, senders)},
        {"from":"可觸達(母體)","to":"重度","rate": pct(power, pop)},
    ]

    return {
        "period": {
            "from": date_from.strftime("%Y-%m-%d"),
            "to": date_to.strftime("%Y-%m-%d"),
            "days": (date_to.date() - date_from.date()).days + 1,
        },
        "stages": stages,
        "rates": rates,
        "by_factory": by_factory,
    }
