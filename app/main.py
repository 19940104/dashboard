from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles
from app.core.config import get_settings
from app.routers import api, dashboard

S = get_settings()

app = FastAPI(title=S.APP_NAME)
app.mount("/static", StaticFiles(directory="app/static"), name="static")

app.include_router(api.router)
app.include_router(dashboard.router)

@app.get("/health")
def health():
    return {"ok": True, "env": S.APP_ENV, "mode": S.APP_MODE, "use_sp": S.APP_USE_SP}
