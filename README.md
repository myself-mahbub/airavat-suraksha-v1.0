# AIRAVAT-SURAKSHA

> Solar-Powered Smart Elephant Detection & Early-Warning System  
> Engineering documentation v1.0 — proposed design; implementation and performance are not independently verified.

## Table of Contents

- [01 — Project overview](#01-project-overview)
- [02 — Technology and components](#02-technology-and-components)
- [03 — Hardware design](#03-hardware-design)
- [04 — Software and programming](#04-software-and-programming)
- [05 — System architecture and workflow](#05-system-architecture-and-workflow)
- [06 — Implementation and development](#06-implementation-and-development)
- [07 — Testing and performance](#07-testing-and-performance)
- [08 — Safety, maintenance and ethics](#08-safety-maintenance-and-ethics)
- [09 — Future scope and expansion](#09-future-scope-and-expansion)
- [10 — Project timeline, conclusion and references](#10-project-timeline-conclusion-and-references)

---

# 01 — Project overview

## Introduction
AIRAVAT-SURAKSHA is a proposed solar-powered Internet of Things (IoT) system for detecting possible elephant activity near forest-border settlements and notifying authorized responders. IoT means physical devices that sense conditions, process information and communicate with other devices or people. The project combines low-cost embedded electronics with non-harmful wildlife monitoring.

## Problem statement
Human–elephant conflict in Alipurduar and the Dooars region can threaten residents, agricultural crops, property and elephants. Darkness, vegetation, limited communications and delayed reporting make timely warnings difficult. The project addresses detection and notification, not physical control of animals. Regional context and existing conservation initiatives are linked in the references chapter.

## Proposed solution
A stationary monitoring node uses PIR, a vibration detector, an MPU6050 and a VL53L1X distance sensor to identify candidate motion. An ESP32 coordinates these inputs and requests an ESP32-CAM image. An elephant-specific verification step distinguishes a suspected event from a verified event. GPS provides the monitoring node location, and a SIM800L modem is proposed for SMS. A local buzzer is intended for human warning only, subject to safety approval. Solar generation and rechargeable storage support remote operation.

**Critical design boundary:** motion sensors do not identify species. A camera alone does not classify elephants; an authorized reviewer or validated classifier is necessary. The short-range ToF sensor is a close-range supplementary detector, not a forest-scale radar. A single prototype cannot guarantee coverage or prevent every encounter.

## Objectives
1. Build a bench prototype demonstrating sensor acquisition and event recording.
2. Implement camera triggering, verification states, location reporting and authorized test alerts.
3. Measure detection accuracy, false alarms, notification latency, energy consumption and availability.
4. Develop safe operating procedures with Forest Department and community representatives before field use.
5. Establish a modular foundation for a future multi-node network.

## Proposed location
Forest-border villages and agricultural areas in Alipurduar and the Dooars, West Bengal. The exact site, mounting height, sensing zone, access arrangements, sunlight, mobile coverage and permission are **To Be Verified** through a joint site survey. Do not publish sensitive wildlife locations.

## Beneficiaries
| Beneficiary | Intended benefit |
|---|---|
| Local residents | Earlier awareness and time to follow official safety advice |
| Farmers | Opportunity to avoid unsafe encounters and seek authorized assistance |
| Forest Department | Time-stamped event information for response coordination |
| Elephants and other wildlife | Reduced pressure from unexpected encounters, if the system proves effective |
| Rural communities | Potential renewable-powered monitoring infrastructure |

## Scope and status
| Capability | Current status |
|---|---|
| Project concept and documentation | Defined in this package |
| Hardware procurement and assembly | Planned; completion To Be Verified |
| Firmware and camera verification | Proposed; not implemented or tested in this package |
| SMS and buzzer alerts | Planned; delivery and safety To Be Verified |
| Solar autonomy | Planned; sizing and measurements To Be Verified |
| Outdoor pilot | Conditional on tests and written permission |
| Regional deployment | Future scope, not committed |

## Expected outcomes
A working prototype is the immediate target. Expected longer-term benefits include timely alerts, faster authorized response, improved human safety, crop protection and safer coexistence. These are hypotheses rather than measured outcomes. The system supplements existing Forest Department procedures and must never be treated as proof that an area is safe when no alert appears.

## Team learning path
Begin with component functions, then learn interfaces and power design. Develop one subsystem at a time, integrate using simulated events, document evidence, and request an independent review before any field trial. Suggested roles are hardware/power, firmware, camera/data, testing and liaison/safety; one member may hold several roles, but approvals should be independently reviewed.

---

# 02 — Technology and components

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

---

# 03 — Hardware design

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
Measure average and peak loads in standby, camera capture, modem registration, SMS and alert states. Convert each to watt-hours (Wh): `energy = voltage × current × hours`. Sum daily load energy, including standby and converter losses; avoid double-counting losses if measured at battery input.

Illustrative example only (not a project measurement): a 2 W average load uses 48 Wh/day. For two days of autonomy, 80% usable battery fraction and 90% discharge-path efficiency, nominal storage is `48 × 2 / (0.8 × 0.9) = 133.3 Wh`. At nominal 12.8 V this corresponds to about 10.4 Ah before extra margin. With 3 equivalent peak-sun hours and 70% solar-to-load efficiency, theoretical panel size is `48 / (3 × 0.7) = 22.9 W`, before recharge and seasonal margin. Every example assumption is **To Be Verified**; this is not a procurement recommendation.

## Environmental enclosure
Use an outdoor enclosure with documented ingress rating appropriate to the surveyed environment; drilling holes may invalidate its rating. Fit cable glands, strain relief, drip loops and a suitable condensation-control vent. Keep optics clear and test cover-window effects on ToF and PIR separately. Separate battery and RF/optical sections as needed; avoid solar overheating and wildlife entanglement. Mount securely without damaging trees or obstructing wildlife routes. Lightning/surge protection and grounding require site-specific professional design.

## Pre-power inspection
Check continuity, polarity, shorts, fuse selection, connector retention, rail voltages under dummy load and output-default states. Power one subsystem at a time using a current-limited bench supply. Record the final schematic revision, wiring photo and measured rail values before integrated testing.

---

# 04 — Software and programming

## Development approach
Develop separate firmware for the main ESP32 and ESP32-CAM. Use Arduino C++ for the prototype; PlatformIO is recommended for reproducible team builds. All examples are proposed scaffolding, not tested firmware. Exact versions, APIs and board profiles are **To Be Verified** and pinned after a successful build.

## Arduino IDE setup
1. Install Arduino IDE from the official Arduino site and the Espressif ESP32 board package using its installation guide.
2. Select the exact board and serial port; upload a serial-print example first.
3. Install the libraries below using Library Manager where available. Run each vendor example independently.
4. For ESP32-CAM select the exact board and camera pin mapping; follow its documented flashing procedure. Check capture with a local test image.
5. Record IDE, board core, compiler and library versions in the project repository. Do not commit Wi-Fi credentials or recipient numbers.

## PlatformIO setup
Install VS Code and the PlatformIO extension (or PlatformIO Core). Create a project with separate environments for controller and camera. Example controller configuration, with dependency versions intentionally not fixed until compatibility testing:

```ini
[env:controller]
platform = espressif32
board = esp32dev
framework = arduino
monitor_speed = 115200
lib_deps =
    pololu/VL53L1X
    adafruit/Adafruit MPU6050
    mikalhart/TinyGPSPlus
```

Use `pio run`, `pio run -t upload` and `pio device monitor`. Verify dependency identifiers and pin versions after first successful compilation. Keep controller and camera source trees separated using project directories or explicit build filters. The Espressif camera driver is included with the Arduino ESP32 core; verify the selected environment.

## Libraries
| Library | Role |
|---|---|
| Wire | I²C communication |
| Pololu VL53L1X | Ranging and status |
| Adafruit MPU6050, Unified Sensor, BusIO | IMU readings and support dependencies |
| TinyGPSPlus | NMEA parsing |
| HardwareSerial | Separate UART channels for GPS and GSM |
| WiFi / HTTPClient / WebServer as applicable | Local camera request and review interface |
| esp_camera.h | Camera capture on the camera board |
| Preferences or LittleFS | Small persistent configuration / event queue |

## Suggested software modules
| Module | Responsibility |
|---|---|
| SensorManager | Sample and validate sensors, detect disconnected devices |
| EventDetector | Debounce, baseline filtering, corroboration and state transitions |
| CameraClient | Authenticated capture request, timeout, result ID |
| VerificationService | Authorized reviewer decision or validated classifier result |
| LocationService | Fresh GPS fix or labeled surveyed-node fallback |
| AlertManager | SMS queue, retry, deduplication and safe buzzer control |
| PowerMonitor | Voltage monitoring and low-power policy |
| EventStore | Persistent event records, recovery and diagnostics |

## Sensor processing
Use monotonic timestamps (`millis()` with wrap-safe elapsed comparisons). For PIR, debounce and allow startup stabilization. For vibration, count pulses within a window and reject repeated switch bounce. For MPU6050, estimate a rolling quiet baseline and calculate acceleration magnitude `sqrt(ax² + ay² + az²)`; subtract the baseline or use a suitable high-pass filter. Compare RMS or peak residual over a window to a calibrated threshold. Reject invalid ToF range status and use a short median filter on valid readings. Store missing measurements as unknown, not zero.

### Detection policy
Any credible sensor trigger can request a camera frame; corroboration raises priority but should not be an absolute requirement because short-range ToF or ground vibration may miss elephants. Candidate events are not verified detections. Thresholds, sample rates, cooldowns and capture timeouts are configurable and **To Be Verified** from labeled observations. Tune on development data, then evaluate on a separate test set.

```text
loop:
  update sensor health, power, GPS and modem state
  acquire samples on scheduled intervals
  if credible motion and no matching active event:
      persist new event ID; state = SUSPECTED
      request camera capture asynchronously
  if image available:
      request authorized verification; state = REVIEW_PENDING
  if reviewer confirms elephant (or approved classifier qualifies):
      persist VERIFIED decision and evidence ID
      enqueue authorized SMS; apply approved buzzer policy
  if review rejects: mark REJECTED; no public alert
  if camera/review unavailable or deadline expires:
      mark UNVERIFIED; send labeled private advisory if authorized
  service alert queue and diagnostics without blocking sampling
  expire buzzer by timer; merge duplicate events; feed watchdog
```

## Camera verification
For bench use, the main controller can create a password-protected local Wi-Fi access point; the camera joins and serves a protected snapshot endpoint. An authorized reviewer connects locally and records a decision through the controller interface. Remote manual review is not provided by SMS alone. A field design needs either a validated edge classifier or a reliable, secure image transfer/review path. Use unique event IDs, bounded image sizes, request authentication and timeouts. No open internet camera stream. Local Wi-Fi authentication alone does not replace application authorization; production transport security is To Be Verified.

Train or select a model only after assembling lawful labeled day/night images of elephants, people, cattle, vegetation and empty scenes. Evaluate false negatives and false positives separately. ESP32-CAM inference capacity and night performance are To Be Verified; a separate edge processor may be required. Until validation, do not label model output as confirmed elephant presence.

## GPS integration
Use a dedicated UART and continuously parse NMEA bytes. Check fix validity and age before attaching coordinates. Example UART mapping: `Serial1.begin(9600, SERIAL_8N1, 16, 17);` where 9600 is an assumed receiver setting, To Be Verified. Save surveyed fixed coordinates after approval; if both GPS and fallback are unavailable, label location unknown. GPS time may be used when valid; otherwise label time quality.

## GSM and SMS integration
Use the second hardware UART with explicit pin assignment, e.g. `Serial2.begin(9600, SERIAL_8N1, 32, 33);` (baud To Be Verified). Typical AT-command sequence:

```text
AT                 -> OK
AT+CPIN?           -> SIM ready
AT+CREG?           -> inspect registration status
AT+CSQ             -> inspect signal quality
AT+CMGF=1          -> text mode
AT+CMGS="<authorized-number>" -> wait for > prompt
<message><Ctrl-Z>  -> wait for +CMGS and OK or error
```

Parse unsolicited modem messages independently. Registration, submission and actual recipient delivery are distinct. Use bounded retries and backoff; after an ambiguous send timeout record UNKNOWN rather than endlessly resending. Persist queue state across resets. Confirm local SIM plan supports SMS and 2G. Test only with consenting recipients. Keep messages short and distinguish verified from suspected events.

## Reliability and security
Use nonblocking timers and watchdog recovery. Store event IDs and send status before side effects. Reset buzzer to off on boot; do not replay old audible alerts after reboot. Log firmware version, reset reason, battery and sensor status without storing secrets. Use restricted configuration access, signed or otherwise authenticated update procedures, rollback and separate development/test configuration. Begin with continuous sensing; consider deep sleep only after proving wake sources and detection coverage.

---

# 05 — System architecture and workflow

## System context
The monitoring node is stationary. It senses physical activity, collects image evidence, records node location and communicates with authorized responders. The human response remains under Forest Department procedures. There is no automated animal deterrent or tracking of an elephant's exact position.

```mermaid
flowchart LR
 A[PIR] --> E[Main ESP32]
 B[Vibration sensor] --> E
 C[MPU6050] --> E
 D[VL53L1X] --> E
 G[GPS receiver] --> E
 E <-->|Authenticated local Wi-Fi| K[ESP32-CAM]
 K --> V[Authorized review or validated classifier]
 V --> E
 E --> L[Persistent event log]
 E --> M[SIM800L]
 M --> O[Authorized Forest Department recipients]
 E --> Z[Approved human-side buzzer driver]
 P[Solar and battery subsystem] --> E
 P --> K
 P --> M
```

## Event lifecycle
```mermaid
stateDiagram-v2
 [*] --> Monitoring
 Monitoring --> Suspected: Candidate trigger
 Suspected --> ReviewPending: Image available
 Suspected --> Unverified: Capture failed
 ReviewPending --> Verified: Authorized confirmation
 ReviewPending --> Rejected: Non-elephant
 ReviewPending --> Unverified: Review timeout
 Verified --> AlertQueued
 AlertQueued --> Submitted: Modem accepts SMS
 AlertQueued --> SendUnknown: Ambiguous failure
 AlertQueued --> SendFailed: Retry exhausted
 Submitted --> Closed
 SendUnknown --> Closed: Reconciliation or escalation
 SendFailed --> Closed: Record and escalate
 Unverified --> Closed: Private advisory if permitted
 Rejected --> Closed
 Closed --> Monitoring
```

## Detection and verification sequence
```mermaid
sequenceDiagram
 participant S as Sensors
 participant E as Main ESP32
 participant C as ESP32-CAM
 participant R as Authorized reviewer
 participant G as GSM modem
 participant O as Authorized recipient
 S->>E: Candidate motion
 E->>E: Persist event ID and sensor evidence
 E->>C: Capture request with event ID
 C-->>E: Image reference or error
 E->>R: Present image for review
 alt Elephant confirmed
 R-->>E: Verified decision
 E->>G: Submit location and event SMS
 G-->>E: Submission status
 G-->>O: SMS via mobile network if delivered
 E->>E: Apply approved buzzer policy
 else Rejected or unavailable
 R-->>E: Rejected or unverified status
 E->>E: Log outcome and handle permitted advisory
 end
```

## Data contract
| Field | Meaning |
|---|---|
| event_id, node_id | Unique event and provisioned node identity |
| observed_at, time_quality | UTC observation time or explicit unknown/estimated quality |
| sensor_summary | Validated distance, PIR, vibration and acceleration features |
| image_ref | Restricted evidence identifier or capture failure |
| verification_status | SUSPECTED, REVIEW_PENDING, VERIFIED, REJECTED or UNVERIFIED |
| verifier_id, model_version | Reviewer identity or approved model version, as applicable |
| location, location_source | Node coordinates and GPS/surveyed/unknown label |
| sms_status | QUEUED, SUBMITTED, DELIVERED if supported, FAILED or UNKNOWN |
| battery_state, firmware_version | Operational context |

## SMS workflow
On verification, build an event message using the authorized contact list. Include the node/site identifier, event ID, time, verification status and location as permitted. Example for a synthetic test: `TEST AIRAVAT N01 E0042: elephant verified (simulation). Node location: approved site ID. Follow official instructions.` Real coordinates are restricted to authorized recipients. Public or community warnings must be approved and use safe instructions rather than inviting people to investigate.

The modem attempts registration and sends queued alerts. Retry only bounded, clearly failed submissions. Record network acceptance separately from delivery. Where delivery reports are supported, reconcile them; otherwise use recipient acknowledgment during tests. If communications fail, log the fault locally and use a pre-agreed response channel; do not assume someone received the message.

## Buzzer workflow
The buzzer is normally off. A verified event may activate a limited-duration warning only if the local policy has been approved, the device is healthy and the alert is not stale. For bench tests use a quiet indicator. The timer must shut it off independently of modem success; reset and fault states default to off. Do not use it as an elephant deterrent or install it where sound may provoke animals.

## Failure behavior
| Failure | Response |
|---|---|
| Sensor invalid | Flag degraded coverage, continue available inputs |
| Camera unavailable | Preserve suspected status; authorized private advisory if policy permits |
| GPS no fix | Use labeled surveyed node location or unknown |
| GSM unavailable | Queue bounded retries, log and escalate through approved fallback |
| Low battery | Report degraded status when possible, preserve essential sensing, apply cutoff safely |
| Restart | Recover queue, default buzzer off, do not replay stale alerts |
| Reviewer unavailable | Keep event unverified; never silently convert to verified |

A heartbeat/health message is proposed for future field operations. Silence may mean no detection, poor coverage or device failure; it is never an all-clear signal.

---

# 06 — Implementation and development

## Development principles
Build a bench demonstration before outdoor hardware. All work below is planned. Keep a version-controlled schematic, BOM, firmware, calibration record and test evidence. Use a current-limited supply and supervised electrical work. Do not use live elephants for prototype experiments.

## Step-by-step build
| Step | Work | Exit evidence |
|---|---|---|
| 1 | Assign roles, approve scope and safety boundaries | Requirements and risk register |
| 2 | Select exact modules and check site network feasibility | Datasheets, BOM and compatibility matrix |
| 3 | Draw schematic and review power budget | Reviewed schematic and pin map |
| 4 | Flash main ESP32 and verify serial logs | Build/upload log |
| 5 | Connect I²C sensors separately, then together | Address scan and labeled readings |
| 6 | Add PIR and vibration inputs | Debounced controlled-motion logs |
| 7 | Test camera board independently | Local sample JPEG and capture latency |
| 8 | Integrate authenticated local camera request and manual review | Event ID linked to image and decision |
| 9 | Test GPS and GSM separately on correct supply rails | Fix log and consenting-recipient SMS receipt |
| 10 | Integrate event state machine and quiet buzzer | Verified/rejected/timeout scenario logs |
| 11 | Measure loads and design solar/battery subsystem | Energy worksheet and reviewed protection plan |
| 12 | Assemble enclosure and perform regression tests | Wiring photo, environmental checks and test report |

## Assembly procedure
Label connectors and use the pin allocation in the hardware chapter. Disconnect power before rewiring. Check rail voltage before adding each module, then verify signal levels. Keep sensor cables short for I²C and separate RF/power wiring from sensitive inputs. Secure connectors, add strain relief and mount the vibration sensors consistently. Record the actual arrangement because changing mounting alters sensitivity. Use dummy targets, controlled movement and synthetic verification decisions for initial integration.

## Installation process (conditional)
1. Obtain written permission and agree with Forest Department personnel on monitoring purpose, access, responders and alert wording.
2. Survey mobile coverage, solar exposure, flooding, terrain, vegetation, animal routes and safe maintenance access. Do not obstruct corridors.
3. Select a protected node location and a human-side alert location. Document detection-zone blind spots and obtain approval of placement.
4. Complete bench acceptance and review outdoor enclosure, battery safety and communication fallback.
5. Install with authorized staff, verify orientation, node coordinates and weather seals, and commission in silent observation mode.
6. Evaluate passive performance; enable operational alerts only after approved acceptance criteria are met. Record handover and removal plan.

## Six-week prototype timeline
| Week | Activities | Deliverable |
|---|---|---|
| 1 | Planning, role allocation, component selection, risk review | BOM draft and schematic |
| 2 | Procurement and compatibility verification | Received component register |
| 3 | ESP32 and sensor connection, calibration | Sensor subsystem evidence |
| 4 | Camera, GPS and GSM integration | Image/fix/SMS demonstration |
| 5 | Solar design, battery and buzzer connection | Measured energy and protected power system |
| 6 | End-to-end testing and improvements | Prototype report and go/no-go review |

## Five-month real-life timeline
| Month | Activities | Gate |
|---|---|---|
| 1 | Site survey, consultation and permission | Written approval and survey |
| 2 | Field design revision, procurement and safety review | Approved design and installation plan |
| 3 | Outdoor installation and silent commissioning | Installation acceptance |
| 4 | Passive field testing and monitoring | Labeled field observations |
| 5 | Improvements, alert-policy review and maintenance planning | Pilot evaluation and next-stage decision |

The five-month plan begins only after successful prototype tests and authorization. Timelines are estimates, not commitments; procurement, seasonal conditions, permission and verification readiness can extend them.

## Team handover
Record actual part numbers, wiring revision, firmware commit, library versions, configuration defaults, calibration method, test results, unresolved issues and authorized maintenance contacts. A new team member should be able to reproduce the bench build without relying on verbal instructions. Keep credentials and precise sensitive site details outside public documentation.

---

# 07 — Testing and performance

## Test strategy and status
No measured test results were supplied. All tests below are **Planned / To Be Verified**. Use controlled targets, simulated events and consenting recipients first. Do not approach or lure wildlife for tests. Separate calibration observations from final evaluation data. Use a reference clock and independent observer or approved reference camera for ground truth.

## Test matrix
| ID | Test | Procedure | Expected behavior (not measured) |
|---|---|---|---|
| T01 | I²C communication | Scan bus, disconnect each module in turn | Expected addresses; missing device flagged |
| T02 | ToF | Compare against measured target distances, angles and lighting | Valid distance and status; invalid readings rejected |
| T03 | MPU6050 | Record stationary baseline, controlled taps and wind-like disturbance | Detect local changes; avoid claiming species |
| T04 | PIR | Observe warm moving target, empty scene and startup | Stable trigger after warm-up; log false triggers |
| T05 | Vibration | Apply repeatable safe vibration and no-motion intervals | Debounced pulses and baseline noise recorded |
| T06 | Camera | Capture day, dim light, backlight and obstructed scenes | Usable evidence or explicit failure |
| T07 | Verification | Present labeled elephant/non-elephant images and unavailable-review scenario | Correct status routing; unverified not confirmed |
| T08 | GPS | Compare fix with known location, obstruct sky and age fix | Fresh location or labeled fallback |
| T09 | GSM | Test registration, SMS receipt, no-network and ambiguous timeout | Correct status, bounded retries, no uncontrolled duplicates |
| T10 | Buzzer | Simulate verified, rejected, reset and stuck-task scenarios | Quiet bench indicator only on approved path, timed off |
| T11 | Solar | Measure panel/controller energy under changing light | Safe charge behavior; energy recorded |
| T12 | Battery | Run representative load from full charge to safe cutoff | Runtime measured; safe cutoff and recovery |
| T13 | Power peaks | Measure rail during capture and SMS | No out-of-limit voltage or unexpected reset |
| T14 | Recovery | Power-cycle during capture and send queue | Event recovery; stale buzzer not replayed |
| T15 | Enclosure | Inspect seals, condensation and temperature under safe test conditions | No harmful ingress or overheating |
| T16 | End-to-end | Run verified, rejected, unverified and degraded scenarios | Correct event log, location, notification and output |
| T17 | Field shadow mode | Authorized passive observations versus reference | Labeled events, misses and false alarms measured |
| T18 | Privacy/security | Unauthorized review request, secret scan, log deletion test | Access denied, no leaked secrets, retention enforced |

## Measurement procedures
### Sensor and camera tests
Use a tape measure for ToF reference and report valid range coverage in actual lighting, not just indoor accuracy. Record sample time, status, target and environmental condition. Mount vibration sensors as intended and repeat tests after remounting. Evaluate camera image usability, capture success rate and latency. For night testing use lawful reference imagery or safe controlled scenes; a normal camera may fail in low light.

### GPS and SMS tests
Record fix age, location source, time to first fix and error against a known reference. For SMS, timestamp candidate detection, verification, modem submission and actual recipient receipt. Record signal condition and failure type. Test loss of coverage without exposing real emergency contacts to simulated messages. Confirm recovery and deduplication after restarts.

### Solar and backup tests
Measure current and voltage at battery input/output and integrate Wh over time. Include idle, sensor activity, camera capture, registration, repeated bounded SMS attempts and buzzer load. Use safe cutoff rather than discharging cells below rated limits. Compare measured daily harvest with demand over representative weather; cloudy-season performance remains To Be Verified. Test battery capacity using a supervised protected load and documented manufacturer limits.

## Performance metrics
| Metric | Calculation / reporting |
|---|---|
| Recall / sensitivity | TP / (TP + FN) |
| Precision | TP / (TP + FP) |
| False alerts per node-day | False verified alerts / monitored node-days |
| Candidate trigger rate | Candidate events / monitored hours |
| Verification coverage | Events with usable decision / candidate events |
| SMS delivery rate | Unique alerts received / unique alerts intended for delivery |
| Alert latency | Recipient receipt time minus ground-truth event time; report median, p95 and maximum |
| Availability | Healthy monitoring time / scheduled monitoring time |
| Battery autonomy | Hours of operation before safe low-voltage cutoff |
| Daily energy balance | Harvested usable Wh minus consumed Wh |

TP is a correctly detected elephant event, FP a non-elephant event incorrectly classified, and FN an observed elephant event missed. Define matching time/zone windows before evaluation. Exclude neither failures nor unverified events silently: report them separately and explain metric denominators. If a denominator is zero, report not applicable. Report sample counts, weather, day/night strata and uncertainty; do not claim accuracy from a few demonstrations.

## Acceptance gates
Bench safety, sensor health, event-state correctness, authorized recipient handling, no stale buzzer replay, protection and recovery must pass before outdoor installation. Quantitative recall, false-alert, latency, availability and autonomy targets are **To Be Verified** and agreed with the supervisor and Forest Department before collecting final field data. Operational deployment requires evidence that warning time is useful for the actual site, not merely that an SMS can be sent.

## Troubleshooting
| Symptom | Likely checks |
|---|---|
| I²C no devices | Power, ground, pin mapping, pull-ups and address |
| ToF inconsistent outdoors | Range status, sunlight, window contamination, target angle |
| Constant motion triggers | PIR stabilization, vibration coupling, wind and threshold calibration |
| Camera fails | Board profile, PSRAM, supply sag, credentials, optics |
| GPS no fix | Antenna, sky visibility, baud, NMEA validity |
| Modem resets | Rail droop, cable resistance, decoupling, burst current |
| SMS fails | SIM balance/service, 2G registration, number format, AT response |
| Battery drains quickly | Standby loads, retries, regulator losses, panel shading |
| Buzzer stays on | Driver wiring, default pull-down, timer and watchdog |

## Test record template
Record test ID, date, operator, firmware commit, hardware revision, setup, environmental conditions, expected outcome, actual readings, evidence reference, PASS/FAIL/BLOCKED and corrective action. Retest after fixes and retain failures for traceability. No PASS may be recorded without evidence.

---

# 08 — Safety, maintenance and ethics

## Human safety and response
The node is a supplementary warning system, not a life-safety guarantee. Residents should follow official Forest Department advice, avoid approaching elephants, and never investigate a detection alone. Agree on alert wording, responsible contacts, acknowledgment and fallback procedures before field activation. Silence is not proof of safety. Do not publicize exact elephant locations or encourage crowds to gather.

## Elephant and wildlife safety
Use passive sensing and non-harmful monitoring. Do not use electric shocks, traps, barriers, bait, pursuit or deliberate animal exposure. The buzzer is for people and may itself disturb wildlife; its placement, volume, duration and permission are **To Be Verified**. Keep field audible output disabled until approved. Avoid bright flash or unvalidated illumination near wildlife. Do not cut vegetation or attach hardware to trees without permission. Mount equipment away from movement paths and prevent loose cables or debris.

## Electrical and environmental safety
Use rated protected battery packs, chemistry-compatible charging equipment, fuses, insulation and secure connectors. Avoid short circuits, reverse polarity, direct sun overheating and water ingress. Disconnect power before servicing; solar panels can remain energized in daylight. Follow the battery manufacturer's temperature and transport instructions. Stop work on swelling, leakage, unusual heat, damaged wiring or enclosure ingress; isolate only if safe and seek trained assistance. Field grounding and lightning protection must be designed by competent personnel. Avoid maintenance during storms or wildlife activity.

## Permissions and governance
Before any outdoor deployment, identify the relevant Forest Department division and land authority, obtain written site permission and agree on access, data ownership, installation/removal, alert contacts, operating hours and incident escalation. Any required wildlife, land, radio/device or privacy approvals are To Be Verified with responsible authorities. Do not assume a student project is exempt. No permissions are claimed as obtained.

## Data privacy and security
Collect only evidence needed for verification. Avoid camera views of homes or private areas. Use consented recipient lists, restrict image access and exact coordinates, and remove unnecessary personal identifiers. Encrypt communication and storage where supported; otherwise restrict access and document residual risk before field use. Store secrets separately from source code. Use unique credentials per node and revoke access when members leave. Retention period, lawful basis, signage and deletion procedures must be agreed with authorities and applicable requirements. Do not upload unapproved wildlife imagery to public model-training services.

## Risk register
| Hazard | Mitigation | Residual issue |
|---|---|---|
| Missed elephant | Independent triggers, validation, no all-clear claim | Coverage remains limited |
| False alert | Verification, deduplication, clear status | Reviewer/model errors possible |
| Sound disturbance | Disabled by default, human-side approved policy | Wildlife response To Be Verified |
| Power failure | Protected supply, monitoring, maintenance | Extended cloudy periods |
| Network loss | Queue and authorized fallback | SMS cannot be guaranteed |
| Sensitive location leak | Access control, restricted logs | Requires ongoing governance |
| Unsafe field access | Authorized escorts and stop-work rules | Site-specific hazards |

## Maintenance schedule (proposed)
| Frequency | Task |
|---|---|
| Each operating day remotely where feasible | Review heartbeat, battery, queue failures and sensor health |
| Weekly or as approved | Check logs and investigate degraded nodes without unsafe access |
| Monthly or site-approved interval | Authorized inspection of mounts, seals, optics, panel and cables |
| After storms or incidents | Inspect when authorities confirm safe access; retest affected systems |
| Before firmware release | Bench regression, backup configuration, approval and rollback check |
| At battery end of service | Replace with compatible protected pack and recycle responsibly |

## Incident and update procedure
Disable affected outputs when unsafe, notify responsible staff, preserve restricted evidence, and document failure and corrective action. Do not restart field alerts until the responsible reviewer approves. Version firmware and configuration together, test changes on a spare node, maintain rollback and record the update. Revalidate detection after sensor relocation, threshold changes, camera replacement or environmental changes. Decommission by authorized removal and appropriate electronics/battery disposal.

---

# 09 — Future scope and expansion

## Expansion principle
Scale only after the prototype and a permitted pilot demonstrate useful warning performance, safe operations and maintainability. The original goal is an affordable location-based network across Alipurduar and the Dooars, not an uncontrolled surveillance system. All expansion features are proposed.

## Technical improvements
| Improvement | Reason | Dependency |
|---|---|---|
| Outdoor-rated PIR or thermal imaging | Improve night/environmental performance | Site validation and non-disturbance review |
| Geophone or calibrated seismic sensor | Investigate ground-borne signals beyond simple vibration switches | Labeled field research |
| Longer-range suitable sensing | Reduce dependence on close-range ToF | Safety, cost and coverage assessment |
| Edge AI classifier | Reduce review delay | Lawful dataset, independent accuracy and compute validation |
| LTE or other approved communication | Address 2G coverage risk | Carrier/site survey and modem redesign |
| Energy optimization | Improve autonomy | Measured load profile and wake-coverage tests |
| Remote health monitoring | Identify outages promptly | Secure network and operations ownership |

## Multi-node network
Assign every node a unique identity and approved site identifier. Record firmware, configuration and health separately. Each node should retain local event handling if the central service is unavailable. Use authenticated event uploads, unique event IDs, bounded retries and encrypted transport where supported. SMS can remain an independent authorized fallback, but SIM800L data service and secure protocol support require verification or replacement.

```mermaid
flowchart LR
 A[Node A] --> G[Secure ingestion gateway]
 B[Node B] --> G
 C[Node C] --> G
 G --> Q[Event validation and deduplication]
 Q --> D[Restricted event database]
 D --> H[Authorized dashboard]
 Q --> N[Approved notification service]
 N --> R[Forest Department response teams]
 H --> O[Health and maintenance workflow]
```

## Central alert system
A future backend receives event records, validates node identity, deduplicates event IDs, stores evidence under access policy and displays node status on a restricted dashboard. The system can show event time, verification, battery, last heartbeat and communications health. A map should display monitoring node coordinates to authorized personnel, not claim an animal's precise trajectory. Maintain role-based access, audit logs, backups and a restore drill. Define acknowledgment and escalation so operators can tell whether a warning was received and acted on.

## Location-based monitoring network
Use Forest Department observation reports and approved surveys to prioritize sites with frequent conflict, adequate response time, suitable connectivity and safe access. Consider detection-zone overlap, seasonal vegetation and terrain. Multiple node events may suggest activity across an area, but association is uncertain; avoid asserting individual elephant identity or movement paths without independent evidence. Do not publish corridor locations to the general public.

## Staged expansion roadmap
| Stage | Scope | Gate |
|---|---|---|
| A | One controlled prototype | Bench evidence and design review |
| B | One permitted passive field node | Permission, safety and field metrics |
| C | Small multi-node pilot | Approved alert protocol and maintenance capacity |
| D | Central service and supervised operations | Security, recovery and acknowledgment tests |
| E | Additional approved sites in Alipurduar/Dooars | Independent impact evaluation and funding |

Node count, coverage radius, capital cost and recurring operating cost are To Be Verified. Budget for hardware, installation, connectivity, replacement batteries, travel, monitoring and maintenance, not just sensors. Compare total cost per monitored site and per useful alert before expansion.

## Long-term vision
Create a responsibly operated early-warning network that supports community safety and elephant conservation. Share aggregate, non-sensitive performance information with stakeholders. Evaluate social outcomes with independent evidence and revise or remove systems that cause disturbance, false reassurance or disproportionate maintenance burdens.

---

# 10 — Project timeline, conclusion and references

## Complete project timeline
The project has a proposed six-week prototype phase followed by a conditional five-month field phase. The dates are relative to project kickoff and approval, not actual completed milestones.

| Phase | Period | Deliverable / decision |
|---|---|---|
| Prototype planning | Week 1 | Scope, BOM, risk review |
| Procurement | Week 2 | Documented components |
| Sensor development | Week 3 | Independent sensor evidence |
| Communication and imaging | Week 4 | Camera, GPS, SMS tests |
| Power and output | Week 5 | Protected solar/battery and quiet buzzer tests |
| Integration | Week 6 | Regression evidence and prototype decision |
| Field preparation | Month 1 | Site survey and written permission |
| Field engineering | Month 2 | Revised hardware and procurement |
| Installation | Month 3 | Silent commissioning |
| Pilot observation | Month 4 | Ground-truth and reliability evidence |
| Evaluation | Month 5 | Improvements and authorized operational decision |

```mermaid
flowchart LR
 A[Weeks 1-2: plan and procure] --> B[Weeks 3-4: sensors and communications]
 B --> C[Weeks 5-6: power and integrated tests]
 C --> D{Prototype accepted?}
 D -->|No| B
 D -->|Yes| E[Months 1-2: permissions and field design]
 E --> F{Permission and safety approval?}
 F -->|No| G[Remain in controlled testing]
 F -->|Yes| H[Month 3: silent installation]
 H --> I[Months 4-5: pilot and evaluation]
 I --> J{Field acceptance?}
 J -->|No| K[Improve or remove]
 J -->|Yes| L[Consider supervised expansion]
```

## Prototype / pilot implementation
1. Build a solar-powered model using ESP32, VL53L1X, MPU6050, PIR, vibration sensor, camera, GPS, GSM and buzzer.
2. Integrate detection, image capture, review states, node location and authorized test alerts.
3. Test controlled scenarios for detection, verification, GPS, SMS, output and power behavior.
4. Install at a selected elephant-prone location only with written permission and successful bench testing; start silently.
5. Evaluate detection misses, false alerts, energy autonomy, alert delivery, environmental reliability and safety before deciding on operational deployment.

**Expected outcome:** a working solar-powered early-warning prototype. This is a development target, not evidence of a completed build or successful pilot.

## Future roadmap and unresolved decisions
| Decision | Status / owner suggestion |
|---|---|
| Exact module variants and schematic | To Be Verified — hardware lead |
| Field-effective sensing range and mounting | To Be Verified — test lead and Forest Department |
| Night imaging and automatic verification model | To Be Verified — camera/firmware lead |
| 2G site service or alternative modem | To Be Verified — communications lead |
| Panel, battery and protection sizing | To Be Verified — power lead |
| Buzzer policy and community response | To Be Verified — authorized officials |
| Privacy, retention and field permission | To Be Verified — liaison/safety lead |
| Acceptance targets and budget | To Be Verified — team and supervisor |

## Conclusion and expected social impact
AIRAVAT-SURAKSHA offers a practical educational platform for embedded systems, renewable energy, sensor fusion and responsible conservation technology. If validated and operated safely, it could support earlier awareness and more coordinated response in forest-border communities. A reduction in injuries, crop damage or conflict cannot be claimed without longitudinal evidence and comparison with existing practices. The immediate success criterion is a reproducible, safely tested prototype with transparent limitations.

## Official datasheets and learning references
The links below are manufacturer, government, official project or library documentation starting points. Obtain the revision matching purchased hardware. External pages can change; the package verification checks local Markdown links, not permanent availability of external resources. No third-party reference is evidence that this project has been built.

| Ref | Resource | Use |
|---|---|---|
| R1 | [Espressif technical documents](https://www.espressif.com/en/support/documents/technical-documents/esp32-) | ESP32 datasheet, hardware design and board documentation |
| R2 | [Arduino ESP32 documentation](https://docs.espressif.com/projects/arduino-esp32/en/latest/) | Board setup, GPIO, UART, I²C and firmware |
| R3 | [ST VL53L1X official product and datasheet page](https://www.st.com/en/imaging-and-photonics-solutions/vl53l1x.html) | Ranging limits, electrical specifications and optical integration |
| R4 | [TDK InvenSense MPU6050 document search](https://www.invensense.tdk.com/en-us/search-result?query=6050) | Product specification and register map; retrieve matching revision |
| R5 | [Panasonic PIR documentation](https://industrial.panasonic.com/ww/products/pt/papirs/documents) | PIR principles and example manufacturer specifications; selected module may differ |
| R6 | [Espressif camera driver](https://github.com/espressif/esp32-camera) | Camera initialization, board pin mapping and frame capture |
| R7 | [u-blox NEO-M8 product documentation](https://www.u-blox.com/en/product/neo-m8-series) | Example GNSS receiver family; exact purchased module To Be Verified |
| R8 | [SIMCom manufacturer website](https://www.simcom.com/) | Obtain SIM800L Hardware Design and SIM800 Series AT Command Manual for actual revision; direct official document URL To Be Verified |
| R9 | [SIMCom SIM800L Hardware Design — third-party hosted copy](https://www.manualslib.com/manual/1747481/Simcom-Sim800l.html?page=20) | Manufacturer-authored power design guidance; confirm against official revision |
| R10 | [PlatformIO Espressif32 documentation](https://docs.platformio.org/en/stable/platforms/espressif32.html) | Reproducible firmware builds |
| R11 | [Pololu VL53L1X Arduino library](https://github.com/pololu/vl53l1x-arduino) | Sensor examples and API |
| R12 | [Adafruit MPU6050 library](https://registry.platformio.org/libraries/adafruit/Adafruit%20MPU6050) | IMU examples and dependencies |
| R13 | [TinyGPSPlus repository](https://github.com/mikalhart/TinyGPSPlus) | NMEA parsing examples |
| R14 | [Arduino software](https://www.arduino.cc/en/software) | IDE installation |
| R15 | [Wildlife Institute of India human–elephant conflict reports](https://wii.gov.in/news/human_elephant_conflict_reports) | Regional conflict context and prioritization |
| R16 | [JICA West Bengal technology pilot](https://www.jica.go.jp/english/about/dx/project/detail/1569305_68029.html) | Relevant independent early-warning pilot in Jhargram; not AIRAVAT results |
| R17 | [West Bengal forest biodiversity project proof of concept](https://wbfbcccr.in/poc.php) | Regional conservation technology context |
| R18 | [Mermaid documentation](https://mermaid.js.org/) | Render and maintain diagrams |

For the vibration module, buzzer, battery, panel, charge controller, regulators and exact ESP32-CAM breakout, the official datasheets cannot be selected until the model numbers are known. Add the matching manufacturer documents to this reference table after procurement; do not substitute generic seller specifications. For battery and installation safety, follow the selected manufacturer's instructions and the approved site-specific electrical design.


