# 03 — Hardware design

> **AIRAVAT-SURAKSHA** | Solar-Powered Smart Elephant Detection & Early-Warning System  
> Engineering documentation v1.0 — proposed design; implementation and performance are not independently verified.

## Architecture and assumptions
The proposed reference uses a classic ESP32-WROOM-based development board and a separate ESP32-CAM. It is a design starting point, not a validated schematic. Final board revisions, regulator ratings, connector pinouts and electrical limits are **To Be Verified**. Do not connect batteries or modules until a qualified team member has reviewed the schematic.

```mermaid
flowchart TD
 P[Solar panel] --> C[Chemistry-compatible charge controller]
 C --> B[Protected rechargeable battery]
 B --> F[Fuse and disconnect]
 F --> R[Regulated controller and sensor rails]
 F --> M[Dedicated modem regulator]
 F --> V[Camera and buzzer supply rails]
 R --> E[Main ESP32]
 R --> S[Sensor modules and GPS]
 M --> G[SIM800L]
 V --> K[ESP32-CAM]
 V --> Z[Buzzer driver and buzzer]
```

## Proposed controller pin allocation
| Signal | ESP32 pin | Connection / constraint |
|---|---|---|
| I²C SDA | GPIO21 | VL53L1X and MPU6050 SDA |
| I²C SCL | GPIO22 | Both sensor SCL pins |
| PIR input | GPIO27 | Verified 3.3 V-compatible output |
| Vibration input | GPIO26 | Digital comparator output assumed |
| GPS RX | GPIO16 | GPS TX via compatible level interface |
| GPS TX | GPIO17 | GPS RX, optional if receiver configuration is needed |
| GSM RX | GPIO32 | Modem TX via appropriate level interface |
| GSM TX | GPIO33 | Modem RX via appropriate level interface |
| Buzzer command | GPIO25 | MOSFET gate/driver input, with default-off pull-down |
| Battery measurement | GPIO34 | Protected ADC1 divider input; input-only pin |
| Camera control | Local Wi-Fi | No GPIO connection needed; authenticated local request |

GPIO numbers are not physical header positions. GPIO16/17 availability depends on board/module (some PSRAM-equipped boards reserve them). Avoid boot-strapping pins and flash-connected pins for this assignment. USB serial remains for debug. On classic ESP32, ADC2 conflicts with Wi-Fi in common configurations; use ADC1 for battery measurement. Verify all mappings against the actual schematic.

## Circuit design and wiring
1. Connect all non-isolated signal circuit grounds to a common reference. Route modem and buzzer return currents directly to the power distribution point, not through sensor traces.
2. Connect I²C modules in parallel. Confirm pull-up voltage is 3.3 V compatible and combined pull-up resistance is appropriate; multiple breakout pull-ups are in parallel. Start with short wires and verify rise time if problems occur.
3. Verify PIR and vibration output voltage with a meter/scope before GPIO connection. Use an appropriate level shifter or divider when necessary; never apply 5 V to an ESP32 input.
4. Connect UART TX to RX and RX to TX. Choose a level interface from the selected module documentation, particularly for SIM800L. Connect antennas before modem operation.
5. Power the ESP32-CAM independently using its documented board input. Configure its own programming adapter and boot procedure; release boot mode before normal operation.
6. Use a logic-level MOSFET or suitable transistor for the buzzer. Connect load to its rated rail, switch the return, and provide a gate/base network and default-off resistor. Add suppression for inductive loads as required by the buzzer type. Verify output is off during boot and reset.
7. For battery sensing, calculate divider ratio using maximum possible pack voltage, not nominal voltage. Keep ADC input within limits including transients. Calibrate readings against a meter and consider divider standby loss.

## Power supply and voltage regulation
| Branch | Design intent | Verification |
|---|---|---|
| Main board | Use documented board power input or regulated 3.3 V as supported | Rail tolerance, USB backfeed protection |
| Sensors | Compatible regulated supply and logic | Each breakout schematic |
| GPS | Selected receiver board rating | Startup current and UART levels |
| SIM800L | Dedicated rail near manufacturer recommended voltage | Bare module design commonly specifies 3.4–4.4 V, nominal 4.0 V, bursts up to 2 A; exact board requirements To Be Verified |
| Camera | Separate stable board-rated rail | Capture and radio peak current |
| Buzzer | Load-rated rail and driver | Current and safe default state |

Do not power SIM800L from an ESP32 3.3 V pin or an arbitrary 5 V adapter. Provide short, low-resistance wiring and manufacturer-recommended local decoupling. Measure voltage at the modem during SMS transmission with an oscilloscope where available. A supply rated for average current alone may fail during bursts.

## Solar charging and battery management
Use a charge controller rated for the selected panel open-circuit voltage, charge current and battery chemistry. Use a protected battery pack with compatible BMS/protection, overcurrent fuse near the battery, disconnect switch, reverse-polarity protection and low-voltage cutoff. A BMS is not a substitute for a charge controller. Verify charging temperature limits, cable ratings, battery ventilation requirements and simultaneous charge/load behavior. Do not assemble unprotected loose lithium cells for field installation.

### Energy sizing method
Measure average and peak loads in standby, camera capture, modem registration, SMS and alert states. **If the Python-capable host is part of a field-deployed node, its continuous power draw (e.g., SBC/laptop rail) must be explicitly measured and included in the daily Wh budget.** Convert each to watt-hours (Wh): `energy = voltage × current × hours`. Sum daily load energy, including standby and converter losses; avoid double-counting losses if measured at battery input.

Illustrative example only (not a project measurement): a 2 W average load uses 48 Wh/day. For two days of autonomy, 80% usable battery fraction and 90% discharge-path efficiency, nominal storage is `48 × 2 / (0.8 × 0.9) = 133.3 Wh`. At nominal 12.8 V this corresponds to about 10.4 Ah before extra margin. With 3 equivalent peak-sun hours and 70% solar-to-load efficiency, theoretical panel size is `48 / (3 × 0.7) = 22.9 W`, before recharge and seasonal margin. Every example assumption is **To Be Verified**; this is not a procurement recommendation.

## Environmental enclosure
Use an outdoor enclosure with documented ingress rating appropriate to the surveyed environment; drilling holes may invalidate its rating. Fit cable glands, strain relief, drip loops and a suitable condensation-control vent. Keep optics clear and test cover-window effects on ToF and PIR separately. Separate battery and RF/optical sections as needed; avoid solar overheating and wildlife entanglement. Mount securely without damaging trees or obstructing wildlife routes. Lightning/surge protection and grounding require site-specific professional design.

## Pre-power inspection
Check continuity, polarity, shorts, fuse selection, connector retention, rail voltages under dummy load and output-default states. Power one subsystem at a time using a current-limited bench supply. Record the final schematic revision, wiring photo and measured rail values before integrated testing.

## Documentation navigation

- [01 — Project Overview](01_project_overview.md)
- [02 — Technology And Components](02_technology.md)
- [03 — Hardware Design](03_hardware_design.md) (this chapter)
- [04 — Software And Programming](04_software_design.md)
- [05 — System Architecture And Workflow](05_architecture.md)
- [06 — Implementation And Development](06_implementation.md)
- [07 — Testing And Performance](07_testing.md)
- [08 — Safety Maintenance And Ethics](08_safety.md)
- [09 — Future Scope And Expansion](09_future_scope.md)
- [10 — Project Timeline Conclusion And References](10_conclusion.md)
