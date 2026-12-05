# 08 — Safety, maintenance and ethics

> **AIRAVAT-SURAKSHA** | Solar-Powered Smart Elephant Detection & Early-Warning System  
> Engineering documentation v1.0 — proposed design; implementation and performance are not independently verified.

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

## Documentation navigation

- [01 — Project Overview](01_PROJECT_OVERVIEW.md)
- [02 — Technology And Components](02_TECHNOLOGY_AND_COMPONENTS.md)
- [03 — Hardware Design](03_HARDWARE_DESIGN.md)
- [04 — Software And Programming](04_SOFTWARE_AND_PROGRAMMING.md)
- [05 — System Architecture And Workflow](05_SYSTEM_ARCHITECTURE_AND_WORKFLOW.md)
- [06 — Implementation And Development](06_IMPLEMENTATION_AND_DEVELOPMENT.md)
- [07 — Testing And Performance](07_TESTING_AND_PERFORMANCE.md)
- [08 — Safety Maintenance And Ethics](08_SAFETY_MAINTENANCE_AND_ETHICS.md) (this chapter)
- [09 — Future Scope And Expansion](09_FUTURE_SCOPE_AND_EXPANSION.md)
- [10 — Project Timeline Conclusion And References](10_PROJECT_TIMELINE_CONCLUSION_AND_REFERENCES.md)
