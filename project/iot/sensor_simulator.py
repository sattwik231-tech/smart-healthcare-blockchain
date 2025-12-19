import time
import json
import random
import paho.mqtt.client as mqtt

# MQTT broker details
BROKER = "127.0.0.1"
PORT = 1883
TOPIC = "healthcare/patient/P101/vitals"

# Create MQTT client
client = mqtt.Client()
client.connect(BROKER, PORT, 60)

print("IoT Sensor Simulator Started...")

while True:
    data = {
        "patient_id": "P101",
        "heart_rate": random.randint(60, 110),
        "temperature": round(random.uniform(36.0, 38.5), 1),
        "spo2": random.randint(94, 100),
        "blood_pressure": f"{random.randint(110,140)}/{random.randint(70,90)}",
        "timestamp": time.time()
    }

    client.publish(TOPIC, json.dumps(data))
    print("Published:", data)

    time.sleep(5)
