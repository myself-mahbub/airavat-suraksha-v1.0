# AIRAVAT-SURAKSHA

![Python](https://img.shields.io/badge/Python-3.12%2B-3776AB?logo=python&logoColor=white)
![ESP32](https://img.shields.io/badge/ESP32-Arduino%20C%2B%2B-E7352C?logo=espressif&logoColor=white)
![PlatformIO](https://img.shields.io/badge/PlatformIO-6.9.0-FF7F00?logo=platformio&logoColor=white)
![Status](https://img.shields.io/badge/Status-Bench%20Prototype-blue)

> **Solar-Powered Smart Elephant Detection & Early-Warning System**  
> A local-first, human-verified IoT prototype for detecting candidate wildlife motion near forest-border settlements (such as Alipurduar and the Dooars) and notifying authorized responders.

---

## Table of Contents
1. [Project Introduction](#1-project-introduction)
2. [System Architecture & Workflows](#2-system-architecture--workflows)
3. [Requirements](#3-requirements)
4. [Complete Installation Guide](#4-complete-installation-guide)
5. [Hardware Setup](#5-hardware-setup)
6. [Firmware Installation](#6-firmware-installation)
7. [Running the Complete System](#7-running-the-complete-system)
8. [Repository Structure & Configuration Reference](#8-repository-structure--configuration-reference)
9. [Testing & Troubleshooting](#9-testing--troubleshooting)
10. [Limitations, Safety & Documentation](#10-limitations-safety--documentation)

---

## 1. Project Introduction

- **Problem Statement:** Human–elephant conflict near forest-border villages and agricultural areas poses risks to residents, crops, and elephants, especially in darkness or poor communications.
- **Objectives:** Build a reproducible, non-harmful bench prototype combining multi-sensor motion detection, authenticated camera evidence capture, human-in-the-loop verification, GPS location fallback, authorized SMS alerting, and safety-interlocked local human-side warning.
- **Key Features:**
  - Single-sensor candidate triggering with multi-sensor corroboration priority (`PIR`, `Vibration`, `MPU6050`, `VL53L1X`).
  - Strict event lifecycle (`MONITORING → SUSPECTED → REVIEW_PENDING → VERIFIED | REJECTED | UNVERIFIED`) with SQLite WAL persistence, migrations, and audit history.
  - Authenticated ESP32-CAM JPEG capture with SOI/EOI validation, SHA-256 hashes, and atomic writes.
  - Nonblocking SIM800L AT state machine with crash-safe `SENDING` recovery (`UNKNOWN` on ambiguous timeout).
  - Safety-interlocked warning indicator (disabled by default; boot-off, max-on timer, cooldown, low-battery & host-timeout cutoffs).
- **Current Status:** Software runtime, dashboard, tests (`25` passing), simulator, and PlatformIO firmware builds are implemented and verified. Physical hardware wiring, RF/optical field tests, and solar sizing remain **To Be Verified** on actual hardware.

---

## 2. System Architecture & Workflows

```mermaid
flowchart LR
    subgraph Node["Hardware Node (ESP32)"]
        S["PIR, Vibration, MPU6050, VL53L1X, GPS"] --> C["Main ESP32 (esp32/controller.ino)"]
        C <-->|UART2 AT| M["SIM800L GSM"]
        C -->|GPIO25 MOSFET| B["Human-Side Buzzer"]
        CAM["ESP32-CAM (esp32/camera.ino)"]
    end
    subgraph Host["Python Host (backend/main.py)"]
        C <-->|"USB Serial JSON (115200)"| RT["runtime.py + bridge.py"]
        RT <-->|"HTTP GET /capture"| CAM
        RT <--> ENG["engine.py + database.py (SQLite)"]
        ENG <--> SRV["server.py (127.0.0.1:8080)"]
        SRV <--> UI["Local REST API / frontend/"]
    end
```

1. **Sensor Detection:** `controller.ino` samples sensors every `500 ms` and sends JSON over USB Serial. `engine.py` rejects malformed/NaN packets and creates a `SUSPECTED` event on credible triggers.
2. **Camera Verification:** `CameraCaptureWorker` fetches a JPEG from `camera.ino` (`/capture`), transitioning the event to `REVIEW_PENDING` (or `UNVERIFIED` on failure). An authorized responder confirms or rejects via `frontend/`.
3. **SMS & Safety Workflow:** Confirmed (`VERIFIED`) events queue persistent SMS records in `sms_alerts` (`QUEUED → SENDING → SUBMITTED / FAILED / UNKNOWN / EXPIRED`). The local buzzer activates only if `buzzer.policy_approved` is `true`, battery is healthy, and the event is fresh.

---

## 3. Requirements

- **Hardware:** Main ESP32 DevKit, ESP32-CAM AI-Thinker, PIR sensor, Vibration sensor, MPU6050, VL53L1X, u-blox GPS, SIM800L + 4 V/2 A supply, battery + BMS + solar panel + charge controller, buzzer + MOSFET driver, Python-capable host.
- **Software:** Windows 10/11 or Linux, **Python 3.12+**, `pyserial >= 3.5`, `pytest` (for tests), **Arduino IDE 2.x** (`esp32` core `2.0.17`) or **PlatformIO** (`espressif32 @ 6.9.0`).
- **Arduino Libraries:** `VL53L1X @ 1.3.1`, `Adafruit MPU6050 @ 2.2.9`, `TinyGPSPlus @ 1.1.0`.

---

## 4. Complete Installation Guide

### Windows PowerShell
```powershell
# 1. Clone & enter repository
git clone https://github.com/myself-mahbub/airavat-suraksha.git
cd airavat-suraksha

# 2. Create & activate Python virtual environment
python -m venv .venv
.\.venv\Scripts\Activate.ps1

# 3. Install Python dependencies
python -m pip install -r backend\requirements.txt pytest

# 4. Prepare local configuration (git-ignored)
copy backend\config.example.json backend\config.json

# 5. Validate configuration & initialize SQLite database
python backend\main.py --config backend\config.json --validate-only
python backend\main.py --config backend\config.json --integrity-check
```

### Linux / macOS
```bash
git clone https://github.com/myself-mahbub/airavat-suraksha.git
cd airavat-suraksha
python3 -m venv .venv
source .venv/bin/activate
pip install -r backend/requirements.txt pytest
cp backend/config.example.json backend/config.json
python backend/main.py --config backend/config.json --validate-only
```

Before running in **hardware mode**, edit `backend/config.json`:
- `serial.port`: `"AUTO"`, `"COM3"` (Windows), or `"/dev/ttyUSB0"` (Linux)
- `camera.base_url` & `camera.auth_token`: must match `esp32/camera.ino`
- `server.auth_token`: set a strong local token (`>= 12` characters)
- `alerts.authorized_recipients`: consenting test phone numbers in E.164 format (e.g. `"+91..."`)
- `surveyed_location`: `[lat, lon]` fallback coordinates when GPS has no fix

---

## 5. Hardware Setup

- Connect sensors, GPS (`GPIO16`/`17`), SIM800L (`GPIO32`/`33`), battery divider (`GPIO34`), and buzzer MOSFET driver (`GPIO25`) per [docs/circuit.md](docs/circuit.md) and [docs/components.md](docs/components.md).
- **Power Requirements:** ESP32 GPIOs are **3.3 V only**. Power SIM800L from a dedicated **3.4–4.4 V (nominal 4.0 V, 2 A burst)** regulator.
- **Safe Power-Up:** Check continuity and polarity, connect SIM800L antenna first, power one rail at a time on a current-limited supply, and verify `GPIO25` stays `LOW` on boot.

---

## 6. Firmware Installation

See [esp32/README.md](esp32/README.md) for full wiring, sensor tests, and troubleshooting:
1. Install **Arduino IDE 2.x** and add `https://espressif.github.io/arduino-esp32/package_esp32_index.json` in Preferences → install **`esp32` 2.0.17** in Boards Manager.
2. Install `VL53L1X` (`1.3.1`), `Adafruit MPU6050` (`2.2.9`), and `TinyGPSPlus` (`1.1.0`) in Library Manager.
3. Copy `esp32/controller.ino` into a folder named `controller/controller.ino`, select `ESP32 Dev Module` + your COM port, and **Upload**.
4. Copy `esp32/camera.ino` into `camera/camera.ino`, set `WIFI_AP_SSID`, `WIFI_AP_PASSWORD`, and `CAMERA_API_TOKEN`, select `AI Thinker ESP32-CAM`, tie `GPIO0` to `GND`, **Upload**, then remove jumper and press **RST**.
5. **Or with PlatformIO:** `cd esp32` → `pio run -e controller -t upload` and `pio run -e camera -t upload`.
6. Open Serial Monitor at **`115200` baud** to confirm JSON boot output.

---

## 7. Running the Complete System

- **Simulation Mode (Default Safe Mode):** Ensure `"mode": "simulation"` in `backend/config.json`, then run `python backend\main.py --config backend\config.json`. Open `http://127.0.0.1:8080` in your browser.
- **Hardware Mode:** Set `"mode": "hardware"`, configure non-default tokens (`>= 12` chars), connect Main ESP32 via USB and host Wi-Fi to ESP32-CAM AP, then run:
  ```powershell
  python backend\main.py --config backend\config.json
  ```
- **Operations:** Check device health (`Overview` tab), review candidate images (`Live Events` tab → `Confirm Elephant` / `Reject`), test SMS only with consenting recipients (`alerts.test_mode: true`), and press `Ctrl+C` for graceful shutdown.

---

## 8. Repository Structure & Configuration Reference

```text
AIRAVAT-SURAKSHA/
├── frontend/               # Optional frontend directory (reserved)
├── backend/                # main.py, engine.py, database.py, server.py, tests/, migrations/, README.md
├── esp32/                  # controller.ino, camera.ino, platformio.ini, README.md
├── docs/                   # Complete project documentation (10 chapters, components, circuit, architecture & checklists)
├── .github/workflows/      # ci.yml
├── README.md / .gitignore
```

Key config blocks in `backend/config.example.json`: `mode`, `node_id`, `site_label`, `surveyed_location`, `serial`, `camera`, `server`, `alerts`, `buzzer`, `detection`, `database`, `classifier`, `logging`.

---

## 9. Testing & Troubleshooting

```powershell
python -m pytest backend\tests -v
python backend\simulate.py --scenario all
```

- **Serial port busy / not found:** Close Arduino Serial Monitor before starting `backend/main.py`.
- **`hardware mode requires a non-default ...`:** Replace placeholder tokens in `backend/config.json`.
- **Dashboard `401 Unauthorized`:** Ensure the token entered at sign-in matches `server.auth_token`.

---

## 10. Limitations, Safety & Documentation

- **Limitations:** Requires a Python-capable host; standalone ESP32-only field operation is not implemented. Physical hardware and field metrics remain **To Be Verified**.
- **Safety:** Passive monitoring only — never add electric shocks, traps, or animal pursuit. Keep `buzzer.policy_approved: false` until authorized.
- **Section Guides:** [Backend README](backend/README.md) · [ESP32 README](esp32/README.md) · [Architecture](docs/architecture.md) · [Hardware Checklist](docs/hardware_checklist.md)
