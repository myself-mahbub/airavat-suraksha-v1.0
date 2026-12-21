// AIRAVAT-SURAKSHA — Main ESP32 Controller Firmware
// Reads PIR, Vibration, VL53L1X (ToF), MPU6050 (IMU), GPS, and Battery ADC.
// Sends JSON telemetry to the Python host over USB Serial and executes
// safety-interlocked buzzer and nonblocking SIM800L SMS commands.

#ifndef AIRAVAT_BUILD_CAMERA

// ============================================================================
// 1. REQUIRED LIBRARIES
// ============================================================================
#include <Arduino.h>
#include <Wire.h>
#include <HardwareSerial.h>
#include <VL53L1X.h>
#include <Adafruit_MPU6050.h>
#include <Adafruit_Sensor.h>
#include <TinyGPSPlus.h>
#include <esp_system.h>
#include <esp_task_wdt.h>
#include <math.h>

// ============================================================================
// 2. PIN CONFIGURATION
// ============================================================================
const int PIN_I2C_SDA   = 21;  // VL53L1X & MPU6050 SDA (3.3 V I2C)
const int PIN_I2C_SCL   = 22;  // VL53L1X & MPU6050 SCL (3.3 V I2C)
const int PIN_PIR       = 27;  // PIR motion sensor output (3.3 V)
const int PIN_VIBRATION = 26;  // Vibration sensor digital output (ISR)
const int PIN_GPS_RX    = 16;  // Connect to GPS TX
const int PIN_GPS_TX    = 17;  // Connect to GPS RX
const int PIN_GSM_RX    = 32;  // Connect to SIM800L TX (3.3 V safe)
const int PIN_GSM_TX    = 33;  // Connect to SIM800L RX (use level shifter if needed)
const int PIN_BUZZER    = 25;  // MOSFET/transistor driver gate (default LOW)
const int PIN_BAT_ADC   = 34;  // Battery voltage divider input (ADC1)

// ============================================================================
// 3. USER-CONFIGURABLE SETTINGS
// ============================================================================
const char* FIRMWARE_VERSION = "0.2.0";

// Serial baud rates
const unsigned long USB_BAUD_RATE = 115200;
const unsigned long GPS_BAUD_RATE = 9600;
const unsigned long GSM_BAUD_RATE = 9600;

// Battery ADC calibration (verify with a multimeter against your resistor divider)
const float BATTERY_DIVIDER_RATIO = 4.0f;
const float BATTERY_CAL_SCALE     = 1.0f;
const float LOW_BATTERY_CUTOFF_V  = 11.5f;

// Sensor sampling & debounce timings
const unsigned long SAMPLE_INTERVAL_MS    = 500;    // Telemetry interval (ms)
const unsigned long IMU_SUBSAMPLE_MS      = 50;     // IMU window sub-sample (ms)
const unsigned long PIR_WARMUP_MS         = 15000;  // PIR stabilization after boot (ms)
const unsigned long PIR_DEBOUNCE_MS       = 80;     // PIR debounce (ms)
const unsigned long VIB_DEBOUNCE_US       = 2000;   // Vibration pulse debounce (us)
const unsigned long SENSOR_REINIT_MS      = 15000;  // Retry interval if I2C sensor drops
const int           TOF_MEDIAN_WINDOW     = 3;      // Median filter window size

// Buzzer & watchdog safety limits
const unsigned long BUZZER_MAX_ON_MS      = 10000;  // Hard max continuous buzzer time (ms)
const unsigned long BUZZER_COOLDOWN_MS    = 30000;  // Minimum off-time between activations
const unsigned long HOST_COMM_TIMEOUT_MS  = 30000;  // Turn buzzer off if host stops talking
const int           WATCHDOG_TIMEOUT_S    = 15;     // Hardware watchdog reset timeout (s)

