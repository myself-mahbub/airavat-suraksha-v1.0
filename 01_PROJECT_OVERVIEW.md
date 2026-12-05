# 01 — Project overview

> **AIRAVAT-SURAKSHA** | Solar-Powered Smart Elephant Detection & Early-Warning System  
> Engineering documentation v1.0 — proposed design; implementation and performance are not independently verified.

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

## Documentation navigation

- [01 — Project Overview](01_PROJECT_OVERVIEW.md) (this chapter)
- [02 — Technology And Components](02_TECHNOLOGY_AND_COMPONENTS.md)
- [03 — Hardware Design](03_HARDWARE_DESIGN.md)
- [04 — Software And Programming](04_SOFTWARE_AND_PROGRAMMING.md)
- [05 — System Architecture And Workflow](05_SYSTEM_ARCHITECTURE_AND_WORKFLOW.md)
- [06 — Implementation And Development](06_IMPLEMENTATION_AND_DEVELOPMENT.md)
- [07 — Testing And Performance](07_TESTING_AND_PERFORMANCE.md)
- [08 — Safety Maintenance And Ethics](08_SAFETY_MAINTENANCE_AND_ETHICS.md)
- [09 — Future Scope And Expansion](09_FUTURE_SCOPE_AND_EXPANSION.md)
- [10 — Project Timeline Conclusion And References](10_PROJECT_TIMELINE_CONCLUSION_AND_REFERENCES.md)
