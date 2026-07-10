/*
  Smart Healthcare IoT Monitor - ESP32

  Hardware used:
  - ESP32 Development Board, 30 pin
  - 0.96 inch I2C OLED display, 128x64, blue
  - MAX30102 pulse oximeter sensor
  - MLX90614 temperature sensor is currently faulty, so temperature is simulated

  Arduino IDE libraries required:
  - Adafruit GFX Library
  - Adafruit SSD1306
  - SparkFun MAX3010x Pulse and Proximity Sensor Library
  - PubSubClient is required only if USE_WIFI_MQTT is set to 1

  I2C wiring for ESP32:
  - SDA -> GPIO 21
  - SCL -> GPIO 22
  - VCC -> 3.3V
  - GND -> GND
*/

#define USE_WIFI_MQTT 0

#include <Wire.h>
#include <Adafruit_GFX.h>
#include <Adafruit_SSD1306.h>
#include "MAX30105.h"
#include "spo2_algorithm.h"

#if USE_WIFI_MQTT
#include <WiFi.h>
#include <PubSubClient.h>
#endif

#define SCREEN_WIDTH 128
#define SCREEN_HEIGHT 64
#define OLED_RESET -1
#define OLED_ADDRESS 0x3C

#define I2C_SDA 21
#define I2C_SCL 22

Adafruit_SSD1306 display(SCREEN_WIDTH, SCREEN_HEIGHT, &Wire, OLED_RESET);
MAX30105 particleSensor;

#if USE_WIFI_MQTT
WiFiClient espClient;
PubSubClient mqttClient(espClient);
#endif

const char *PATIENT_ID = "P101";

#if USE_WIFI_MQTT
// Update these values before uploading.
const char *WIFI_SSID = "YOUR_WIFI_NAME";
const char *WIFI_PASSWORD = "YOUR_WIFI_PASSWORD";

// Use your PC/laptop IPv4 address where EMQX is running. Do not use localhost on ESP32.
const char *MQTT_BROKER = "192.168.1.10";
const int MQTT_PORT = 1883;
const char *MQTT_CLIENT_ID = "esp32-health-monitor-p101";
const char *MQTT_TOPIC = "healthcare/patient/P101/vitals";
#endif

uint32_t irBuffer[100];
uint32_t redBuffer[100];

int32_t spo2Value = 0;
int8_t validSpO2 = 0;
int32_t heartRateValue = 0;
int8_t validHeartRate = 0;

const int MIN_REALISTIC_HR = 45;
const int MAX_REALISTIC_HR = 140;
const int MIN_REALISTIC_SPO2 = 80;
const int MAX_REALISTIC_SPO2 = 100;

bool trustedHeartRate = false;
bool trustedSpO2 = false;
bool displayHeartRateTrusted = false;
bool displaySpO2Trusted = false;
int stableHeartRate = 0;
int stableSpO2 = 0;
int invalidReadingCount = 0;

const int HOLD_LAST_VALID_READINGS = 5;

float simulatedTemperature = 36.8;
int systolicBP = 120;
int diastolicBP = 80;

unsigned long lastDisplayTime = 0;

#if USE_WIFI_MQTT
unsigned long lastMqttReconnectAttempt = 0;
#endif

const unsigned long DISPLAY_INTERVAL_MS = 1000;

#if USE_WIFI_MQTT
const unsigned long MQTT_RECONNECT_INTERVAL_MS = 5000;
#endif

int clampInt(int value, int minValue, int maxValue) {
  if (value < minValue) return minValue;
  if (value > maxValue) return maxValue;
  return value;
}

float clampFloat(float value, float minValue, float maxValue) {
  if (value < minValue) return minValue;
  if (value > maxValue) return maxValue;
  return value;
}

void showStartupMessage(const String &line1, const String &line2) {
  display.clearDisplay();
  display.setTextSize(1);
  display.setTextColor(SSD1306_WHITE);
  display.setCursor(0, 12);
  display.println(line1);
  display.setCursor(0, 30);
  display.println(line2);
  display.display();
}

