# 05 — System architecture and workflow

> **AIRAVAT-SURAKSHA** | Solar-Powered Smart Elephant Detection & Early-Warning System  
> Engineering documentation v1.0 — proposed design; implementation and performance are not independently verified.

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

## Documentation navigation

- [01 — Project Overview](01_PROJECT_OVERVIEW.md)
- [02 — Technology And Components](02_TECHNOLOGY_AND_COMPONENTS.md)
- [03 — Hardware Design](03_HARDWARE_DESIGN.md)
- [04 — Software And Programming](04_SOFTWARE_AND_PROGRAMMING.md)
- [05 — System Architecture And Workflow](05_SYSTEM_ARCHITECTURE_AND_WORKFLOW.md) (this chapter)
- [06 — Implementation And Development](06_IMPLEMENTATION_AND_DEVELOPMENT.md)
- [07 — Testing And Performance](07_TESTING_AND_PERFORMANCE.md)
- [08 — Safety Maintenance And Ethics](08_SAFETY_MAINTENANCE_AND_ETHICS.md)
- [09 — Future Scope And Expansion](09_FUTURE_SCOPE_AND_EXPANSION.md)
- [10 — Project Timeline Conclusion And References](10_PROJECT_TIMELINE_CONCLUSION_AND_REFERENCES.md)
