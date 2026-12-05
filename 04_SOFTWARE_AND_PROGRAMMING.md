# 04 — Software and programming

> **AIRAVAT-SURAKSHA** | Solar-Powered Smart Elephant Detection & Early-Warning System  
> Engineering documentation v1.0 — proposed design; implementation and performance are not independently verified.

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

## Documentation navigation

- [01 — Project Overview](01_PROJECT_OVERVIEW.md)
- [02 — Technology And Components](02_TECHNOLOGY_AND_COMPONENTS.md)
- [03 — Hardware Design](03_HARDWARE_DESIGN.md)
- [04 — Software And Programming](04_SOFTWARE_AND_PROGRAMMING.md) (this chapter)
- [05 — System Architecture And Workflow](05_SYSTEM_ARCHITECTURE_AND_WORKFLOW.md)
- [06 — Implementation And Development](06_IMPLEMENTATION_AND_DEVELOPMENT.md)
- [07 — Testing And Performance](07_TESTING_AND_PERFORMANCE.md)
- [08 — Safety Maintenance And Ethics](08_SAFETY_MAINTENANCE_AND_ETHICS.md)
- [09 — Future Scope And Expansion](09_FUTURE_SCOPE_AND_EXPANSION.md)
- [10 — Project Timeline Conclusion And References](10_PROJECT_TIMELINE_CONCLUSION_AND_REFERENCES.md)
