import json
import csv
from datetime import datetime
import paho.mqtt.client as mqtt
import requests


MQTT_BROKER = "localhost"
MQTT_PORT = 1883
MQTT_TOPIC = "healthcare/#"

CSV_FILE = "patient_data.csv"
BLOCKCHAIN_URL = "http://localhost:5001/health/add"



def detect_anomaly(data):
    alerts = []

    heart_rate = int(data["heart_rate"])
    temperature = float(data["temperature"])
    spo2 = int(data["spo2"])

    if heart_rate > 100 or heart_rate < 50:
        alerts.append("Abnormal Heart Rate")

    if temperature > 38.0:
        alerts.append("Fever")

    if spo2 < 92:
        alerts.append("Low Oxygen Level")

    return alerts


def on_connect(client, userdata, flags, rc):
    print("Connected to broker")
    client.subscribe(MQTT_TOPIC)


def on_message(client, userdata, msg):
    data = json.loads(msg.payload.decode())
    data["received_time"] = datetime.now().isoformat()

    # ---- Save ALL data to CSV ----
    with open(CSV_FILE, "a", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=data.keys())
        if f.tell() == 0:
            writer.writeheader()
        writer.writerow(data)

    print("Saved:", data)

    # ---- ML Anomaly Detection ----
    alerts = detect_anomaly(data)

    if alerts:
        print("⚠ Anomaly detected:", alerts)

        blockchain_payload = {
            "patient_id": data["patient_id"],
            "heart_rate": data["heart_rate"],
            "bp": data["blood_pressure"],
            "spo2": data["spo2"],
            "temperature": data["temperature"]
        }

        try:
            r = requests.post(BLOCKCHAIN_URL, json=blockchain_payload, timeout=3)
            print("Sent to blockchain:", r.json())
        except Exception as e:
            print("Blockchain error:", e)


# -------- MQTT CLIENT SETUP --------
client = mqtt.Client()
client.on_connect = on_connect
client.on_message = on_message

client.connect(MQTT_BROKER, MQTT_PORT, 60)
client.loop_forever()

