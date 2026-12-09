#include <Arduino.h>
#include <ArduinoJson.h>
#include <Adafruit_PWMServoDriver.h>
#include <HTTPClient.h>
#include <Preferences.h>
#include <Wire.h>
#include <WebServer.h>
#include <WebSocketsServer.h>
#include <WiFi.h>
#include <driver/i2s.h>
#include <cstring>
#include <vector>

constexpr uint8_t PIN_TRIG = 25;
constexpr uint8_t PIN_ECHO = 26;
constexpr uint8_t PIN_LED = 18;
constexpr uint8_t PIN_FAN_PWM = 19;
constexpr uint8_t PIN_I2C_SDA = 21;
constexpr uint8_t PIN_I2C_SCL = 22;
constexpr uint8_t PIN_MIC_BCLK = 27;
constexpr uint8_t PIN_MIC_WS = 32;
constexpr uint8_t PIN_MIC_DIN = 33;
constexpr uint8_t PIN_SPK_BCLK = 14;
constexpr uint8_t PIN_SPK_WS = 13;
constexpr uint8_t PIN_SPK_DOUT = 23;
constexpr uint8_t PCA9685_ADDRESS = 0x40;
constexpr uint16_t DEFAULT_SERVO_MIN_PULSE = 110;
constexpr uint16_t DEFAULT_SERVO_MAX_PULSE = 510;
constexpr uint32_t AUDIO_RATE = 16000;
constexpr size_t AUDIO_SECONDS = 2;
const char *BACKEND_URL = "http://192.168.1.10:8000";
const char *AP_NAME = "Hermes-Setup";
const char *AP_PASSWORD = "hermes1234";

WebServer server(80);
WebSocketsServer webSocket(81);
Preferences preferences;
Adafruit_PWMServoDriver pca9685(PCA9685_ADDRESS);

struct DynamicDevice {
  String name;
  String type;
  int gpioPin = -1;
  int channel = -1;
  float openAngle = 90;
  float closeAngle = 0;
  float currentAngle = 0;
  uint16_t minPulse = DEFAULT_SERVO_MIN_PULSE;
  uint16_t maxPulse = DEFAULT_SERVO_MAX_PULSE;
  uint8_t value = 0;
  bool state = false;
};

std::vector<DynamicDevice> devices;
float distanceCm = -1;
bool ultrasonicPresent = false;
bool pca9685Present = false;
bool ledOn = false;
uint8_t ledBrightness = 0;
bool fanOn = false;
uint8_t fanSpeed = 0;
String ttsLanguage = "en-US";
String ttsGender = "female";
String activeTask = "";
String wifiSsid = "";
String esp32ApiKey = "";
String deviceId = "esp32-home-1";
bool portalMode = false;
bool hermesConfigured = false;
bool dashboardVisible = false;
bool isSpeaking = false;
float speakingEnergy = 0.0f;
String speakingSource = "";
String speakingLanguage = "en-US";
String speakingGender = "female";
String dashboardTitle = "Smart Home Command Center";
String assistantName = "Assistant";
String creatorName = "";
String creatorDetails = "";
unsigned long lastSensorRead = 0;
unsigned long lastHeartbeat = 0;
unsigned long lastTaskPoll = 0;
unsigned long lastDashboardPresence = 0;

void speakText(const String &text);

void addBackendHeaders(HTTPClient &http) {
  if (!esp32ApiKey.isEmpty()) http.addHeader("X-ESP32-Key", esp32ApiKey);
  http.addHeader("X-Device-ID", deviceId);
}

bool isServoType(const String &type) {
  return type == "servo" || type == "door_servo";
}

int findDeviceByName(const String &name) {
  for (size_t i = 0; i < devices.size(); ++i) {
    if (devices[i].name == name) return static_cast<int>(i);
  }
  return -1;
}

bool safeOutputPin(int pin, const String &type) {
  if ((pin == PIN_LED && type == "led_pwm") ||
      (pin == PIN_FAN_PWM && type == "dc_motor_pwm")) return true;
  if (pin == 4 || pin == 16 || pin == 17) return true;
  return false;
}

bool readClampedAngle(JsonVariantConst value, float fallback, float &result) {
  if (value.isNull()) {
    result = fallback;
    return true;
  }
  if (!value.is<float>() && !value.is<int>()) return false;
  result = constrain(value.as<float>(), 0.0f, 180.0f);
  return true;
}

int findReplaceIndex(const String &name, const String &type, int pin, int channel) {
  int index = findDeviceByName(name);
  if (index >= 0) return index;
  if (isServoType(type)) {
    for (size_t i = 0; i < devices.size(); ++i) {
      if (isServoType(devices[i].type) && devices[i].channel == channel) {
        return static_cast<int>(i);
      }
    }
  } else if (pin == PIN_LED || pin == PIN_FAN_PWM) {
    for (size_t i = 0; i < devices.size(); ++i) {
      if (devices[i].gpioPin == pin && devices[i].type == type) {
        return static_cast<int>(i);
      }
    }
  }
  return -1;
}

bool parseDevice(JsonObjectConst input, DynamicDevice &candidate, String &error) {
  if (!input["name"].is<const char *>() || !input["type"].is<const char *>()) {
    error = "name and type are required";
    return false;
  }
  candidate.name = input["name"].as<String>();
  candidate.name.trim();
  candidate.type = input["type"].as<String>();
  if (candidate.name.isEmpty() || candidate.name.length() > 40) {
    error = "name must contain 1 to 40 characters";
    return false;
  }
  if (candidate.type != "door_servo" && candidate.type != "servo" &&
      candidate.type != "led_pwm" && candidate.type != "relay_switch" &&
      candidate.type != "dc_motor_pwm") {
    error = "unsupported device type";
    return false;
  }
  if (isServoType(candidate.type)) {
    if (!input["channel"].is<int>()) {
      error = "servo devices require an integer channel";
      return false;
    }
    candidate.channel = constrain(input["channel"].as<int>(), 0, 15);
    if (!readClampedAngle(input["open_angle"], 90, candidate.openAngle) ||
        !readClampedAngle(input["close_angle"], 0, candidate.closeAngle) ||
        !readClampedAngle(input["current_angle"], 0, candidate.currentAngle)) {
      error = "servo angles must be numeric";
      return false;
    }
    if ((!input["min_pulse"].isNull() && !input["min_pulse"].is<int>()) ||
        (!input["max_pulse"].isNull() && !input["max_pulse"].is<int>())) {
      error = "servo pulse values must be integers";
      return false;
    }
    const int minPulse = constrain(input["min_pulse"] | DEFAULT_SERVO_MIN_PULSE, 0, 4095);
    const int maxPulse = constrain(input["max_pulse"] | DEFAULT_SERVO_MAX_PULSE, 0, 4095);
    if (minPulse >= maxPulse) {
      error = "min_pulse must be lower than max_pulse";
      return false;
    }
    candidate.minPulse = static_cast<uint16_t>(minPulse);
    candidate.maxPulse = static_cast<uint16_t>(maxPulse);
  } else {
    if (!input["gpio_pin"].is<int>()) {
      error = "GPIO devices require an integer gpio_pin";
      return false;
    }
    candidate.gpioPin = input["gpio_pin"].as<int>();
    if (!safeOutputPin(candidate.gpioPin, candidate.type)) {
      error = "unsafe or reserved GPIO; dynamic outputs may use GPIO 4, 16, or 17";
      return false;
    }
    if (!input["value"].isNull() && !input["value"].is<int>()) {
      error = "GPIO value must be an integer";
      return false;
    }
    candidate.value = constrain(input["value"] | 0, 0, 255);
  }

  const int replaceIndex = findReplaceIndex(
      candidate.name, candidate.type, candidate.gpioPin, candidate.channel
  );
  for (size_t i = 0; i < devices.size(); ++i) {
    if (static_cast<int>(i) == replaceIndex) continue;
    const DynamicDevice &current = devices[i];
    if (current.name == candidate.name) {
      error = "device name is already assigned";
      return false;
    }
    if (isServoType(candidate.type) && isServoType(current.type) &&
        current.channel == candidate.channel) {
      error = "PCA9685 channel is already assigned";
      return false;
    }
    if (!isServoType(candidate.type) && current.gpioPin == candidate.gpioPin) {
      error = "GPIO is already assigned";
      return false;
    }
  }
  return true;
}

