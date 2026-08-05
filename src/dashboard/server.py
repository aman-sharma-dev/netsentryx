import os
import json
import logging
from typing import Set, List, Optional
from pydantic import BaseModel, Field

from fastapi import FastAPI, Request, WebSocket, WebSocketDisconnect, BackgroundTasks
from fastapi.staticfiles import StaticFiles
from fastapi.responses import HTMLResponse
import jinja2
from jinja2 import FileSystemLoader, Environment

from src.database.manager import DatabaseManager
from src.events.event_bus import bus, Event, EventType
from src.core.time_utils import to_iso, get_now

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
# ML ENGINE STARTUP TRAINING
# -----------------------------
@app.on_event("startup")
async def init_ml_engine():
    try:
        from src.alerts.ml_detection import train_synthetic_model
        # Run PyTorch auto-training and threshold calibration
        train_synthetic_model()
        logger.info("ML anomaly detection engine successfully initialized and calibrated.")
    except Exception as e:
        logger.error(f"Failed to auto-train ML anomaly detector on startup: {e}")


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
# DASHBOARD GET
# -----------------------------
@app.get("/", response_class=HTMLResponse)
async def dashboard(request: Request):
    try:
        db = get_db()
        recent_alerts = []
        status = "OPTIMAL"
        alerts_count = 0
        
        if db:
            recent_alerts = db.get_recent_alerts(limit=15)
            # Fetch recent alerts to check overall security posture
            # If critical or high alerts exist, classify status accordingly
            if any(a.get("severity", "").lower() in ["critical", "high"] for a in recent_alerts):
                status = "ANOMALOUS"
            elif any(a.get("severity", "").lower() == "medium" for a in recent_alerts):
                status = "WARNING"
            
            alerts_count = len(recent_alerts)

        context = {
            "request": request,
            "recent_alerts": recent_alerts,
            "system_status": status,
            "active_alerts_count": alerts_count
        }
        return templates.TemplateResponse("index.html", context)
    except Exception as e:
        logger.error(f"Template rendering error: {e}")
        return HTMLResponse(f"<h1>Dashboard Error: {e}</h1>")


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
# API: TELEMETRY ANALYSIS
# -----------------------------
class TelemetryData(BaseModel):
    packet_count: float = Field(..., description="Number of packets observed in flow", example=120)
    byte_count: float = Field(..., description="Number of bytes observed in flow", example=85000)
    flow_duration: float = Field(..., description="Flow duration in seconds", example=4.5)
    syn_flag_ratio: float = Field(..., description="Ratio of SYN packets to total packets", example=0.02)
    port_entropy: float = Field(..., description="Entropy score of source/dest ports", example=0.85)
    byte_rate: float = Field(..., description="Bytes per second rate of flow", example=18888.8)
    source_ip: str = Field("192.168.1.100", description="IP address of traffic source")
    dest_ip: str = Field("10.0.0.5", description="Destination IP address")
    protocol: str = Field("TCP", description="Protocol abbreviation (e.g. TCP, UDP, ICMP)")

@app.post("/api/v1/telemetry/analyze")
async def analyze_telemetry(data: TelemetryData, background_tasks: BackgroundTasks):
    from src.alerts.ml_detection import evaluate_telemetry
    
    # 1. Run evaluation through PyTorch autoencoder
    result = evaluate_telemetry(
        packet_count=data.packet_count,
        byte_count=data.byte_count,
        flow_duration=data.flow_duration,
        syn_flag_ratio=data.syn_flag_ratio,
        port_entropy=data.port_entropy,
        byte_rate=data.byte_rate
    )
    
    db = get_db()
    
    # 2. If anomalous, trigger alerting flow
    if result["anomaly"]:
        alert_payload = {
            "rule_id": "ml_autoencoder_anomaly",
            "rule_name": "ML Autoencoder Anomaly",
            "source_ip": data.source_ip,
            "severity": result["threat_level"],
            "description": f"Deep autoencoder reconstruction error exceeded anomaly threshold (score: {result['anomaly_score']:.4f}, threshold: {result['threshold']:.4f}).",
            "metrics": {
                "packet_count": data.packet_count,
                "byte_count": data.byte_count,
                "flow_duration": data.flow_duration,
                "syn_flag_ratio": data.syn_flag_ratio,
                "port_entropy": data.port_entropy,
                "byte_rate": data.byte_rate,
                "anomaly_score": result["anomaly_score"],
                "threshold": result["threshold"]
            },
            "timestamp": get_now()
        }
        
        # Save to database
        saved_alert = {}
        if db:
            saved_alert = db.add_alert(alert_payload)
        else:
            saved_alert = alert_payload
            saved_alert["id"] = 999
        
        # Broadcast alert to dynamic UI frontend via websocket
        ws_msg = {
            "type": "alert",
            "timestamp": to_iso(saved_alert.get("timestamp", get_now())),
            "data": saved_alert
        }
        await manager.broadcast(ws_msg)
        
        # Run background notification dispatch
        alert_manager = getattr(app.state, "alert_manager", None)
        if alert_manager:
            background_tasks.add_task(alert_manager.dispatch_alert, saved_alert)
            
        return {
            "status": "ANOMALOUS",
            "threat_level": result["threat_level"],
            "anomaly_score": result["anomaly_score"],
            "threshold": result["threshold"],
            "alert": saved_alert
        }
        
    return {
        "status": "NORMAL",
        "threat_level": "low",
        "anomaly_score": result["anomaly_score"],
        "threshold": result["threshold"]
    }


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