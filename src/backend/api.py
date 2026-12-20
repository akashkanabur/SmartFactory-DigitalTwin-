import asyncio
import logging
from datetime import datetime, timezone

from contextlib import asynccontextmanager
from functools import lru_cache
from typing import Optional, Literal

from fastapi import (
    FastAPI,
    Depends,
    HTTPException,
    Query,
    WebSocket,
    WebSocketDisconnect
)

from sqlalchemy.orm import Session
from sqlalchemy import func, text, case
from sqlalchemy.exc import SQLAlchemyError
from fastapi.responses import JSONResponse

from src.database.database import (
    Base,
    engine,
    get_db
)

from src.database.models import Telemetry, Alert

from src.backend.mqtt_service import mqtt_service
from src.backend.websocket_manager import manager

from src.ml.inference import IntelligenceEngine

from src.analytics.metrics import (
    calculate_health_score,
    calculate_production_metrics
)


# ==========================================
# APPLICATION LIFECYCLE
# ==========================================

logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):

    Base.metadata.create_all(bind=engine)

    mqtt_service.start(
        asyncio.get_running_loop()
    )

    print("Smart Factory Backend Started")

    try:

        yield

    finally:

        mqtt_service.stop()

        print("Smart Factory Backend Stopped")


app = FastAPI(
    title="Smart Factory Intelligence API",
    description=(
        "Industrial IoT, Predictive Maintenance, "
        "Intelligent Alerts and Digital Twin Backend"
    ),
    version="1.2.0",
    lifespan=lifespan
)


# ==========================================
# REUSABLE DATABASE FUNCTIONS
# ==========================================

def fetch_latest_records(db):

    latest = db.query(
        Telemetry.machine_id,
        func.max(Telemetry.id).label("latest_id")
    ).group_by(
        Telemetry.machine_id
    ).subquery()

    return db.query(Telemetry).join(
        latest,
        Telemetry.id == latest.c.latest_id
    ).order_by(
        Telemetry.machine_id
    ).all()


def fetch_machine_record(machine_id, db):

    record = db.query(Telemetry).filter(
        Telemetry.machine_id == machine_id
    ).order_by(
        Telemetry.id.desc()
    ).first()

    if record is None:

        raise HTTPException(
            status_code=404,
            detail=f"Machine {machine_id} not found"
        )

    return record


# ==========================================
# SYSTEM STATUS
# ==========================================

@app.get("/")
def home():

    return {
        "system": "Smart Factory Intelligence",
        "status": "Running",
        "version": "1.2.0",
        "mqtt_connected": mqtt_service.connected
    }


# ==========================================
# MACHINE AND TELEMETRY APIs
# ==========================================

@app.get("/machines")
def get_machines(
    db: Session = Depends(get_db)
):

    records = fetch_latest_records(db)

    return [
        {
            "machine_id": record.machine_id,
            "machine_name": record.machine_name
        }
        for record in records
    ]


@app.get("/telemetry/latest")
def get_latest_telemetry(
    db: Session = Depends(get_db)
):

    return fetch_latest_records(db)


@app.get("/machines/{machine_id}/latest")
def get_machine_latest(
    machine_id: str,
    db: Session = Depends(get_db)
):

    return fetch_machine_record(
        machine_id,
        db
    )


@app.get("/machines/{machine_id}/history")
def get_machine_history(
    machine_id: str,
    limit: int = Query(
        100,
        ge=1,
        le=10000
    ),
    db: Session = Depends(get_db)
):

    records = db.query(Telemetry).filter(
        Telemetry.machine_id == machine_id
    ).order_by(
        Telemetry.id.desc()
    ).limit(limit).all()

    return list(reversed(records))


# ==========================================
# DATABASE STATISTICS
# ==========================================

@app.get("/statistics")
def get_statistics(
    db: Session = Depends(get_db)
):

    total, machines, warnings, critical = db.query(
        func.count(Telemetry.id),
        func.count(func.distinct(Telemetry.machine_id)),
        func.coalesce(func.sum(case((Telemetry.status == "WARNING", 1), else_=0)), 0),
        func.coalesce(func.sum(case((Telemetry.status == "CRITICAL", 1), else_=0)), 0)
    ).one()
    total_alerts, active = db.query(
        func.count(Alert.id),
        func.coalesce(func.sum(case((Alert.status == "ACTIVE", 1), else_=0)), 0)
    ).one()
    return {
        "total_records": total,
        "total_machines": machines,
        "warning_records": warnings,
        "critical_records": critical,
        "total_alerts": total_alerts,
        "active_alerts": active
    }