bool persistDevices() {
  JsonDocument document;
  JsonArray array = document["devices"].to<JsonArray>();
  for (const DynamicDevice &device : devices) {
    JsonObject item = array.add<JsonObject>();
    item["name"] = device.name;
    item["type"] = device.type;
    if (device.gpioPin >= 0) item["gpio_pin"] = device.gpioPin;
    if (device.channel >= 0) item["channel"] = device.channel;
    item["open_angle"] = device.openAngle;
    item["close_angle"] = device.closeAngle;
    item["current_angle"] = device.currentAngle;
    item["min_pulse"] = device.minPulse;
    item["max_pulse"] = device.maxPulse;
    item["value"] = device.value;
  }
  String serialized;
  serializeJson(document, serialized);
  preferences.begin("hermes", false);
  const size_t storedBytes = preferences.putString("devices", serialized);
  preferences.end();
  return storedBytes == serialized.length();
}

void sendJsonError(int statusCode, const String &message) {
  JsonDocument document;
  document["detail"] = message;
  String response;
  serializeJson(document, response);
  server.send(statusCode, "application/json", response);
}

bool registerDevice(JsonObjectConst input, String &error, bool persist) {
  const std::vector<DynamicDevice> previous = devices;
  DynamicDevice candidate;
  if (!parseDevice(input, candidate, error)) return false;
  const int index = findReplaceIndex(
      candidate.name, candidate.type, candidate.gpioPin, candidate.channel
  );
  if (index >= 0) devices[index] = candidate;
  else devices.push_back(candidate);
  if (persist && !persistDevices()) {
    devices = previous;
    error = "unable to persist device configuration in NVS";
    return false;
  }
  return true;
}

void addDefaultDevices() {
  devices.clear();
  DynamicDevice led;
  led.name = "Status LED";
  led.type = "led_pwm";
  led.gpioPin = PIN_LED;
  devices.push_back(led);
  DynamicDevice fan;
  fan.name = "DC Fan";
  fan.type = "dc_motor_pwm";
  fan.gpioPin = PIN_FAN_PWM;
  devices.push_back(fan);
  for (int channel = 0; channel < 16; ++channel) {
    DynamicDevice servo;
    servo.name = "Door Servo CH" + String(channel);
    servo.type = "door_servo";
    servo.channel = channel;
    devices.push_back(servo);
  }
}

void loadDevices() {
  preferences.begin("hermes", true);
  const String serialized = preferences.getString("devices", "");
  preferences.end();
  if (serialized.isEmpty()) {
    addDefaultDevices();
    return;
  }
  JsonDocument document;
  const DeserializationError parseError = deserializeJson(document, serialized);
  if (parseError || !document["devices"].is<JsonArray>()) {
    Serial.printf("Saved device configuration is invalid (%s); using defaults.\n",
                  parseError ? parseError.c_str() : "missing devices array");
    addDefaultDevices();
    return;
  }
  addDefaultDevices();
  String error;
  for (JsonObjectConst item : document["devices"].as<JsonArrayConst>()) {
    if (!registerDevice(item, error, false)) {
      Serial.printf("Ignoring invalid saved device: %s\n", error.c_str());
    }
  }
}

void appendDevice(JsonArray output, const DynamicDevice &device) {
  JsonObject item = output.add<JsonObject>();
  item["name"] = device.name;
  item["type"] = device.type;
  item["present"] = isServoType(device.type) ? pca9685Present : true;
  if (isServoType(device.type)) {
    item["channel"] = device.channel;
    item["channel_label"] = "CH" + String(device.channel);
    item["gpio_pin"] = nullptr;
    item["pin_display"] = "CH" + String(device.channel) + " / I2C GPIO 21/22";
    JsonArray i2cPins = item["gpio_pin_numbers"].to<JsonArray>();
    i2cPins.add(PIN_I2C_SDA);
    i2cPins.add(PIN_I2C_SCL);
    item["open_angle"] = device.openAngle;
    item["close_angle"] = device.closeAngle;
    item["current_angle"] = device.currentAngle;
    item["min_pulse"] = device.minPulse;
    item["max_pulse"] = device.maxPulse;
  } else {
    item["gpio_pin"] = device.gpioPin;
    item["pin_display"] = "GPIO " + String(device.gpioPin);
    JsonArray pins = item["gpio_pin_numbers"].to<JsonArray>();
    pins.add(device.gpioPin);
    item["value"] = device.value;
    item["state"] = device.state;
  }
}

