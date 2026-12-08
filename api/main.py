
from contextlib import asynccontextmanager
from typing import Optional, Literal
from fastapi.middleware.cors import CORSMiddleware
from fastapi import FastAPI
from pydantic import BaseModel

from api.database import (
    create_tables,
    upsert_device,
    get_devices,
    add_event,
    get_events,
    get_stats
)


@asynccontextmanager
async def lifespan(app: FastAPI):
    create_tables()
    yield


app = FastAPI(
    title="IoT Sentinel API",
    description="MQTT tabanlı IoT güvenlik izleme API'si",
    version="1.0.0",
    lifespan=lifespan
)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)


class EventCreate(BaseModel):
    ts: str
    device_id: Optional[str] = None
    attack_type: Optional[str] = None
    rule_score: Optional[float] = None
    ml_score: Optional[float] = None
    risk_level: Literal["low", "medium", "high"]
    message: Optional[str] = None


@app.get("/api/health")
def health():
    return {"status": "ok"}


@app.get("/api/devices")
def devices():
    return get_devices()



@app.get("/api/events")
def events(
    since: Optional[str] = None,
    risk: Optional[str] = None,
    limit: int = 100
):
    risk_levels = None

    if risk:
        risk_levels = [
            level.strip()
            for level in risk.split(",")
            if level.strip()
        ]

        allowed_levels = {"low", "medium", "high"}

        if not risk_levels or not set(risk_levels).issubset(allowed_levels):
            from fastapi import HTTPException
            raise HTTPException(
                status_code=422,
                detail="Geçersiz risk seviyesi."
            )

    if limit < 1 or limit > 100:
        from fastapi import HTTPException
        raise HTTPException(
            status_code=422,
            detail="Limit 1 ile 100 arasında olmalıdır."
        )

    return get_events(since, risk_levels, limit)


@app.post("/api/events")
def create_event(event: EventCreate):
    if event.device_id:
        device_type = event.device_id.split("-")[0]

        upsert_device(
            event.device_id,
            device_type,
            event.ts
        )

    add_event(
        event.ts,
        event.device_id,
        event.attack_type,
        event.rule_score,
        event.ml_score,
        event.risk_level,
        event.message
    )

    return {"message": "Event created successfully"}



@app.get("/api/stats")
def stats():
    return get_stats()
