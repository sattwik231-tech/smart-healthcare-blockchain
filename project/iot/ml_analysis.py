import csv

from health_ml_model import predict_health_status, train_model


INPUT_FILE = "patient_data.csv"
OUTPUT_FILE = "patient_data_with_anomaly.csv"


metadata = train_model(force=True)
print("Analyzing patient health data with Random Forest...\n")
print(f"Model accuracy: {metadata['accuracy'] * 100:.2f}%")

with open(INPUT_FILE, "r") as infile, open(OUTPUT_FILE, "w", newline="") as outfile:
    reader = csv.DictReader(infile)

    fieldnames = reader.fieldnames + [
        "anomaly_detected",
        "ml_confidence",
        "alerts",
        "suggestions",
    ]
    writer = csv.DictWriter(outfile, fieldnames=fieldnames)
    writer.writeheader()

    for row in reader:
        result = predict_health_status(row)

        row["anomaly_detected"] = result["anomaly_detected"]
        row["ml_confidence"] = result["confidence"]
        row["alerts"] = ", ".join(result["alerts"]) if result["alerts"] else "None"
        row["suggestions"] = " | ".join(result["suggestions"])

        if result["anomaly_detected"]:
            print("ALERT:", row["alerts"], "| Confidence:", result["confidence"], "| Data:", row)

        writer.writerow(row)