String makeDeviceList() {
  JsonDocument document;
  JsonArray array = document["devices"].to<JsonArray>();
  JsonObject ultrasonic = array.add<JsonObject>();
  ultrasonic["name"] = "Ultrasonic Sensor";
  ultrasonic["type"] = "ultrasonic_sensor";
  ultrasonic["gpio_pin_numbers"][0] = PIN_TRIG;
  ultrasonic["gpio_pin_numbers"][1] = PIN_ECHO;
  ultrasonic["pin_display"] = "TRIG GPIO 25 / ECHO GPIO 26";
  ultrasonic["present"] = ultrasonicPresent;
  JsonObject microphone = array.add<JsonObject>();
  microphone["name"] = "I2S Microphone";
  microphone["type"] = "i2s_microphone";
  microphone["gpio_pin_numbers"][0] = PIN_MIC_BCLK;
  microphone["gpio_pin_numbers"][1] = PIN_MIC_WS;
  microphone["gpio_pin_numbers"][2] = PIN_MIC_DIN;
  microphone["pin_display"] = "BCLK GPIO 27 / WS GPIO 32 / DIN GPIO 33";
  microphone["present"] = true;
  JsonObject speaker = array.add<JsonObject>();
  speaker["name"] = "I2S Speaker";
  speaker["type"] = "i2s_speaker";
  speaker["gpio_pin_numbers"][0] = PIN_SPK_BCLK;
  speaker["gpio_pin_numbers"][1] = PIN_SPK_WS;
  speaker["gpio_pin_numbers"][2] = PIN_SPK_DOUT;
  speaker["pin_display"] = "BCLK GPIO 14 / WS GPIO 13 / DOUT GPIO 23";
  speaker["present"] = true;
  for (const DynamicDevice &device : devices) appendDevice(array, device);
  document["ultrasonic_present"] = ultrasonicPresent;
  document["pca9685_present"] = pca9685Present;
  document["i2c_gpio_pins"][0] = PIN_I2C_SDA;
  document["i2c_gpio_pins"][1] = PIN_I2C_SCL;
  document["simulation"] = false;
  String result;
  serializeJson(document, result);
  return result;
}

int servoPulse(const DynamicDevice &device, float angle) {
  const float clampedAngle = constrain(angle, 0.0f, 180.0f);
  return constrain(
      static_cast<int>(device.minPulse + (device.maxPulse - device.minPulse) *
                       (clampedAngle / 180.0f)),
      0,
      4095
  );
}

bool setServoAngle(DynamicDevice &device, float angle) {
  if (!pca9685Present || !isServoType(device.type)) return false;
  const float previousAngle = device.currentAngle;
  device.currentAngle = constrain(angle, 0.0f, 180.0f);
  pca9685.setPWM(
      constrain(device.channel, 0, 15),
      0,
      servoPulse(device, device.currentAngle)
  );
  if (persistDevices()) return true;
  device.currentAngle = previousAngle;
  pca9685.setPWM(
      constrain(device.channel, 0, 15),
      0,
      servoPulse(device, device.currentAngle)
  );
  return false;
}

DynamicDevice *findDevice(const String &name) {
  const int index = findDeviceByName(name);
  return index < 0 ? nullptr : &devices[static_cast<size_t>(index)];
}

String makeStatus() {
  JsonDocument doc;
  doc["wifi_connected"] = WiFi.status() == WL_CONNECTED;
  doc["wifi_ssid"] = WiFi.status() == WL_CONNECTED ? WiFi.SSID() : "";
  doc["portal_mode"] = portalMode;
  doc["device_id"] = deviceId;
  doc["dashboard_title"] = dashboardTitle;
  doc["assistant_name"] = assistantName;
  doc["creator_name"] = creatorName;
  doc["creator_details"] = creatorDetails;
  doc["ip"] = WiFi.status() == WL_CONNECTED ? WiFi.localIP().toString() : WiFi.softAPIP().toString();
  doc["distance_cm"] = distanceCm;
  doc["ultrasonic_present"] = ultrasonicPresent;
  doc["pca9685_present"] = pca9685Present;
  doc["i2c_sda_gpio"] = PIN_I2C_SDA;
  doc["i2c_scl_gpio"] = PIN_I2C_SCL;
  doc["is_speaking"] = isSpeaking && dashboardVisible;
  doc["energy"] = dashboardVisible ? speakingEnergy : 0;
  doc["source"] = dashboardVisible ? speakingSource : "";
  doc["language"] = speakingLanguage;
  doc["voice_gender"] = speakingGender;
  doc["led_on"] = ledOn;
  doc["led_brightness"] = ledBrightness;
  doc["fan_on"] = fanOn;
  doc["fan_speed"] = fanSpeed;
  doc["tts_language"] = ttsLanguage;
  doc["tts_gender"] = ttsGender;
  doc["hermes_configured"] = hermesConfigured;
  JsonDocument task;
  if (activeTask.length() && !deserializeJson(task, activeTask)) {
    doc["hermes_task"] = task.as<JsonVariant>();
  } else {
    doc["hermes_task"] = nullptr;
  }
  String json;
  serializeJson(doc, json);
  return json;
}

void sendStatus() {
  server.send(200, "application/json", makeStatus());
}

void readDistance() {
  digitalWrite(PIN_TRIG, LOW);
  delayMicroseconds(2);
  digitalWrite(PIN_TRIG, HIGH);
  delayMicroseconds(10);
  digitalWrite(PIN_TRIG, LOW);
  const unsigned long duration = pulseIn(PIN_ECHO, HIGH, 30000);
  ultrasonicPresent = duration > 0;
  distanceCm = duration == 0 ? -1 : duration * 0.0343f / 2.0f;
}

void setFan(uint8_t speed) {
  fanSpeed = speed;
  fanOn = speed > 0;
  analogWrite(PIN_FAN_PWM, fanSpeed);
}

void probeHardware() {
  Wire.begin(PIN_I2C_SDA, PIN_I2C_SCL);
  pca9685Present = pca9685.begin();
  if (pca9685Present) {
    pca9685.setPWMFreq(50);
    for (DynamicDevice &device : devices) {
      if (isServoType(device.type)) {
        pca9685.setPWM(
            constrain(device.channel, 0, 15),
            0,
            servoPulse(device, device.currentAngle)
        );
      }
    }
  }
  pinMode(PIN_TRIG, OUTPUT);
  pinMode(PIN_ECHO, INPUT);
  readDistance();
}

void postSpeakingState(bool speaking, float energy) {
  if (WiFi.status() != WL_CONNECTED || esp32ApiKey.isEmpty()) return;
  HTTPClient http;
  http.begin(String(BACKEND_URL) + "/api/dashboard/speaking");
  addBackendHeaders(http);
  http.addHeader("Content-Type", "application/json");
  JsonDocument request;
  request["dashboard_id"] = "onboard:" + deviceId;
  request["is_speaking"] = speaking;
  request["energy"] = constrain(energy, 0.0f, 1.0f);
  request["language"] = ttsLanguage;
  request["voice_gender"] = ttsGender;
  String body;
  serializeJson(request, body);
  const int code = http.POST(body);
  if (code < 200 || code >= 300) {
    Serial.printf("Speaking state update failed (HTTP %d).\n", code);
  }
  http.end();
}

