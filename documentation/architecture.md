# System Architecture Specification

## 1. Executive Architecture Overview

The **Time-of-Use (ToU) Smart Energy Meter** system comprises a distributed embedded and edge software pipeline designed for high-resolution electrical measurement, dynamic multi-tier tariff accounting, local database persistence, and web analytics.

The system features two completely isolated data streams:
1. **Physical Telemetry Stream:** Real electrical sensor signals acquired by the 38-pin ESP32 microcontroller, integrated locally against physical time from a DS3231 Real-Time Clock (RTC), streamed via USB Serial JSON to a local Python Flask backend, and persisted into SQLite.
2. **Laptop-Only Simulation Sandbox:** An isolated software service running within the Flask application that allows arbitrary temporal progression, load modeling, and tariff evaluation without perturbing the physical RTC, database logs, or meter calibration.

---

## 2. High-Level System Architecture Diagram

```mermaid
flowchart TD
    subgraph Hardware_Layer ["1. Physical Hardware & Sensing Layer"]
        AC_Mains["230V AC Mains & Load (100W Test Bulb)"]
        ZMPT["ZMPT101B Voltage Transformer (GPIO 35)"]
        ACS["ACS712-20A Hall Current Sensor (GPIO 34)"]
        RTC["DS3231 Precision I2C RTC (GPIO 21/22)"]
        LCD["16x2 I2C LCD Display (0x27) (GPIO 21/22)"]
        ESP32["ESP32 Dev Module (38-pin, 240MHz Dual Core)"]
        
        AC_Mains --> ZMPT
        AC_Mains --> ACS
        ZMPT -->|Analog Waveform| ESP32
        ACS -->|Analog Waveform| ESP32
        RTC <-->|I2C SDA/SCL (0x68)| ESP32
        ESP32 -->|I2C SDA/SCL (0x27)| LCD
    end

    subgraph Firmware_Layer ["2. ESP32 Firmware Engine (PlatformIO / C++)"]
        ADC_Engine["Dynamic DC Offset Removal & True RMS Integration"]
        Tariff_Engine["3-Tier Time-of-Use Engine (OP / NP / PP)"]
        Energy_Accum["Double-Precision Riemann Energy Integrator"]
        Serial_Emitter["JSON Telemetry Serializer (115200 Baud)"]
        
        ESP32 --> ADC_Engine
        ADC_Engine --> Energy_Accum
        RTC --> Tariff_Engine
        Tariff_Engine --> Energy_Accum
        Energy_Accum --> Serial_Emitter
        Tariff_Engine --> Serial_Emitter
    end

    subgraph Backend_Layer ["3. Laptop Edge Backend (Python / Flask)"]
        Serial_Thread["PySerial Background Reconnect Thread"]
        SQLite_DB[("SQLite Database (meter_data.db)")]
        Flask_API["Flask REST Controller (Port 5000)"]
        Sim_Engine["Independent Simulation Sandbox Service"]
        
        Serial_Emitter -->|USB Serial Virtual COM Port| Serial_Thread
        Serial_Thread -->|3-Second Telemetry Persistence| SQLite_DB
        Serial_Thread --> Flask_API
        Sim_Engine -->|Isolated Simulation Records| SQLite_DB
        Sim_Engine --> Flask_API
    end

    subgraph Frontend_Layer ["4. User Presentation & Analytics (Web Dashboard)"]
        Live_Cards["Real-Time Metric Cards (V, I, P, Tariff: OP/NP/PP)"]
        History_Table["SQLite Historical Records Table"]
        Trend_Charts["Dual Chart.js Canvas (Power & Energy Trends)"]
        Sim_Panel["Interactive Time Simulation Controls"]
        
        Flask_API <-->|REST JSON Polling (2s/10s)| Frontend_Layer
        Live_Cards --- Trend_Charts
        Trend_Charts --- History_Table
        Sim_Panel --- Trend_Charts
    end
```

---

## 3. Data Flow & Communication Pathways

### 3.1 Primary Telemetry Path (Physical Metering)
```
[AC Mains 230V] 
       │
       ▼
[ZMPT101B & ACS712] ──(Analog Volts: 0-3.3V)──► [ESP32 ADC1 (GPIO 35/34)]
                                                         │
                                             (40ms RMS Sampling @ 5kHz)
                                                         ▼
[DS3231 RTC] ◄───(I2C @ 100kHz)───► [ESP32 Tariff State Machine]
                                                         │
                                             (Riemann kWh Integration)
                                                         ▼
                                           [16x2 I2C LCD Display]
                                                         │
                                               (JSON Serial Emitter)
                                                         ▼
                                           [USB Serial @ 115200 Baud]
                                                         │
                                               (COM7 / Silicon Labs CP210x)
                                                         ▼
                                           [Python PySerial Service Thread]
                                                         │
                                        ┌────────────────┴────────────────┐
                                        ▼                                 ▼
                          [SQLite: real_meter_readings]        [Flask REST Endpoints]
                                                                          │
                                                                   (HTTP JSON 2s Polling)
                                                                          ▼
                                                                [Browser Dark Dashboard]
```

### 3.2 Auxiliary Blynk Cloud Path (Preserved)
The ESP32 firmware incorporates a non-blocking Blynk IoT client configured for Virtual Pins:
- `V0`: Relay Control State (0/1)
- `V1`: RMS Voltage (V)
- `V2`: RMS Current (A)
- `V3`: Real Active Power (W)
- `V4`: Cumulative Total Energy (kWh)
- `V5`: Cumulative Electricity Bill (₹)

