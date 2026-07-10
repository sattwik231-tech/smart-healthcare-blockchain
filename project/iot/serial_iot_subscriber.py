import argparse
import csv
import json
import os
from datetime import datetime

import requests
import serial

from health_ml_model import predict_health_status, train_model


CSV_FILE = "patient_data.csv"
BLOCKCHAIN_URL = os.getenv("BLOCKCHAIN_URL", "http://localhost:5000/health/add")


def extract_json_from_serial_line(line):
    if "JSON" not in line or "{" not in line:
        return None

    json_text = line[line.find("{") :].strip()
    try:
        return json.loads(json_text)
    except json.JSONDecodeError:
        return None


def append_to_csv(data):
    file_exists = os.path.exists(CSV_FILE)
    fieldnames = list(data.keys())

    with open(CSV_FILE, "a", newline="") as csv_file:
        writer = csv.DictWriter(csv_file, fieldnames=fieldnames)
        if not file_exists or csv_file.tell() == 0:
            writer.writeheader()
        writer.writerow(data)


def send_anomaly_to_blockchain(data, ml_result):
    payload = {
        "patient_id": data["patient_id"],
        "heart_rate": data["heart_rate"],
        "spo2": data["spo2"],
        "bp": data["blood_pressure"],
        "temperature": data["temperature"],
        "ml_confidence": ml_result["confidence"],
        "alerts": ml_result["alerts"],
        "suggestions": ml_result["suggestions"],
    }

    response = requests.post(BLOCKCHAIN_URL, json=payload, timeout=5)
    response.raise_for_status()
    return response.json()


def process_sensor_data(data):
    if data.get("heart_rate") is None or data.get("spo2") is None:
        print("Skipped incomplete reading:", data)
        return

    data["received_time"] = datetime.now().isoformat()
    append_to_csv(data)

    ml_result = predict_health_status(data)
    print("\nReceived:", data)
    print(
        "ML:",
        "ANOMALY" if ml_result["anomaly_detected"] else "NORMAL",
        "| confidence:",
        ml_result["confidence"],
        "| alerts:",
        ml_result["alerts"] or ["None"],
    )

    if not ml_result["anomaly_detected"]:
        print("Blockchain write skipped: no anomaly detected.")
        return

    try:
        blockchain_result = send_anomaly_to_blockchain(data, ml_result)
        print("Anomaly stored in blockchain:", blockchain_result)
    except Exception as exc:
        print("Blockchain error:", exc)


def main():
    parser = argparse.ArgumentParser(description="Read ESP32 USB serial vitals, run ML, and store anomalies in blockchain.")
    parser.add_argument("--port", default="COM3", help="ESP32 serial port, for example COM3 or COM5.")
    parser.add_argument("--baud", default=115200, type=int, help="Serial baud rate.")
    args = parser.parse_args()

    metadata = train_model()
    print(
        "Random Forest ML model ready "
        f"(accuracy: {metadata['accuracy'] * 100:.2f}%, training rows: {metadata['training_rows']})"
    )
    print(f"Reading ESP32 serial data from {args.port} at {args.baud} baud.")
    print(f"Blockchain anomaly endpoint: {BLOCKCHAIN_URL}")
    print("Close Arduino Serial Monitor before running this script, otherwise the COM port may be busy.\n")

    with serial.Serial(args.port, args.baud, timeout=2) as ser:
        while True:
            raw_line = ser.readline().decode("utf-8", errors="ignore").strip()
            if not raw_line:
                continue

            data = extract_json_from_serial_line(raw_line)
            if data is not None:
                process_sensor_data(data)


if __name__ == "__main__":
    main()
