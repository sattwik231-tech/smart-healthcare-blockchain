# Smart Healthcare IoT + EMQX + ML + Blockchain Run Guide

## 1. Start EMQX

From this folder:

```powershell
docker compose -f emqx-docker-compose.yml up -d
```

EMQX dashboard:

```text
http://localhost:18083
username: admin
password: public
```

MQTT broker:

```text
localhost:1883
```

## 2. Start Blockchain

Open a second terminal:

```powershell
cd F:\Final_year_project\smart-healthcare-blockchain\simple-blockchain
python app.py
```

Blockchain API:

```text
http://localhost:5000
```

View chain:

```text
http://localhost:5000/chain
```

## 3. Start ML Subscriber

Open a third terminal:

```powershell
cd F:\Final_year_project\smart-healthcare-blockchain\project\iot
python subscriber.py
```

The subscriber listens to:

```text
healthcare/#
```

When an anomaly is detected, the subscriber posts it to:

```text
http://localhost:5000/health/add
```

The blockchain endpoint mines the anomaly immediately into a new block.

## 4. Upload ESP32 Sketch

Open this Arduino sketch:

```text
F:\Final_year_project\smart-healthcare-blockchain\project\iot\esp32_health_monitor\esp32_health_monitor.ino
```

Before uploading, update:

```cpp
const char *WIFI_SSID = "YOUR_WIFI_NAME";
const char *WIFI_PASSWORD = "YOUR_WIFI_PASSWORD";
const char *MQTT_BROKER = "192.168.1.10";
```

Important: `MQTT_BROKER` must be your PC/laptop IPv4 address on the same WiFi network as the ESP32. Do not use `localhost` in the ESP32 code.

The ESP32 publishes to:

```text
healthcare/patient/P101/vitals
```

## 5. Check EMQX Device Monitoring

In EMQX dashboard:

```text
Monitoring -> Clients
```

You should see:

```text
esp32-health-monitor-p101
python-ml-blockchain-subscriber
```

## Data Flow

```text
ESP32 + MAX30102 + OLED
        -> EMQX MQTT Broker
        -> Python Subscriber
        -> Random Forest ML Anomaly Detection
        -> Blockchain Storage for Anomalies
```