// ============================================================================
// 4. GLOBAL VARIABLES
// ============================================================================
HardwareSerial gpsSerial(1);
HardwareSerial gsmSerial(2);
VL53L1X tofSensor;
Adafruit_MPU6050 mpuSensor;
TinyGPSPlus gpsParser;

// Boot & telemetry tracking
char bootId[24] = {0};
unsigned long bootTimeMs = 0;
unsigned long telemetrySeq = 0;
unsigned long lastSampleMs = 0;
unsigned long lastSensorReinitMs = 0;

// Sensor health flags
bool tofReady = false;
bool mpuReady = false;
bool pirReady = false;
int tofFailStreak = 0;
int mpuFailStreak = 0;

// PIR debounce state
int pirStableState = LOW;
int pirLastRawState = LOW;
unsigned long pirChangedMs = 0;

// Interrupt-safe vibration pulse counter
portMUX_TYPE vibMutex = portMUX_INITIALIZER_UNLOCKED;
volatile unsigned long vibPulseCount = 0;
volatile unsigned long lastVibMicros = 0;

// VL53L1X median filter ring buffer
uint16_t tofRing[5] = {0};
int tofRingCount = 0;
int tofRingIndex = 0;

// MPU6050 baseline & window statistics
float imuBaseline = 9.81f;
float imuLastAx = 0.0f;
float imuLastAy = 0.0f;
float imuLastAz = 0.0f;
float imuPeakResidual = 0.0f;
double imuSumSqResidual = 0.0;
int imuSampleCount = 0;
unsigned long lastImuSubsampleMs = 0;

// Buzzer safety state
bool buzzerActive = false;
unsigned long buzzerOnSinceMs = 0;
unsigned long buzzerCooldownUntilMs = 0;
unsigned long lastHostCommMs = 0;

// Nonblocking SIM800L AT-command state machine
const int SMS_IDLE           = 0;
const int SMS_WAIT_AT        = 1;
const int SMS_WAIT_CPIN      = 2;
const int SMS_WAIT_CREG      = 3;
const int SMS_WAIT_CSQ       = 4;
const int SMS_WAIT_CMGF      = 5;
const int SMS_WAIT_PROMPT    = 6;
const int SMS_WAIT_CMGS_RESP = 7;

int smsState = SMS_IDLE;
bool smsJobActive = false;
String smsCorrId = "";
String smsNumber = "";
String smsMessage = "";
unsigned long smsStateStartMs = 0;
int smsCsq = -1;
int smsCreg = -1;

char gsmBuffer[512];
int gsmBufferLen = 0;
bool gsmRegistered = false;
int gsmLastCsq = -1;

// Nonblocking USB Serial command buffer
char hostBuffer[384];
int hostBufferLen = 0;

// Interrupt Service Routine for vibration sensor
void IRAM_ATTR onVibrationPulse() {
  unsigned long nowUs = micros();
  if (nowUs - lastVibMicros >= VIB_DEBOUNCE_US) {
    lastVibMicros = nowUs;
    portENTER_CRITICAL_ISR(&vibMutex);
    vibPulseCount++;
    portEXIT_CRITICAL_ISR(&vibMutex);
  }
}

// ============================================================================
// 5. SENSOR INITIALIZATION
// ============================================================================
void calibrateImuBaseline() {
  if (!mpuReady) {
    return;
  }
  double sumMag = 0.0;
  int validCount = 0;
  for (int i = 0; i < 20; i++) {
    sensors_event_t a, g, temp;
    if (mpuSensor.getEvent(&a, &g, &temp)) {
      float mag = sqrtf(a.acceleration.x * a.acceleration.x +
                        a.acceleration.y * a.acceleration.y +
                        a.acceleration.z * a.acceleration.z);
      if (isfinite(mag) && mag > 1.0f) {
        sumMag += mag;
        validCount++;
      }
    }
    delay(5);
  }
  if (validCount > 0) {
    imuBaseline = static_cast<float>(sumMag / validCount);
  }
}

