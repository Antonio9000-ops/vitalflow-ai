import os
from fastapi.testclient import TestClient


def test_health_and_iot_flow(tmp_path, monkeypatch):
    monkeypatch.setenv("DATA_DIR", str(tmp_path))
    from main import app

    client = TestClient(app)

    r_health = client.get("/health")
    assert r_health.status_code == 200
    assert r_health.json()["status"] == "ok"

    r_iot = client.post(
        "/api/iot/ingest",
        json={"device_id": "test-sensor", "temperature": 39.1, "heart_rate": 120, "spo2": 90},
    )
    assert r_iot.status_code == 200
    assert r_iot.json()["is_critical"] is True

    r_latest = client.get("/api/iot/latest")
    assert r_latest.status_code == 200
    assert r_latest.json()["temperature"] == 39.1


def test_triage_and_rpa_pdf_mocked(tmp_path, monkeypatch):
    monkeypatch.setenv("DATA_DIR", str(tmp_path))
    import main

    def fake_analyze(**kwargs):
        return {
            "urgencia": "AMARILLO",
            "especialidad": "Medicina General",
            "resumen_clinico": "Cuadro febril leve estable.",
            "recomendaciones": ["Hidratación oral", "Control térmico"],
            "justificacion_signos": "Temperatura de 38.0 °C sin desaturación.",
            "modelo_usado": "mock-groq",
            "latencia_ms": 120.5,
        }

    monkeypatch.setattr(main, "analyze_triage", fake_analyze)
    client = TestClient(main.app)

    r_triage = client.post(
        "/api/triage",
        json={
            "patient_name": "Ana Torres",
            "age": 31,
            "email": "ana@ejemplo.com",
            "symptoms": "Fiebre moderada y dolor muscular desde ayer.",
            "temperature": 38.0,
            "heart_rate": 88,
            "spo2": 97,
        },
    )
    assert r_triage.status_code == 200
    body = r_triage.json()
    assert body["urgencia"] == "AMARILLO"
    assert body["pdf_filename"].endswith(".pdf")

    r_pdf = client.get(f"/api/reports/{body['id']}")
    assert r_pdf.status_code == 200
    assert r_pdf.headers["content-type"] == "application/pdf"
