import csv
import os
import smtplib
from datetime import datetime
from email.message import EmailMessage
from pathlib import Path

import httpx
from fpdf import FPDF


def _clean_latin1(text: str) -> str:
    replacements = {
        "—": "-",
        "–": "-",
        "“": '"',
        "”": '"',
        "‘": "'",
        "’": "'",
        "•": "-",
    }
    for k, v in replacements.items():
        text = text.replace(k, v)
    return text.encode("latin-1", "replace").decode("latin-1")


def create_triage_pdf(record: dict, reports_dir: Path) -> str:
    reports_dir.mkdir(parents=True, exist_ok=True)
    filename = f"ficha_triaje_{record['id']}.pdf"
    pdf_path = reports_dir / filename

    pdf = FPDF()
    pdf.set_auto_page_break(auto=True, margin=15)
    pdf.add_page()

    urgency_colors = {
        "ROJO": (200, 40, 40),
        "AMARILLO": (210, 145, 0),
        "VERDE": (35, 145, 75),
    }
    r, g, b = urgency_colors.get(record["urgencia"], (50, 80, 140))

    pdf.set_fill_color(r, g, b)
    pdf.set_text_color(255, 255, 255)
    pdf.set_font("Helvetica", "B", 15)
    pdf.cell(
        0,
        12,
        _clean_latin1(f"VITALFLOW AI - FICHA DE PRE-TRIAJE #{record['id']} [{record['urgencia']}]"),
        fill=True,
        new_x="LMARGIN",
        new_y="NEXT",
        align="C",
    )
    pdf.ln(5)

    pdf.set_text_color(30, 30, 30)
    pdf.set_font("Helvetica", "B", 11)
    pdf.cell(0, 8, _clean_latin1("1. Datos del Paciente y Registro"), new_x="LMARGIN", new_y="NEXT")
    pdf.set_font("Helvetica", "", 10)
    pdf.cell(0, 6, _clean_latin1(f"Paciente: {record['patient_name']} | Edad: {record['age']} años"), new_x="LMARGIN", new_y="NEXT")
    pdf.cell(0, 6, _clean_latin1(f"Correo: {record.get('email') or 'No especificado'} | Fecha: {record['created_at']}"), new_x="LMARGIN", new_y="NEXT")
    pdf.cell(0, 6, _clean_latin1(f"Especialidad sugerida: {record['especialidad']}"), new_x="LMARGIN", new_y="NEXT")
    pdf.ln(3)

    pdf.set_font("Helvetica", "B", 11)
    pdf.cell(0, 8, _clean_latin1("2. Signos Vitales Capturados (IoT)"), new_x="LMARGIN", new_y="NEXT")
    pdf.set_font("Helvetica", "", 10)
    pdf.cell(
        0,
        6,
        _clean_latin1(
            f"Temperatura: {record['temperature']:.1f} C | "
            f"Ritmo Cardíaco: {record['heart_rate']} lpm | "
            f"SpO2: {record['spo2']}%"
        ),
        new_x="LMARGIN",
        new_y="NEXT",
    )
    pdf.ln(3)

    pdf.set_font("Helvetica", "B", 11)
    pdf.cell(0, 8, _clean_latin1("3. Síntomas Reportados"), new_x="LMARGIN", new_y="NEXT")
    pdf.set_font("Helvetica", "", 10)
    pdf.multi_cell(pdf.epw, 6, _clean_latin1(record["symptoms"]), new_x="LMARGIN", new_y="NEXT")
    pdf.ln(3)

    pdf.set_font("Helvetica", "B", 11)
    pdf.cell(0, 8, _clean_latin1("4. Análisis Clínico Automatizado (IA)"), new_x="LMARGIN", new_y="NEXT")
    pdf.set_font("Helvetica", "", 10)
    pdf.multi_cell(pdf.epw, 6, _clean_latin1(record["resumen_clinico"]), new_x="LMARGIN", new_y="NEXT")
    pdf.ln(2)
    pdf.multi_cell(pdf.epw, 6, _clean_latin1(f"Criterio IoT: {record['justificacion_signos']}"), new_x="LMARGIN", new_y="NEXT")
    pdf.ln(3)

    pdf.set_font("Helvetica", "B", 11)
    pdf.cell(0, 8, _clean_latin1("5. Recomendaciones Preventivas"), new_x="LMARGIN", new_y="NEXT")
    pdf.set_font("Helvetica", "", 10)
    for rec in record["recomendaciones"]:
        pdf.set_x(pdf.l_margin)
        pdf.multi_cell(pdf.epw, 6, _clean_latin1(f"- {rec}"), new_x="LMARGIN", new_y="NEXT")

    pdf.ln(5)
    pdf.set_font("Helvetica", "I", 8)
    pdf.set_text_color(100, 100, 100)
    pdf.multi_cell(
        pdf.epw,
        5,
        _clean_latin1(
            f"Documento generado automáticamente por el módulo RPA de VitalFlow AI. "
            f"Modelo: {record.get('modelo_usado', 'Groq')} ({record.get('latencia_ms', 0)} ms). "
            f"Este reporte es orientativo y no reemplaza la evaluación médica presencial."
        ),
        new_x="LMARGIN",
        new_y="NEXT",
    )

    pdf.output(str(pdf_path))
    return filename