void initTofSensor() {
  tofSensor.setTimeout(100);
  tofReady = tofSensor.init();
  if (tofReady) {
    tofSensor.setDistanceMode(VL53L1X::Long);
    tofSensor.setMeasurementTimingBudget(50000);
    tofSensor.startContinuous(100);
    tofFailStreak = 0;
  }
}

void initMpuSensor() {
  mpuReady = mpuSensor.begin();
  if (mpuReady) {
    mpuSensor.setAccelerometerRange(MPU6050_RANGE_4_G);
    mpuSensor.setFilterBandwidth(MPU6050_BAND_21_HZ);
    mpuFailStreak = 0;
  }
}

void retryDegradedSensors(unsigned long nowMs) {
  if ((tofReady && mpuReady) || (nowMs - lastSensorReinitMs < SENSOR_REINIT_MS)) {
    return;
  }
  lastSensorReinitMs = nowMs;
  if (!tofReady) {
    initTofSensor();
  }
  if (!mpuReady) {
    initMpuSensor();
  }
}

// ============================================================================
// 6. HELPER FUNCTIONS
// ============================================================================
float readBatteryVoltage() {
  uint32_t totalMv = 0;
  for (int i = 0; i < 4; i++) {
    totalMv += analogReadMilliVolts(PIN_BAT_ADC);
  }
  float pinVolts = (totalMv / 4.0f) / 1000.0f;
  return pinVolts * BATTERY_DIVIDER_RATIO * BATTERY_CAL_SCALE;
}

uint16_t computeMedianTof(uint16_t newSample) {
  int win = (TOF_MEDIAN_WINDOW <= 5) ? TOF_MEDIAN_WINDOW : 5;
  tofRing[tofRingIndex] = newSample;
  tofRingIndex = (tofRingIndex + 1) % win;
  if (tofRingCount < win) {
    tofRingCount++;
  }
  uint16_t sorted[5];
  for (int i = 0; i < tofRingCount; i++) {
    sorted[i] = tofRing[i];
  }
  for (int i = 1; i < tofRingCount; i++) {
    uint16_t key = sorted[i];
    int j = i - 1;
    while (j >= 0 && sorted[j] > key) {
      sorted[j + 1] = sorted[j];
      j--;
    }
    sorted[j + 1] = key;
  }
  return sorted[tofRingCount / 2];
}

void updatePirDebounce(unsigned long nowMs) {
  if (!pirReady && (nowMs - bootTimeMs >= PIR_WARMUP_MS)) {
    pirReady = true;
  }
  int rawPir = digitalRead(PIN_PIR);
  if (rawPir != pirLastRawState) {
    pirLastRawState = rawPir;
    pirChangedMs = nowMs;
  } else if ((nowMs - pirChangedMs) >= PIR_DEBOUNCE_MS) {
    pirStableState = rawPir;
  }
}

void updateImuWindow(unsigned long nowMs) {
  if (!mpuReady || (nowMs - lastImuSubsampleMs < IMU_SUBSAMPLE_MS)) {
    return;
  }
  lastImuSubsampleMs = nowMs;
  sensors_event_t a, g, temp;
  if (mpuSensor.getEvent(&a, &g, &temp)) {
    mpuFailStreak = 0;
    imuLastAx = a.acceleration.x;
    imuLastAy = a.acceleration.y;
    imuLastAz = a.acceleration.z;
    float mag = sqrtf(imuLastAx * imuLastAx + imuLastAy * imuLastAy + imuLastAz * imuLastAz);
    float residual = fabsf(mag - imuBaseline);
    if (residual < 0.8f) {
      imuBaseline = 0.95f * imuBaseline + 0.05f * mag;
    }
    if (residual > imuPeakResidual) {
      imuPeakResidual = residual;
    }
    imuSumSqResidual += static_cast<double>(residual) * static_cast<double>(residual);
    imuSampleCount++;
  } else {
    mpuFailStreak++;
    if (mpuFailStreak >= 5) {
      mpuReady = false;
    }
  }
}