void postDashboardPresence(bool visible) {
  if (WiFi.status() != WL_CONNECTED || esp32ApiKey.isEmpty()) return;
  HTTPClient http;
  http.begin(String(BACKEND_URL) + "/api/dashboard/presence");
  addBackendHeaders(http);
  http.addHeader("Content-Type", "application/json");
  JsonDocument request;
  request["dashboard_id"] = "onboard:" + deviceId;
  request["visible"] = visible;
  String body;
  serializeJson(request, body);
  const int code = http.POST(body);
  if (code < 200 || code >= 300) {
    Serial.printf("Dashboard presence update failed (HTTP %d).\n", code);
  }
  http.end();
}

bool controlDevice(const JsonObjectConst &input, String &error) {
  if (!input["name"].is<const char *>() || !input["action"].is<const char *>()) {
    error = "name and action are required";
    return false;
  }
  DynamicDevice *device = findDevice(input["name"].as<String>());
  if (device == nullptr) {
    error = "unknown device";
    return false;
  }
  const String action = input["action"].as<String>();
  if (isServoType(device->type)) {
    float angle = device->currentAngle;
    if (action == "open") angle = device->openAngle;
    else if (action == "close") angle = device->closeAngle;
    else if (action == "angle") {
      if (!input["angle"].is<float>() && !input["angle"].is<int>()) {
        error = "angle action requires a numeric angle";
        return false;
      }
      angle = constrain(input["angle"].as<float>(), 0.0f, 180.0f);
    } else {
      error = "servo action must be open, close, or angle";
      return false;
    }
    if (!setServoAngle(*device, angle)) {
      error = "PCA9685 is unavailable or the servo position could not be saved";
      return false;
    }
    return true;
  }
  const uint8_t previousValue = device->value;
  const bool previousState = device->state;
  const uint8_t previousLedBrightness = ledBrightness;
  const bool previousLedOn = ledOn;
  const uint8_t previousFanSpeed = fanSpeed;
  const bool previousFanOn = fanOn;
  int value = device->value;
  if (action == "on") value = input["value"] | 255;
  else if (action == "off") value = 0;
  else if (action == "set") {
    if (!input["value"].is<int>()) {
      error = "set action requires an integer value";
      return false;
    }
    value = input["value"].as<int>();
  } else {
    error = "GPIO action must be on, off, or set";
    return false;
  }
  device->value = static_cast<uint8_t>(constrain(value, 0, 255));
  device->state = device->value > 0;
  pinMode(device->gpioPin, OUTPUT);
  if (device->type == "relay_switch") {
    digitalWrite(device->gpioPin, device->state ? HIGH : LOW);
  } else {
    analogWrite(device->gpioPin, device->value);
  }
  if (device->gpioPin == PIN_LED) {
    ledBrightness = previousLedBrightness;
    ledOn = previousLedOn;
  }
  if (device->gpioPin == PIN_FAN_PWM) {
    fanSpeed = previousFanSpeed;
    fanOn = previousFanOn;
  }
  if (device->gpioPin == PIN_LED) {
    ledBrightness = device->value;
    ledOn = device->state;
  }
  if (device->gpioPin == PIN_FAN_PWM) {
    fanSpeed = device->value;
    fanOn = device->state;
  }
  if (!persistDevices()) {
    device->value = previousValue;
    device->state = previousState;
    if (device->type == "relay_switch") {
      digitalWrite(device->gpioPin, device->state ? HIGH : LOW);
    } else {
      analogWrite(device->gpioPin, device->value);
    }
    error = "unable to persist device state in NVS";
    return false;
  }
  return true;
}

bool connectSavedWifi() {
  preferences.begin("hermes", true);
  wifiSsid = preferences.getString("ssid", "");
  const String password = preferences.getString("password", "");
  esp32ApiKey = preferences.getString("api_key", "");
  deviceId = preferences.getString("device_id", "esp32-home-1");
  preferences.end();
  if (wifiSsid.isEmpty()) return false;
  WiFi.mode(WIFI_STA);
  WiFi.begin(wifiSsid.c_str(), password.c_str());
  const unsigned long started = millis();
  while (WiFi.status() != WL_CONNECTED && millis() - started < 15000) {
    delay(250);
  }
  return WiFi.status() == WL_CONNECTED;
}

void startSetupPortal() {
  portalMode = true;
  WiFi.mode(WIFI_AP_STA);
  WiFi.softAP(AP_NAME, AP_PASSWORD);
}

void addWavHeader(uint8_t *header, uint32_t samples) {
  const uint32_t dataSize = samples * sizeof(int16_t);
  const uint32_t fileSize = dataSize + 36;
  const uint16_t channels = 1, bits = 16, blockAlign = 2;
  const uint32_t byteRate = AUDIO_RATE * blockAlign;
  memcpy(header, "RIFF", 4); memcpy(header + 4, &fileSize, 4); memcpy(header + 8, "WAVEfmt ", 8);
  const uint32_t fmtSize = 16; const uint16_t format = 1;
  memcpy(header + 16, &fmtSize, 4); memcpy(header + 20, &format, 2);
  memcpy(header + 22, &channels, 2); memcpy(header + 24, &AUDIO_RATE, 4);
  memcpy(header + 28, &byteRate, 4); memcpy(header + 32, &blockAlign, 2);
  memcpy(header + 34, &bits, 2); memcpy(header + 36, "data", 4); memcpy(header + 40, &dataSize, 4);
}

void captureAndTranscribe() {
  constexpr size_t sampleCount = AUDIO_RATE * AUDIO_SECONDS;
  std::unique_ptr<int16_t[]> pcm(new int16_t[sampleCount]);
  size_t captured = 0;
  while (captured < sampleCount) {
    int32_t raw[256];
    size_t bytesRead = 0;
    const size_t wanted = min<size_t>(256, sampleCount - captured);
    if (i2s_read(I2S_NUM_0, raw, wanted * sizeof(int32_t), &bytesRead, pdMS_TO_TICKS(1000)) != ESP_OK) break;
    const size_t count = bytesRead / sizeof(int32_t);
    for (size_t i = 0; i < count && captured < sampleCount; ++i) pcm[captured++] = raw[i] >> 16;
  }
  if (captured == 0) {
    Serial.println("Microphone capture returned no samples.");
    return;
  }
  std::unique_ptr<uint8_t[]> wav(new uint8_t[44 + captured * sizeof(int16_t)]);
  addWavHeader(wav.get(), captured);
  memcpy(wav.get() + 44, pcm.get(), captured * sizeof(int16_t));
  HTTPClient http;
  http.begin(String(BACKEND_URL) + "/api/audio/stt/raw");
  addBackendHeaders(http);
  http.addHeader("Content-Type", "audio/wav");
  const int code = http.POST(wav.get(), 44 + captured * sizeof(int16_t));
  if (code != HTTP_CODE_OK) {
    Serial.printf("STT request failed: %s\n", http.errorToString(code).c_str());
    http.end();
    return;
  }
  const String sttResponse = http.getString();
  http.end();
  JsonDocument transcript;
  if (deserializeJson(transcript, sttResponse) || !transcript["text"].is<const char *>()) {
    Serial.println("STT service returned no transcript.");
    return;
  }
  const String message = transcript["text"].as<String>();
  if (message.isEmpty()) return;
  Serial.printf("You said: %s\n", message.c_str());

  HTTPClient assistant;
  assistant.begin(String(BACKEND_URL) + "/api/chat");
  addBackendHeaders(assistant);
  assistant.addHeader("Content-Type", "application/json");
  JsonDocument chatRequest;
  chatRequest["message"] = message;
  String chatBody;
  serializeJson(chatRequest, chatBody);
  const int chatCode = assistant.POST(chatBody);
  if (chatCode != HTTP_CODE_OK) {
    Serial.printf("Assistant request failed: %s\n", assistant.errorToString(chatCode).c_str());
    assistant.end();
    return;
  }
  const String chatResponse = assistant.getString();
  assistant.end();
  JsonDocument reply;
  if (deserializeJson(reply, chatResponse) || !reply["reply"].is<const char *>()) {
    Serial.println("Assistant returned no text reply.");
    return;
  }
  const String replyText = reply["reply"].as<String>();
  Serial.printf("Assistant: %s\n", replyText.c_str());
  speakText(replyText);
}

