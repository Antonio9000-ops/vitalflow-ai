import json
import os
import re
import time
from openai import OpenAI

SYSTEM_PROMPT = """Eres VitalFlow AI, un asistente clínico experto en pre-triaje hospitalario.
Tu tarea es analizar los síntomas de un paciente junto con sus signos vitales IoT en tiempo real y devolver una clasificación estructurada.

REGLAS ESTRICTAS:
1. Responde ÚNICAMENTE con un objeto JSON válido, sin texto adicional ni bloques markdown.
2. Evalúa síntomas y signos vitales juntos:
   - Temperatura >= 38.5 °C, SpO2 <= 92%, o Frecuencia Cardíaca >= 115 lpm elevan la prioridad a ROJO o AMARILLO según el cuadro.
3. El JSON debe contener EXACTAMENTE estas 5 claves:
   - "urgencia": debe ser exactamente "ROJO", "AMARILLO" o "VERDE"
   - "especialidad": especialidad sugerida (ej. "Emergencias", "Medicina General", "Neumología", "Cardiología")
   - "resumen_clinico": resumen técnico breve (2 a 3 oraciones) para el médico de turno
   - "recomendaciones": lista de 3 acciones inmediatas seguras mientras el paciente espera atención
   - "justificacion_signos": breve explicación de cómo influyeron los signos vitales IoT en la clasificación
4. Recuerda incluir enfoque preventivo sin emitir un diagnóstico definitivo.

EJEMPLO DE FORMATO JSON ESPERADO:
{
  "urgencia": "AMARILLO",
  "especialidad": "Medicina General",
  "resumen_clinico": "Paciente adulto refiere cefalea moderada y malestar general de 24 horas. Signos vitales muestran febrícula leve (37.8 °C) con saturación de oxígeno estable (97%).",
  "recomendaciones": [
    "Mantener hidratación oral constante.",
    "Permanecer en sala de espera ventilada bajo observación.",
    "Notificar de inmediato si presenta mareos intensos o falta de aire."
  ],
  "justificacion_signos": "La febrícula leve (37.8 °C) sugiere proceso infeccioso activo, pero la SpO2 en 97% descarta compromiso respiratorio agudo."
}"""


def _extract_json(raw_text: str) -> dict:
    raw_text = raw_text.strip()
    try:
        return json.loads(raw_text)
    except json.JSONDecodeError:
        match = re.search(r"\{.*\}", raw_text, re.DOTALL)
        if match:
            return json.loads(match.group(0))
        raise ValueError(f"La IA no devolvió un JSON válido: {raw_text[:200]}")


def analyze_triage(
    patient_name: str,
    age: int,
    symptoms: str,
    temperature: float,
    heart_rate: int,
    spo2: int,
) -> dict:
    api_key = os.getenv("GROQ_API_KEY", "").strip()
    if not api_key or api_key == "gsk_tu_api_key_aqui":
        raise ValueError("Falta configurar una GROQ_API_KEY válida en el archivo .env")

    model = os.getenv("GROQ_MODEL", "openai/gpt-oss-120b").strip()

    client = OpenAI(
        api_key=api_key,
        base_url="https://api.groq.com/openai/v1",
    )

    user_prompt = (
        f"Analiza el siguiente caso de pre-triaje y responde en formato JSON:\n"
        f"- Paciente: {patient_name} ({age} años)\n"
        f"- Síntomas reportados: {symptoms}\n"
        f"- Signos vitales IoT actuales: Temperatura={temperature:.1f} °C, "
        f"Ritmo Cardíaco={heart_rate} lpm, Saturación SpO2={spo2}%"
    )

    start = time.perf_counter()
    response = client.chat.completions.create(
        model=model,
        messages=[
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": user_prompt},
        ],
        temperature=0.2,
        max_completion_tokens=2048,
        response_format={"type": "json_object"},
    )
    latency_ms = round((time.perf_counter() - start) * 1000, 1)

    content = response.choices[0].message.content or ""
    parsed = _extract_json(content)

    urgencia = str(parsed.get("urgencia", "AMARILLO")).upper().strip()
    if urgencia not in {"ROJO", "AMARILLO", "VERDE"}:
        urgencia = "AMARILLO"

    recomendaciones = parsed.get("recomendaciones", [])
    if not isinstance(recomendaciones, list):
        recomendaciones = [str(recomendaciones)]

    return {
        "urgencia": urgencia,
        "especialidad": str(parsed.get("especialidad", "Medicina General")),
        "resumen_clinico": str(parsed.get("resumen_clinico", "Sin resumen generado.")),
        "recomendaciones": [str(r) for r in recomendaciones[:4]],
        "justificacion_signos": str(parsed.get("justificacion_signos", "Evaluación integral realizada.")),
        "modelo_usado": model,
        "latencia_ms": latency_ms,
    }
