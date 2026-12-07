import os
import random
import time
import httpx

BACKEND_URL = os.getenv("BACKEND_URL", "http://backend:8000")
INTERVAL_SEC = float(os.getenv("IOT_INTERVAL_SEC", "3.0"))


def generate_vitals(temp: float, hr: int, spo2: int):
    # Pequeña variación realista; 8% de probabilidad de episodio febril leve
    if random.random() < 0.08:
        return round(random.uniform(38.1, 39.0), 1), random.randint(105, 122), random.randint(91, 94)

    new_temp = round(min(37.6, max(36.2, temp + random.uniform(-0.15, 0.15))), 1)
    new_hr = min(98, max(62, hr + random.randint(-4, 4)))
    new_spo2 = min(100, max(95, spo2 + random.randint(-1, 1)))
    return new_temp, new_hr, new_spo2


def main():
    temp, hr, spo2 = 36.7, 76, 98
    print(f"[IoT Simulator] Iniciando envío de telemetría hacia {BACKEND_URL}...")

    while True:
        temp, hr, spo2 = generate_vitals(temp, hr, spo2)
        payload = {
            "device_id": "esp32-oximetro-01",
            "temperature": temp,
            "heart_rate": hr,
            "spo2": spo2,
        }
        try:
            resp = httpx.post(f"{BACKEND_URL}/api/iot/ingest", json=payload, timeout=4.0)
            print(f"[IoT] Enviado {payload} -> HTTP {resp.status_code}")
        except Exception as exc:
            print(f"[IoT] Esperando backend... ({exc})")
        time.sleep(INTERVAL_SEC)


if __name__ == "__main__":
    main()
