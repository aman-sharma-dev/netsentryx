import os
import json
import logging
from typing import Set

from fastapi import FastAPI, Request, WebSocket, WebSocketDisconnect
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
import jinja2
from jinja2 import FileSystemLoader, Environment
from fastapi.responses import HTMLResponse

from src.database.manager import DatabaseManager
from src.events.event_bus import bus, Event, EventType
from src.core.time_utils import to_iso

app = FastAPI(title="NetSentryx SOC")
logger = logging.getLogger("Dashboard")

# -----------------------------
# INIT DB (SINGLE INSTANCE)
# -----------------------------
db_manager = DatabaseManager()

@app.on_event("startup")
async def startup():
    app.state.db_manager = db_manager
    logger.info("DB initialized and attached to app state")


# -----------------------------
# PATHS (SAFE INIT)
# -----------------------------
BASE_DIR = os.path.dirname(__file__)
static_path = os.path.join(BASE_DIR, "static")
templates_path = os.path.join(BASE_DIR, "templates")

templates_env = Environment(
    loader=FileSystemLoader(templates_path),
    autoescape=True
)

class SafeTemplates:
    def TemplateResponse(self, name, context):
        template = templates_env.get_template(name)
        html = template.render(**context)
        return HTMLResponse(html)

templates = SafeTemplates()

os.makedirs(static_path, exist_ok=True)
os.makedirs(templates_path, exist_ok=True)

app.mount("/static", StaticFiles(directory=static_path), name="static")


# -----------------------------
# WEBSOCKET MANAGER
# -----------------------------
class ConnectionManager:
    def __init__(self):
        self.active_connections: Set[WebSocket] = set()

    async def connect(self, websocket: WebSocket):
        await websocket.accept()
        self.active_connections.add(websocket)

    def disconnect(self, websocket: WebSocket):
        self.active_connections.discard(websocket)

    async def broadcast(self, message: dict):
        if not self.active_connections:
            return

        def safe(obj):
            if hasattr(obj, "isoformat"):
                return obj.isoformat()
            return str(obj)

        data = json.dumps(message, default=safe)

        dead = []
        for conn in self.active_connections:
            try:
                await conn.send_text(data)
            except Exception:
                dead.append(conn)

        for d in dead:
            self.active_connections.discard(d)


manager = ConnectionManager()


# -----------------------------
# EVENT → WS BRIDGE
# -----------------------------
async def event_bridge(event: Event):
    payload = {
        "type": event.type.value,
        "timestamp": to_iso(event.timestamp),
        "data": event.data
    }
    await manager.broadcast(payload)


@app.on_event("startup")
async def subscribe_events():
    for event_type in EventType:
        bus.subscribe(event_type, event_bridge)
        jinja2.clear_caches()
    logger.info("Event bus subscribed")


# -----------------------------
# DASHBOARD
# -----------------------------
@app.get("/", response_class=HTMLResponse)
async def dashboard(request: Request):
    try:
        return templates.TemplateResponse(
            "index.html",
            {"request": request}
        )
    except Exception as e:
        logger.error(f"Template error: {e}")
        return HTMLResponse("<h1>Dashboard Error: Template missing</h1>")


# -----------------------------
# WEBSOCKET
# -----------------------------
@app.websocket("/ws")
async def ws_endpoint(websocket: WebSocket):
    await manager.connect(websocket)
    try:
        while True:
            await websocket.receive_text()
    except WebSocketDisconnect:
        manager.disconnect(websocket)


# -----------------------------
# SAFE DB ACCESS HELPER
# -----------------------------
def get_db():
    return getattr(app.state, "db_manager", None)


# -----------------------------
# API: ALERTS
# -----------------------------
@app.get("/api/alerts")
async def get_alerts():
    db = get_db()
    if not db:
        return []

    return db.get_recent_alerts(limit=50)


# -----------------------------
# API: LOGS
# -----------------------------
@app.get("/api/logs")
async def get_logs(limit: int = 100):
    db = get_db()
    if not db:
        return []

    return db.get_recent_logs(limit=limit)


# -----------------------------
# API: FLOWS
# -----------------------------
@app.get("/api/flows")
async def get_flows(limit: int = 50):
    db = get_db()
    if not db:
        return []

    return db.get_recent_flows(limit=limit)