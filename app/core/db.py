# app/core/db.py
import os
import pyodbc
import pandas as pd
from typing import Any, Iterable, Dict
from app.core.config import get_settings

S = get_settings()

def _pick_driver() -> str:
    """自動挑選可用的 SQL Server ODBC Driver。優先：.env → 18 → 17 → NativeClient11 → SQL Server"""
    wanted = [S.APP_ODBC_DRIVER, "ODBC Driver 18 for SQL Server",
              "ODBC Driver 17 for SQL Server", "SQL Server Native Client 11.0", "SQL Server"]
    installed = set(pyodbc.drivers())  # 取已安裝的驅動名稱清單
    for d in [x for x in wanted if x]:
        if d in installed:
            return d
    raise RuntimeError(
        "找不到可用的 SQL Server ODBC Driver。\n"
        f"已安裝：{sorted(installed)}\n"
        "請安裝『Microsoft ODBC Driver 18/17 for SQL Server（64位元）』或把 .env 的 APP_ODBC_DRIVER 改成已安裝的名稱。"
    )

def get_conn() -> pyodbc.Connection:
    """建立到 SQL Server 的連線（自動偵測驅動；支援加密參數）。"""
    driver = _pick_driver()

    # 加密設定：Driver 18 預設 Encrypt=yes；老版本可設 Encrypt=no
    encrypt = os.getenv("APP_ENCRYPT", "auto").lower()
    enc_part = ""
    if encrypt == "no":
        enc_part = "Encrypt=no"
    else:
        # 預設 or yes：啟用加密；若是內網或自簽憑證，TrustServerCertificate=yes
        enc_part = "Encrypt=yes"
        if S.APP_TRUST_SERVER_CERT:
            enc_part += ";TrustServerCertificate=yes"

    parts = [
        f"DRIVER={{{driver}}}",
        f"SERVER={S.APP_HOST}",
        f"DATABASE={S.APP_DB}",
        f"UID={S.APP_USER}",
        f"PWD={S.APP_PASSWORD}",
        enc_part,
    ]
    conn_str = ";".join([p for p in parts if p])
    return pyodbc.connect(conn_str, timeout=S.APP_TIMEOUT)

def query_df(sql: str, params: Iterable[Any] | None = None) -> pd.DataFrame:
    """執行查詢並回傳 DataFrame。"""
    params = tuple(params or ())
    with get_conn() as conn:
        cur = conn.cursor()
        cur.execute(sql, params)
        cols = [d[0] for d in cur.description] if cur.description else []
        rows = cur.fetchall()
        return pd.DataFrame.from_records([tuple(r) for r in rows], columns=cols) if rows else pd.DataFrame(columns=cols)

def call_ut_apprecord() -> Dict[str, Any]:
    """呼叫 dbo.UT_AppRecord，依序讀出四個結果集。"""
    with get_conn() as conn:
        cur = conn.cursor()
        cur.execute("EXEC dbo.UT_AppRecord")
        def fetch_df():
            if not cur.description:
                return pd.DataFrame()
            cols = [d[0] for d in cur.description]
            rows = cur.fetchall()
            return pd.DataFrame.from_records([tuple(r) for r in rows], columns=cols)

        users = fetch_df(); cur.nextset()
        daily_active = fetch_df(); cur.nextset()
        daily_msgs = fetch_df(); cur.nextset()
        total_df = fetch_df()
        total = int(total_df.iloc[0,0]) if not total_df.empty else 0

        return {
            "users": users,
            "daily_active": daily_active,
            "daily_msgs": daily_msgs,
            "total_messages_all_time": total,
        }