> **Operational Status:** In accordance with user token preservation protocols, the cloud networking routines are toggled off via `#define ENABLE_BLYNK 0` in firmware. All tokens (`<REDACTED_TEMPLATE_ID>`, `<REDACTED_AUTH_TOKEN>`) and WiFi configurations are kept in untracked `timeofuse/include/secrets.h` for instant reactivation.

---

## 4. Software Concurrency & Threading Architecture

The edge Python backend operates four distinct execution contexts ensuring high performance, zero data loss, and uninterrupted web serving:

```mermaid
sequenceDiagram
    autonumber
    participant ESP32 as ESP32 Hardware (COM7)
    participant SerThread as PySerial Worker Thread
    participant DB as SQLite (meter_data.db)
    participant SimThread as Sim Ticker Thread
    participant Flask as Flask Web Server (WSGI)
    participant UI as Browser Dashboard

    Note over ESP32,SerThread: Non-Blocking Telemetry Streaming (115200 Baud)
    ESP32->>SerThread: Emit JSON Telemetry {"v":225.0,"i":0.44,"p":99.0,"tariff_code":"OP"...}
    Note over SerThread: Validate JSON & Extract Telemetry
    opt Interval >= 3.0 Seconds
        SerThread->>DB: INSERT INTO real_meter_readings VALUES (...)
    end
    
    Note over SimThread: Background Simulation Ticker (1.0s Step)
    SimThread->>SimThread: Advance Simulated Clock & Integrate Sim Load
    opt Sim Active & Logging Triggered
        SimThread->>DB: INSERT INTO simulation_records VALUES (...)
    end

    Note over UI,Flask: Asynchronous REST Polling (HTTP GET)
    UI->>Flask: GET /api/meter/live
    Flask-->>UI: Return Latest Telemetry Payload (200 OK)
    UI->>Flask: GET /api/meter/history?limit=30
    Flask->>DB: SELECT * FROM real_meter_readings ORDER BY id DESC
    DB-->>Flask: 30 Latest Records
    Flask-->>UI: Return Records Array (200 OK)
```

### 4.1 PySerial Background Worker Thread
- Runs indefinitely in daemon mode (`serial_service.py`).
- Manages dynamic auto-detection and reconnect across USB disconnection/reconnection cycles.
- Reads lines terminated with `\n`, validates JSON schemas, and caches the latest valid packet in thread-safe memory under a `threading.Lock()`.
- Throttles physical database writes to exactly once every 3.0 seconds to prevent flash drive wear while retaining sub-second transient cache for live dashboard polling.

### 4.2 Simulation Sandbox Ticker Thread
- Fully decoupled daemon thread executing at 1.0-second intervals.
- Queries `SimulationService.step()`, advancing independent simulation time.
- Operates under discrete load states (Idle 0W, Bulb 100W, Computer 500W, Heater 1000W, Heavy 2000W).
- Persists exclusively to `simulation_records`.

### 4.3 Flask WSGI Application Thread Pool
- Responds to client HTTP requests independently of USB serial latency.
- Delivers static web assets (`index.html`, `styles.css`, `dashboard.js`, Chart.js).
- Provides JSON REST endpoints for status, live data, history, and simulation controls.

---

## 5. Database Schema & Isolation Guarantees

The SQLite database (`backend/meter_data.db`) implements two strictly segregated relational tables:

```mermaid
erDiagram
    real_meter_readings {
        INTEGER id PK
        TEXT pc_timestamp "ISO8601 Edge Timestamp"
        TEXT rtc_timestamp "DS3231 Hardware Timestamp"
        REAL voltage "Volts RMS"
        REAL current "Amperes RMS"
        REAL power "Active Real Watts"
        REAL energy_total "Total kWh"
        REAL energy_offpeak "Off-Peak Tier kWh"
        REAL energy_normal "Normal Tier kWh"
        REAL energy_peak "Peak Tier kWh"
        TEXT tariff_period "offpeak | normal | peak"
        REAL tariff_rate "INR per kWh (4, 6, 9)"
        REAL bill "Cumulative Bill in INR"
        INTEGER relay_state "0 (OFF) | 1 (ON)"
        INTEGER rtc_valid "1 (OK) | 0 (Uncalibrated)"
        INTEGER data_valid "1 (Valid) | 0 (Corrupt)"
    }

    simulation_records {
        INTEGER id PK
        TEXT pc_timestamp "Real Wall Clock Timestamp"
        TEXT sim_timestamp "Simulated Clock Timestamp"
        REAL load_power "Simulated Load in Watts"
        REAL energy_total "Simulated Total kWh"
        REAL cost_total "Simulated Bill in INR"
        REAL energy_offpeak "Simulated Off-Peak kWh"
        REAL energy_normal "Simulated Normal kWh"
        REAL energy_peak "Simulated Peak kWh"
        TEXT tariff_period "Simulated Tier Name"
        REAL tariff_rate "Simulated Rate in INR"
    }
```

### Formal Isolation Rule
No database query, API endpoint, or frontend script allows simulated values to be inserted into `real_meter_readings` or physical meter values to overwrite `simulation_records`. The two tables share no foreign keys, triggers, or shared memory accumulators.
