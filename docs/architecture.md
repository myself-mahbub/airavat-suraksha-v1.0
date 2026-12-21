# System Architecture — AIRAVAT-SURAKSHA

> **Architecture Type:** Python-assisted prototype (Main ESP32 + ESP32-CAM + Python Host). Standalone ESP32-only field operation is **not** implemented or claimed.

## End-to-End Architecture

![AIRAVAT-SURAKSHA Flowchart](AIRAVAT-SURAKSHA%20Flowchart.jpeg)

```mermaid
flowchart LR
    subgraph FieldNode["Hardware Node"]
        SENSORS["PIR, Vibration, MPU6050, VL53L1X, GPS"] --> ESP["Main ESP32 (esp32/controller.ino)"]
        ESP <-->|UART2 AT| GSM["SIM800L 2G Modem"]
        ESP -->|GPIO25| BUZ["Human-Side Buzzer Driver"]
        CAM["ESP32-CAM (esp32/camera.ino)"]
    end
    subgraph PythonHost["Python Host (backend/main.py)"]
        ESP <-->|"USB Serial JSON (115200)"| RT["runtime.py + bridge.py"]
        RT <-->|"HTTP GET /capture"| CAM
        RT <--> ENG["engine.py (Detection & Lifecycle)"]
        ENG <--> DB[("database.py (SQLite WAL)")]
        ENG <--> SRV["server.py (Auth API & Static UI)"]
        SRV <--> UI["frontend/ (index.html, style.css, script.js)"]
    end
```

## Event Lifecycle

```mermaid
stateDiagram-v2
    [*] --> MONITORING
    MONITORING --> SUSPECTED: Credible sensor trigger
    SUSPECTED --> REVIEW_PENDING: Valid JPEG captured
    SUSPECTED --> UNVERIFIED: Camera capture failed
    REVIEW_PENDING --> VERIFIED: Authorized confirmation
    REVIEW_PENDING --> REJECTED: Authorized rejection
    REVIEW_PENDING --> UNVERIFIED: Review deadline expired
    VERIFIED --> [*]: SMS queued & safe buzzer policy evaluated
    REJECTED --> [*]: Closed (no alert)
    UNVERIFIED --> [*]: Closed (never silently verified)
```

For full design details, see [chapters/05_architecture.md](chapters/05_architecture.md) and [../backend/README.md](../backend/README.md).

---

[← Back to Root README](../README.md)
