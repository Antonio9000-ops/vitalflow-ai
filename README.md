# VitalFlow AI

Solución automatizada de pre-triaje clínico que integra:
1. **IA Generativa + Prompt Engineering** (Groq API compatible con OpenAI SDK, salida JSON estructurada)
2. **Telemetría IoT en tiempo real** (Simulador de signos vitales)
3. **Automatización RPA** (Generación automática de ficha PDF, bitácora CSV HIS, alertas Email/Telegram)
4. **Contenedores + CI/CD** (Docker Compose + GitHub Actions)

## Ejecución rápida

    cp .env.example .env
    # Edita .env con tu GROQ_API_KEY
    docker compose up --build

- Interfaz Streamlit: http://localhost:8501
- Documentación API FastAPI: http://localhost:8000/docs
