import json
import os
import time
from pathlib import Path
from collections import defaultdict

from sqlalchemy import create_engine, text
from sqlalchemy.exc import OperationalError

from domain import seed, transition, snapshot, now, require

db = create_engine(os.getenv("DATABASE_URL", "sqlite:///volt.db"), pool_pre_ping=True)
pg = db.dialect.name == "postgresql"


def migrate():
    with db.begin() as c:
        if pg:
            c.execute(text("SELECT pg_advisory_xact_lock(75632)"))
        else:
            c.exec_driver_sql("BEGIN IMMEDIATE")
        c.exec_driver_sql(
            "CREATE TABLE IF NOT EXISTS migrations (version TEXT PRIMARY KEY)"
        )
        for path in sorted(Path(__file__).with_name("migrations").glob("*.sql")):
            if c.scalar(
                text("SELECT count(*) FROM migrations WHERE version=:v"),
                dict(v=path.name),
            ):
                continue
            for stmt in path.read_text().split(";"):
                if stmt.strip():
                    c.exec_driver_sql(stmt)
            c.execute(text("INSERT INTO migrations VALUES (:v)"), dict(v=path.name))
        if pg:
            c.exec_driver_sql("""CREATE OR REPLACE FUNCTION block_change() RETURNS trigger
                 LANGUAGE plpgsql AS $$ BEGIN RAISE EXCEPTION 'append only'; END; $$""")
            c.exec_driver_sql("DROP TRIGGER IF EXISTS immutable ON audit")
            c.exec_driver_sql(
                "CREATE TRIGGER immutable BEFORE UPDATE OR DELETE OR TRUNCATE ON audit FOR EACH STATEMENT EXECUTE FUNCTION block_change()"
            )
        else:
            for op in ("UPDATE", "DELETE"):
                c.exec_driver_sql(f"""CREATE TRIGGER IF NOT EXISTS immutable_{op} BEFORE {op} ON audit
                    BEGIN SELECT RAISE(ABORT,'append only'); END""")
        if not c.scalar(text("SELECT count(*) FROM fleet")):
            data, events = seed()
            c.execute(
                text("INSERT INTO fleet VALUES (1,:n,:data)"),
                dict(n=len(events), data=json.dumps(data)),
            )
            for n, (key, msg, at) in enumerate(events, 1):
                append(c, n, key, "simulator", msg, at)


def append(c, n, key, actor, msg, at):
    c.execute(
        text("INSERT INTO audit VALUES (:n,:key,:actor,:msg,:at)"),
        dict(n=n, key=key, actor=actor, msg=msg, at=at),
    )


def revision():
    with db.connect() as c:
        return c.scalar(text("SELECT revision FROM fleet"))


def read(role):
    with db.connect() as c:
        rev, raw = c.execute(text("SELECT revision,data FROM fleet")).one()
        events = defaultdict(list)
        for row in c.execute(
            text("SELECT * FROM audit WHERE seq<=:rev ORDER BY seq"), dict(rev=rev)
        ).mappings():
            events[row["incident"]].append(dict(row))
        return snapshot(json.loads(raw), events, role)


def command(request_id, actor, key, action, body):
    payload = json.dumps([actor, key, action, body.model_dump()], sort_keys=True)
    for attempt in range(3):
        try:
            with db.begin() as c:
                if not pg:
                    c.exec_driver_sql("BEGIN IMMEDIATE")
                rev, raw = c.execute(
                    text(
                        "SELECT revision,data FROM fleet"
                        + (" FOR UPDATE" if pg else "")
                    )
                ).one()
                prior = c.execute(
                    text("SELECT payload,result FROM commands WHERE request_id=:i"),
                    dict(i=request_id),
                ).first()
                if prior:
                    require(prior.payload == payload, "Idempotency key reused")
                    return json.loads(prior.result)
                data = json.loads(raw)
                at = now()
                case, msg = transition(data, key, action, body, actor, at)
                result = dict(id=case["id"], status=case["status"])
                append(c, rev + 1, case["id"], actor, msg, at.isoformat())
                c.execute(
                    text("UPDATE fleet SET data=:d, revision=revision+1"),
                    dict(d=json.dumps(data)),
                )
                c.execute(
                    text("INSERT INTO commands VALUES (:i,:p,:r)"),
                    dict(i=request_id, p=payload, r=json.dumps(result)),
                )
                return result
        except OperationalError:
            if attempt == 2:
                raise
            time.sleep(0.05 * 2**attempt)