// ============================================================================
// 7. COMMUNICATION FUNCTIONS (USB SERIAL + NONBLOCKING SIM800L)
// ============================================================================
void clearGsmBuffer() {
  gsmBufferLen = 0;
  gsmBuffer[0] = '\0';
}

void readGsmBytes() {
  while (gsmSerial.available()) {
    char c = static_cast<char>(gsmSerial.read());
    if (gsmBufferLen < static_cast<int>(sizeof(gsmBuffer)) - 1) {
      gsmBuffer[gsmBufferLen++] = c;
      gsmBuffer[gsmBufferLen] = '\0';
    }
  }
}

void finishSmsJob(const char* result) {
  Serial.printf(
      "{\"sms_result\":\"%s\",\"corr_id\":\"%s\",\"csq\":%d,\"creg\":%d}\n",
      result,
      smsCorrId.c_str(),
      smsCsq,
      smsCreg);
  smsJobActive = false;
  smsState = SMS_IDLE;
  clearGsmBuffer();
}

void startSmsJob(const String& corrId, const String& number, const String& msg) {
  if (smsJobActive) {
    Serial.printf("{\"sms_result\":\"FAILED\",\"corr_id\":\"%s\",\"reason\":\"modem_busy\"}\n", corrId.c_str());
    return;
  }
  while (gsmSerial.available()) {
    gsmSerial.read();
  }
  clearGsmBuffer();
  smsJobActive = true;
  smsCorrId = corrId;
  smsNumber = number;
  smsMessage = msg;
  smsCsq = -1;
  smsCreg = -1;
  smsState = SMS_WAIT_AT;
  smsStateStartMs = millis();
  gsmSerial.println("AT");
}

