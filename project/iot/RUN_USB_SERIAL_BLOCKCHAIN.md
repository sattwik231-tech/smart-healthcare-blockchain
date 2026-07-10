# USB Serial IoT + ML + Blockchain Run Guide

Use this mode when Docker/EMQX is not installed.

## Data Flow

```text
ESP32 Sensors
  -> USB Serial COM Port
  -> Python serial_iot_subscriber.py
  -> Random Forest ML Anomaly Detection
  -> Blockchain Storage for Anomalies
```

## 1. Upload ESP32 Sketch

Open:

```text
F:\Final_year_project\smart-healthcare-blockchain\project\iot\esp32_health_monitor\esp32_health_monitor.ino
```

The sketch is currently set to USB mode:

```cpp
#define USE_WIFI_MQTT 0
```

Upload it to the ESP32. Keep baud rate at:

```text
115200
```

## 2. Close Arduino Serial Monitor

After checking readings, close the Arduino Serial Monitor.

Only one program can use the COM port at a time. If Serial Monitor is open, Python cannot read the ESP32.

## 3. Start Blockchain

Open PowerShell:

```powershell
cd F:\Final_year_project\smart-healthcare-blockchain\simple-blockchain
python app.py
```

Blockchain runs at:

```text
http://localhost:5000
```

View chain:

```text
http://localhost:5000/chain
```

## 4. Install Python Dependencies

Open another PowerShell:

```powershell
cd F:\Final_year_project\smart-healthcare-blockchain\project\iot
pip install -r requirements.txt
```

## 5. Find ESP32 COM Port

In Arduino IDE, check:

```text
Tools -> Port
```

Example:

```text
COM3
```

## 6. Start USB Serial Subscriber

Run:

```powershell
cd F:\Final_year_project\smart-healthcare-blockchain\project\iot
python serial_iot_subscriber.py --port COM3
```

Change `COM3` if your ESP32 is on another port.

## 7. Test

Place your finger on MAX30102.

Python will:

```text
1. Read JSON vitals from ESP32 USB serial
2. Save readings to patient_data.csv
3. Run Random Forest ML anomaly detection
4. Store only anomalies in blockchain
```

If an anomaly is detected, the terminal will show:

```text
Anomaly stored in blockchain
```

Then open:

```text
http://localhost:5000/chain
```
