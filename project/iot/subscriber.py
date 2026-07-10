import csv
import json
import os
from datetime import datetime

import paho.mqtt.client as mqtt
import requests

from health_ml_model import predict_health_status, train_model


MQTT_BROKER = os.getenv("MQTT_BROKER", "localhost")
MQTT_PORT = int(os.getenv("MQTT_PORT", "1883"))
MQTT_TOPIC = os.getenv("MQTT_TOPIC", "healthcare/#")
MQTT_CLIENT_ID = os.getenv("MQTT_CLIENT_ID", "python-ml-blockchain-subscriber")

CSV_FILE = "patient_data.csv"
BLOCKCHAIN_URL = os.getenv("BLOCKCHAIN_URL", "http://localhost:5000/health/add")


def on_connect(client, userdata, flags, rc):
    if rc == 0:
        print(f"Connected to EMQX MQTT broker at {MQTT_BROKER}:{MQTT_PORT}")
        client.subscribe(MQTT_TOPIC)
        print(f"Subscribed to topic: {MQTT_TOPIC}")
    else:
        print(f"MQTT connection failed with code: {rc}")


def on_message(client, userdata, msg):
    try:
        data = json.loads(msg.payload.decode())
    except json.JSONDecodeError:
        print("Invalid JSON received:", msg.payload.decode(errors="ignore"))
        return

    if data.get("heart_rate") is None or data.get("spo2") is None:
        print("Skipped incomplete sensor reading:", data)
        return

    data["received_time"] = datetime.now().isoformat()

    # ---- Save ALL data to CSV ----
    with open(CSV_FILE, "a", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=data.keys())
        if f.tell() == 0:
            writer.writeheader()
        writer.writerow(data)

    print("Saved MQTT sensor data:", data)

    # ---- ML Anomaly Detection ----
    ml_result = predict_health_status(data)

    if ml_result["anomaly_detected"]:
        print(
            "Anomaly detected:",
            ml_result["alerts"],
            "| confidence:",
            ml_result["confidence"],
            "| suggestions:",
            ml_result["suggestions"],
        )

        blockchain_payload = {
            "patient_id": data["patient_id"],
            "heart_rate": data["heart_rate"],
            "bp": data["blood_pressure"],
            "spo2": data["spo2"],
            "temperature": data["temperature"],
            "ml_confidence": ml_result["confidence"],
            "alerts": ml_result["alerts"],
            "suggestions": ml_result["suggestions"],
        }

        try:
            r = requests.post(BLOCKCHAIN_URL, json=blockchain_payload, timeout=3)
            print("Anomaly sent to blockchain:", r.json())
        except Exception as e:
            print("Blockchain error:", e)
    else:
        print("No anomaly detected. Blockchain write skipped.")


# -------- MQTT CLIENT SETUP --------
model_metadata = train_model()
print(
    "Random Forest ML model ready "
    f"(accuracy: {model_metadata['accuracy'] * 100:.2f}%, "
    f"training rows: {model_metadata['training_rows']})"
)

client = mqtt.Client(client_id=MQTT_CLIENT_ID)
client.on_connect = on_connect
client.on_message = on_message

print(f"Blockchain anomaly endpoint: {BLOCKCHAIN_URL}")
client.connect(MQTT_BROKER, MQTT_PORT, 60)
client.loop_forever()