void setupMax30102() {
  if (!particleSensor.begin(Wire, I2C_SPEED_FAST)) {
    showStartupMessage("MAX30102 not found", "Check wiring/I2C");
    Serial.println("ERROR: MAX30102 was not found. Check SDA, SCL, VCC, and GND.");
    while (true) {
      delay(1000);
    }
  }

  byte ledBrightness = 60;
  byte sampleAverage = 4;
  byte ledMode = 2;
  byte sampleRate = 100;
  int pulseWidth = 411;
  int adcRange = 4096;

  particleSensor.setup(ledBrightness, sampleAverage, ledMode, sampleRate, pulseWidth, adcRange);
  particleSensor.setPulseAmplitudeRed(0x3F);
  particleSensor.setPulseAmplitudeIR(0x3F);
  particleSensor.setPulseAmplitudeGreen(0);
}

#if USE_WIFI_MQTT
void connectWiFi() {
  WiFi.mode(WIFI_STA);
  WiFi.begin(WIFI_SSID, WIFI_PASSWORD);

  Serial.print("Connecting to WiFi");
  showStartupMessage("Connecting WiFi", WIFI_SSID);

  int attempts = 0;
  while (WiFi.status() != WL_CONNECTED && attempts < 40) {
    delay(500);
    Serial.print(".");
    attempts++;
  }

  Serial.println();
  if (WiFi.status() != WL_CONNECTED) {
    Serial.println("WiFi not connected. Sensor display will continue, MQTT will retry in loop.");
    showStartupMessage("WiFi not connected", "MQTT retry later");
    delay(1500);
    return;
  }

  Serial.print("WiFi connected. ESP32 IP: ");
  Serial.println(WiFi.localIP());
}

void setupMqtt() {
  mqttClient.setServer(MQTT_BROKER, MQTT_PORT);
}

void reconnectMqttIfNeeded() {
  if (WiFi.status() != WL_CONNECTED) {
    return;
  }

  if (mqttClient.connected()) {
    return;
  }

  if (millis() - lastMqttReconnectAttempt < MQTT_RECONNECT_INTERVAL_MS) {
    return;
  }

  lastMqttReconnectAttempt = millis();
  Serial.print("Connecting to EMQX MQTT broker at ");
  Serial.print(MQTT_BROKER);
  Serial.print(":");
  Serial.println(MQTT_PORT);

  if (mqttClient.connect(MQTT_CLIENT_ID)) {
    Serial.println("MQTT connected. Device visible in EMQX dashboard.");
    mqttClient.publish("healthcare/devices/status", "{\"device_id\":\"esp32-health-monitor-p101\",\"status\":\"online\"}", true);
  } else {
    Serial.print("MQTT connection failed. State: ");
    Serial.println(mqttClient.state());
  }
}

void publishVitalsToMqtt(int heartRate, int spo2, float temperature, int systolic, int diastolic, const String &status, const String &suggestion) {
  if (!mqttClient.connected()) {
    return;
  }

  if (!displayHeartRateTrusted || !displaySpO2Trusted) {
    Serial.println("MQTT publish skipped: HR/SpO2 reading is not trusted yet.");
    return;
  }

  char payload[320];
  snprintf(
    payload,
    sizeof(payload),
    "{\"patient_id\":\"%s\",\"device_id\":\"%s\",\"heart_rate\":%d,\"spo2\":%d,\"temperature\":%.1f,\"blood_pressure\":\"%d/%d\",\"status\":\"%s\",\"suggestion\":\"%s\",\"timestamp\":%lu}",
    PATIENT_ID,
    MQTT_CLIENT_ID,
    heartRate,
    spo2,
    temperature,
    systolic,
    diastolic,
    status.c_str(),
    suggestion.c_str(),
    millis()
  );

  bool published = mqttClient.publish(MQTT_TOPIC, payload);
  Serial.print("MQTT publish : ");
  Serial.println(published ? "success" : "failed");
}
#endif

