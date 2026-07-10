import csv
import json
import os
import random
from typing import Dict, List, Tuple

try:
    import joblib
    from sklearn.ensemble import RandomForestClassifier
    from sklearn.metrics import accuracy_score
    from sklearn.model_selection import train_test_split
except ImportError as exc:
    raise ImportError(
        "The ML module requires scikit-learn and joblib. "
        "Install them with: pip install scikit-learn joblib"
    ) from exc


BASE_DIR = os.path.dirname(os.path.abspath(__file__))
MODEL_PATH = os.path.join(BASE_DIR, "health_anomaly_rf.joblib")
METADATA_PATH = os.path.join(BASE_DIR, "health_anomaly_rf_metadata.json")
TRAINING_CSV = os.path.join(BASE_DIR, "patient_data.csv")

FEATURE_NAMES = [
    "heart_rate",
    "temperature",
    "spo2",
    "systolic_bp",
    "diastolic_bp",
]


def parse_blood_pressure(value) -> Tuple[float, float]:
    if value is None:
        return 120.0, 80.0

    if isinstance(value, (int, float)):
        return float(value), 80.0

    text = str(value).strip()
    if "/" not in text:
        return 120.0, 80.0

    systolic, diastolic = text.split("/", 1)
    return float(systolic), float(diastolic)


def extract_features(row: Dict) -> List[float]:
    bp_value = row.get("blood_pressure", row.get("bp", "120/80"))
    systolic_bp, diastolic_bp = parse_blood_pressure(bp_value)

    return [
        float(row.get("heart_rate", 0)),
        float(row.get("temperature", 0)),
        float(row.get("spo2", 0)),
        systolic_bp,
        diastolic_bp,
    ]


def explain_vitals(features: List[float]) -> Tuple[List[str], List[str]]:
    heart_rate, temperature, spo2, systolic_bp, diastolic_bp = features
    alerts = []
    suggestions = []

    if heart_rate < 60:
        alerts.append("Low Heart Rate")
        suggestions.append("Rest and retake the pulse reading; seek medical help if dizziness or fainting is present.")
    elif heart_rate > 100:
        alerts.append("High Heart Rate")
        suggestions.append("Ask the patient to sit calmly and recheck heart rate after a few minutes.")

    if temperature < 35.5:
        alerts.append("Low Body Temperature")
        suggestions.append("Keep the patient warm and repeat the temperature reading.")
    elif temperature > 38.0:
        alerts.append("Fever")
        suggestions.append("Encourage fluids, monitor temperature, and consult a clinician if fever persists.")

    if spo2 < 92:
        alerts.append("Low Oxygen Level")
        suggestions.append("Check sensor placement, repeat SpO2, and get urgent help if breathing difficulty is present.")
    elif spo2 < 95:
        alerts.append("Borderline Oxygen Level")
        suggestions.append("Recheck SpO2 after ensuring the finger is still and the sensor has good contact.")

    if systolic_bp < 90 or diastolic_bp < 60:
        alerts.append("Low Blood Pressure")
        suggestions.append("Have the patient sit or lie down and monitor for weakness or fainting.")
    elif systolic_bp > 140 or diastolic_bp > 90:
        alerts.append("High Blood Pressure")
        suggestions.append("Repeat BP after rest and consider medical advice if readings remain high.")

    return alerts, suggestions


def clinical_label(features: List[float]) -> int:
    alerts, _ = explain_vitals(features)
    return int(bool(alerts))


