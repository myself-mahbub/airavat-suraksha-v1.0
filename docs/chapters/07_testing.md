# 07 — Testing and performance

> **AIRAVAT-SURAKSHA** | Solar-Powered Smart Elephant Detection & Early-Warning System  
> Engineering documentation v1.0 — proposed design; implementation and performance are not independently verified.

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
| SMS submission rate | Unique alerts accepted by modem (`SUBMITTED` + `DELIVERED`) / unique alerts intended for delivery |
| SMS delivery rate | Unique alerts with confirmed recipient receipt (`DELIVERED`) / unique alerts intended for delivery (reported separately from submission; `0` or `N/A` when delivery receipts are unavailable) |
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

## Documentation navigation

- [01 — Project Overview](01_project_overview.md)
- [02 — Technology And Components](02_technology.md)
- [03 — Hardware Design](03_hardware_design.md)
- [04 — Software And Programming](04_software_design.md)
- [05 — System Architecture And Workflow](05_architecture.md)
- [06 — Implementation And Development](06_implementation.md)
- [07 — Testing And Performance](07_testing.md) (this chapter)
- [08 — Safety Maintenance And Ethics](08_safety.md)
- [09 — Future Scope And Expansion](09_future_scope.md)
- [10 — Project Timeline Conclusion And References](10_conclusion.md)