void readMax30102Vitals() {
  for (byte i = 0; i < 100; i++) {
    while (!particleSensor.available()) {
      particleSensor.check();
    }

    redBuffer[i] = particleSensor.getRed();
    irBuffer[i] = particleSensor.getIR();
    particleSensor.nextSample();
  }

  maxim_heart_rate_and_oxygen_saturation(
    irBuffer,
    100,
    redBuffer,
    &spo2Value,
    &validSpO2,
    &heartRateValue,
    &validHeartRate
  );

  trustedHeartRate = validHeartRate && heartRateValue >= MIN_REALISTIC_HR && heartRateValue <= MAX_REALISTIC_HR;
  trustedSpO2 = validSpO2 && spo2Value >= MIN_REALISTIC_SPO2 && spo2Value <= MAX_REALISTIC_SPO2;

  if (trustedHeartRate) {
    if (stableHeartRate == 0) {
      stableHeartRate = heartRateValue;
    } else {
      stableHeartRate = (stableHeartRate * 2 + heartRateValue) / 3;
    }
  }

  if (trustedSpO2) {
    if (stableSpO2 == 0) {
      stableSpO2 = spo2Value;
    } else {
      stableSpO2 = (stableSpO2 * 2 + spo2Value) / 3;
    }
  }

  if (trustedHeartRate && trustedSpO2) {
    invalidReadingCount = 0;
  } else {
    invalidReadingCount++;
  }

  displayHeartRateTrusted = trustedHeartRate || (stableHeartRate > 0 && invalidReadingCount <= HOLD_LAST_VALID_READINGS);
  displaySpO2Trusted = trustedSpO2 || (stableSpO2 > 0 && invalidReadingCount <= HOLD_LAST_VALID_READINGS);
}

void simulateTemperatureAndBP() {
  float wave = sin(millis() / 15000.0);
  float randomNoise = random(-15, 16) / 100.0;
  simulatedTemperature = clampFloat(36.8 + (wave * 0.4) + randomNoise, 35.8, 38.7);

  int hrForBp = displayHeartRateTrusted ? stableHeartRate : 78;
  systolicBP = 118 + ((hrForBp - 75) / 4) + random(-4, 5);
  diastolicBP = 78 + ((hrForBp - 75) / 8) + random(-3, 4);

  systolicBP = clampInt(systolicBP, 95, 150);
  diastolicBP = clampInt(diastolicBP, 60, 95);
}

String buildSuggestion(int heartRate, int spo2, float temperature, int systolic, int diastolic) {
  if (!displayHeartRateTrusted || !displaySpO2Trusted) {
    return "Place finger properly on MAX30102 sensor.";
  }

  if (spo2 < 92) {
    return "Low SpO2: recheck sensor and seek help if breathing issue.";
  }

  if (heartRate > 100) {
    return "High HR: ask patient to rest and monitor again.";
  }

  if (heartRate < 60) {
    return "Low HR: retake reading and observe symptoms.";
  }

  if (temperature > 38.0) {
    return "Fever: monitor temperature and drink fluids.";
  }

  if (systolic > 140 || diastolic > 90) {
    return "High BP: repeat after rest and monitor.";
  }

  if (systolic < 90 || diastolic < 60) {
    return "Low BP: sit or lie down and monitor.";
  }

  return "Vitals stable. Continue routine monitoring.";
}

String buildStatus(int heartRate, int spo2, float temperature, int systolic, int diastolic) {
  if (!displayHeartRateTrusted || !displaySpO2Trusted) return "CHECK SENSOR";
  if (spo2 < 92 || heartRate > 100 || heartRate < 60 || temperature > 38.0 || systolic > 140 || diastolic > 90) {
    return "ANOMALY";
  }
  return "NORMAL";
}

void displayVitals(int heartRate, int spo2, float temperature, int systolic, int diastolic, const String &status) {
  display.clearDisplay();
  display.setTextColor(SSD1306_WHITE);

  display.setTextSize(1);
  display.setCursor(0, 0);
  display.print("Patient: ");
  display.print(PATIENT_ID);
  display.setCursor(78, 0);
  display.print(status);

  display.setTextSize(1);
  display.setCursor(0, 14);
  display.print("HR   : ");
  display.print(displayHeartRateTrusted ? String(heartRate) : "--");
  display.println(" bpm");

  display.setCursor(0, 26);
  display.print("SpO2 : ");
  display.print(displaySpO2Trusted ? String(spo2) : "--");
  display.println(" %");

  display.setCursor(0, 38);
  display.print("Temp : ");
  display.print(temperature, 1);
  display.println(" C");

  display.setCursor(0, 50);
  display.print("BP   : ");
  display.print(systolic);
  display.print("/");
  display.print(diastolic);
  display.println(" mmHg");

  display.display();
}

