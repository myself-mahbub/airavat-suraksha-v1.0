# ESP32 Firmware Guide — AIRAVAT-SURAKSHA

This directory contains the two beginner-friendly Arduino C++ sketches for AIRAVAT-SURAKSHA:

- [controller.ino](controller.ino) — Main ESP32 controller (PIR, Vibration, VL53L1X, MPU6050, GPS, SIM800L, battery ADC, safety-interlocked warning indicator, USB Serial JSON bridge).
- [camera.ino](camera.ino) — ESP32-CAM AI-Thinker local Wi-Fi AP & authenticated JPEG snapshot server (`/capture`, `/health`).
- [platformio.ini](platformio.ini) — Pinned PlatformIO build configuration for both targets.

## Table of Contents
1. [Required Libraries & Versions](#1-required-libraries--versions)
2. [Arduino IDE & Board Manager Setup](#2-arduino-ide--board-manager-setup)
3. [Complete Pin Mapping & Wiring](#3-complete-pin-mapping--wiring)
4. [Power Distribution & Safety](#4-power-distribution--safety)
5. [Code Structure & Configurable Settings](#5-code-structure--configurable-settings)
6. [Building & Uploading (Arduino IDE & PlatformIO)](#6-building--uploading-arduino-ide--platformio)
7. [Serial Monitor & Individual Sensor Testing](#7-serial-monitor--individual-sensor-testing)
8. [Troubleshooting](#8-troubleshooting)

---

## 1. Required Libraries & Versions

| Library | Verified Version | Used In |
|---|---|---|
| `VL53L1X` (by Pololu) | `1.3.1` | `controller.ino` |
| `Adafruit MPU6050` | `2.2.9` (installs `Adafruit BusIO` & `Adafruit Unified Sensor`) | `controller.ino` |
| `TinyGPSPlus` (by Mikal Hart) | `1.1.0` | `controller.ino` |

Built-in ESP32 Core libraries: `Wire`, `HardwareSerial`, `WiFi`, `WebServer`, `esp_camera.h`, `esp_task_wdt.h`.

---

## 2. Arduino IDE & Board Manager Setup

1. Install **Arduino IDE 2.x** and open **File → Preferences**.
2. Add to **Additional Boards Manager URLs**:
   `https://espressif.github.io/arduino-esp32/package_esp32_index.json`
3. Open **Tools → Board → Boards Manager**, install **`esp32` by Espressif Systems** (`2.0.17`).
4. **Board Selection:**
   - For `controller.ino`: `ESP32 Dev Module`, Upload Speed `115200`.
   - For `camera.ino`: `AI Thinker ESP32-CAM`, PSRAM `Enabled`, Partition `Huge APP (3MB No OTA/1MB SPIFFS)`.

---

## 3. Complete Pin Mapping & Wiring

> **Warning:** ESP32 GPIOs use **3.3 V logic** only. Never apply 5 V to any ESP32 pin. All module breakout levels are **To Be Verified** with a multimeter before wiring.

```mermaid
flowchart LR
    PIR["PIR (GPIO27)"] --> ESP["Main ESP32 (controller.ino)"]
    VIB["Vibration (GPIO26 ISR)"] --> ESP
    I2C["VL53L1X 0x29 + MPU6050 0x68 (GPIO21 SDA, GPIO22 SCL)"] <--> ESP
    GPS["GPS UART1 (GPIO16 RX, GPIO17 TX)"] --> ESP
    GSM["SIM800L UART2 (GPIO32 RX, GPIO33 TX)"] <--> ESP
    BAT["Battery Divider (GPIO34 ADC1)"] --> ESP
    ESP -->|"GPIO25 (MOSFET Gate)"| BUZ["Warning Indicator"]
```

| Module / Signal | Module Pin | ESP32 GPIO | Notes |
|---|---|---|---|
| VL53L1X & MPU6050 | `SDA` / `SCL` | `GPIO21` / `GPIO22` | Shared 3.3 V I²C bus |
| PIR Motion Sensor | `OUT` | `GPIO27` | 15 s warmup (`PIR_WARMUP_MS`) + 80 ms debounce |
| Vibration Sensor | `DO` | `GPIO26` | Rising-edge ISR + 2 ms debounce |
| GPS Module | `TX` / `RX` | `GPIO16` / `GPIO17` | `Serial1` @ `9600` baud |
| SIM800L GSM | `TX` / `RX` | `GPIO32` / `GPIO33` | `Serial2` @ `9600` baud (use level interface if needed) |
| Warning Indicator | MOSFET Gate | `GPIO25` | Forced `LOW` on boot; 10 s max-on; 30 s cooldown |
| Battery Sense | Divider Out | `GPIO34` | ADC1 input-only (`BATTERY_DIVIDER_RATIO = 4.0`) |
| ESP32-CAM | Internal Camera | AI-Thinker Map | `PWDN=32`, `XCLK=0`, `SIOD=26`, `SIOC=27`, `Y2..Y9`, `VSYNC=25`, `HREF=23`, `PCLK=22` |

---

## 4. Power Distribution & Safety

- **SIM800L:** Dedicated **3.4–4.4 V (nominal 4.0 V, up to 2 A burst)** regulator with local decoupling — **never** power from the ESP32 3.3 V pin. Connect antenna before energizing.
- **Buzzer Driver:** Logic-level MOSFET/transistor with gate pull-down resistor so `GPIO25` stays `LOW` during reset.
- **Safe Power-Up Checklist:** Check common ground, verify no shorts, confirm `< 3.3 V` on `GPIO34`, power one rail at a time from a current-limited bench supply.

---

## 5. Code Structure & Configurable Settings

Both `.ino` files are organized into 10 numbered sections (`1. Required Libraries` through `10. Loop`). Key settings near the top of each file:
- `controller.ino`: `USB_BAUD_RATE` (`115200`), `GPS_BAUD_RATE` (`9600`), `GSM_BAUD_RATE` (`9600`), `BATTERY_DIVIDER_RATIO` (`4.0`), `BATTERY_CAL_SCALE` (`1.0`), `LOW_BATTERY_CUTOFF_V` (`11.5`), `SAMPLE_INTERVAL_MS` (`500`), `PIR_WARMUP_MS` (`15000`), `BUZZER_MAX_ON_MS` (`10000`), `BUZZER_COOLDOWN_MS` (`30000`), `HOST_COMM_TIMEOUT_MS` (`30000`).
  - Key functions: `initTofSensor()`, `initMpuSensor()`, `calibrateImuBaseline()`, `updatePirDebounce()`, `updateImuWindow()`, `updateSim800lStateMachine()`, `sendTelemetryJson()`, `setBuzzerSafe()`, `enforceBuzzerSafety()`.
- `camera.ino`: `WIFI_AP_SSID`, `WIFI_AP_PASSWORD`, `CAMERA_API_TOKEN`, `JPEG_QUALITY` (`12`).
  - Key functions: `initCameraModule()`, `isValidJpegBytes()`, `handleHealthRequest()`, `handleCaptureRequest()`, `tokensMatchConstantTime()`.

---

## 6. Building & Uploading (Arduino IDE & PlatformIO)

### Option A — Arduino IDE
Arduino IDE requires each `.ino` to be inside a folder matching its filename:
1. Create a local folder `controller/` and copy `esp32/controller.ino` into `controller/controller.ino`. Open in Arduino IDE, select `ESP32 Dev Module`, and click **Upload**.
2. Create a local folder `camera/` and copy `esp32/camera.ino` into `camera/camera.ino`. Edit `WIFI_AP_SSID`, `WIFI_AP_PASSWORD`, and `CAMERA_API_TOKEN`, tie `GPIO0` to `GND` on ESP32-CAM, select `AI Thinker ESP32-CAM`, click **Upload**, then remove `GPIO0` jumper and press **RST**.

### Option B — PlatformIO CLI
```powershell
cd esp32
pio run -e controller
pio run -e camera
# Upload to connected boards:
pio run -e controller -t upload
pio run -e camera -t upload
```

---

## 7. Serial Monitor & Individual Sensor Testing

Open Serial Monitor at **`115200` baud**:
- **Boot line:** `{"status":"boot","fw":"0.2.0","boot_id":"...","tof_ready":true,"mpu_ready":true}`
- **Telemetry line:** `{"seq":1,"fw":"0.2.0","boot_id":"...","pir":false,"vib_pulses":0,"bat_v":12.48,"tof_mm":null,"tof_valid":false,"accel":[0.012,-0.034,9.805],"imu_peak_res":0.042,"imu_rms_res":0.019,"gps_fix":null,"gps_age_ms":null,"gsm_reg":false,"gsm_csq":-1,"health":{"pir":false,"tof":true,"mpu":true,"gps":false}}`

**Bench sensor checks:**
1. **PIR:** Wait 15 s for `health.pir: true`, wave hand in front of lens → `pir: true`.
2. **Vibration:** Gently tap mounting surface → `vib_pulses > 0`.
3. **MPU6050:** Tap board → `imu_peak_res` spikes above `0.0`.
4. **VL53L1X:** Place target at 1 m → `tof_valid: true`, `tof_mm` ~ `1000`.
5. **GPS:** Place near window/outdoors → `gps_fix: [lat, lon]`, `health.gps: true`.
6. **Buzzer:** Type `BUZZER:ON` in Serial Monitor (if `bat_v >= 11.5`) → activates for max 10 s, then auto-offs.

---

## 8. Troubleshooting

| Symptom | Fix |
|---|---|
| `tof_ready: false` / `mpu_ready: false` | Check 3.3 V supply, `GPIO21`/`GPIO22`, and common ground. |
| `Failed to connect to ESP32` | Hold **BOOT** on DevKit or ground `GPIO0` on ESP32-CAM during upload. |
| `camera_ready: false` | Reseat ribbon cable, verify 5 V / >= 500 mA supply, enable PSRAM. |
| SIM800L resets on TX | Use dedicated 4.0 V / 2 A supply with decoupling capacitor and attached antenna. |

---

[← Back to Root README](../README.md) · [Backend README →](../backend/README.md) · [Circuit & Pins →](../docs/circuit.md)