void updateSim800lStateMachine(unsigned long nowMs) {
  if (!smsJobActive) {
    readGsmBytes();
    if (gsmBufferLen > 0 && strstr(gsmBuffer, "+CREG:") != nullptr) {
      gsmRegistered = (strstr(gsmBuffer, ",1") != nullptr || strstr(gsmBuffer, ",5") != nullptr);
    }
    if (gsmBufferLen >= static_cast<int>(sizeof(gsmBuffer)) - 16) {
      clearGsmBuffer();
    }
    return;
  }

  readGsmBytes();
  unsigned long elapsed = nowMs - smsStateStartMs;

  if (smsState == SMS_WAIT_AT) {
    if (strstr(gsmBuffer, "OK") != nullptr) {
      clearGsmBuffer();
      smsState = SMS_WAIT_CPIN;
      smsStateStartMs = nowMs;
      gsmSerial.println("AT+CPIN?");
    } else if (elapsed >= 1500) {
      finishSmsJob("FAILED");
    }
  } else if (smsState == SMS_WAIT_CPIN) {
    if (strstr(gsmBuffer, "+CPIN: READY") != nullptr) {
      clearGsmBuffer();
      smsState = SMS_WAIT_CREG;
      smsStateStartMs = nowMs;
      gsmSerial.println("AT+CREG?");
    } else if (strstr(gsmBuffer, "ERROR") != nullptr || elapsed >= 2000) {
      finishSmsJob("FAILED");
    }
  } else if (smsState == SMS_WAIT_CREG) {
    if (strstr(gsmBuffer, "+CREG:") != nullptr && strstr(gsmBuffer, "OK") != nullptr) {
      bool reg = (strstr(gsmBuffer, ",1") != nullptr || strstr(gsmBuffer, ",5") != nullptr);
      smsCreg = reg ? 1 : 0;
      gsmRegistered = reg;
      clearGsmBuffer();
      if (!reg) {
        finishSmsJob("FAILED");
      } else {
        smsState = SMS_WAIT_CSQ;
        smsStateStartMs = nowMs;
        gsmSerial.println("AT+CSQ");
      }
    } else if (elapsed >= 2000) {
      finishSmsJob("FAILED");
    }
  } else if (smsState == SMS_WAIT_CSQ) {
    if (strstr(gsmBuffer, "+CSQ:") != nullptr && strstr(gsmBuffer, "OK") != nullptr) {
      const char* p = strstr(gsmBuffer, "+CSQ:");
      if (p != nullptr) {
        smsCsq = atoi(p + 5);
        gsmLastCsq = smsCsq;
      }
      clearGsmBuffer();
      smsState = SMS_WAIT_CMGF;
      smsStateStartMs = nowMs;
      gsmSerial.println("AT+CMGF=1");
    } else if (elapsed >= 2000) {
      finishSmsJob("FAILED");
    }
  } else if (smsState == SMS_WAIT_CMGF) {
    if (strstr(gsmBuffer, "OK") != nullptr) {
      clearGsmBuffer();
      smsState = SMS_WAIT_PROMPT;
      smsStateStartMs = nowMs;
      gsmSerial.print("AT+CMGS=\"");
      gsmSerial.print(smsNumber);
      gsmSerial.println("\"");
    } else if (strstr(gsmBuffer, "ERROR") != nullptr || elapsed >= 2000) {
      finishSmsJob("FAILED");
    }
  } else if (smsState == SMS_WAIT_PROMPT) {
    if (strchr(gsmBuffer, '>') != nullptr) {
      clearGsmBuffer();
      smsState = SMS_WAIT_CMGS_RESP;
      smsStateStartMs = nowMs;
      gsmSerial.print(smsMessage);
      gsmSerial.write(26);  // Ctrl-Z
    } else if (strstr(gsmBuffer, "ERROR") != nullptr || elapsed >= 3000) {
      finishSmsJob("FAILED");
    }
  } else if (smsState == SMS_WAIT_CMGS_RESP) {
    if (strstr(gsmBuffer, "+CMGS:") != nullptr && strstr(gsmBuffer, "OK") != nullptr) {
      finishSmsJob("SUBMITTED");
    } else if (strstr(gsmBuffer, "ERROR") != nullptr) {
      finishSmsJob("FAILED");
    } else if (elapsed >= 10000) {
      finishSmsJob("AMBIGUOUS");
    }
  }
}

void setBuzzerSafe(bool turnOn, float batteryV);  // Forward declaration for handleHostCommand

void handleHostCommand(const String& cmd) {
  lastHostCommMs = millis();
  float batV = readBatteryVoltage();
  if (cmd == "BUZZER:ON") {
    setBuzzerSafe(true, batV);
  } else if (cmd == "BUZZER:OFF") {
    setBuzzerSafe(false, batV);
  } else if (cmd == "PING") {
    Serial.printf("{\"status\":\"pong\",\"boot_id\":\"%s\",\"seq\":%lu}\n", bootId, telemetrySeq);
  } else if (cmd.startsWith("SMS:")) {
    int sep1 = cmd.indexOf(':', 4);
    if (sep1 > 4) {
      int sep2 = cmd.indexOf(':', sep1 + 1);
      if (sep2 > sep1 + 1 && !cmd.substring(4, sep1).startsWith("+")) {
        startSmsJob(cmd.substring(4, sep1), cmd.substring(sep1 + 1, sep2), cmd.substring(sep2 + 1));
      } else {
        startSmsJob("legacy", cmd.substring(4, sep1), cmd.substring(sep1 + 1));
      }
    }
  }
}

void readHostSerialCommands() {
  while (Serial.available()) {
    char c = static_cast<char>(Serial.read());
    if (c == '\n') {
      hostBuffer[hostBufferLen] = '\0';
      String cmd(hostBuffer);
      cmd.trim();
      hostBufferLen = 0;
      if (cmd.length() > 0) {
        handleHostCommand(cmd);
      }
    } else if (c != '\r' && hostBufferLen < static_cast<int>(sizeof(hostBuffer)) - 1) {
      hostBuffer[hostBufferLen++] = c;
    }
  }
}

