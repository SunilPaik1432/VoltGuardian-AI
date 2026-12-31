"""Verify a disposable Compose fleet through HTTP and check its backing services."""
from pathlib import Path
import sys
from uuid import uuid4
import os

import httpx
import psycopg
import redis
from dotenv import load_dotenv

load_dotenv(Path(__file__).resolve().parents[1] / ".env")
url = os.getenv("API_URL", "http://127.0.0.1:8017")
cache = redis.Redis.from_url(os.getenv("REDIS_URL","redis://127.0.0.1:6389/0"))
with_redis = os.getenv("CHECK_REDIS", "1") == "1"
if with_redis:
    assert cache.ping()
    print("Redis PING successful")
db = psycopg.connect(host="127.0.0.1", port=int(os.getenv("PGPORT","5442")), user="volt",
                     password=os.environ["POSTGRES_PASSWORD"], dbname=os.getenv("PGDATABASE","voltguardian"), autocommit=True)
print("PostgreSQL connected on port", os.getenv("PGPORT","5442"))
http = httpx.Client(base_url=url, timeout=60, trust_env=False)
tokens = {}
for user in ["partner","admin","tech1","driver"]:
    login = http.post("/login",json=dict(username=user,password=os.environ["DEMO_PASSWORD"]))
    tokens[user] = {"Authorization":"Bearer "+login.raise_for_status().json()["token"]}
if with_redis:
    assert any(cache.scan_iter("volt:login:*"))
    print("Redis login counters present")
else:
    print("Redis assertions disabled for standalone PostgreSQL run")


def state(user="admin"):
    return http.get("/state",headers=tokens[user]).raise_for_status().json()


def post(user,path,expected=200,**data):
    headers = tokens[user] | {"Idempotency-Key":str(uuid4())}
    response = http.post(path,headers=headers,json=data)
    assert response.status_code==expected, (path,response.status_code,response.text[:120])
    return response.json()


for fault in ["charger","battery","connectivity","power","overheating"]:
    sid = next(s["id"] for s in state()["stations"] if s["online"])
    key = post("partner","/report",station_id=sid,fault=fault)["id"]
    path = f"/incidents/{key}/"
    case = state("driver")["incidents"][0]
    assert case["diagnosis"]["fault"]==fault and case["diagnosis"]["routes"]
    post("partner",path+"check")
    post("admin",path+"assign",technician="tech1")
    post("tech1",path+"start")
    post("admin",path+"repair",403,evidence="Invalid self approval")
    post("tech1",path+"repair",evidence="Simulated service inspection completed")
    post("tech1",path+"sample",fault="healthy")
    post("admin",path+"close",409)
    post("tech1",path+"sample",fault="healthy")
    post("admin",path+"close")
    assert state()["incidents"][0]["status"]=="closed"
    assert db.execute("SELECT count(*) FROM audit WHERE incident=%s",(key,)).fetchone()[0]==8
    print(f"{fault}: incident {key} closed, 8 persisted events, early closure and admin evidence blocked")
try:
    db.execute("DELETE FROM audit WHERE FALSE")
except psycopg.errors.RaiseException:
    print("Append-only statement trigger confirmed")
else:
    sys.exit("Missing PostgreSQL trigger")

