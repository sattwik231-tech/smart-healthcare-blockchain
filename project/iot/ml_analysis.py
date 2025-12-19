import csv

INPUT_FILE = "patient_data.csv"
OUTPUT_FILE = "patient_data_with_anomaly.csv"

print("Analyzing patient health data...\n")

with open(INPUT_FILE, "r") as infile, open(OUTPUT_FILE, "w", newline="") as outfile:
    reader = csv.DictReader(infile)

    # Add new fields
    fieldnames = reader.fieldnames + ["anomaly_detected", "alerts"]
    writer = csv.DictWriter(outfile, fieldnames=fieldnames)
    writer.writeheader()

    for row in reader:
        alerts = []

        heart_rate = int(row["heart_rate"])
        temperature = float(row["temperature"])
        spo2 = int(row["spo2"])

        if heart_rate > 100 or heart_rate < 60:
            alerts.append("Abnormal Heart Rate")

        if temperature > 38.0:
            alerts.append("Fever")

        if spo2 < 92:
            alerts.append("Low Oxygen Level")

        # Add anomaly flag
        anomaly_detected = True if alerts else False

        row["anomaly_detected"] = anomaly_detected
        row["alerts"] = ", ".join(alerts) if alerts else "None"

        # Print alert for monitoring
        if anomaly_detected:
            print("⚠ ALERT:", alerts, "| Data:", row)

        writer.writerow(row)

