import os
import httpx
import pandas as pd
import streamlit as st

BACKEND_URL = os.getenv("BACKEND_URL", "http://backend:8000")

st.set_page_config(
    page_title="VitalFlow AI - Triaje y Monitoreo",
    page_icon="🏥",
    layout="wide",
)

st.title("🏥 VitalFlow AI")
st.caption(
    "Solución automatizada con IA Generativa (Groq) + Prompt Engineering + "
    "Telemetría IoT en tiempo real + RPA + Docker & CI/CD"
)


def fetch_json(path: str, default=None):
    try:
        r = httpx.get(f"{BACKEND_URL}{path}", timeout=5.0)
        r.raise_for_status()
        return r.json()
    except Exception:
        return default


# Sidebar: Estado de arquitectura en vivo
with st.sidebar:
    st.header("⚙️ Estado del Sistema")
    health = fetch_json("/health")
    if health:
        st.success("Backend FastAPI: En línea")
        st.info(f"Modelo IA: `{health.get('model')}`")
    else:
        st.error("Backend FastAPI: Sin conexión")

    st.divider()
    st.markdown("**Ejes integrados:**")
    st.markdown(
        "- 🤖 IA + Prompt Engineering (JSON)\n"
        "- ⚡ Automatización RPA (PDF + Log + Alertas)\n"
        "- 📡 IoT en tiempo real (Simulador)\n"
        "- 🐳 Docker Compose + CI/CD"
    )

tab_triaje, tab_iot, tab_rpa = st.tabs(
    [
        "🩺 Triaje Inteligente (IA + RPA)",
        "📡 Monitoreo IoT en Tiempo Real",
        "🤖 Auditoría RPA y Prompts",
    ]
)

# ================= TAB 1: TRIAJE =================
with tab_triaje:
    col_form, col_result = st.columns([1, 1.1], gap="large")

    latest_iot = fetch_json(
        "/api/iot/latest",
        {"temperature": 36.7, "heart_rate": 76, "spo2": 98, "is_critical": False},
    )

    with col_form:
        st.subheader("Registro del Paciente")
        use_live_iot = st.toggle(
            "Vincular signos vitales del sensor IoT en vivo",
            value=True,
        )

        with st.form("triage_form"):
            patient_name = st.text_input("Nombre completo", placeholder="Ej. María Pérez")
            c1, c2 = st.columns(2)
            age = c1.number_input("Edad", min_value=0, max_value=120, value=29)
            email = c2.text_input("Correo (para envío de ficha PDF)", placeholder="paciente@correo.com")

            symptoms = st.text_area(
                "Síntomas y tiempo de evolución",
                placeholder="Ej. Fiebre desde anoche, dolor de garganta y tos seca moderada...",
                height=110,
            )

            if use_live_iot:
                temp = float(latest_iot["temperature"])
                hr = int(latest_iot["heart_rate"])
                spo2 = int(latest_iot["spo2"])
                st.info(
                    f"📡 Lectura IoT actual: **{temp:.1f} °C** | **{hr} lpm** | **SpO2 {spo2}%**"
                )
            else:
                v1, v2, v3 = st.columns(3)
                temp = v1.number_input("Temp (°C)", 34.0, 43.0, 37.5, step=0.1)
                hr = v2.number_input("FC (lpm)", 40, 200, 82)
                spo2 = v3.number_input("SpO2 (%)", 70, 100, 97)

            submitted = st.form_submit_button("🚀 Evaluar con IA y Ejecutar RPA", use_container_width=True)

    with col_result:
        st.subheader("Resultado del Análisis y RPA")
        if submitted:
            if not patient_name.strip() or len(symptoms.strip()) < 5:
                st.warning("Ingresa un nombre válido y describe los síntomas (mínimo 5 caracteres).")
            else:
                with st.spinner("Consultando Groq AI y ejecutando automatización RPA..."):
                    try:
                        resp = httpx.post(
                            f"{BACKEND_URL}/api/triage",
                            json={
                                "patient_name": patient_name.strip(),
                                "age": int(age),
                                "email": email.strip(),
                                "symptoms": symptoms.strip(),
                                "temperature": temp,
                                "heart_rate": hr,
                                "spo2": spo2,
                            },
                            timeout=30.0,
                        )
                        if resp.status_code == 200:
                            st.session_state["last_triage"] = resp.json()
                        else:
                            st.error(f"Error ({resp.status_code}): {resp.json().get('detail', resp.text)}")
                    except Exception as exc:
                        st.error(f"No se pudo conectar al backend: {exc}")

        res = st.session_state.get("last_triage")
        if res:
            urg = res["urgencia"]
            if urg == "ROJO":
                st.error(f"🚨 PRIORIDAD ROJA — Atención Inmediata | {res['especialidad']}")
            elif urg == "AMARILLO":
                st.warning(f"⚠️ PRIORIDAD AMARILLA — Urgencia Moderada | {res['especialidad']}")
            else:
                st.success(f"✅ PRIORIDAD VERDE — Atención Estándar | {res['especialidad']}")

            m1, m2, m3 = st.columns(3)
            m1.metric("Ficha #", res["id"])
            m2.metric("Latencia Groq", f"{res['latencia_ms']} ms")
            m3.metric("Modelo", res["modelo_usado"].split("/")[-1])

            st.markdown("**Resumen Clínico (IA):**")
            st.write(res["resumen_clinico"])
            st.markdown("**Influencia de Signos IoT:**")
            st.write(res["justificacion_signos"])

            st.markdown("**Recomendaciones Preventivas:**")
            for rec in res["recomendaciones"]:
                st.markdown(f"- {rec}")

            st.markdown("**Acciones RPA Ejecutadas Automáticamente:**")
            for act in res.get("rpa_actions", []):
                st.markdown(f"- ⚙️ {act}")

            try:
                pdf_bytes = httpx.get(
                    f"{BACKEND_URL}/api/reports/{res['id']}", timeout=10.0
                ).content
                st.download_button(
                    label="📄 Descargar Ficha Clínica en PDF",
                    data=pdf_bytes,
                    file_name=res["pdf_filename"],
                    mime="application/pdf",
                    use_container_width=True,
                )
            except Exception:
                st.info("PDF guardado en el servidor.")
        else:
            st.info("Completa el formulario de la izquierda para ver la clasificación IA y el reporte PDF automático.")