void printVitalsToSerial(int heartRate, int spo2, float temperature, int systolic, int diastolic, const String &status, const String &suggestion) {
  Serial.println();
  Serial.println("========== SMART HEALTHCARE VITALS ==========");
  Serial.print("Patient ID  : ");
  Serial.println(PATIENT_ID);
  Serial.print("Heart Rate  : ");
  Serial.print(displayHeartRateTrusted ? String(heartRate) : "Invalid");
  Serial.println(" bpm");
  Serial.print("SpO2 Level  : ");
  Serial.print(displaySpO2Trusted ? String(spo2) : "Invalid");
  Serial.println(" %");
  Serial.print("Temperature : ");
  Serial.print(temperature, 1);
  Serial.println(" C");
  Serial.print("Blood Press.: ");
  Serial.print(systolic);
  Serial.print("/");
  Serial.print(diastolic);
  Serial.println(" mmHg (simulated)");
  Serial.print("Status      : ");
  Serial.println(status);
  Serial.print("Suggestion  : ");
  Serial.println(suggestion);
  Serial.print("Raw HR/SpO2 : ");
  Serial.print(heartRateValue);
  Serial.print(" / ");
  Serial.println(spo2Value);

  Serial.print("JSON        : {\"patient_id\":\"");
  Serial.print(PATIENT_ID);
  Serial.print("\",\"heart_rate\":");
  Serial.print(displayHeartRateTrusted ? String(heartRate) : "null");
  Serial.print(",\"spo2\":");
  Serial.print(displaySpO2Trusted ? String(spo2) : "null");
  Serial.print(",\"temperature\":");
  Serial.print(temperature, 1);
  Serial.print(",\"blood_pressure\":\"");
  Serial.print(systolic);
  Serial.print("/");
  Serial.print(diastolic);
  Serial.print("\",\"status\":\"");
  Serial.print(status);
  Serial.print("\",\"suggestion\":\"");
  Serial.print(suggestion);
  Serial.println("\"}");
  Serial.println("=============================================");
}

void setup() {
  Serial.begin(115200);
  delay(1000);

  randomSeed(esp_random());
  Wire.begin(I2C_SDA, I2C_SCL);

  if (!display.begin(SSD1306_SWITCHCAPVCC, OLED_ADDRESS)) {
    Serial.println("ERROR: OLED display was not found. Check I2C address and wiring.");
    while (true) {
      delay(1000);
    }
  }

#if USE_WIFI_MQTT
  connectWiFi();
  setupMqtt();
#endif

  showStartupMessage("Smart Healthcare", "Initializing...");
  setupMax30102();
  showStartupMessage("MAX30102 Ready", "Place finger...");

  Serial.println("Smart Healthcare IoT Monitor started.");
  Serial.println("Open Serial Monitor at 115200 baud.");
#if USE_WIFI_MQTT
  Serial.print("Publishing MQTT topic: ");
  Serial.println(MQTT_TOPIC);
#else
  Serial.println("USB Serial mode enabled. Python can read JSON lines from this COM port.");
#endif
}

void loop() {
#if USE_WIFI_MQTT
  reconnectMqttIfNeeded();
  mqttClient.loop();
#endif

  readMax30102Vitals();
  simulateTemperatureAndBP();

  int displayHeartRate = displayHeartRateTrusted ? stableHeartRate : 0;
  int displaySpO2 = displaySpO2Trusted ? stableSpO2 : 0;

  String status = buildStatus(displayHeartRate, displaySpO2, simulatedTemperature, systolicBP, diastolicBP);
  String suggestion = buildSuggestion(displayHeartRate, displaySpO2, simulatedTemperature, systolicBP, diastolicBP);

  if (millis() - lastDisplayTime >= DISPLAY_INTERVAL_MS) {
    displayVitals(displayHeartRate, displaySpO2, simulatedTemperature, systolicBP, diastolicBP, status);
    printVitalsToSerial(displayHeartRate, displaySpO2, simulatedTemperature, systolicBP, diastolicBP, status, suggestion);
#if USE_WIFI_MQTT
    publishVitalsToMqtt(displayHeartRate, displaySpO2, simulatedTemperature, systolicBP, diastolicBP, status, suggestion);
#endif
    lastDisplayTime = millis();
  }
}
