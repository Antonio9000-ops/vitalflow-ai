import csv
import json
import os
import sqlite3
from datetime import datetime
from pathlib import Path
from typing import Optional

from dotenv import load_dotenv
from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from ai_service import analyze_triage
from rpa_service import create_triage_pdf, dispatch_rpa_notifications

load_dotenv()

app = FastAPI(title="VitalFlow AI Backend", version="1.0.0")


def get_data_dir() -> Path:
    data_dir = Path(os.getenv("DATA_DIR", "/app/data"))
    data_dir.mkdir(parents=True, exist_ok=True)
    return data_dir


def get_db_path() -> Path:
    return get_data_dir() / "vitalflow.db"


def init_db() -> None:
    with sqlite3.connect(get_db_path()) as conn:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS iot_readings (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                device_id TEXT NOT NULL,
                temperature REAL NOT NULL,
                heart_rate INTEGER NOT NULL,
                spo2 INTEGER NOT NULL,
                is_critical INTEGER NOT NULL DEFAULT 0,
                created_at TEXT NOT NULL
            )
            """
        )
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS triage_records (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                patient_name TEXT NOT NULL,
                age INTEGER NOT NULL,
                email TEXT,
                symptoms TEXT NOT NULL,
                temperature REAL NOT NULL,
                heart_rate INTEGER NOT NULL,
                spo2 INTEGER NOT NULL,
                urgencia TEXT NOT NULL,
                especialidad TEXT NOT NULL,
                resumen_clinico TEXT NOT NULL,
                recomendaciones TEXT NOT NULL,
                justificacion_signos TEXT NOT NULL,
                modelo_usado TEXT NOT NULL,
                latencia_ms REAL NOT NULL,
                pdf_filename TEXT,
                rpa_actions TEXT,
                created_at TEXT NOT NULL
            )
            """
        )
        conn.commit()


@app.on_event("startup")
def on_startup() -> None:
    init_db()


class IoTReadingIn(BaseModel):
    device_id: str = "esp32-oximetro-01"
    temperature: float = Field(..., ge=30.0, le=45.0)
    heart_rate: int = Field(..., ge=30, le=220)
    spo2: int = Field(..., ge=50, le=100)


class TriageRequest(BaseModel):
    patient_name: str = Field(..., min_length=2, max_length=100)
    age: int = Field(..., ge=0, le=120)
    email: Optional[str] = ""
    symptoms: str = Field(..., min_length=5, max_length=1500)
    temperature: float = Field(36.8, ge=30.0, le=45.0)
    heart_rate: int = Field(76, ge=30, le=220)
    spo2: int = Field(98, ge=50, le=100)


@app.get("/health")
def health_check():
    return {
        "status": "ok",
        "service": "vitalflow-backend",
        "model": os.getenv("GROQ_MODEL", "openai/gpt-oss-120b"),
    }