# ==========================================
# WEBSOCKET STREAMING
# ==========================================

@app.websocket("/ws/telemetry")
async def telemetry_websocket(
    websocket: WebSocket
):

    await manager.connect(websocket)

    try:

        while True:

            await websocket.receive_text()

    except WebSocketDisconnect:

        pass

    finally:

        manager.disconnect(websocket)


# ==========================================
# MACHINE LEARNING ENGINE
# ==========================================

@lru_cache(maxsize=1)
def get_intelligence_engine():

    try:

        return IntelligenceEngine()

    except FileNotFoundError:

        raise HTTPException(
            status_code=503,
            detail=(
                "Trained ML models are missing. "
                "Run the model training script."
            )
        )

    except Exception as error:
        logger.exception("ML model initialization failed")
        raise HTTPException(status_code=503, detail="ML models unavailable") from error


def generate_prediction(record):

    telemetry = {
        "machine_id": record.machine_id,
        "temperature": record.temperature,
        "vibration": record.vibration,
        "rpm": record.rpm,
        "power_kw": record.power_kw,
        "status": record.status
    }

    intelligence = get_intelligence_engine()

    result = intelligence.predict(telemetry)
    return {**result, "telemetry_id": record.id, "telemetry_timestamp": record.timestamp}


# ==========================================
# PREDICTIVE MAINTENANCE APIs
# ==========================================

@app.get("/machines/{machine_id}/prediction")
def predict_machine(
    machine_id: str,
    db: Session = Depends(get_db)
):

    record = fetch_machine_record(
        machine_id,
        db
    )

    return generate_prediction(record)


@app.get("/predictions")
def predict_all_machines(
    db: Session = Depends(get_db)
):

    records = fetch_latest_records(db)

    return [
        generate_prediction(record)
        for record in records
    ]


# ==========================================
# INDUSTRIAL ANALYTICS ENGINE
# ==========================================

def build_machine_analytics(latest, db):

    records = db.query(Telemetry).filter(
        Telemetry.machine_id == latest.machine_id,
        Telemetry.planned_seconds > 0
    ).order_by(
        Telemetry.id.desc()
    ).limit(1800).all()

    metrics = calculate_production_metrics(
        records
    )

    health_score = calculate_health_score(
        latest
    )

    return {
        "machine_id": latest.machine_id,
        "machine_name": latest.machine_name,
        "health_score": health_score,
        **metrics
    }


# ==========================================
# INDIVIDUAL MACHINE ANALYTICS
# ==========================================

@app.get("/machines/{machine_id}/analytics")
def machine_analytics(
    machine_id: str,
    db: Session = Depends(get_db)
):

    latest = fetch_machine_record(
        machine_id,
        db
    )

    return build_machine_analytics(
        latest,
        db
    )


# ==========================================
# FACTORY-WIDE ANALYTICS
# ==========================================

@app.get("/analytics/factory")
def factory_analytics(
    db: Session = Depends(get_db)
):

    latest_records = fetch_latest_records(db)

    results = [
        build_machine_analytics(record, db)
        for record in latest_records
    ]

    valid_health = [
        r["health_score"]
        for r in results
        if r["health_score"] is not None
    ]

    valid_oee = [
        r["oee"]
        for r in results
        if r["oee"] is not None
    ]

    average_health = (
        round(
            sum(valid_health) / len(valid_health),
            2
        )
        if valid_health else None
    )

    average_oee = (
        round(
            sum(valid_oee) / len(valid_oee),
            2
        )
        if valid_oee else None
    )

    return {
        "total_machines": len(results),

        "average_health": average_health,

        "average_oee": average_oee,

        "total_energy_kwh": round(
            sum(
                r["energy_kwh"]
                for r in results
            ),
            4
        ),

        "total_work_units": sum(
            r["total_units"]
            for r in results
        ),

        "total_rejected_units": sum(
            r["rejected_units"]
            for r in results
        ),

        "machines": results
    }


# ==========================================
# INTELLIGENT ALERT HISTORY
# ==========================================

@app.get("/alerts")
def get_alerts(

    status: Optional[
        Literal["ACTIVE", "RESOLVED"]
    ] = None,

    severity: Optional[
        Literal["WARNING", "CRITICAL"]
    ] = None,

    machine_id: Optional[str] = None,

    limit: int = Query(
        100,
        ge=1,
        le=1000
    ),

    db: Session = Depends(get_db)
):

    query = db.query(Alert)

    if status is not None:

        query = query.filter(
            Alert.status == status
        )

    if severity is not None:

        query = query.filter(
            Alert.severity == severity
        )

    if machine_id is not None:

        query = query.filter(
            Alert.machine_id == machine_id
        )

    return (

        query.order_by(
            Alert.id.desc()
        )

        .limit(limit)

        .all()
    )