def dispatch_rpa_notifications(record: dict, pdf_path: Path, data_dir: Path) -> list[str]:
    actions = [f"PDF generado: {pdf_path.name}"]

    audit_csv = data_dir / "rpa_audit_log.csv"
    file_exists = audit_csv.exists()
    with audit_csv.open("a", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        if not file_exists:
            writer.writerow(["timestamp", "record_id", "patient", "urgencia", "especialidad", "pdf_file", "canal_alerta"])
        writer.writerow([
            datetime.now().isoformat(timespec="seconds"),
            record["id"],
            record["patient_name"],
            record["urgencia"],
            record["especialidad"],
            pdf_path.name,
            "HIS_CSV+Notificador",
        ])
    actions.append("Registro sincronizado en bitácora CSV (HIS)")

    tg_token = os.getenv("TELEGRAM_BOT_TOKEN", "").strip()
    tg_chat = os.getenv("TELEGRAM_CHAT_ID", "").strip()
    if tg_token and tg_chat:
        try:
            msg = (
                f"Alerta VitalFlow AI [{record['urgencia']}]\n"
                f"Paciente: {record['patient_name']} ({record['age']} años)\n"
                f"Especialidad: {record['especialidad']}\n"
                f"Signos: {record['temperature']:.1f}°C | {record['heart_rate']} lpm | SpO2 {record['spo2']}%"
            )
            httpx.post(
                f"https://api.telegram.org/bot{tg_token}/sendMessage",
                json={"chat_id": tg_chat, "text": msg},
                timeout=5.0,
            )
            actions.append("Alerta enviada en tiempo real a Telegram")
        except Exception as exc:
            actions.append(f"Telegram no enviado ({exc})")
    else:
        actions.append(f"Alerta Telegram preparada (modo demo local) [{record['urgencia']}]")

    smtp_host = os.getenv("SMTP_HOST", "").strip()
    smtp_user = os.getenv("SMTP_USER", "").strip()
    smtp_pass = os.getenv("SMTP_PASS", "").strip()
    smtp_port = int(os.getenv("SMTP_PORT", "587") or 587)
    recipient = (record.get("email") or "").strip()

    if smtp_host and smtp_user and smtp_pass and recipient:
        try:
            msg = EmailMessage()
            msg["Subject"] = f"[VitalFlow AI] Ficha de Pre-Triaje #{record['id']} - Prioridad {record['urgencia']}"
            msg["From"] = smtp_user
            msg["To"] = recipient
            msg.set_content(
                f"Hola {record['patient_name']},\n\n"
                f"Adjuntamos tu ficha automatizada de pre-triaje.\n"
                f"Prioridad: {record['urgencia']} | Especialidad sugerida: {record['especialidad']}.\n\n"
                f"Atentamente,\nSistema Automatizado VitalFlow AI"
            )
            msg.add_attachment(
                pdf_path.read_bytes(),
                maintype="application",
                subtype="pdf",
                filename=pdf_path.name,
            )
            with smtplib.SMTP(smtp_host, smtp_port, timeout=8) as server:
                server.starttls()
                server.login(smtp_user, smtp_pass)
                server.send_message(msg)
            actions.append(f"Correo con PDF enviado a {recipient}")
        except Exception as exc:
            actions.append(f"Correo SMTP falló ({exc})")
    else:
        target = recipient if recipient else "correo del turno"
        actions.append(f"Despacho de correo con PDF encolado para {target} (modo demo local)")

    return actions
