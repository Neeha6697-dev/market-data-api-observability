import hashlib
import time
from datetime import datetime, timezone

from fastapi import FastAPI, HTTPException, Request, Response
from prometheus_client import CONTENT_TYPE_LATEST, Counter, Gauge, Histogram, generate_latest
from pydantic import BaseModel

app = FastAPI(
    title="Market Data API",
    description="A demo market data service with Prometheus observability.",
    version="1.0.0",
)

REQUESTS = Counter(
    "http_requests_total",
    "Total HTTP requests",
    ("method", "route", "status"),
)
REQUEST_DURATION = Histogram(
    "http_request_duration_seconds",
    "HTTP request duration in seconds",
    ("method", "route"),
    buckets=(0.005, 0.01, 0.025, 0.05, 0.1, 0.25, 0.5, 1, 2.5, 5, 10),
)
APPLICATION_ERRORS = Counter(
    "application_errors_total",
    "Total HTTP responses with a 5xx status",
    ("method", "route"),
)
SERVICE_UPTIME = Gauge("service_uptime_seconds", "Service uptime in seconds")
STARTED_AT = time.monotonic()


class Quote(BaseModel):
    symbol: str
    price: float
    currency: str
    as_of: datetime


@app.middleware("http")
async def observe_requests(request: Request, call_next):
    started = time.perf_counter()
    try:
        response = await call_next(request)
    except Exception:
        route = getattr(request.scope.get("route"), "path", "unmatched")
        REQUESTS.labels(request.method, route, "500").inc()
        REQUEST_DURATION.labels(request.method, route).observe(time.perf_counter() - started)
        APPLICATION_ERRORS.labels(request.method, route).inc()
        raise

    route = getattr(request.scope.get("route"), "path", "unmatched")
    duration = time.perf_counter() - started
    REQUESTS.labels(request.method, route, str(response.status_code)).inc()
    REQUEST_DURATION.labels(request.method, route).observe(duration)
    if response.status_code >= 500:
        APPLICATION_ERRORS.labels(request.method, route).inc()
    return response


@app.get("/health/live", tags=["health"])
async def liveness():
    return {"status": "ok"}


@app.get("/health/ready", tags=["health"])
async def readiness():
    return {"status": "ready"}


@app.get("/api/v1/quotes/{symbol}", response_model=Quote, tags=["market data"])
async def get_quote(symbol: str):
    normalized_symbol = symbol.upper()
    if not normalized_symbol.isascii() or not normalized_symbol.replace(".", "").replace("-", "").isalnum():
        raise HTTPException(status_code=422, detail="Symbol must contain only letters, numbers, dots, or hyphens")

    seed = int.from_bytes(hashlib.sha256(normalized_symbol.encode()).digest()[:4], "big")
    price = round(20 + (seed % 48000) / 100, 2)
    return Quote(
        symbol=normalized_symbol,
        price=price,
        currency="USD",
        as_of=datetime.now(timezone.utc),
    )


@app.get("/metrics", include_in_schema=False)
async def metrics():
    SERVICE_UPTIME.set(time.monotonic() - STARTED_AT)
    return Response(generate_latest(), media_type=CONTENT_TYPE_LATEST)