void initializeI2S() {
  i2s_config_t micConfig = {};
  micConfig.mode = static_cast<i2s_mode_t>(I2S_MODE_MASTER | I2S_MODE_RX);
  micConfig.sample_rate = AUDIO_RATE;
  micConfig.bits_per_sample = I2S_BITS_PER_SAMPLE_32BIT;
  micConfig.channel_format = I2S_CHANNEL_FMT_ONLY_LEFT;
  micConfig.communication_format = I2S_COMM_FORMAT_STAND_I2S;
  micConfig.intr_alloc_flags = ESP_INTR_FLAG_LEVEL1;
  micConfig.dma_buf_count = 8;
  micConfig.dma_buf_len = 256;
  micConfig.use_apll = false;
  micConfig.tx_desc_auto_clear = false;
  i2s_pin_config_t micPins = {};
  micPins.bck_io_num = PIN_MIC_BCLK;
  micPins.ws_io_num = PIN_MIC_WS;
  micPins.data_out_num = I2S_PIN_NO_CHANGE;
  micPins.data_in_num = PIN_MIC_DIN;
  ESP_ERROR_CHECK(i2s_driver_install(I2S_NUM_0, &micConfig, 0, nullptr));
  ESP_ERROR_CHECK(i2s_set_pin(I2S_NUM_0, &micPins));

  i2s_config_t speakerConfig = micConfig;
  speakerConfig.mode = static_cast<i2s_mode_t>(I2S_MODE_MASTER | I2S_MODE_TX);
  speakerConfig.bits_per_sample = I2S_BITS_PER_SAMPLE_16BIT;
  i2s_pin_config_t speakerPins = {};
  speakerPins.bck_io_num = PIN_SPK_BCLK;
  speakerPins.ws_io_num = PIN_SPK_WS;
  speakerPins.data_out_num = PIN_SPK_DOUT;
  speakerPins.data_in_num = I2S_PIN_NO_CHANGE;
  ESP_ERROR_CHECK(i2s_driver_install(I2S_NUM_1, &speakerConfig, 0, nullptr));
  ESP_ERROR_CHECK(i2s_set_pin(I2S_NUM_1, &speakerPins));
}

void speakText(const String &text) {
  HTTPClient http;
  http.begin(String(BACKEND_URL) + "/api/audio/tts");
  addBackendHeaders(http);
  http.addHeader("Content-Type", "application/json");
  JsonDocument request;
  request["message"] = text;
  String body;
  serializeJson(request, body);
  const int code = http.POST(body);
  if (code != HTTP_CODE_OK) {
    Serial.printf("TTS request failed: %s\n", http.errorToString(code).c_str());
    http.end();
    return;
  }
  const int contentLength = http.getSize();
  WiFiClient *stream = http.getStreamPtr();
  uint8_t header[44];
  if (stream->readBytes(header, sizeof(header)) != sizeof(header)) {
    http.end();
    Serial.println("TTS response did not contain WAV audio.");
    return;
  }
  uint32_t sampleRate = 0;
  memcpy(&sampleRate, header + 24, sizeof(sampleRate));
  if (sampleRate < 8000 || sampleRate > 96000 || contentLength <= 44) {
    http.end();
    Serial.println("TTS response has an invalid WAV header.");
    return;
  }
  isSpeaking = true;
  speakingEnergy = 0.65f;
  speakingSource = "esp32_speaker";
  speakingLanguage = ttsLanguage;
  speakingGender = ttsGender;
  postSpeakingState(true, speakingEnergy);
  i2s_set_clk(I2S_NUM_1, sampleRate, I2S_BITS_PER_SAMPLE_16BIT, I2S_CHANNEL_MONO);
  int remaining = contentLength - sizeof(header);
  uint8_t audioChunk[1024];
  while (remaining > 0 && http.connected()) {
    const size_t available = stream->available();
    if (available == 0) {
      delay(1);
      continue;
    }
    const size_t wanted = min<size_t>(sizeof(audioChunk), min<size_t>(available, remaining));
    const size_t received = stream->readBytes(audioChunk, wanted);
    if (received == 0) break;
    size_t written = 0;
    i2s_write(I2S_NUM_1, audioChunk, received, &written, portMAX_DELAY);
    remaining -= received;
  }
  http.end();
  isSpeaking = false;
  speakingEnergy = 0;
  postSpeakingState(false, 0);
}

