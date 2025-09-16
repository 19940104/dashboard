# app/services/stats_service.py
"""
統計服務：
- 讀取 SP 或直接查表（依 APP_USE_SP）
- KPI / 趨勢 / 週統計 / 廠別 / 使用者清單
- 日期比較全採一致處理（避免 datetime64 vs date 錯誤）
- resolve_range(): 支援 today/7d/month/quarter/year 或 date_from/date_to
- get_dept_usage(): 部門使用分析
"""

from __future__ import annotations
import pandas as pd
from datetime import datetime, timedelta, timezone
from typing import Dict, Tuple, List
from app.core.config import get_settings
from app.core.db import call_ut_apprecord, query_df

S = get_settings()
TZ = timezone(timedelta(hours=8))

# -------------------------
# 時間與型別處理
# -------------------------
def _default_range(days: int = 30) -> Tuple[datetime, datetime]:
    end = datetime.now(TZ).replace(hour=23, minute=59, second=59, microsecond=0)
    start = end - timedelta(days=days - 1)
    # 回傳 naive，避免 pandas tz-aware/naive 比較錯誤
    return start.replace(tzinfo=None), end.replace(tzinfo=None)

def resolve_range(range_token: str | None, date_from: str | None, date_to: str | None):
    """
    把 range token 或明確日期 轉成 (start_dt, end_dt)，一律 naive(datetime)。
      - today / week / month / quarter / year
      - 7d / 30d / 90d / 365d / 1m / 3m / 1y
      - 或傳 ISO 日期：date_from=YYYY-MM-DD, date_to=YYYY-MM-DD
    """
    if date_from and date_to:
        s = datetime.fromisoformat(date_from)
        e = datetime.fromisoformat(date_to).replace(hour=23, minute=59, second=59, microsecond=0)
        return s, e

    token = (range_token or "").lower()
    now = datetime.now(TZ)
    today0 = now.replace(hour=0, minute=0, second=0, microsecond=0).replace(tzinfo=None)
    end = now.replace(hour=23, minute=59, second=59, microsecond=0).replace(tzinfo=None)

    if token in ("today","td"):
        return today0, end

    if token in ("week","w"):
        start = today0 - timedelta(days=today0.weekday())  # 週一
        return start, start + timedelta(days=7) - timedelta(seconds=1)

    if token in ("month","m"):
        start = today0.replace(day=1)
        nm = 1 if start.month == 12 else start.month + 1
        ny = start.year + (1 if start.month == 12 else 0)
        next_start = start.replace(year=ny, month=nm, day=1)
        return start, next_start - timedelta(seconds=1)

    if token in ("quarter","q"):
        q_start_month = ((today0.month - 1)//3)*3 + 1
        start = today0.replace(month=q_start_month, day=1)
        nm = q_start_month + 3
        ny = start.year + (1 if nm > 12 else 0)
        nm = nm - 12 if nm > 12 else nm
        next_start = start.replace(year=ny, month=nm, day=1)
        return start, next_start - timedelta(seconds=1)

    if token in ("year","y"):
        start = today0.replace(month=1, day=1)
        next_start = start.replace(year=start.year+1)
        return start, next_start - timedelta(seconds=1)

    mapping = {"7d":7, "30d":30, "90d":90, "365d":365, "1m":30, "3m":90, "1y":365}
    if token in mapping:
        days = mapping[token]
        start = end - timedelta(days=days-1)
        return start, end

    # 預設近 30 天
    start = end - timedelta(days=29)
    return start, end

def _as_date_series(series_or_col) -> pd.Series:
    """轉成 date（只保留日期），遇到壞值轉 NaT 後丟掉。"""
    return pd.to_datetime(series_or_col, errors="coerce").dt.date

def _to_naive(dt: datetime) -> datetime:
    """tz-aware 轉 naive，避免比較錯誤。"""
    return dt.replace(tzinfo=None) if getattr(dt, "tzinfo", None) else dt

# -------------------------
# 原始資料載入（SP 或 直接查表）
# -------------------------
def _load_via_sp():
    return call_ut_apprecord()

def _load_via_tables():
    # users（等價 SP 的 #Final_Result + LineGPTUsers union）
    sql_final_part = """
    SELECT
      [廠別] = CASE
        WHEN t1.Factory = 'A2' THEN N'二廠'
        WHEN t1.Factory = 'AB' THEN N'四廠'
        WHEN t1.Factory = 'AK' THEN N'泰國'
        WHEN t1.Factory = 'AF' THEN N'宜蘭'
        WHEN t1.Factory = 'A1' THEN N'一廠'
        ELSE N'' END,
      [部門] = t3.OrgName,
      [工號] = t1.EmpId,
      [姓名] = t1.EmpName,
      [職稱] = t2.PositionName,
      Pid = t1.PositionId
    FROM empbas t1 WITH (NOLOCK)
    JOIN PositionTab t2 WITH (NOLOCK) ON t1.PositionId = t2.PositionId
    JOIN ClassOrg t3 WITH (NOLOCK) ON t1.UnitId = t3.OrgId
    WHERE t1.EmpId IN (SELECT DISTINCT EmpId FROM UTLife_DeviceInfoList WITH (NOLOCK))
    """
    df_final_part = query_df(sql_final_part)

    sql_other = """
    SELECT
      [廠別] = CASE WHEN LEFT(EmpId,2)='NT' THEN N'展華' ELSE N'泰國' END,
      [部門] = OrgId,
      [工號] = EmpId,
      [姓名] = EmpName,
      [職稱] = PositionName,
      Pid = LEFT(EmpId,2)
    FROM LineGPTUsers WITH (NOLOCK)
    WHERE EmpId NOT IN ('admin5566','NTtest01','GS23002','TH23001','THB0001','guest99')
    """
    df_other = query_df(sql_other)

    df_users = pd.concat([df_final_part, df_other], ignore_index=True)

    sql_active = f"""
    SELECT CAST({S.APP_LOGIN_AT_COL} AS DATE) AS ActivateDate, COUNT(*) AS DailyCount
    FROM {S.APP_LOGIN_TABLE} WITH (NOLOCK)
    GROUP BY CAST({S.APP_LOGIN_AT_COL} AS DATE)
    ORDER BY ActivateDate
    """
    df_daily_active = query_df(sql_active)

    sql_msg = f"""
    SELECT CAST({S.APP_MSG_AT_COL} AS DATE) AS [Date], COUNT(*) AS MessageCount
    FROM {S.APP_MSG_TABLE} WITH (NOLOCK)
    GROUP BY CAST({S.APP_MSG_AT_COL} AS DATE)
    ORDER BY [Date]
    """
    df_daily_msgs = query_df(sql_msg)

    sql_total = f"SELECT COUNT({S.APP_MSG_ID_COL}) AS MessageCount FROM {S.APP_MSG_TABLE} WITH (NOLOCK)"
    df_total = query_df(sql_total)
    total = int(df_total.iloc[0, 0]) if len(df_total) else 0

    return {
        "users": df_users,
        "daily_active": df_daily_active,
        "daily_msgs": df_daily_msgs,
        "total_messages_all_time": total,
    }

def _load_raw():
    return _load_via_sp() if S.APP_USE_SP == 1 else _load_via_tables()

# -------------------------
# 對外服務：KPI / 趨勢 / 週統計 / 廠別 / 使用者
# -------------------------
def get_all_data():
    return _load_raw()

def get_kpis(date_from: datetime | None = None, date_to: datetime | None = None) -> Dict:
    raw = _load_raw()
    if date_from is None or date_to is None:
        date_from, date_to = _default_range(30)

    users_df = raw["users"].copy()
    act_df = raw["daily_active"].copy()
    msg_df = raw["daily_msgs"].copy()

    d_from = date_from.date()
    d_to = date_to.date()

    act_dates = _as_date_series(act_df.iloc[:, 0])
    act_df = act_df[(act_dates >= d_from) & (act_dates <= d_to)]

    msg_dates = _as_date_series(msg_df.iloc[:, 0])
    msg_df = msg_df[(msg_dates >= d_from) & (msg_dates <= d_to)]

    total_users = int(users_df["工號"].nunique()) if "工號" in users_df.columns else len(users_df)
    total_days = max(1, (d_to - d_from).days + 1)

    avg_daily_active = float(act_df.iloc[:, 1].mean()) if len(act_df) else 0.0
    total_messages = int(msg_df.iloc[:, 1].sum()) if len(msg_df) else 0
    avg_daily_messages = round(total_messages / total_days, 2)

    # 期間內發訊息的人數（for 人均訊息）
    sql_dist_sender = f"""
    SELECT COUNT(DISTINCT {S.APP_MSG_USER_COL}) AS Senders
    FROM {S.APP_MSG_TABLE} WITH (NOLOCK)
    WHERE {S.APP_MSG_AT_COL} >= ? AND {S.APP_MSG_AT_COL} <= ?
    """
    df_senders = query_df(sql_dist_sender, (date_from, date_to))
    sender_cnt = int(df_senders.iloc[0, 0]) if len(df_senders) else 0
    avg_messages_per_user = round(total_messages / max(1, sender_cnt), 2)

    return {
        "total_users": total_users,
        "avg_daily_active": round(float(avg_daily_active), 2),
        "total_messages": total_messages,
        "avg_daily_messages": avg_daily_messages,
        "avg_messages_per_user": avg_messages_per_user,
    }

def get_trend(date_from: datetime | None = None, date_to: datetime | None = None):
    raw = _load_raw()
    if date_from is None or date_to is None:
        date_from, date_to = _default_range(30)

    act = raw["daily_active"].copy()
    msg = raw["daily_msgs"].copy()
    act.columns = ["Date", "Active"]
    msg.columns = ["Date", "Msg"]

    act["Date"] = pd.to_datetime(act["Date"], errors="coerce").dt.date
    msg["Date"] = pd.to_datetime(msg["Date"], errors="coerce").dt.date

    rng = pd.date_range(date_from.date(), date_to.date(), freq="D").date
    df = pd.DataFrame({"Date": rng})
    df = df.merge(act, on="Date", how="left").merge(msg, on="Date", how="left").fillna(0)

    return {
        "dates": [d.strftime("%Y-%m-%d") for d in df["Date"]],
        "active": df["Active"].astype(int).tolist(),
        "messages": df["Msg"].astype(int).tolist(),
    }

def get_weekly_stats(date_from: datetime | None = None, date_to: datetime | None = None):
    raw = _load_raw()
    if date_from is None or date_to is None:
        date_from, date_to = _default_range(84)  # 12 週

    act = raw["daily_active"].copy()
    msg = raw["daily_msgs"].copy()
    act.columns = ["Date", "Active"]
    msg.columns = ["Date", "Msg"]

    act["Date"] = pd.to_datetime(act["Date"], errors="coerce")
    msg["Date"] = pd.to_datetime(msg["Date"], errors="coerce")
    d_from = _to_naive(date_from)
    d_to = _to_naive(date_to)

    act = act[(act["Date"] >= d_from) & (act["Date"] <= d_to)]
    msg = msg[(msg["Date"] >= d_from) & (msg["Date"] <= d_to)]

    act["Week"] = act["Date"].dt.strftime("%Y-W%U")
    msg["Week"] = msg["Date"].dt.strftime("%Y-W%U")

    w_act = act.groupby("Week", as_index=False)["Active"].mean().astype({"Active": int})
    w_msg = msg.groupby("Week", as_index=False)["Msg"].sum().astype({"Msg": int})
    df = w_act.merge(w_msg, on="Week", how="outer").fillna(0)
    df = df.sort_values("Week")

    return [{"week": r["Week"], "active": int(r["Active"]), "messages": int(r["Msg"])} for _, r in df.iterrows()]

def get_factory_stats():
    raw = _load_raw()
    users = raw["users"].copy()
    col = "廠別" if "廠別" in users.columns else S.APP_USER_FACTORY_COL
    df = (
        users.groupby(col).size().reset_index(name="Users")
        .rename(columns={col: "Factory"}).sort_values("Users", ascending=False)
    )
    return [{"factory": r["Factory"], "users": int(r["Users"])} for _, r in df.iterrows()]

def get_user_table():
    raw = _load_raw()
    cols = raw["users"].columns
    def pick(row, name):
        return row[name] if name in cols else ""
    result = []
    for _, r in raw["users"].iterrows():
        result.append({
            "emp_id": pick(r, "工號"),
            "emp_name": pick(r, "姓名"),
            "dept": pick(r, "部門"),
            "factory": pick(r, "廠別"),
            "title": pick(r, "職稱"),
        })
    return result

# -------------------------
# 部門分析（名冊 + 登入 + 訊息）
# -------------------------
def get_dept_usage(date_from: datetime | None = None, date_to: datetime | None = None, top_n: int = 10):
    """
    期間內部門使用：
      - 每部門：總人數、登入人數、發訊息人數、訊息數、登入率、人均訊息
      - 回傳 bar/pie 用陣列與明細表
    """
    if date_from is None or date_to is None:
        date_from, date_to = _default_range(30)

    # EmpId -> Dept(OrgName)
    df_map = query_df("""
        SELECT e.EmpId, COALESCE(c.OrgName, N'未分類') AS Dept
        FROM empbas e WITH (NOLOCK)
        LEFT JOIN ClassOrg c WITH (NOLOCK) ON e.UnitId = c.OrgId
    """)
    df_map["EmpId"] = df_map["EmpId"].astype(str)

    # 總人數（名冊）
    df_total = df_map.groupby("Dept").size().reset_index(name="TotalUsers")

    # 登入（期間）
    df_login = query_df(
        f"""
        SELECT {S.APP_LOGIN_USER_COL} AS EmpId
        FROM {S.APP_LOGIN_TABLE} WITH (NOLOCK)
        WHERE {S.APP_LOGIN_AT_COL} >= ? AND {S.APP_LOGIN_AT_COL} <= ?
        """,
        (date_from, date_to),
    )
    if not df_login.empty:
        df_login["EmpId"] = df_login["EmpId"].astype(str)
        df_login = df_login.drop_duplicates().merge(df_map, on="EmpId", how="left")
        df_login = df_login.groupby("Dept").size().reset_index(name="LoginUsers")
    else:
        df_login = pd.DataFrame(columns=["Dept","LoginUsers"])

    # 訊息（期間）
    df_msg = query_df(
        f"""
        SELECT {S.APP_MSG_USER_COL} AS EmpId, COUNT(*) AS Msgs
        FROM {S.APP_MSG_TABLE} WITH (NOLOCK)
        WHERE {S.APP_MSG_AT_COL} >= ? AND {S.APP_MSG_AT_COL} <= ?
        GROUP BY {S.APP_MSG_USER_COL}
        """,
        (date_from, date_to),
    )
    if not df_msg.empty:
        df_msg["EmpId"] = df_msg["EmpId"].astype(str)
        df_msg_users = df_msg[["EmpId"]].drop_duplicates().merge(df_map, on="EmpId", how="left")
        df_msg_users = df_msg_users.groupby("Dept").size().reset_index(name="MsgUsers")
        df_msg_sum = df_msg.merge(df_map, on="EmpId", how="left").groupby("Dept")["Msgs"].sum().reset_index()
    else:
        df_msg_users = pd.DataFrame(columns=["Dept","MsgUsers"])
        df_msg_sum   = pd.DataFrame(columns=["Dept","Msgs"])

    # 合併
    df = df_total.merge(df_login, on="Dept", how="left") \
                 .merge(df_msg_users, on="Dept", how="left") \
                 .merge(df_msg_sum, on="Dept", how="left") \
                 .fillna(0)

    # 衍生指標
    df["LoginRate"] = (df["LoginUsers"] / df["TotalUsers"]).replace([float("inf")], 0).round(3)
    df["AvgMsgPerUser"] = (df["Msgs"] / df["TotalUsers"]).replace([float("inf")], 0).round(2)

    # 排序（登入人數）
    df = df.sort_values(["LoginUsers","Msgs"], ascending=False)

    # 回傳資料
    bar_labels = df["Dept"].tolist()[:top_n]
    bar_values = df["LoginUsers"].astype(int).tolist()[:top_n]
    pie_labels = df["Dept"].tolist()
    pie_values = df["LoginUsers"].astype(int).tolist()

    detail = [
        {
            "dept": r.Dept,
            "total": int(r.TotalUsers),
            "login": int(r.LoginUsers),
            "msg_users": int(r.MsgUsers),
            "msgs": int(r.Msgs),
            "login_rate": float(r.LoginRate),
            "avg_msg_per_user": float(r.AvgMsgPerUser),
        }
        for r in df.itertuples(index=False)
    ]

    return {
        "bar": {"labels": bar_labels, "values": bar_values},
        "pie": {"labels": pie_labels, "values": pie_values},
        "detail": detail,
    }
