# Hardware Setup & Commissioning Checklist — AIRAVAT-SURAKSHA

> **Important:** Software verification does not validate physical wiring, RF performance, battery safety, or field readiness. Qualified personnel must inspect power protection, charging equipment, and outdoor electrical installation before field use.

## 1. Pre-Power Electrical & Wiring Inspection

- [ ] Common ground verified across main ESP32, sensors, GPS, SIM800L, and buzzer driver return.
- [ ] No 5 V signal connected directly to any 3.3 V ESP32 GPIO (`GPIO21`, `GPIO22`, `GPIO25`, `GPIO26`, `GPIO27`, `GPIO32`, `GPIO33`, `GPIO34`).
- [ ] SIM800L powered from dedicated 3.4–4.4 V (nominal 4.0 V, >= 2 A burst) regulator with local decoupling — NOT from ESP32 3.3 V pin.
- [ ] SIM800L antenna connected before powering modem.
- [ ] Buzzer driven via logic-level MOSFET/transistor with gate pull-down resistor (`GPIO25` forced `LOW` at boot).
- [ ] Battery pack has integrated BMS/protection, inline fuse near battery terminal, disconnect switch, and reverse-polarity protection.
- [ ] Battery voltage divider on `GPIO34` verified against multimeter using maximum pack voltage (`BAT_DIVIDER_RATIO` & `BAT_ADC_CAL_SCALE` calibrated).

## 2. Bench Assembly & Subsystem Verification

- [ ] Flash `controller` (`pio run -e controller -t upload`) and verify boot JSON (`fw`, `boot_id`, `tof_ready`, `mpu_ready`).
- [ ] Flash `camera` (`pio run -e camera -t upload`) after setting local credentials in `esp32/camera.ino` and verify `/health` and `/capture` with `X-Auth-Token`.
- [ ] Verify I²C sensors (`VL53L1X` at `0x29`, `MPU6050` at `0x68`/`0x69`) and confirm invalid ToF reads emit `null` (`tof_valid: false`).
- [ ] Verify PIR warmup (`15 s`) and debounce, plus vibration ISR pulse counting.
- [ ] Verify GPS NMEA fix outdoors/window and confirm fallback to `surveyed_location` when no fix is available.
- [ ] Verify SIM800L registration (`AT+CREG?`) and test SMS to consenting test recipient only.
- [ ] Verify buzzer remains OFF by default, activates only with `buzzer_policy_approved: true` on fresh verified events, and turns OFF within `<= 10 s` even if host disconnects.
- [ ] Verify Python host power consumption is included in the solar/battery energy worksheet (`Wh = V × I × h`).

## 3. Solar Energy Measurement Worksheet (Template — All Values To Be Verified)

| Subsystem | Measured Voltage (V) | Measured Current (A) | Duty Hours / Day (h) | Daily Energy (Wh) | Status |
|---|---:|---:|---:|---:|---|
| Python Host (if field-deployed) | TBD | TBD | 24.0 | TBD | To Be Verified |
| Main ESP32 + Sensors + GPS | TBD | TBD | 24.0 | TBD | To Be Verified |
| ESP32-CAM (idle + capture) | TBD | TBD | TBD | TBD | To Be Verified |
| SIM800L (idle + TX bursts) | TBD | TBD | TBD | TBD | To Be Verified |
| Buzzer (authorized human-side) | TBD | TBD | TBD | TBD | To Be Verified |
| **Total Daily Load** | — | — | — | **TBD** | **To Be Verified** |

## 4. Field Commissioning Gates (Conditional on Written Permission)

- [ ] Written permission obtained from relevant Forest Department division and land authority.
- [ ] Outdoor enclosure IP rating, cable glands, drip loops, and optical windows verified.
- [ ] System commissioned in silent observation mode first before enabling any operational alerts.