void configureRoutes() {
  server.on("/", HTTP_GET, []() {
    static const char page[] PROGMEM = R"HTML(
<!doctype html><html lang="en"><meta name="viewport" content="width=device-width,initial-scale=1">
<meta name="theme-color" content="#070B14"><title>Assistant Device HUD</title>
<style>
:root{color-scheme:dark;font:15px system-ui;color:#e2e8f0;background:#070B14}body{max-width:1000px;margin:1.5rem auto;padding:0 1rem}
section{background:rgba(15,23,42,.82);border:1px solid #334155;border-radius:14px;padding:1rem;margin:1rem 0}
h1,h2{color:#00F5D4;letter-spacing:.06em}h1{text-shadow:0 0 16px #7b2cbf88}#hermesPanel{border-color:#7b2cbf66}button,input,select{font:inherit;color:inherit;background:#0b1220;border:1px solid #334155;border-radius:8px;padding:.6rem;margin:.2rem}
button{color:#00F5D4;border-color:#00F5D477}pre{white-space:pre-wrap;overflow-wrap:anywhere;background:#030712;padding:.8rem;border-radius:8px;max-height:260px;overflow:auto}
.grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(280px,1fr));gap:.5rem}.approval{border:1px solid #fb7185;padding:.7rem;border-radius:8px;margin:.6rem 0}.approval code{display:block;color:#fda4af;overflow-wrap:anywhere}
</style>
<h1 id="brandTitle">SMART HOME // DEVICE HUD</h1>
<p id="creator" class="muted"></p>
<section><h2>Live telemetry</h2><pre id="deviceStatus">Connecting…</pre></section>
<div class="grid">
<section><h2>Hardware controls</h2>
<p><button onclick="call('/api/led',{on:true,brightness:Number(document.getElementById('brightness').value)})">LED on</button>
<button onclick="call('/api/led',{on:false,brightness:0})">LED off</button>
<label>LED PWM <input id="brightness" type="range" min="0" max="255" value="255"></label></p>
<p><button onclick="call('/api/fan',{on:true,speed:180})">Fan on</button>
<button onclick="call('/api/fan',{on:false,speed:0})">Fan off</button>
<button onclick="call('/api/audio/capture',{})">Record 2s</button></p></section>
<section><h2>Voice</h2>
<label>Language <select id="ttsLanguage"><option>en-US</option><option>en-GB</option><option>hi</option><option>es</option><option>fr</option><option>ja</option><option>zh</option><option>it</option><option>pt</option></select></label>
<select id="ttsGender"><option>female</option><option>male</option></select><button onclick="setVoice()">Apply voice</button>
<p><input id="speechText" placeholder="Text to speak"><button onclick="speak()">Speak</button></p></section>
<section><h2>Wi-Fi &amp; backend credentials</h2><button onclick="scan()">Scan networks</button>
<select id="wifiSsid"></select><input id="wifiPassword" type="password" placeholder="Wi-Fi password">
<input id="deviceId" placeholder="Device ID"><input id="apiKey" type="password" placeholder="ESP32 API key">
<button onclick="saveWifi()">Save &amp; connect</button><p class="muted">The API key is stored in ESP32 NVS and is not shown in telemetry.</p></section>
<section id="hermesPanel"><h2>Hermes active task</h2><pre id="activeTask">No active task</pre></section>
<section><h2>Human approval queue</h2><div id="approvals">Loading approvals…</div></section>
<section><h2>Named devices // GPIO &amp; PCA9685</h2><button onclick="reattach()">Re-attach / Re-probe</button><div id="devices">Loading devices…</div></section>
<section><h2>Speaking state</h2><div class="jarvis-ring" id="jarvisRing"></div><pre id="speakingState">VOICE STANDBY</pre></section>
</div><script>
const statusEl=document.getElementById('deviceStatus'),taskEl=document.getElementById('activeTask'),panelEl=document.getElementById('hermesPanel');
async function call(path,data){try{let r=await fetch(path,{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(data)});let text=await r.text();if(!r.ok)throw Error(text);statusEl.textContent=text;refresh()}catch(e){statusEl.textContent='ERROR: '+e.message}}
async function speak(){await call('/api/audio/speak',{text:document.getElementById('speechText').value})}
async function setVoice(){await call('/api/voice',{language:document.getElementById('ttsLanguage').value,gender:document.getElementById('ttsGender').value})}
async function resolveApproval(id,decision){await call('/api/approvals/resolve',{approval_id:id,decision})}
async function loadBranding(){try{let r=await fetch('/api/capabilities');if(!r.ok)return;let c=await r.json();document.title=c.dashboard_title||'Assistant Device HUD';document.getElementById('brandTitle').textContent=(c.dashboard_title||'SMART HOME')+' // DEVICE HUD';document.getElementById('creator').textContent=c.creator_name?('Built by '+c.creator_name+' — '+(c.creator_details||'')):''}catch(e){console.warn('Branding unavailable',e)}}
async function refresh(){try{let r=await fetch('/api/status');let s=await r.json();statusEl.textContent=JSON.stringify(s,null,2);document.getElementById('deviceId').value=s.device_id||'';panelEl.hidden=!s.hermes_configured;taskEl.textContent=s.hermes_task?JSON.stringify(s.hermes_task,null,2):'No active task';document.title=s.dashboard_title||'Assistant Device HUD';document.getElementById('brandTitle').textContent=(s.dashboard_title||'SMART HOME')+' // DEVICE HUD';document.getElementById('creator').textContent=s.creator_name?('Built by '+s.creator_name+' — '+(s.creator_details||'')):'';document.getElementById('jarvisRing').classList.toggle('active',!!s.is_speaking&&document.visibilityState==='visible');document.getElementById('speakingState').textContent=s.is_speaking?('SPEAKING // '+s.source+' // '+s.language+' '+s.voice_gender):'VOICE STANDBY';if(document.visibilityState==='visible')fetch('/api/dashboard/presence',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({dashboard_id:'onboard',visible:true})});loadApprovals();loadDevices()}catch(e){statusEl.textContent='Status unavailable: '+e.message}}
async function loadApprovals(){try{let r=await fetch('/api/approvals');let d=await r.json();let root=document.getElementById('approvals');root.replaceChildren();if(!d.approvals.length){root.textContent='No pending approvals.';return}d.approvals.forEach(a=>{let box=document.createElement('div');box.className='approval';let command=document.createElement('code');command.textContent=a.command;let info=document.createElement('p');info.textContent='Task: '+a.task_id+' | Status: '+(a.status||'pending')+' | Context: '+(a.working_context||'Not provided')+' | Risk: '+a.risk_level+' | Expires: '+a.expires_at;box.append(command,info);['approve','reject'].forEach(decision=>{let b=document.createElement('button');b.textContent=decision.toUpperCase();b.onclick=()=>resolveApproval(a.approval_id,decision);box.append(b)});root.append(box)})}catch(e){document.getElementById('approvals').textContent='Approval service unavailable: '+e.message}}
async function loadDevices(){try{let r=await fetch('/api/devices');if(!r.ok)throw Error(await r.text());let d=await r.json(),root=document.getElementById('devices');root.replaceChildren();(d.devices||[]).forEach(device=>{let box=document.createElement('div');box.className='approval';let title=document.createElement('b');title.textContent=device.name+' — '+device.type+' — '+device.pin_display;let state=document.createElement('p');state.textContent='Present: '+device.present+' | '+(device.channel_label||'GPIO '+(device.gpio_pin??''))+(device.current_angle!==undefined?' | Angle: '+device.current_angle+'°':'');box.append(title,state);if(device.type==='servo'||device.type==='door_servo'){['open','close'].forEach(action=>{let b=document.createElement('button');b.textContent=action.toUpperCase();b.onclick=()=>call('/api/devices/control',{name:device.name,action});box.append(b)})}root.append(box)});if(!d.devices?.length)root.textContent='No devices reported.'}catch(e){document.getElementById('devices').textContent='Device list unavailable: '+e.message}}
async function reattach(){await call('/api/devices/reattach',{})}
async function scan(){let r=await fetch('/api/wifi/scan');let d=await r.json();document.getElementById('wifiSsid').replaceChildren(...d.networks.map(n=>{let o=document.createElement('option');o.textContent=n.ssid;o.value=n.ssid;return o}))}
async function saveWifi(){let r=await fetch('/api/wifi',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({ssid:document.getElementById('wifiSsid').value,password:document.getElementById('wifiPassword').value,device_id:document.getElementById('deviceId').value,api_key:document.getElementById('apiKey').value})});if(!r.ok){alert(await r.text());return}alert('Credentials stored; device will restart.')}
refresh();loadBranding();setInterval(refresh,5000);document.addEventListener('visibilitychange',()=>fetch('/api/dashboard/presence',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({dashboard_id:'onboard',visible:document.visibilityState==='visible'})}));window.addEventListener('pagehide',()=>navigator.sendBeacon('/api/dashboard/presence',new Blob([JSON.stringify({dashboard_id:'onboard',visible:false})],{type:'application/json'})))</script></html>)HTML";
    server.send_P(200, "text/html", page);
  });
  server.on("/api/status", HTTP_GET, sendStatus);
  server.on("/api/capabilities", HTTP_GET, []() {
    HTTPClient http;
    http.begin(String(BACKEND_URL) + "/api/capabilities");
    addBackendHeaders(http);
    const int code = http.GET();
    const String response = code > 0 ? http.getString() : "{}";
    if (code == HTTP_CODE_OK) {
      JsonDocument capabilities;
      if (!deserializeJson(capabilities, response)) {
        dashboardTitle = capabilities["dashboard_title"] | dashboardTitle;
        assistantName = capabilities["assistant_name"] | assistantName;
        creatorName = capabilities["creator_name"] | creatorName;
        creatorDetails = capabilities["creator_details"] | creatorDetails;
      }
    }
    http.end();
    server.send(code > 0 ? code : 502, "application/json", response);
  });
  server.on("/api/devices", HTTP_GET, []() {
    server.send(200, "application/json", makeDeviceList());
  });
  server.on("/api/devices", HTTP_POST, []() {
    JsonDocument body;
    String error;
    const DeserializationError parseError = deserializeJson(body, server.arg("plain"));
    if (parseError) {
      sendJsonError(400, String("Invalid JSON: ") + parseError.c_str());
      return;
    }
    if (!registerDevice(body.as<JsonObjectConst>(), error, true)) {
      sendJsonError(422, error);
      return;
    }
    server.send(200, "application/json", makeDeviceList());
  });
  server.on("/api/devices/reattach", HTTP_POST, []() {
    probeHardware();
    JsonDocument result;
    result["reattached"] = true;
    result["ultrasonic_present"] = ultrasonicPresent;
    result["pca9685_present"] = pca9685Present;
    JsonDocument deviceList;
    deserializeJson(deviceList, makeDeviceList());
    result["devices"] = deviceList["devices"];
    String response;
    serializeJson(result, response);
    server.send(200, "application/json", response);
  });
  server.on("/api/devices/control", HTTP_POST, []() {
    JsonDocument body;
    String error;
    const DeserializationError parseError = deserializeJson(body, server.arg("plain"));
    if (parseError) {
      sendJsonError(400, String("Invalid JSON: ") + parseError.c_str());
      return;
    }
    if (!controlDevice(body.as<JsonObjectConst>(), error)) {
      sendJsonError(422, error);
      return;
    }
    server.send(200, "application/json", makeDeviceList());
  });
  server.on("/api/dashboard/presence", HTTP_POST, []() {
    JsonDocument body;
    if (deserializeJson(body, server.arg("plain")) || !body["visible"].is<bool>()) {
      server.send(400, "text/plain", "visible is required");
      return;
    }
    dashboardVisible = body["visible"].as<bool>();
    lastDashboardPresence = millis();
    postDashboardPresence(dashboardVisible);
    if (!dashboardVisible) {
      isSpeaking = false;
      speakingEnergy = 0;
      postSpeakingState(false, 0);
    }
    server.send(200, "application/json", "{\"ok\":true}");
  });
  server.on("/api/sensor/distance", HTTP_GET, []() {
    JsonDocument doc; doc["distance_cm"] = distanceCm;
    String out; serializeJson(doc, out); server.send(200, "application/json", out);
  });
  server.on("/api/led", HTTP_POST, []() {
    JsonDocument body;
    if (deserializeJson(body, server.arg("plain"))) { server.send(400, "text/plain", "Invalid JSON"); return; }
    ledOn = body["on"] | false;
    ledBrightness = ledOn ? constrain(body["brightness"] | 255, 0, 255) : 0;
    analogWrite(PIN_LED, ledBrightness);
    for (DynamicDevice &device : devices) {
      if (device.gpioPin == PIN_LED) {
        device.value = ledBrightness;
        device.state = ledOn;
      }
    }
    JsonDocument reply; reply["led_on"] = ledOn; reply["led_brightness"] = ledBrightness;
    String out; serializeJson(reply, out); server.send(200, "application/json", out);
  });
  server.on("/api/fan", HTTP_POST, []() {
    JsonDocument body;
    if (deserializeJson(body, server.arg("plain"))) { server.send(400, "text/plain", "Invalid JSON"); return; }
    const bool on = body["on"] | false;
    setFan(on ? constrain(body["speed"] | 180, 0, 255) : 0);
    for (DynamicDevice &device : devices) {
      if (device.gpioPin == PIN_FAN_PWM) {
        device.value = fanSpeed;
        device.state = fanOn;
      }
    }
    JsonDocument reply; reply["fan_on"] = fanOn; reply["fan_speed"] = fanSpeed;
    String out; serializeJson(reply, out); server.send(200, "application/json", out);
  });
  server.on("/api/wifi/scan", HTTP_GET, []() {
    const int count = WiFi.scanNetworks();
    JsonDocument doc; JsonArray networks = doc["networks"].to<JsonArray>();
    for (int i = 0; i < count; ++i) { JsonObject network = networks.add<JsonObject>(); network["ssid"] = WiFi.SSID(i); network["rssi"] = WiFi.RSSI(i); }
    String out; serializeJson(doc, out); server.send(200, "application/json", out);
  });
  server.on("/api/wifi", HTTP_POST, []() {
    JsonDocument body;
    if (deserializeJson(body, server.arg("plain")) || !body["ssid"].is<const char *>()) {
      server.send(400, "text/plain", "SSID is required"); return;
    }
    preferences.begin("hermes", false);
    preferences.putString("ssid", body["ssid"].as<String>());
    preferences.putString("password", body["password"] | "");
    const String newApiKey = body["api_key"] | "";
    const String newDeviceId = body["device_id"] | "";
    if (!newApiKey.isEmpty()) preferences.putString("api_key", newApiKey);
    if (!newDeviceId.isEmpty()) preferences.putString("device_id", newDeviceId);
    preferences.end();
    server.send(202, "application/json", "{\"saved\":true,\"restarting\":true}");
    delay(500); ESP.restart();
  });
  server.on("/api/voice", HTTP_POST, []() {
    JsonDocument body;
    if (deserializeJson(body, server.arg("plain"))) { server.send(400, "text/plain", "Invalid JSON"); return; }
    ttsLanguage = body["language"] | ttsLanguage;
    ttsGender = body["gender"] | ttsGender;
    preferences.begin("hermes", false);
    preferences.putString("language", ttsLanguage);
    preferences.putString("gender", ttsGender);
    preferences.end();
    server.send(200, "application/json", "{\"saved\":true}");
  });
  server.on("/api/audio/capture", HTTP_POST, []() {
    server.send(202, "application/json", "{\"capturing\":true}");
    captureAndTranscribe();
  });
  server.on("/api/audio/speak", HTTP_POST, []() {
    JsonDocument body;
    if (deserializeJson(body, server.arg("plain")) || !body["text"].is<const char *>()) {
      server.send(400, "text/plain", "Text is required"); return;
    }
    server.send(202, "application/json", "{\"speaking\":true}");
    speakText(body["text"].as<String>());
  });
  server.on("/api/hermes/task", HTTP_GET, []() {
    HTTPClient http;
    http.begin(String(BACKEND_URL) + "/api/hermes/task");
    addBackendHeaders(http);
    const int code = http.GET();
    if (code == HTTP_CODE_OK) {
      JsonDocument response;
      if (!deserializeJson(response, http.getString())) {
        hermesConfigured = response["configured"] | false;
        if (!response["task"].isNull()) serializeJson(response["task"], activeTask);
      }
    }
    http.end();
    server.send(200, "application/json", activeTask.length() ? activeTask : "{}");
  });
  server.on("/api/approvals", HTTP_GET, []() {
    HTTPClient http;
    http.begin(String(BACKEND_URL) + "/api/approvals/pending");
    addBackendHeaders(http);
    const int code = http.GET();
    const String response = code > 0 ? http.getString() : "{\"approvals\":[]}";
    http.end();
    server.send(code > 0 ? code : 502, "application/json", response);
  });
  server.on("/api/approvals/resolve", HTTP_POST, []() {
    JsonDocument body;
    if (deserializeJson(body, server.arg("plain")) ||
        !body["approval_id"].is<const char *>() ||
        !body["decision"].is<const char *>()) {
      server.send(400, "text/plain", "Approval ID and decision are required");
      return;
    }
    const String approvalId = body["approval_id"].as<String>();
    const String decision = body["decision"].as<String>();
    if (decision != "approve" && decision != "reject") {
      server.send(400, "text/plain", "Decision must be approve or reject");
      return;
    }
    HTTPClient http;
    http.begin(String(BACKEND_URL) + "/api/approvals/" + approvalId + "/resolve");
    addBackendHeaders(http);
    http.addHeader("Content-Type", "application/json");
    JsonDocument request;
    request["decision"] = decision;
    String requestBody;
    serializeJson(request, requestBody);
    const int code = http.POST(requestBody);
    const String response = code > 0 ? http.getString() : http.errorToString(code);
    http.end();
    server.send(code > 0 ? code : 502, "application/json", response);
  });
}