void sendTelemetryJson(float batteryV) {
  telemetrySeq++;
  bool pirTriggered = pirReady && (pirStableState == HIGH);

  portENTER_CRITICAL(&vibMutex);
  unsigned long pulses = vibPulseCount;
  vibPulseCount = 0;
  portEXIT_CRITICAL(&vibMutex);

  bool tofValid = false;
  uint16_t tofMedianMm = 0;
  if (tofReady) {
    uint16_t rawTof = tofSensor.read(false);
    bool ok = !tofSensor.timeoutOccurred() &&
              (tofSensor.ranging_data.range_status == VL53L1X::RangeValid) &&
              rawTof > 0 && rawTof <= 6000;
    if (ok) {
      tofFailStreak = 0;
      tofMedianMm = computeMedianTof(rawTof);
      tofValid = true;
    } else {
      tofFailStreak++;
      if (tofFailStreak >= 20) {
        tofReady = false;
      }
    }
  }

  float rmsRes = (imuSampleCount > 0)
                     ? sqrtf(static_cast<float>(imuSumSqResidual / imuSampleCount))
                     : 0.0f;
  float peakRes = imuPeakResidual;
  imuPeakResidual = 0.0f;
  imuSumSqResidual = 0.0;
  imuSampleCount = 0;

  bool gpsValid = gpsParser.location.isValid() &&
                  gpsParser.location.age() < 10000 &&
                  !(gpsParser.location.lat() == 0.0 && gpsParser.location.lng() == 0.0) &&
                  gpsParser.location.lat() >= -90.0 && gpsParser.location.lat() <= 90.0 &&
                  gpsParser.location.lng() >= -180.0 && gpsParser.location.lng() <= 180.0;

  Serial.print("{");
  Serial.printf("\"seq\":%lu,\"fw\":\"%s\",\"boot_id\":\"%s\",", telemetrySeq, FIRMWARE_VERSION, bootId);
  Serial.printf("\"pir\":%s,\"vib_pulses\":%lu,\"bat_v\":%.2f,", pirTriggered ? "true" : "false", pulses, batteryV);
  if (tofValid) {
    Serial.printf("\"tof_mm\":%u,\"tof_valid\":true,", tofMedianMm);
  } else {
    Serial.print("\"tof_mm\":null,\"tof_valid\":false,");
  }
  if (mpuReady) {
    Serial.printf("\"accel\":[%.3f,%.3f,%.3f],\"imu_peak_res\":%.3f,\"imu_rms_res\":%.3f,",
                  imuLastAx, imuLastAy, imuLastAz, peakRes, rmsRes);
  } else {
    Serial.print("\"accel\":null,\"imu_peak_res\":null,\"imu_rms_res\":null,");
  }
  if (gpsValid) {
    Serial.printf("\"gps_fix\":[%.6f,%.6f],\"gps_age_ms\":%lu,",
                  gpsParser.location.lat(), gpsParser.location.lng(), gpsParser.location.age());
  } else {
    Serial.print("\"gps_fix\":null,\"gps_age_ms\":null,");
  }
  Serial.printf("\"gsm_reg\":%s,\"gsm_csq\":%d,", gsmRegistered ? "true" : "false", gsmLastCsq);
  Serial.printf("\"health\":{\"pir\":%s,\"tof\":%s,\"mpu\":%s,\"gps\":%s}",
                pirReady ? "true" : "false",
                tofReady ? "true" : "false",
                mpuReady ? "true" : "false",
                gpsValid ? "true" : "false");
  Serial.println("}");
}

