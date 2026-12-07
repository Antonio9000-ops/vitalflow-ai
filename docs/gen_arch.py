import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch

fig, ax = plt.subplots(figsize=(12, 6.4), dpi=200)
ax.set_xlim(0, 12)
ax.set_ylim(0, 6.4)
ax.axis("off")
fig.patch.set_facecolor("#FFFFFF")

ax.text(6.0, 6.05, "Arquitectura de Solución - VitalFlow AI", ha="center", va="center",
        fontsize=15, fontweight="bold", color="#1B365D", family="sans-serif")
ax.text(6.0, 5.72, "Flujo articulado: IoT Simulado + IA Generativa (Groq) + RPA + Contenedores Docker & CI/CD",
        ha="center", va="center", fontsize=9.5, color="#4A5568", family="sans-serif")

docker_box = FancyBboxPatch((0.25, 0.55), 7.65, 4.85, boxstyle="round,pad=0.1,rounding_size=0.18",
                            linewidth=1.6, linestyle="--", edgecolor="#0066CC", facecolor="#F4F8FD")
ax.add_patch(docker_box)
ax.text(4.08, 5.2, "Entorno Contenedorizado: Docker Compose (Red Interna)", ha="center", va="center",
        fontsize=9.5, fontweight="bold", color="#0052A3")


def draw_box(x, y, w, h, title, subtitle, bg, edge, title_color="#FFFFFF", sub_color="#EDF2F7"):
    box = FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0.06,rounding_size=0.14",
                         linewidth=1.5, edgecolor=edge, facecolor=bg)
    ax.add_patch(box)
    ax.text(x + w / 2, y + h * 0.68, title, ha="center", va="center",
            fontsize=10.5, fontweight="bold", color=title_color)
    ax.text(x + w / 2, y + h * 0.30, subtitle, ha="center", va="center",
            fontsize=8.3, color=sub_color, linespacing=1.35)


draw_box(0.55, 3.35, 2.75, 1.45, "Frontend Web\n(Streamlit :8501)",
         "Portal Paciente & Médico\nGráfico IoT en vivo (3s)\nDescarga de Ficha PDF",
         "#1E4E79", "#133452")

draw_box(0.55, 0.90, 2.75, 1.45, "Simulador IoT\n(iot-simulator)",
         "Telemetría ESP32 simulada\nTemp, FC, SpO2 cada 3s\nBotón de Pico Crítico",
         "#2C7A7B", "#1D5354")

draw_box(4.55, 3.35, 3.00, 1.45, "Backend API\n(FastAPI :8000)",
         "Orquestador REST\nPrompt Engineering + JSON\nValidación de Signos Vitales",
         "#1B365D", "#0F223D")

draw_box(4.55, 0.90, 3.00, 1.45, "Módulo RPA & Datos\n(rpa_service + SQLite)",
         "Generación Ficha PDF (fpdf2)\nBitácora CSV (HIS)\nAlertas Email SMTP / Telegram",
         "#2B6CB0", "#1E4E8C")

draw_box(8.55, 3.35, 3.10, 1.45, "Groq Cloud API\n(OpenAI SDK)",
         "Modelo: openai/gpt-oss-120b\nRespuesta JSON Estricta\nLatencia ultrabaja (~ms)",
         "#744210", "#522E0A", "#FFFFFF", "#FEEBC8")

draw_box(8.55, 0.90, 3.10, 1.45, "CI/CD & Calidad\n(GitHub Actions)",
         "Tests automáticos (Pytest)\nBuild Docker Compose\nControl de Versiones Git",
         "#276749", "#1B4A34", "#FFFFFF", "#C6F6D5")


def arrow(x1, y1, x2, y2, label="", lx=0, ly=0, both=False):
    style = "<->" if both else "->"
    ax.annotate("", xy=(x2, y2), xytext=(x1, y1),
                arrowprops=dict(arrowstyle=style, color="#2D3748", lw=1.7, shrinkA=2, shrinkB=2))
    if label:
        ax.text(lx, ly, label, ha="center", va="center", fontsize=7.8, fontweight="bold",
                color="#2D3748", bbox=dict(boxstyle="round,pad=0.2", fc="white", ec="#CBD5E0", lw=0.7))


arrow(3.35, 4.08, 4.50, 4.08, "HTTP REST", 3.92, 4.30, both=True)
arrow(3.35, 1.80, 4.50, 3.55, "POST /iot/ingest", 3.65, 2.75)
arrow(6.05, 3.30, 6.05, 2.40, "Dispara RPA", 6.68, 2.85)
arrow(7.60, 4.08, 8.50, 4.08, "HTTPS JSON", 8.05, 4.32, both=True)
arrow(7.95, 1.62, 8.50, 1.62, "Push", 8.22, 1.85)

plt.tight_layout(pad=0.3)
plt.savefig("docs/arquitectura.png", dpi=200)
print("✅ Diagrama generado en docs/arquitectura.png")