void setup() {
  Serial.begin(115200);
  pinMode(PIN_TRIG, OUTPUT); pinMode(PIN_ECHO, INPUT); pinMode(PIN_LED, OUTPUT);
  pinMode(PIN_FAN_PWM, OUTPUT); digitalWrite(PIN_LED, LOW);
  preferences.begin("hermes", true);
  ttsLanguage = preferences.getString("language", "en-US");
  ttsGender = preferences.getString("gender", "female");
  esp32ApiKey = preferences.getString("api_key", "");
  deviceId = preferences.getString("device_id", "esp32-home-1");
  preferences.end();
  loadDevices();
  bool resetOutputState = false;
  for (DynamicDevice &device : devices) {
    if (isServoType(device.type)) continue;
    pinMode(device.gpioPin, OUTPUT);
    if (device.value != 0 || device.state) resetOutputState = true;
    device.value = 0;
    device.state = false;
    if (device.type == "relay_switch") digitalWrite(device.gpioPin, LOW);
    else analogWrite(device.gpioPin, 0);
  }
  if (resetOutputState && !persistDevices()) {
    Serial.println("Could not save safe output-off state to NVS.");
  }
  probeHardware();
  initializeI2S();
  if (!connectSavedWifi()) startSetupPortal();
  configureRoutes();
  server.begin();
  webSocket.begin();
  Serial.printf("Dashboard: http://%s/\n", portalMode ? WiFi.softAPIP().toString().c_str() : WiFi.localIP().toString().c_str());
}