# ================= TAB 2: IOT EN TIEMPO REAL =================
with tab_iot:
    st.subheader("Telemetría de Signos Vitales (Actualización cada 3s)")

    b_col1, b_col2 = st.columns([1, 3])
    if b_col1.button("⚡ Simular Pico Crítico IoT (Demo)", use_container_width=True):
        httpx.post(f"{BACKEND_URL}/api/iot/spike", timeout=5.0)
        st.toast("Pico crítico simulado enviado al backend!", icon="🚨")

    @st.fragment(run_every=3)
    def render_iot_live():
        latest = fetch_json("/api/iot/latest")
        history = fetch_json("/api/iot/history?limit=25", [])
        if not latest:
            st.warning("Esperando lecturas del simulador IoT...")
            return

        if latest.get("is_critical"):
            st.error(
                f"🚨 ALERTA TEMPRANA IoT ({latest['created_at']}): "
                f"Signos fuera de rango seguro -> Temp {latest['temperature']} °C | "
                f"FC {latest['heart_rate']} lpm | SpO2 {latest['spo2']}%"
            )

        k1, k2, k3, k4 = st.columns(4)
        k1.metric("🌡️ Temperatura", f"{latest['temperature']:.1f} °C")
        k2.metric("❤️ Ritmo Cardíaco", f"{latest['heart_rate']} lpm")
        k3.metric("🫁 Saturación SpO2", f"{latest['spo2']} %")
        k4.metric("📟 Dispositivo", latest["device_id"])

        if history:
            df = pd.DataFrame(history)
            df["hora"] = df["created_at"].str.slice(11, 19)
            chart_df = df.set_index("hora")[["temperature", "heart_rate", "spo2"]]
            st.line_chart(chart_df, height=280)

    render_iot_live()

# ================= TAB 3: AUDITORIA RPA Y PROMPTS =================
with tab_rpa:
    st.subheader("Historial de Triajes y Bitácora RPA")
    records = fetch_json("/api/records", [])
    if records:
        df_rec = pd.DataFrame(records)[
            ["id", "created_at", "patient_name", "age", "urgencia", "especialidad", "latencia_ms", "pdf_filename"]
        ]
        st.dataframe(df_rec, use_container_width=True, hide_index=True)
    else:
        st.info("Aún no hay atenciones registradas.")

    st.markdown("**Bitácora de Sincronización RPA (`rpa_audit_log.csv`):**")
    logs = fetch_json("/api/rpa/logs", [])
    if logs:
        st.dataframe(pd.DataFrame(logs), use_container_width=True, hide_index=True)
    else:
        st.caption("La bitácora se llenará automáticamente al registrar el primer triaje.")

    with st.expander("🧠 Ver Prompt Engineering utilizado (System Prompt + JSON Estricto)"):
        st.code(
            'response_format={"type": "json_object"} -> Rol clínico + Reglas por signos IoT + Few-Shot JSON',
            language="python",
        )