def generate_synthetic_training_rows(total_rows: int = 3000) -> Tuple[List[List[float]], List[int]]:
    random.seed(42)
    features = []
    labels = []

    for _ in range(total_rows):
        if random.random() < 0.65:
            row = [
                random.gauss(78, 9),
                random.gauss(36.8, 0.35),
                random.gauss(97, 1.3),
                random.gauss(120, 10),
                random.gauss(78, 7),
            ]
        else:
            anomaly_type = random.choice(["hr_low", "hr_high", "fever", "spo2", "bp_low", "bp_high", "mixed"])
            row = [
                random.gauss(78, 12),
                random.gauss(36.8, 0.5),
                random.gauss(97, 2),
                random.gauss(120, 14),
                random.gauss(78, 9),
            ]

            if anomaly_type == "hr_low":
                row[0] = random.gauss(48, 7)
            elif anomaly_type == "hr_high":
                row[0] = random.gauss(116, 12)
            elif anomaly_type == "fever":
                row[1] = random.gauss(38.8, 0.45)
            elif anomaly_type == "spo2":
                row[2] = random.gauss(89, 3)
            elif anomaly_type == "bp_low":
                row[3] = random.gauss(84, 7)
                row[4] = random.gauss(55, 5)
            elif anomaly_type == "bp_high":
                row[3] = random.gauss(153, 10)
                row[4] = random.gauss(96, 6)
            else:
                row[0] = random.choice([random.gauss(50, 6), random.gauss(114, 10)])
                row[1] = random.gauss(38.5, 0.5)
                row[2] = random.gauss(90, 3)

        row[0] = max(35, min(160, row[0]))
        row[1] = max(34, min(41.5, row[1]))
        row[2] = max(75, min(100, row[2]))
        row[3] = max(70, min(190, row[3]))
        row[4] = max(45, min(120, row[4]))

        row = [round(value, 2) for value in row]
        features.append(row)
        labels.append(clinical_label(row))

    return features, labels


def load_project_training_rows() -> Tuple[List[List[float]], List[int]]:
    if not os.path.exists(TRAINING_CSV):
        return [], []

    features = []
    labels = []
    with open(TRAINING_CSV, "r", newline="") as csv_file:
        reader = csv.DictReader(csv_file)
        for row in reader:
            try:
                feature_row = extract_features(row)
            except (TypeError, ValueError):
                continue
            features.append(feature_row)
            labels.append(clinical_label(feature_row))

    return features, labels


def train_model(force: bool = False) -> Dict:
    if os.path.exists(MODEL_PATH) and os.path.exists(METADATA_PATH) and not force:
        with open(METADATA_PATH, "r") as metadata_file:
            return json.load(metadata_file)

    synthetic_x, synthetic_y = generate_synthetic_training_rows()
    project_x, project_y = load_project_training_rows()

    x = synthetic_x + project_x
    y = synthetic_y + project_y

    x_train, x_test, y_train, y_test = train_test_split(
        x,
        y,
        test_size=0.2,
        random_state=42,
        stratify=y,
    )

    model = RandomForestClassifier(
        n_estimators=250,
        max_depth=12,
        min_samples_leaf=2,
        class_weight="balanced",
        random_state=42,
    )
    model.fit(x_train, y_train)

    predictions = model.predict(x_test)
    accuracy = accuracy_score(y_test, predictions)

    metadata = {
        "model": "RandomForestClassifier",
        "features": FEATURE_NAMES,
        "accuracy": round(float(accuracy), 4),
        "training_rows": len(x),
        "project_csv_rows": len(project_x),
    }

    joblib.dump(model, MODEL_PATH)
    with open(METADATA_PATH, "w") as metadata_file:
        json.dump(metadata, metadata_file, indent=2)

    return metadata


def load_model():
    if not os.path.exists(MODEL_PATH):
        train_model()
    return joblib.load(MODEL_PATH)


def predict_health_status(data: Dict) -> Dict:
    model = load_model()
    metadata = train_model()
    features = extract_features(data)

    anomaly_prediction = int(model.predict([features])[0])
    anomaly_probability = float(model.predict_proba([features])[0][1])
    alerts, suggestions = explain_vitals(features)

    if anomaly_probability >= 0.45:
        anomaly_prediction = 1

    if anomaly_prediction and not alerts:
        alerts.append("Unusual Vital Pattern")
        suggestions.append("Repeat the measurement and monitor the patient because the combined readings look unusual.")

    if not anomaly_prediction:
        suggestions = ["Vitals look stable. Continue routine monitoring."]

    return {
        "anomaly_detected": bool(anomaly_prediction),
        "confidence": round(anomaly_probability, 3),
        "alerts": alerts,
        "suggestions": suggestions,
        "features": dict(zip(FEATURE_NAMES, features)),
        "model_accuracy": metadata.get("accuracy"),
    }


if __name__ == "__main__":
    result = train_model(force=True)
    print("Random Forest model trained successfully.")
    print(json.dumps(result, indent=2))
