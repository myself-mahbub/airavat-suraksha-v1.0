# 10 — Project timeline, conclusion and references

> **AIRAVAT-SURAKSHA** | Solar-Powered Smart Elephant Detection & Early-Warning System  
> Engineering documentation v1.0 — proposed design; implementation and performance are not independently verified.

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

## Documentation navigation

- [01 — Project Overview](01_PROJECT_OVERVIEW.md)
- [02 — Technology And Components](02_TECHNOLOGY_AND_COMPONENTS.md)
- [03 — Hardware Design](03_HARDWARE_DESIGN.md)
- [04 — Software And Programming](04_SOFTWARE_AND_PROGRAMMING.md)
- [05 — System Architecture And Workflow](05_SYSTEM_ARCHITECTURE_AND_WORKFLOW.md)
- [06 — Implementation And Development](06_IMPLEMENTATION_AND_DEVELOPMENT.md)
- [07 — Testing And Performance](07_TESTING_AND_PERFORMANCE.md)
- [08 — Safety Maintenance And Ethics](08_SAFETY_MAINTENANCE_AND_ETHICS.md)
- [09 — Future Scope And Expansion](09_FUTURE_SCOPE_AND_EXPANSION.md)
- [10 — Project Timeline Conclusion And References](10_PROJECT_TIMELINE_CONCLUSION_AND_REFERENCES.md) (this chapter)