// ============================================================================
// 8. SAFETY FUNCTIONS
// ============================================================================
void setBuzzerSafe(bool turnOn, float batteryV) {
  unsigned long nowMs = millis();
  if (turnOn) {
    if (buzzerActive || (nowMs < buzzerCooldownUntilMs)) {
      return;  // Prevent indefinite extension or rapid re-triggering
    }
    if (batteryV > 0.0f && batteryV < LOW_BATTERY_CUTOFF_V) {
      return;  // Low-battery interlock
    }
    buzzerActive = true;
    buzzerOnSinceMs = nowMs;
    digitalWrite(PIN_BUZZER, HIGH);
  } else {
    if (buzzerActive) {
      buzzerCooldownUntilMs = nowMs + BUZZER_COOLDOWN_MS;
    }
    buzzerActive = false;
    buzzerOnSinceMs = 0;
    digitalWrite(PIN_BUZZER, LOW);
  }
}

void enforceBuzzerSafety(unsigned long nowMs, float batteryV) {
  if (!buzzerActive) {
    return;
  }
  if ((nowMs - buzzerOnSinceMs >= BUZZER_MAX_ON_MS) ||
      (nowMs - lastHostCommMs >= HOST_COMM_TIMEOUT_MS) ||
      (batteryV > 0.0f && batteryV < LOW_BATTERY_CUTOFF_V)) {
    setBuzzerSafe(false, batteryV);
  }
}

// ============================================================================
// 9. SETUP
// ============================================================================
void setup() {
  // Force warning indicator OFF before initializing anything else
  pinMode(PIN_BUZZER, OUTPUT);
  digitalWrite(PIN_BUZZER, LOW);

  Serial.begin(USB_BAUD_RATE);
  Wire.begin(PIN_I2C_SDA, PIN_I2C_SCL);

  uint64_t mac = ESP.getEfuseMac();
  snprintf(bootId, sizeof(bootId), "%04X%08X-%d",
           static_cast<uint16_t>(mac >> 32),
           static_cast<uint32_t>(mac & 0xFFFFFFFF),
           static_cast<int>(esp_reset_reason()));
  bootTimeMs = millis();
  lastHostCommMs = bootTimeMs;

  pinMode(PIN_PIR, INPUT);
  pinMode(PIN_VIBRATION, INPUT);
  attachInterrupt(digitalPinToInterrupt(PIN_VIBRATION), onVibrationPulse, RISING);

  gpsSerial.begin(GPS_BAUD_RATE, SERIAL_8N1, PIN_GPS_RX, PIN_GPS_TX);
  gsmSerial.begin(GSM_BAUD_RATE, SERIAL_8N1, PIN_GSM_RX, PIN_GSM_TX);

  initTofSensor();
  initMpuSensor();
  calibrateImuBaseline();

  esp_task_wdt_init(WATCHDOG_TIMEOUT_S, true);
  esp_task_wdt_add(NULL);

  Serial.printf(
      "{\"status\":\"boot\",\"fw\":\"%s\",\"boot_id\":\"%s\",\"tof_ready\":%s,\"mpu_ready\":%s}\n",
      FIRMWARE_VERSION,
      bootId,
      tofReady ? "true" : "false",
      mpuReady ? "true" : "false");
}

// ============================================================================
// 10. LOOP
// ============================================================================
void loop() {
  esp_task_wdt_reset();

  while (gpsSerial.available()) {
    gpsParser.encode(gpsSerial.read());
  }

  readHostSerialCommands();

  unsigned long nowMs = millis();
  updateSim800lStateMachine(nowMs);
  updatePirDebounce(nowMs);
  updateImuWindow(nowMs);

  float batteryV = readBatteryVoltage();
  enforceBuzzerSafety(nowMs, batteryV);
  retryDegradedSensors(nowMs);

  if (nowMs - lastSampleMs >= SAMPLE_INTERVAL_MS) {
    lastSampleMs = nowMs;
    sendTelemetryJson(batteryV);
  }
}

#endif // AIRAVAT_BUILD_CAMERA