void loop() {
  server.handleClient();
  webSocket.loop();
  const unsigned long now = millis();
  if (now - lastSensorRead >= 1000) {
    readDistance(); lastSensorRead = now;
    String statusJson = makeStatus();
    webSocket.broadcastTXT(statusJson);
  }
  if (dashboardVisible && now - lastDashboardPresence > 20000) {
    dashboardVisible = false;
    isSpeaking = false;
    speakingEnergy = 0;
    postDashboardPresence(false);
    postSpeakingState(false, 0);
  }
  if (WiFi.status() == WL_CONNECTED && now - lastHeartbeat >= 10000) {
    HTTPClient http;
    http.begin(String(BACKEND_URL) + "/api/device/heartbeat");
    addBackendHeaders(http);
    http.addHeader("Content-Type", "application/json");
    JsonDocument status; deserializeJson(status, makeStatus());
    JsonDocument payload; payload["status"] = status.as<JsonVariant>();
    String body; serializeJson(payload, body);
    const int heartbeatCode = http.POST(body);
    if (heartbeatCode != HTTP_CODE_OK) {
      Serial.printf("Heartbeat request failed (HTTP %d): %s\n", heartbeatCode,
                    http.errorToString(heartbeatCode).c_str());
    }
    http.end();
    lastHeartbeat = now;
  }
  if (WiFi.status() == WL_CONNECTED && now - lastTaskPoll >= 5000) {
    HTTPClient http;
    http.begin(String(BACKEND_URL) + "/api/hermes/task");
    addBackendHeaders(http);
    if (http.GET() == HTTP_CODE_OK) {
      JsonDocument response;
      if (!deserializeJson(response, http.getString())) {
        hermesConfigured = response["configured"] | false;
        if (!response["task"].isNull()) serializeJson(response["task"], activeTask);
        else activeTask = "";
      }
    }
    http.end();
    lastTaskPoll = now;
  }
}
