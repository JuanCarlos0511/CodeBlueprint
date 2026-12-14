"""Telemetry API: a FastAPI service in a subfolder of a React repo."""

from fastapi import FastAPI
from pydantic import BaseModel

app = FastAPI(title="telemetry")


class Event(BaseModel):
    name: str
    value: float


@app.post("/events", status_code=202)
async def ingest(event: Event) -> dict[str, str]:
    return {"status": "queued", "name": event.name}


@app.get("/metrics")
async def metrics() -> list[Event]:
    return []
