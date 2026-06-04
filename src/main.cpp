#include <Arduino.h>
#include <BLEDevice.h>
#include <BLEServer.h>
#include <BLEUtils.h>

#ifndef DEVICE_ID
#define DEVICE_ID "unconfigured"
#endif

const int RED_PIN = 23;
const int GREEN_PIN = 21;
const int YELLOW_PIN = 22;
const int RED_CHANNEL = 0;
const int GREEN_CHANNEL = 1;
const int YELLOW_CHANNEL = 2;
const int LED_PWM_FREQ = 5000;
const int LED_PWM_RESOLUTION = 8;
const unsigned long BREATH_PERIOD_MS = 2000;
const unsigned long FAST_BLINK_MS = 180;
const unsigned long ERROR_BLINK_MS = 350;
const unsigned long CHASE_STEP_MS = 140;
const int SUCCESS_CHASE_STEPS = 15;

const char *DEVICE_NAME = "AI-LED-" DEVICE_ID;
const char *SERVICE_UUID = "7d2f2a10-6c43-4a8f-9c71-4a47b0f3a001";
const char *COMMAND_UUID = "7d2f2a11-6c43-4a8f-9c71-4a47b0f3a001";

enum class LedMode {
  Off,
  Red,
  Green,
  Yellow,
  BlinkRed,
  BlinkYellow,
  GreenBreath,
  SuccessChase,
};

LedMode currentMode = LedMode::Off;
bool blinkOn = false;
unsigned long lastBlinkAt = 0;
unsigned long modeStartedAt = 0;
int chaseStep = 0;
String serialBuffer;
BLECharacteristic *commandCharacteristic = nullptr;

const char *modeName(LedMode mode);

void writeLedLevels(uint8_t red, uint8_t green, uint8_t yellow) {
  ledcWrite(RED_CHANNEL, red);
  ledcWrite(GREEN_CHANNEL, green);
  ledcWrite(YELLOW_CHANNEL, yellow);
}

void writeLeds(bool red, bool green, bool yellow) {
  writeLedLevels(red ? 255 : 0, green ? 255 : 0, yellow ? 255 : 0);
}

void publishMode(LedMode mode) {
  const char *name = modeName(mode);
  if (commandCharacteristic != nullptr) {
    commandCharacteristic->setValue(name);
  }
  Serial.print("LED=");
  Serial.println(name);
}

const char *modeName(LedMode mode) {
  switch (mode) {
    case LedMode::Off:
      return "off";
    case LedMode::Red:
      return "red";
    case LedMode::Green:
      return "green";
    case LedMode::Yellow:
      return "yellow";
    case LedMode::BlinkRed:
      return "blink_red";
    case LedMode::BlinkYellow:
      return "blink_yellow";
    case LedMode::GreenBreath:
      return "green_breath";
    case LedMode::SuccessChase:
      return "success_chase";
  }

  return "unknown";
}

void setMode(LedMode mode) {
  currentMode = mode;
  blinkOn = true;
  modeStartedAt = millis();
  lastBlinkAt = modeStartedAt;
  chaseStep = 0;

  switch (mode) {
    case LedMode::Off:
      writeLeds(false, false, false);
      break;
    case LedMode::Red:
      writeLeds(true, false, false);
      break;
    case LedMode::Green:
      writeLeds(false, true, false);
      break;
    case LedMode::Yellow:
      writeLeds(false, false, true);
      break;
    case LedMode::BlinkRed:
      writeLeds(true, false, false);
      break;
    case LedMode::BlinkYellow:
      writeLeds(false, false, true);
      break;
    case LedMode::GreenBreath:
      writeLeds(false, false, false);
      break;
    case LedMode::SuccessChase:
      writeLeds(true, false, false);
      break;
  }

  publishMode(mode);
}

String normalized(String command) {
  command.trim();
  command.toLowerCase();
  command.replace("-", "_");
  command.replace(" ", "_");
  return command;
}

void handleCommand(String command) {
  command = normalized(command);
  if (command.length() == 0) {
    return;
  }

  if (command == "off") {
    setMode(LedMode::Off);
  } else if (command == "red") {
    setMode(LedMode::Red);
  } else if (command == "green") {
    setMode(LedMode::Green);
  } else if (command == "yellow") {
    setMode(LedMode::Yellow);
  } else if (command == "working_breathe" || command == "green_breath" ||
             command == "running" || command == "start" || command == "working") {
    setMode(LedMode::GreenBreath);
  } else if (command == "success_chase" || command == "done" ||
             command == "stop" || command == "complete") {
    setMode(LedMode::SuccessChase);
  } else if (command == "attention" || command == "input" ||
             command == "need_input" || command == "permission" ||
             command == "permission_request" || command == "blink_yellow" ||
             command == "busy") {
    setMode(LedMode::BlinkYellow);
  } else if (command == "blink_red" || command == "error" ||
             command == "stop_failure") {
    setMode(LedMode::BlinkRed);
  } else {
    Serial.print("UNKNOWN=");
    Serial.println(command);
  }
}

