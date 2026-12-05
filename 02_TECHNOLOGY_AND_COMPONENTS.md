# 02 — Technology and components

> **AIRAVAT-SURAKSHA** | Solar-Powered Smart Elephant Detection & Early-Warning System  
> Engineering documentation v1.0 — proposed design; implementation and performance are not independently verified.

## Component selection principle
The following is a proposed bill of materials (BOM), not a purchase record. Quantities describe one prototype. Exact breakout board, vendor, revision, cost, electrical ratings and availability are **To Be Verified** before ordering. A chip datasheet does not automatically describe a third-party breakout board.

| Item | Qty. | Function | Interface / selection note |
|---|---:|---|---|
| ESP32 development board | 1 | Main controller | I²C, GPIO, UART; classic ESP32 DevKit assumed |
| VL53L1X breakout | 1 | Close-range distance measurement | I²C; choose documented 3.3 V-compatible carrier |
| MPU6050 breakout | 1 | Acceleration and rotation measurement | I²C; rigid mounting required |
| PIR module | 1 | Detect changes in infrared radiation | Digital output; outdoor suitability To Be Verified |
| Vibration sensor | 1 | Independent candidate trigger | Digital comparator or analog sensor, model To Be Verified |
| ESP32-CAM | 1 | Capture evidence | Separate firmware; local Wi-Fi proposed |
| GPS/GNSS receiver | 1 | Node position and time | UART NMEA; exact model To Be Verified |
| SIM800L | 1 | 2G GSM SMS | UART, dedicated supply and antenna |
| Solar panel and controller | 1 each | Generate and manage charging | Sized using measured loads and site conditions |
| Rechargeable battery and protection | 1 set | Energy storage | Chemistry, capacity and BMS To Be Verified |
| Buzzer and driver | 1 set | Human-side local warning | Transistor/MOSFET controlled, not directly driven by GPIO |
| Enclosure, mounts, fuses, converters, cables | 1 set | Environmental and electrical protection | Ratings determined during design review |

## ESP32 microcontroller
The ESP32 executes firmware, reads signals, maintains event state, controls outputs and coordinates communications. GPIO is a general-purpose digital pin; I²C is a shared two-wire bus; UART is a serial connection between devices. The proposed controller uses 3.3 V logic. Do not assume pins tolerate 5 V. Select a board with accessible UART pins, sufficient GPIO and documented supply input.

## VL53L1X Time-of-Flight sensor
The sensor emits infrared light and estimates distance from travel time. ST advertises a maximum ranging capability of up to 4 m under suitable conditions; this is not a guaranteed outdoor detection distance. Sunlight, rain, window contamination, target angle and field of view reduce practical performance. Read range status as well as distance; invalid readings must be ignored. The common seven-bit I²C address is 0x29 (the corresponding eight-bit write address is 0x52). Use it for near-zone corroboration, never as the sole elephant detector. See ST reference in chapter 10.

## MPU6050 inertial measurement unit
This device combines a three-axis accelerometer with a three-axis gyroscope. The accelerometer measures acceleration including gravity; the gyroscope measures angular velocity. It can detect movement of its mounting structure or a coupled surface, but cannot reliably identify elephant footsteps without validated mounting and data. Common I²C addresses are 0x68 or 0x69 depending on AD0. Establish a baseline and record wind, vehicle and handling noise. Exact breakout supply and pull-ups: To Be Verified.

## PIR sensor
Passive infrared sensing detects changes in thermal radiation across a lens pattern. It does not measure distance or determine animal species, and a stationary animal may not trigger it. Warm weather, sun-heated objects and moving vegetation can affect detection. Select a documented module and verify startup stabilization, output voltage, range and weather protection.

## Separate vibration sensor
A low-cost switch/comparator module can report local shaking. It is not equivalent to a calibrated ground seismic detector. Its mounting, sensitivity, contact bounce and output type must be verified. If reliable long-distance footstep sensing is needed, investigate a geophone or suitable seismic transducer in a later phase.

## ESP32-CAM
A camera-equipped ESP32 board can capture JPEG frames. Board pin mapping, camera model, PSRAM and power requirements depend on the selected revision. Capture does not imply species recognition. Initial review can be manual on a local network; automatic inference needs a tested model and compute budget. Night imagery is an unresolved requirement; do not assume the standard camera sees elephants in darkness.

## GPS/GNSS module
A receiver such as a documented u-blox-based module may provide position and UTC time through NMEA serial messages. Exact model is To Be Verified. Fix acquisition depends on sky visibility. The device reports the node position, not the position of the elephant. Fixed surveyed coordinates can be a labeled fallback when a fresh fix is unavailable.

## GSM SIM800L
SIM800L is a 2G GSM/GPRS modem, not LTE. It exchanges AT commands with the ESP32 to register on a network and submit SMS. Its supply needs substantial transient current and appropriate UART level compatibility. Verify 2G service at the actual site with the intended SIM before buying deployment units. If unsupported, select a locally compatible LTE modem with SMS support and revise the electrical and firmware design.

## Solar and battery
The photovoltaic panel converts sunlight to electricity; a charge controller manages energy transfer to a rechargeable battery. The battery supplies nighttime and cloudy-period demand. Regulators provide stable rails for sensors, camera and modem. Choose a protected pack and chemistry-compatible controller; capacity and panel wattage must follow measured energy use.

## Buzzer
An active buzzer emits a tone when powered; a passive buzzer requires a waveform. The prototype may use a quiet bench indicator. Outdoor audible alerts are disabled until authorities approve placement, sound level, duration and purpose. A driver prevents excessive GPIO current.

## Procurement checklist
- Record manufacturer, part number, revision, datasheet and supplier.
- Confirm pinout, supply limits, logic levels, connectors and operating conditions.
- Check modem network availability and camera low-light suitability before committing.
- Buy documented modules and suitable protection components; keep receipts and identify alternatives.

## Documentation navigation

- [01 — Project Overview](01_PROJECT_OVERVIEW.md)
- [02 — Technology And Components](02_TECHNOLOGY_AND_COMPONENTS.md) (this chapter)
- [03 — Hardware Design](03_HARDWARE_DESIGN.md)
- [04 — Software And Programming](04_SOFTWARE_AND_PROGRAMMING.md)
- [05 — System Architecture And Workflow](05_SYSTEM_ARCHITECTURE_AND_WORKFLOW.md)
- [06 — Implementation And Development](06_IMPLEMENTATION_AND_DEVELOPMENT.md)
- [07 — Testing And Performance](07_TESTING_AND_PERFORMANCE.md)
- [08 — Safety Maintenance And Ethics](08_SAFETY_MAINTENANCE_AND_ETHICS.md)
- [09 — Future Scope And Expansion](09_FUTURE_SCOPE_AND_EXPANSION.md)
- [10 — Project Timeline Conclusion And References](10_PROJECT_TIMELINE_CONCLUSION_AND_REFERENCES.md)