@app.post("/api/iot/ingest")
def ingest_iot(reading: IoTReadingIn):
    init_db()
    is_critical = int(
        reading.temperature >= 38.5 or reading.heart_rate >= 115 or reading.spo2 <= 92
    )
    now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    with sqlite3.connect(get_db_path()) as conn:
        conn.execute(
            """
            INSERT INTO iot_readings (device_id, temperature, heart_rate, spo2, is_critical, created_at)
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            (reading.device_id, reading.temperature, reading.heart_rate, reading.spo2, is_critical, now),
        )
        conn.commit()
    return {"status": "recorded", "is_critical": bool(is_critical), "created_at": now}


@app.post("/api/iot/spike")
def trigger_iot_spike():
    return ingest_iot(
        IoTReadingIn(
            device_id="esp32-oximetro-01",
            temperature=39.2,
            heart_rate=124,
            spo2=89,
        )
    )


@app.get("/api/iot/latest")
def get_latest_iot():
    init_db()
    with sqlite3.connect(get_db_path()) as conn:
        conn.row_factory = sqlite3.Row
        row = conn.execute(
            "SELECT * FROM iot_readings ORDER BY id DESC LIMIT 1"
        ).fetchone()
    if not row:
        return {
            "device_id": "esp32-oximetro-01",
            "temperature": 36.7,
            "heart_rate": 75,
            "spo2": 98,
            "is_critical": False,
            "created_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        }
    data = dict(row)
    data["is_critical"] = bool(data["is_critical"])
    return data


@app.get("/api/iot/history")
def get_iot_history(limit: int = 30):
    init_db()
    with sqlite3.connect(get_db_path()) as conn:
        conn.row_factory = sqlite3.Row
        rows = conn.execute(
            "SELECT * FROM iot_readings ORDER BY id DESC LIMIT ?", (limit,)
        ).fetchall()
    return [dict(r) for r in reversed(rows)]


@app.post("/api/triage")
def create_triage(req: TriageRequest):
    init_db()
    try:
        ai_result = analyze_triage(
            patient_name=req.patient_name,
            age=req.age,
            symptoms=req.symptoms,
            temperature=req.temperature,
            heart_rate=req.heart_rate,
            spo2=req.spo2,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    except Exception as exc:
        raise HTTPException(status_code=502, detail=f"Error al consultar API de Groq: {exc}")

    created_at = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    data_dir = get_data_dir()

    with sqlite3.connect(get_db_path()) as conn:
        cursor = conn.execute(
            """
            INSERT INTO triage_records (
                patient_name, age, email, symptoms,
                temperature, heart_rate, spo2,
                urgencia, especialidad, resumen_clinico,
                recomendaciones, justificacion_signos,
                modelo_usado, latencia_ms, created_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                req.patient_name,
                req.age,
                req.email or "",
                req.symptoms,
                req.temperature,
                req.heart_rate,
                req.spo2,
                ai_result["urgencia"],
                ai_result["especialidad"],
                ai_result["resumen_clinico"],
                json.dumps(ai_result["recomendaciones"], ensure_ascii=False),
                ai_result["justificacion_signos"],
                ai_result["modelo_usado"],
                ai_result["latencia_ms"],
                created_at,
            ),
        )
        record_id = cursor.lastrowid
        conn.commit()

    record = {
        "id": record_id,
        "patient_name": req.patient_name,
        "age": req.age,
        "email": req.email or "",
        "symptoms": req.symptoms,
        "temperature": req.temperature,
        "heart_rate": req.heart_rate,
        "spo2": req.spo2,
        **ai_result,
        "created_at": created_at,
    }

    reports_dir = data_dir / "reports"
    pdf_filename = create_triage_pdf(record, reports_dir)
    rpa_actions = dispatch_rpa_notifications(record, reports_dir / pdf_filename, data_dir)

    with sqlite3.connect(get_db_path()) as conn:
        conn.execute(
            "UPDATE triage_records SET pdf_filename = ?, rpa_actions = ? WHERE id = ?",
            (pdf_filename, json.dumps(rpa_actions, ensure_ascii=False), record_id),
        )
        conn.commit()

    record["pdf_filename"] = pdf_filename
    record["rpa_actions"] = rpa_actions
    return record


@app.get("/api/records")
def list_records():
    init_db()
    with sqlite3.connect(get_db_path()) as conn:
        conn.row_factory = sqlite3.Row
        rows = conn.execute("SELECT * FROM triage_records ORDER BY id DESC LIMIT 50").fetchall()
    result = []
    for r in rows:
        item = dict(r)
        item["recomendaciones"] = json.loads(item["recomendaciones"] or "[]")
        item["rpa_actions"] = json.loads(item["rpa_actions"] or "[]")
        result.append(item)
    return result


@app.get("/api/reports/{record_id}")
def download_report(record_id: int):
    init_db()
    with sqlite3.connect(get_db_path()) as conn:
        conn.row_factory = sqlite3.Row
        row = conn.execute(
            "SELECT pdf_filename FROM triage_records WHERE id = ?", (record_id,)
        ).fetchone()
    if not row or not row["pdf_filename"]:
        raise HTTPException(status_code=404, detail="Reporte PDF no encontrado")
    pdf_path = get_data_dir() / "reports" / row["pdf_filename"]
    if not pdf_path.exists():
        raise HTTPException(status_code=404, detail="Archivo PDF no existe en disco")
    return FileResponse(path=pdf_path, media_type="application/pdf", filename=row["pdf_filename"])


@app.get("/api/rpa/logs")
def get_rpa_logs():
    audit_csv = get_data_dir() / "rpa_audit_log.csv"
    if not audit_csv.exists():
        return []
    with audit_csv.open("r", encoding="utf-8") as f:
        return list(csv.DictReader(f))