void updateBlink() {
  if (currentMode != LedMode::BlinkRed && currentMode != LedMode::BlinkYellow) {
    return;
  }

  const unsigned long now = millis();
  const unsigned long interval =
      currentMode == LedMode::BlinkYellow ? FAST_BLINK_MS : ERROR_BLINK_MS;
  if (now - lastBlinkAt < interval) {
    return;
  }

  lastBlinkAt = now;
  blinkOn = !blinkOn;
  if (currentMode == LedMode::BlinkRed) {
    writeLeds(blinkOn, false, false);
  } else {
    writeLeds(false, false, blinkOn);
  }
}

void updateBreath() {
  if (currentMode != LedMode::GreenBreath) {
    return;
  }

  const unsigned long elapsed = (millis() - modeStartedAt) % BREATH_PERIOD_MS;
  const unsigned long halfPeriod = BREATH_PERIOD_MS / 2;
  const uint8_t level = elapsed < halfPeriod
                            ? map(elapsed, 0, halfPeriod, 20, 255)
                            : map(elapsed, halfPeriod, BREATH_PERIOD_MS, 255, 20);
  writeLedLevels(0, level, 0);
}

void updateChase() {
  if (currentMode != LedMode::SuccessChase) {
    return;
  }

  const unsigned long now = millis();
  if (now - lastBlinkAt < CHASE_STEP_MS) {
    return;
  }

  lastBlinkAt = now;
  chaseStep++;
  if (chaseStep >= SUCCESS_CHASE_STEPS) {
    setMode(LedMode::Off);
    return;
  }

  switch (chaseStep % 3) {
    case 0:
      writeLeds(true, false, false);
      break;
    case 1:
      writeLeds(false, true, false);
      break;
    case 2:
      writeLeds(false, false, true);
      break;
  }
}

void readSerialCommands() {
  while (Serial.available() > 0) {
    char ch = static_cast<char>(Serial.read());
    if (ch == '\n' || ch == '\r') {
      handleCommand(serialBuffer);
      serialBuffer = "";
    } else {
      serialBuffer += ch;
    }
  }
}

class CommandCallbacks : public BLECharacteristicCallbacks {
  void onWrite(BLECharacteristic *characteristic) override {
    std::string value = characteristic->getValue();
    handleCommand(String(value.c_str()));
  }
};

class ServerCallbacks : public BLEServerCallbacks {
  void onDisconnect(BLEServer *server) override {
    server->getAdvertising()->start();
    Serial.println("BLE disconnected, advertising restarted");
  }
};

void setupBle() {
  BLEDevice::init(DEVICE_NAME);
  BLEServer *server = BLEDevice::createServer();
  server->setCallbacks(new ServerCallbacks());

  BLEService *service = server->createService(SERVICE_UUID);
  commandCharacteristic = service->createCharacteristic(
      COMMAND_UUID,
      BLECharacteristic::PROPERTY_READ | BLECharacteristic::PROPERTY_WRITE |
          BLECharacteristic::PROPERTY_WRITE_NR);
  commandCharacteristic->setCallbacks(new CommandCallbacks());
  commandCharacteristic->setValue(modeName(currentMode));

  service->start();
  BLEAdvertising *advertising = BLEDevice::getAdvertising();
  advertising->addServiceUUID(SERVICE_UUID);
  advertising->setScanResponse(true);
  advertising->start();
  Serial.print("BLE READY: ");
  Serial.println(DEVICE_NAME);
}

void setup() {
  Serial.begin(115200);

  ledcSetup(RED_CHANNEL, LED_PWM_FREQ, LED_PWM_RESOLUTION);
  ledcSetup(GREEN_CHANNEL, LED_PWM_FREQ, LED_PWM_RESOLUTION);
  ledcSetup(YELLOW_CHANNEL, LED_PWM_FREQ, LED_PWM_RESOLUTION);
  ledcAttachPin(RED_PIN, RED_CHANNEL);
  ledcAttachPin(GREEN_PIN, GREEN_CHANNEL);
  ledcAttachPin(YELLOW_PIN, YELLOW_CHANNEL);
  setMode(LedMode::Off);

  setupBle();
  Serial.println("BOOT OK");
}

void loop() {
  readSerialCommands();
  updateBlink();
  updateBreath();
  updateChase();
}