# ==========================================
# ALERT SUMMARY
# ==========================================

@app.get("/alerts/summary")
def get_alert_summary(
    db: Session = Depends(get_db)
):

    active_query = db.query(Alert).filter(
        Alert.status == "ACTIVE"
    )

    return {

        "total_alerts": db.query(
            Alert
        ).count(),

        "active_alerts": active_query.count(),

        "critical_alerts": active_query.filter(
            Alert.severity == "CRITICAL"
        ).count(),

        "warning_alerts": active_query.filter(
            Alert.severity == "WARNING"
        ).count(),

        "resolved_alerts": db.query(
            Alert
        ).filter(
            Alert.status == "RESOLVED"
        ).count(),

        "affected_machines": active_query.with_entities(
            Alert.machine_id
        ).distinct().count()
    }


# ==========================================
# INDIVIDUAL MACHINE ALERTS
# ==========================================

@app.get("/machines/{machine_id}/alerts")
def get_machine_alerts(

    machine_id: str,

    limit: int = Query(
        100,
        ge=1,
        le=1000
    ),

    db: Session = Depends(get_db)
):

    return (

        db.query(Alert)

        .filter(
            Alert.machine_id == machine_id
        )

        .order_by(
            Alert.id.desc()
        )

        .limit(limit)

        .all()
    )


# ==========================================
# INTELLIGENT MAINTENANCE RECOMMENDATIONS
# ==========================================

@app.get("/maintenance/recommendations")
def get_maintenance_recommendations(
    db: Session = Depends(get_db)
):

    alerts = (

        db.query(Alert)

        .filter(
            Alert.status == "ACTIVE"
        )

        .order_by(
            case((Alert.severity == "CRITICAL", 0), else_=1),
            Alert.id.desc()
        )

        .all()
    )

    recommendations = {}

    for alert in alerts:

        machine_id = alert.machine_id

        if machine_id not in recommendations:

            recommendations[machine_id] = {

                "machine_id": machine_id,

                "machine_name": alert.machine_name,

                "priority": "WARNING",

                "active_alerts": 0,

                "recommendations": []
            }

        machine = recommendations[machine_id]

        machine["active_alerts"] += 1

        if alert.severity == "CRITICAL":

            machine["priority"] = "CRITICAL"

        if (
            alert.recommendation
            not in machine["recommendations"]
        ):

            machine["recommendations"].append(
                alert.recommendation
            )

    results = list(
        recommendations.values()
    )

    results.sort(
        key=lambda machine: (
            machine["priority"] != "CRITICAL",
            -machine["active_alerts"],
            machine["machine_id"]
        )
    )

    return results


# ==========================================
# SERVICE READINESS
# ==========================================

@app.get("/health")
def health(db: Session = Depends(get_db)):
    database_ready = False
    try:
        db.execute(text("SELECT 1"))
        database_ready = True
    except SQLAlchemyError:
        logger.exception("Database health check failed")
        db.rollback()
    mqtt_ready = bool(mqtt_service.connected)
    ready = database_ready and mqtt_ready
    return JSONResponse(
        status_code=200 if ready else 503,
        content={
            "status": "ready" if ready else "degraded",
            "database_connected": database_ready,
            "mqtt_connected": mqtt_ready
        }
    )


# ==========================================
# COMBINED DIGITAL TWIN SNAPSHOT
# ==========================================

@app.get("/factory/snapshot")
def factory_snapshot(db: Session = Depends(get_db)):
    # Explicit SQLite read transaction: keep telemetry and alerts
    # in the same database snapshot, even with concurrent ingestion.
    db.execute(text("BEGIN"))
    records = fetch_latest_records(db)
    alerts = db.query(Alert).filter(
        Alert.status == "ACTIVE"
    ).order_by(Alert.id.desc()).all()

    predictions = []
    prediction_error = None
    try:
        predictions = [generate_prediction(record) for record in records]
    except Exception:
        logger.exception("Snapshot ML predictions unavailable")
        prediction_error = "ML predictions unavailable"

    return {
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "telemetry": records,
        "predictions": predictions,
        "active_alerts": alerts,
        "prediction_error": prediction_error,
        "alert_error": None,
        "mqtt_connected": bool(mqtt_service.connected)
    }
