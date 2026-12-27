"""Local operator endpoints and a separate, opt-in read-only report server."""
import asyncio
import os
import ipaddress
import json
from contextlib import asynccontextmanager
from pathlib import Path

import uvicorn
from fastapi import APIRouter, FastAPI, HTTPException, Request, Response
from fastapi.responses import FileResponse
from pydantic import BaseModel, ConfigDict

if __package__:
    from . import batches
else:
    import batches

FRONT = Path(__file__).resolve().parents[1] / "frontend"
HEADERS = {"Cache-Control": "no-store", "Referrer-Policy": "no-referrer"}


class Operator(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)
    operator: str


class Weight(Operator):
    net: str | float | None = None
    gross: str | float | None = None
    tare: str | float | None = None


class Status(Operator):
    status: str
    note: str = ""


def read_report(ledger, key):
    with ledger.connect() as db:
        db.execute("BEGIN")
        try:
            return batches.report(db, key)
        except KeyError as exc:
            raise HTTPException(404, "Unknown batch.") from exc


def reports(ledger, readonly=False):
    router = APIRouter()

    @router.get("/batch-report.js")
    def javascript():
        return FileResponse(FRONT / "batch.js", media_type="text/javascript", headers=HEADERS)

    @router.get("/batches/{batch_id}")
    def show(batch_id: str, request: Request, response: Response):
        data = read_report(ledger, batch_id)
        if "text/html" in request.headers.get("accept", ""):
            return FileResponse(FRONT / "batch.html", headers=HEADERS)
        response.headers.update(HEADERS)
        return {**data, "read_only": readonly}

    @router.get("/batches/{batch_id}/qr")
    def image(batch_id: str, download: bool = False):
        with ledger.connect() as db:
            row = db.execute("SELECT png FROM batch_qr WHERE batch_id=?", (batch_id,)).fetchone()
        if not row:
            raise HTTPException(404, "Unknown batch.")
        headers = HEADERS.copy()
        if download:
            headers["Content-Disposition"] = f'attachment; filename="{batch_id}.png"'
        return Response(row[0], media_type="image/png", headers=headers)

    @router.get("/batches/{batch_id}/download")
    def download_report(batch_id: str):
        data = read_report(ledger, batch_id)
        return Response(json.dumps(data, indent=2), media_type="application/json",
                        headers={**HEADERS, "Content-Disposition": f'attachment; filename="{batch_id}.json"'})

    return router


def install(app, ledger):
    @app.get("/batches")
    def listing():
        with ledger.connect() as db:
            return [dict(row) for row in db.execute("""SELECT id,category,created,item_count,status,
                    (SELECT net_g/1000.0 FROM batch_weights WHERE batch_id=b.id
                    ORDER BY id DESC LIMIT 1) AS net_kg FROM batches b ORDER BY created DESC,id DESC""")]

    @app.get("/batches/progress")
    def progress():
        with ledger.connect() as db:
            db.execute("BEGIN")
            return batches.progress(db, ledger.categories)

    @app.get("/batches/{batch_id}/history")
    def history(batch_id: str):
        return read_report(ledger, batch_id)["history"]

    def change(key, action, data):
        try:
            with ledger.connect() as db:
                return batches.change(db, key, action, data.model_dump())
        except KeyError as exc:
            raise HTTPException(404, "Unknown batch.") from exc
        except ValueError as exc:
            raise HTTPException(400, str(exc)) from exc

    @app.post("/batches/{batch_id}/weight")
    def weigh(batch_id: str, data: Weight):
        return change(batch_id, "weight", data)

    @app.post("/batches/{batch_id}/status")
    def status(batch_id: str, data: Status):
        return change(batch_id, "status", data)

    @app.post("/batches/{batch_id}/qr")
    def reissue(batch_id: str, data: Operator):
        return change(batch_id, "qr", data)

    app.include_router(reports(ledger))


def phone_app(ledger):
    app = FastAPI(openapi_url=None, docs_url=None, redoc_url=None)
    app.include_router(reports(ledger, readonly=True))
    return app


@asynccontextmanager
async def phone_server(ledger):
    address = os.getenv("EPR_LAN_IP")
    if not address:
        yield
        return
    ip = ipaddress.IPv4Address(address)
    if not any(ip in ipaddress.ip_network(block) for block in
               ("192.168.0.0/16", "172.16.0.0/12", "10.0.0.0/8")):
        raise ValueError("Choose a private laptop Wi-Fi IPv4 address.")
    import socket
    import threading

    # Bind before startup. A wrong IP should fail visibly, not generate unreachable labels.
    with socket.create_server((address, 8001)) as sock:
        server = uvicorn.Server(uvicorn.Config(phone_app(ledger), lifespan="off",
                                               proxy_headers=False, access_log=False))
        thread = threading.Thread(target=server.run, kwargs={"sockets": [sock]}, daemon=True)
        thread.start()
        try:
            while not server.started:
                if not thread.is_alive():
                    raise RuntimeError("Could not start the read-only phone report server.")
                await asyncio.sleep(0.05)
            yield
        finally:
            server.should_exit = True
            await asyncio.to_thread(thread.join, 5)
