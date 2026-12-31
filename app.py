import asyncio
import os
import time
from contextlib import asynccontextmanager
from threading import Lock
from uuid import UUID
from typing import Literal

import jwt
import redis
from argon2 import PasswordHasher
from argon2.exceptions import VerifyMismatchError
from fastapi import (
    FastAPI,
    Depends,
    Request,
    Header,
    WebSocket,
    WebSocketDisconnect,
    HTTPException,
)
from fastapi.security import HTTPBearer
from fastapi.middleware.cors import CORSMiddleware
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from pydantic import Field, ValidationError

import storage
from domain import Strict, Report, Assignment, Repair, Sample, ROLES, require

origins = os.getenv("ORIGINS", "http://localhost:3017,http://127.0.0.1:3017").split(",")
secret = os.environ["JWT_SECRET"]
password = os.environ["DEMO_PASSWORD"]
if len(secret) < 32 or len(password) < 11:
    raise RuntimeError("Set JWT_SECRET (32+ characters) and DEMO_PASSWORD (11+)")
hasher = PasswordHasher()
accounts = {u: hasher.hash(os.getenv(u.upper() + "_PASSWORD", password)) for u in ROLES}
cache = (
    redis.Redis.from_url(
        os.environ["REDIS_URL"],
        socket_timeout=0.5,
        socket_connect_timeout=0.5,
        retry=redis.retry.Retry(redis.backoff.NoBackoff(), 0),
    )
    if os.getenv("REDIS_URL")
    else None
)
counts = {}
lock = Lock()


@asynccontextmanager
async def lifespan(_):
    for attempt in range(6):
        try:
            await asyncio.to_thread(storage.migrate)
            break
        except storage.OperationalError:
            if attempt == 5:
                raise
            await asyncio.sleep(2**attempt)
    yield


app = FastAPI(
    title="VoltGuardian AI · Simulated operations", version="1.0", lifespan=lifespan
)
app.add_middleware(
    CORSMiddleware,
    allow_origins=origins,
    allow_methods=["GET", "POST"],
    allow_headers=["Authorization", "Idempotency-Key", "Content-Type"],
)


@app.exception_handler(RequestValidationError)
async def invalid(request, exc):
    return JSONResponse({"detail": "Invalid request fields"}, 422)


def limit(request, scope, maximum):
    minute = int(time.time() // 60)
    key = f"volt:{scope}:{request.client.host}:{minute}"
    if cache:
        try:
            total, _ = cache.pipeline().incr(key).expire(key, 120).execute()
            require(total <= maximum, "Too many requests", 429)
            return
        except redis.RedisError:
            pass
    with lock:
        if counts.get("minute") != minute:
            counts.clear()
            counts["minute"] = minute
        counts[key] = counts.get(key, 0) + 1
        require(counts[key] <= maximum, "Too many requests", 429)


class Login(Strict):
    username: str = Field(max_length=32)
    password: str = Field(min_length=1, max_length=128)


@app.get("/health")
def health():
    return {"revision": storage.revision(), "simulated": True}


@app.post("/login")
def login(credentials: Login, request: Request):
    limit(request, "login", 20)
    user = credentials.username
    try:
        hasher.verify(accounts.get(user, accounts["admin"]), credentials.password)
    except VerifyMismatchError:
        raise HTTPException(401, "Invalid credentials")
    require(user in accounts, "Invalid credentials", 401)
    token = jwt.encode(
        dict(sub=user, exp=int(time.time()) + 3600), secret, algorithm="HS256"
    )
    return dict(username=user, role=ROLES[user], token=token)


def decode(token):
    try:
        claims = jwt.decode(
            token, secret, algorithms=["HS256"], options={"require": ["exp", "sub"]}
        )
        require(claims["sub"] in ROLES, "Unknown account", 401)
        return claims
    except jwt.InvalidTokenError:
        raise HTTPException(401, "Expired or invalid session")


def actor(request: Request, auth=Depends(HTTPBearer())):
    limit(request, "api", 300)
    return decode(auth.credentials)["sub"]


@app.get("/state")
def state(user=Depends(actor)):
    return storage.read(ROLES[user])


@app.post("/report")
def report(body: Report, user=Depends(actor), idempotency_key: UUID = Header()):
    return storage.command(str(idempotency_key), user, None, "report", body)


Action = Literal["check", "assign", "start", "repair", "sample", "close"]


@app.post("/incidents/{key}/{action}")
def act(
    key: int,
    action: Action,
    body: dict,
    user=Depends(actor),
    idempotency_key: UUID = Header(),
):
    model = {"assign": Assignment, "repair": Repair, "sample": Sample}.get(
        action, Strict
    )
    try:
        validated = model.model_validate(body)
    except ValidationError:
        raise HTTPException(422, "Invalid action fields")
    return storage.command(str(idempotency_key), user, key, action, validated)


@app.websocket("/ws")
async def notifications(ws: WebSocket):
    if ws.headers.get("origin") not in origins:
        return await ws.close(code=1008)
    await ws.accept()
    try:
        claims = decode(await asyncio.wait_for(ws.receive_text(), 5))
        last = -1
        while claims["exp"] > time.time():
            current = await asyncio.to_thread(storage.revision)
            if current != last:
                await ws.send_json({"revision": current})
                last = current
            try:
                await asyncio.wait_for(ws.receive_text(), 1)
                break
            except asyncio.TimeoutError:
                continue
        await ws.close(code=1008)
    except (HTTPException, asyncio.TimeoutError):
        await ws.close(code=1008)
    except WebSocketDisconnect:
        pass
