# app/core/config.py
"""
載入 .env 並提供設定值。
盡量保持簡單：dotenv + os.getenv，方便在 Windows/venv 環境維護。
"""

import os
from functools import lru_cache
from dotenv import load_dotenv

# 優先載入專案根目錄的 .env
load_dotenv(".env")

class Settings:
    # --- App 基本 ---
    APP_NAME = os.getenv("APP_NAME", "APP 使用分析 Dashboard")
    APP_ENV = os.getenv("APP_ENV", "dev")

    # excel/db 模式（目前我們用 db）
    APP_MODE = os.getenv("APP_MODE", "db")
    APP_EXCEL_FILE = os.getenv("APP_EXCEL_FILE")

    # 是否使用 SP（1=用 SP；0=直接查表）
    APP_USE_SP = int(os.getenv("APP_USE_SP", "1"))

    # --- DB 連線 ---
    APP_HOST = os.getenv("APP_HOST", "127.0.0.1")
    APP_DB = os.getenv("APP_DB", "YourDB")
    APP_USER = os.getenv("APP_USER", "sa")
    APP_PASSWORD = os.getenv("APP_PASSWORD", "")
    # Windows 請安裝 Microsoft ODBC Driver 17/18 for SQL Server
    APP_ODBC_DRIVER = os.getenv("APP_ODBC_DRIVER", "ODBC Driver 18 for SQL Server")
    # 有些舊版伺服器需要關閉憑證驗證
    APP_TRUST_SERVER_CERT = os.getenv("APP_TRUST_SERVER_CERT", "true").lower() in ("1","true","yes")
    APP_TIMEOUT = int(os.getenv("APP_TIMEOUT", "5"))

    # --- ERP (可選，不用可留空) ---
    ERP_HOST = os.getenv("ERP_HOST")
    ERP_DB = os.getenv("ERP_DB")
    ERP_USER = os.getenv("ERP_USER")
    ERP_PASSWORD = os.getenv("ERP_PASSWORD")
    ERP_ODBC_DRIVER = os.getenv("ERP_ODBC_DRIVER", "SQL Server")

    # --- 使用者 / 登入 / 訊息 表與欄位 ---
    APP_USER_TABLE = os.getenv("APP_USER_TABLE", "empbas")
    APP_USER_ID_COL = os.getenv("APP_USER_ID_COL", "EmpId")
    APP_USER_EMP_COL = os.getenv("APP_USER_EMP_COL", "EmpId")
    APP_USER_FACTORY_COL = os.getenv("APP_USER_FACTORY_COL", "Factory")
    # 沒有 isActive 欄位 → 固定寫 1（全部算有效）
    APP_USER_ISACTIVE_COL = os.getenv("APP_USER_ISACTIVE_COL", "1")

    APP_LOGIN_TABLE = os.getenv("APP_LOGIN_TABLE", "UTLife_DailyActivateUser")
    APP_LOGIN_USER_COL = os.getenv("APP_LOGIN_USER_COL", "EmpId")
    APP_LOGIN_AT_COL = os.getenv("APP_LOGIN_AT_COL", "ActivateTime")

    APP_MSG_TABLE = os.getenv("APP_MSG_TABLE", "LineGPT_Messages")
    APP_MSG_ID_COL = os.getenv("APP_MSG_ID_COL", "MsgId")
    APP_MSG_USER_COL = os.getenv("APP_MSG_USER_COL", "SendEmpid")
    APP_MSG_AT_COL = os.getenv("APP_MSG_AT_COL", "Timestamp")

    # --- 漏斗參數（可在 .env 調整） ---
    FUNNEL_DAYS = int(os.getenv("FUNNEL_DAYS", "30"))
    FUNNEL_POWER_MSGS = int(os.getenv("FUNNEL_POWER_MSGS", "20"))

@lru_cache
def get_settings() -> Settings:
    return Settings()
