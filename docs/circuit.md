# Circuit, Pin Connections & Power Supply — AIRAVAT-SURAKSHA

> **Source of truth:** [../esp32/controller.ino](../esp32/controller.ino) and [../esp32/camera.ino](../esp32/camera.ino).  
> **Safety Notice:** ESP32 GPIOs use **3.3 V logic** only. Never apply 5 V directly to any ESP32 input pin. All unverified electrical assumptions and ratings are marked **To Be Verified**.

## Table of Contents
1. [Main ESP32 Pin Allocation](#1-main-esp32-pin-allocation)
2. [ESP32-CAM AI-Thinker Pin Allocation](#2-esp32-cam-ai-thinker-pin-allocation)
3. [Power Distribution & Voltage Compatibility](#3-power-distribution--voltage-compatibility)
4. [Battery ADC Calibration](#4-battery-adc-calibration)
5. [Safe Power-Up Procedure](#5-safe-power-up-procedure)

---

## 1. Main ESP32 Pin Allocation

| Subsystem | Module Pin | ESP32 GPIO | Interface / Notes |
|---|---|---|---|
| VL53L1X & MPU6050 | `SDA` | `GPIO21` | Shared 3.3 V I²C bus (`0x29` ToF, `0x68`/`0x69` IMU) |
| VL53L1X & MPU6050 | `SCL` | `GPIO22` | Shared 3.3 V I²C bus |
| PIR Motion Sensor | `OUT` | `GPIO27` | 3.3 V digital input; 15 s warmup + 80 ms debounce |
| Vibration Sensor | `DO` | `GPIO26` | Rising-edge ISR (`onVibrationPulse`) + 2 ms debounce |
| GPS Receiver | `TX` → ESP32 `RX1` | `GPIO16` | UART1 NMEA (`9600` baud assumed, To Be Verified) |
| GPS Receiver | `RX` ← ESP32 `TX1` | `GPIO17` | UART1 optional TX |
| SIM800L GSM | `TX` → ESP32 `RX2` | `GPIO32` | UART2 AT (`9600` baud; use level interface if needed) |
| SIM800L GSM | `RX` ← ESP32 `TX2` | `GPIO33` | UART2 AT |
| Warning Indicator / Buzzer | Driver Gate | `GPIO25` | Logic-level MOSFET/transistor + pull-down; forced `LOW` on boot |
| Battery Sense | Divider Output | `GPIO34` | ADC1 input-only (`BATTERY_DIVIDER_RATIO = 4.0`) |
| Python Host | USB Serial | UART0 (`115200`) | JSON telemetry & `BUZZER:` / `SMS:` / `PING` commands |

---

## 2. ESP32-CAM AI-Thinker Pin Allocation

Internal camera bus pins: `PWDN=32`, `RESET=-1`, `XCLK=0`, `SIOD=26`, `SIOC=27`, `Y2..Y9=5,18,19,21,36,39,34,35`, `VSYNC=25`, `HREF=23`, `PCLK=22`. For USB-TTL flashing, tie `GPIO0` to `GND` during reset, then remove the jumper to run.

---

## 3. Power Distribution & Voltage Compatibility

```mermaid
flowchart TD
    SOLAR["Solar Panel (To Be Verified)"] --> CC["Chemistry-Compatible Charge Controller"]
    CC --> BAT["Protected Battery Pack + BMS + Fuse + Disconnect"]
    BAT --> REG33["Regulated 3.3V / 5V Rails (ESP32, Sensors, GPS, CAM)"]
    BAT --> REG40["Dedicated SIM800L Regulator (3.4-4.4V, >= 2A Burst)"]
    BAT --> BUZ["Buzzer / Indicator Load Rail (MOSFET Switched)"]
    HOST["Python Host (if field-deployed)"] -.->|"Include Wh = V*I*h in budget"| BAT
```

- **SIM800L Supply:** Dedicated **3.4–4.4 V (nominal 4.0 V, up to 2 A burst)** regulator with local decoupling — **never** power from the ESP32 3.3 V pin.
- **Python Host Power:** If a Python-capable host is deployed on-site, measure its continuous power draw and include it in the daily Wh budget.

---

## 4. Battery ADC Calibration

1. Verify divider output stays strictly `< 3.3 V` at maximum pack voltage before connecting `GPIO34`.
2. Measure actual battery voltage $V_{\text{meter}}$ with a calibrated multimeter.
3. Read `bat_v` from `controller.ino` Serial telemetry.
4. Update `BATTERY_CAL_SCALE = V_meter / bat_v` at the top of `esp32/controller.ino`.

---

## 5. Safe Power-Up Procedure

1. Verify common ground continuity and check for short circuits before energizing.
2. Confirm no 5 V signal is wired to any 3.3 V ESP32 GPIO.
3. Power one subsystem at a time from a current-limited bench supply.
4. Connect the SIM800L antenna **before** powering the modem rail.
5. Confirm `GPIO25` stays `LOW` at boot/reset before attaching the buzzer load.

---

[← Back to Root README](../README.md)
