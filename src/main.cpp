#include <Arduino.h>
#include <BLEDevice.h>
#include <BLEServer.h>
#include <BLEUtils.h>

const int RED_PIN = 2;
const int GREEN_PIN = 18;
const int YELLOW_PIN = 23;

const char *DEVICE_NAME = "AI-LED";
const char *SERVICE_UUID = "7d2f2a10-6c43-4a8f-9c71-4a47b0f3a001";
const char *COMMAND_UUID = "7d2f2a11-6c43-4a8f-9c71-4a47b0f3a001";

enum class LedMode {
  Off,
  Red,
  Green,
  Yellow,
  BlinkRed,
  BlinkYellow,
};

LedMode currentMode = LedMode::Off;
bool blinkOn = false;
unsigned long lastBlinkAt = 0;
String serialBuffer;
BLECharacteristic *commandCharacteristic = nullptr;

void writeLeds(bool red, bool green, bool yellow) {
  digitalWrite(RED_PIN, red ? HIGH : LOW);
  digitalWrite(GREEN_PIN, green ? HIGH : LOW);
  digitalWrite(YELLOW_PIN, yellow ? HIGH : LOW);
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
  }

  return "unknown";
}

void setMode(LedMode mode) {
  currentMode = mode;
  blinkOn = true;
  lastBlinkAt = millis();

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
  }

  const char *name = modeName(mode);
  if (commandCharacteristic != nullptr) {
    commandCharacteristic->setValue(name);
  }
  Serial.print("LED=");
  Serial.println(name);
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
  } else if (command == "red" || command == "input" || command == "need_input" ||
             command == "notification") {
    setMode(LedMode::Red);
  } else if (command == "green" || command == "done" || command == "stop" ||
             command == "complete") {
    setMode(LedMode::Green);
  } else if (command == "yellow" || command == "running" || command == "start" ||
             command == "working") {
    setMode(LedMode::Yellow);
  } else if (command == "blink_red" || command == "error" ||
             command == "permission" || command == "permission_request") {
    setMode(LedMode::BlinkRed);
  } else if (command == "blink_yellow" || command == "busy") {
    setMode(LedMode::BlinkYellow);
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
  if (now - lastBlinkAt < 350) {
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
  Serial.println("BLE READY: AI-LED");
}

void setup() {
  Serial.begin(115200);

  pinMode(RED_PIN, OUTPUT);
  pinMode(GREEN_PIN, OUTPUT);
  pinMode(YELLOW_PIN, OUTPUT);
  setMode(LedMode::Off);

  setupBle();
  Serial.println("BOOT OK");
}

void loop() {
  readSerialCommands();
  updateBlink();
}
