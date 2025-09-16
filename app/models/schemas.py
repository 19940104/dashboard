from pydantic import BaseModel
from typing import List, Optional

class KPIResponse(BaseModel):
    total_users: int
    avg_daily_active: float
    total_messages: int
    avg_daily_messages: float
    avg_messages_per_user: float

class SeriesPoint(BaseModel):
    date: str
    value1: float
    value2: float

class TrendResponse(BaseModel):
    dates: List[str]
    active: List[int]
    messages: List[int]

class WeeklyBar(BaseModel):
    week: str
    active: int
    messages: int

class FactoryItem(BaseModel):
    factory: str
    users: int

class UserItem(BaseModel):
    emp_id: str
    emp_name: str
    dept: str
    factory: str
    title: str
