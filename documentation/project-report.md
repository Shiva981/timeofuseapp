# Smart Energy Meter with Time-of-Use Tariff Monitoring, IoT Dashboard, and Independent Simulation

**A Formal Engineering Technical Project Report**

---

## Front Matter

### Title Page
```
================================================================================
          TIME-OF-USE (ToU) SMART ENERGY METER WITH EDGE DATABASE LOGGING, 
                  WEB DASHBOARD, AND TIME-SIMULATION SANDBOX
================================================================================

Submitted in partial fulfillment of the requirements for the degree of
Bachelor of Technology / Engineering in Electrical and Electronics Engineering / 
Computer Science and Engineering / Embedded Systems

Submitted by:
[Editable: Student Name / Candidate Name]
[Editable: Enrollment / Roll Number]

Under the Guidance of:
[Editable: Project Guide / Supervisor Name]
[Editable: Designation, Department]

Department of Electrical & Computer Engineering
[Editable: College / Institution / University Name]
[Editable: Academic Year 2025–2026]
```

---

### Certificate
```
================================================================================
                              CERTIFICATE
================================================================================

This is to certify that the project entitled "Smart Energy Meter with Time-of-Use 
Tariff Monitoring, IoT Dashboard, and Independent Simulation" is a bona fide record 
of engineering work carried out by [Editable: Student Name], bearing Roll Number 
[Editable: Roll Number], under my supervision and guidance during the academic 
session [Editable: 2025-2026].

The results embodied in this report have been verified on physical hardware prototypes 
and have not been submitted to any other Institute or University for the award of any 
degree or diploma.


_________________________                             _________________________
[Editable: Guide Name]                                [Editable: Head of Dept]
Project Supervisor                                    Head of Department
Department of EEE/CSE                                 Department of EEE/CSE
[Editable: Institution Name]                          [Editable: Institution Name]
```

---

### Declaration
```
================================================================================
                              DECLARATION
================================================================================

I hereby declare that this project report entitled "Smart Energy Meter with 
Time-of-Use Tariff Monitoring, IoT Dashboard, and Independent Simulation" is an 
authentic record of my own research and engineering implementation. All software, 
firmware, and test results presented were developed on the physical test bench. 
All technical literature, standards, and datasheets cited have been properly credited.

Date: [Editable: Date]
Place: [Editable: Location]

_________________________
[Editable: Student Name]
Roll No: [Editable: Roll No]
```

---

### Acknowledgement
I express my sincere gratitude to my project supervisor, **[Editable: Guide Name]**, for invaluable guidance, constructive criticism, and technical insights throughout the design and calibration of this smart energy meter. I also extend my thanks to the faculty members and technical staff of the **[Editable: Department Name]** at **[Editable: College Name]** for providing access to laboratory instrumentation and computing infrastructure.

---

### Abstract
Conventional electromechanical and basic static energy meters record total electrical energy on a single flat-rate tariff, failing to provide consumers or utilities with dynamic temporal consumption insights or incentives for peak-load shifting. This project presents the design, mathematical formulation, embedded implementation, and experimental validation of an IoT-enabled **Time-of-Use (ToU) Smart Energy Meter**.

The system utilizes an **ESP32 38-pin dual-core microcontroller** interfaced with a **ZMPT101B micro-transformer voltage sensor**, an **ACS712-20A Hall-effect current sensor**, a **DS3231 precision I2C Real-Time Clock (RTC)**, and a **16×2 I2C Liquid Crystal Display (LCD)**. The firmware executes high-frequency synchronized analog sampling ($5\,\text{kHz}$ over $40\,\text{ms}$ AC cycles) with dynamic mean DC offset subtraction, calculating True RMS Voltage ($V_{\text{RMS}}$), True RMS Current ($I_{\text{RMS}}$), and instantaneous Real Active Power ($P$). Energy accumulation is partitioned across three ToU tariff buckets (Off-Peak @ ₹4/kWh, Normal @ ₹6/kWh, and Peak @ ₹9/kWh) using discrete Riemann integration, computing real-time electricity bills.

An edge **Python/Flask backend** communicates with the ESP32 via high-speed USB Serial (115200 baud JSON telemetry) and logs readings into an **SQLite database** at 3-second intervals. A modern dark web dashboard visualizes real-time metrics, Chart.js trends, and historical records. Crucially, the system features a **laptop-only simulation sandbox** that allows interactive time-advancement and load demonstration without corrupting the physical RTC, meter database, or hardware state. The prototype was validated on a $230\,\text{V}$ AC mains test bench using a $100\,\text{W}$ incandescent load, achieving calibrated readings ($V = 225.0\,\text{V}$, $I = 0.44\,\text{A}$, $P = 99.0\,\text{W}$) with $100\%$ pass rate across 20 automated software unit tests.

---

### Table of Contents
1. **Chapter 1 — Introduction**
   - 1.1 Background of Electrical Energy Monitoring
   - 1.2 Limitations of Conventional Metering Systems
   - 1.3 Need for IoT and Time-of-Use Tariffs
   - 1.4 Problem Statement
   - 1.5 Project Objectives
   - 1.6 Scope & Limitations
2. **Chapter 2 — Literature & Technology Review**
   - 2.1 Microcontroller-Based Energy Measurement
   - 2.2 ESP32 Microcontroller Architecture
   - 2.3 AC Voltage & Current Sensing Transducers
   - 2.4 True RMS and Real Power Theory
   - 2.5 Real-Time Clock Synchronization
   - 2.6 Dynamic Time-of-Use Electricity Tariffs
   - 2.7 Edge Databases and Web Dashboard Analytics
3. **Chapter 3 — System Architecture and Design**
   - 3.1 Overall System Block Diagram
   - 3.2 Data Flow Pathways
   - 3.3 Firmware Engine Design
   - 3.4 Laptop Backend Architecture
   - 3.5 Database Relational Design
   - 3.6 Simulation Sandbox Decoupling
4. **Chapter 4 — Hardware Implementation**
   - 4.1 Component Selection & Specifications
   - 4.2 Complete Interfacing Pinout Table
   - 4.3 Schematic & Circuit Topology
   - 4.4 Electrical Safety & Galvanic Isolation Protocols
5. **Chapter 5 — Software and Firmware Implementation**
   - 5.1 Development Environment & Build Toolchain
   - 5.2 Sensor Signal Conditioning & Dynamic DC Offset Removal
   - 5.3 Mathematical Formulation & Execution
   - 5.4 DS3231 RTC Interfacing & Autonomous Sync
   - 5.5 Multi-Tier ToU Tariff State Machine
   - 5.6 16×2 LCD Throttled Dual-Screen Rotation
   - 5.7 USB Serial Structured JSON Telemetry Protocol
6. **Chapter 6 — Backend and Database Architecture**
   - 6.1 Flask Framework & PySerial Concurrency
   - 6.2 SQLite Relational Schema & 3-Second Write Throttling
   - 6.3 RESTful API Endpoint Reference
7. **Chapter 7 — Web Dashboard & Simulation Sandbox**
   - 7.1 Modern Dark Dashboard Architecture
   - 7.2 Real-Time Visualization & Dynamic Period Badges (OP/NP/PP)
   - 7.3 Independent Simulation Sandbox Implementation
   - 7.4 Verification of Strict Data Isolation
8. **Chapter 8 — Experimental Results and Testing**
   - 8.1 Automated Unit & Integration Testing (20/20 Pass)
   - 8.2 No-Load Zero-Calibration Benchmarks
   - 8.3 100W Incandescent Load Empirical Progression
   - 8.4 Long-Term Serial Telemetry Integrity
9. **Chapter 9 — Engineering Limitations & Future Scope**
   - 9.1 Hardware Limitations & ADC Non-Linearities
   - 9.2 Dedicated Metering IC Migration (ADE7758 / ATM90E32)
   - 9.3 Utility AMR/AMI Integration Possibilities
10. **Chapter 10 — Conclusion**
11. **References & Appendices**

---

### List of Abbreviations
- **AC:** Alternating Current
- **ADC:** Analog-to-Digital Converter
- **AMR:** Automated Meter Reading
- **AMI:** Advanced Metering Infrastructure
- **CORS:** Cross-Origin Resource Sharing
- **DC:** Direct Current
- **ESP32:** Espressif Systems 32-bit Microcontroller
- **GPIO:** General Purpose Input/Output
- **I2C:** Inter-Integrated Circuit Bus
- **JSON:** JavaScript Object Notation
- **LCD:** Liquid Crystal Display
- **NP:** Normal Period Tariff
- **OP:** Off-Peak Period Tariff
- **PP:** Peak Period Tariff
- **REST:** Representational State Transfer
- **RMS:** Root Mean Square
- **RTC:** Real-Time Clock
- **TCXO:** Temperature-Compensated Crystal Oscillator
- **ToU:** Time-of-Use Electricity Tariff
- **UART:** Universal Asynchronous Receiver-Transmitter
- **WSGI:** Web Server Gateway Interface

---

## Chapter 1 — Introduction

### 1.1 Background of Electrical Energy Monitoring
In modern electrical utility grids, energy measurement serves as the foundational interface between energy generation, distribution networks, and consumers. Historically, mechanical induction-disc Ferraris meters measured accumulated electrical energy via eddy currents rotating an aluminum disc geared to a mechanical cyclometer register. In recent decades, solid-state electronic meters replaced mechanical systems, measuring voltage and current with analog front-ends.

### 1.2 Limitations of Conventional Energy Meters
Despite modern digital displays, the vast majority of deployed residential energy meters suffer from critical operational limitations:
1. **Flat-Rate Tariff Billing:** Energy consumed during peak grid hours (such as evening peak when expensive peaker thermal plants operate) is billed at the exact same rate as energy consumed during overnight off-peak valleys.
2. **Lack of Consumer Visibility:** Consumers receive an aggregated monthly electricity bill days or weeks after energy has been consumed, preventing real-time identification of wasteful loads or operational anomalies.
3. **Absence of Local Edge Analytics:** Most digital meters provide no direct PC or local database connectivity for homeowner automation, research logging, or localized energy audits.

### 1.3 Need for IoT and Time-of-Use (ToU) Tariffs
Electric utility systems experience dramatic load fluctuations throughout a 24-hour cycle. Supplying peak demand requires utilities to start expensive gas turbines and maintain idle generation capacity, significantly driving up carbon emissions and generation costs.

**Time-of-Use (ToU)** electricity pricing addresses this imbalance by varying electricity rates according to the time of day:
- **Off-Peak (OP):** Lower electricity rates during low-demand periods (overnight), incentivizing consumers to schedule high-power appliances (EV charging, water pumping, laundry).
- **Normal (NP):** Moderate baseline rates during standard daytime hours.
- **Peak (PP):** Premium electricity rates during peak grid demand (evening hours) to discourage non-essential consumption.

Combining ToU pricing with an IoT-enabled local dashboard empowers consumers to visualize instantaneous electrical power, identify active tariff rates, and optimize operational costs.

### 1.4 Problem Statement
Existing student and maker smart meter designs frequently rely entirely on third-party cloud brokers (such as Blynk or ThingSpeak), failing when local internet access drops, and lacking local persistent databases for offline historical analysis. Furthermore, many prototypes suffer from severe analog measurement errors:
- DC midpoint offsets from sensors like the ACS712 registering as false current (often exceeding $5\,\text{A} - 9\,\text{A}$) at zero load.
- Out-of-phase sensor polarities resulting in negative active power clamped to zero.
- Complete dependence on cloud network time, causing tariff tracking to collapse during outages.

### 1.5 Project Objectives
The objective of this engineering project is to design, implement, calibrate, and validate a standalone, edge-capable Smart Energy Meter prototype that:
1. Measures single-phase AC RMS Voltage ($V_{\text{RMS}}$), RMS Current ($I_{\text{RMS}}$), and instantaneous Real Active Power ($P$).
2. Operates a hardware **DS3231 RTC** to track real calendar time independently of network or laptop connectivity.
3. Implements an onboard **3-tier Time-of-Use (ToU) tariff engine** with separate energy accumulators and live bill estimation.
4. Cycles real-time metrics cleanly on a local **16×2 I2C LCD** with zero bus contention.
5. Emits structured **JSON telemetry over USB Serial** to a local **Flask Python backend**.
6. Logs readings every 3 seconds into a persistent **SQLite database**.
7. Delivers an interactive **dark web dashboard** displaying live metric cards, historical trends, and dynamic tariff indicators (`OP`, `NP`, `PP`).
8. Provides a strictly isolated **laptop-only simulation sandbox** for evaluating arbitrary time and load scenarios without corrupting the physical meter database or physical RTC.

### 1.6 Scope & Limitations
- **Scope:** Single-phase AC electrical systems ($220\,\text{V} - 240\,\text{V}_{\text{RMS}}$, $50\,\text{Hz}$), loads up to $20\,\text{A}$ ($4.6\,\text{kW}$), local edge logging, web visualization, and educational tariff demonstration.
- **Explicit Limitations:** This prototype is an academic engineering demonstrator and is **not certified by legal metrology bodies** (such as ANSI C12.20 or IEC 62053) for revenue-grade utility billing. The prototype utilizes micro-transformer and Hall-effect sensors with software compensation rather than a dedicated hermetic metering Application-Specific Integrated Circuit (ASIC).

---

## Chapter 2 — Literature & Technology Review

### 2.1 Microcontroller-Based Energy Measurement
Embedded microcontrollers have revolutionized instrumentation by enabling simultaneous sampling, digital filtering, and communications on a single monolithic die. Microcontroller-based metering replaces analog multiplier circuits with digital numerical integration.

### 2.2 ESP32 Dual-Core Microcontroller
The Espressif Systems ESP32 is an industry-standard embedded platform featuring dual Xtensa 32-bit LX6 cores operating at $240\,\text{MHz}$, providing over $600\,\text{DMIPS}$ of computing throughput. Key features leveraged in this project include:
- Dedicated **ADC1** peripheral providing 12-bit SAR conversion across 4095 discrete quantization levels, free from WiFi radio channel arbitration.
- Hardware **I2C Master** controller supporting multiple addressable slaves (DS3231 at `0x68`, PCF8574 LCD at `0x27`).
- Hardware Universal Asynchronous Receiver-Transmitter (**UART0**) enabling robust 115200 baud serial communications.

### 2.3 AC Voltage and Current Transducers
1. **ZMPT101B Voltage Transformer:** Unlike resistive voltage dividers that expose the microcontroller to high-voltage transients and lack isolation, the ZMPT101B provides $4000\,\text{V}$ galvanic isolation using a micro-current transformer ($2\,\text{mA} : 2\,\text{mA}$). The secondary current is converted into a voltage signal via an operational amplifier conditioning circuit with adjustable potentiometer gain.
2. **ACS712-20A Hall-Effect Current Sensor:** Employs an internal low-resistance copper loop ($1.2\,\text{m}\Omega$) with integrated Allegro Hall-effect circuitry, providing $2.1\,\text{kV}_{\text{RMS}}$ dielectric isolation. When powered from $5.0\,\text{V}$, it outputs a linear analog voltage centered at $V_{CC} / 2 = 2.5\,\text{V}$ with a nominal sensitivity of $100\,\text{mV/A}$.

### 2.4 True RMS and Real Power Theory
For non-ideal or harmonic-distorted AC waveforms, peak-detection or average-rectified approximations produce severe measurement errors. **True RMS (Root Mean Square)** reflects the heating equivalent of the AC signal and is mathematically evaluated over an integer number of AC cycles:

$$V_{\mathrm{RMS}} = \sqrt{\frac{1}{N}\sum_{k=1}^{N} v[k]^2}$$

$$I_{\mathrm{RMS}} = \sqrt{\frac{1}{N}\sum_{k=1}^{N} i[k]^2}$$

Where $v[k]$ and $i[k]$ represent the instantaneous voltage and current samples after subtracting their DC midpoint offsets, and $N$ represents the sample count over integer cycle periods (e.g., $N=200$ samples over $40\,\text{ms}$, exactly two $50\,\text{Hz}$ periods).

**Real Active Power ($P$):** Defined as the true time-average of the instantaneous power product:
$$P = \frac{1}{N}\sum_{k=1}^{N} v[k] \cdot i[k]$$

Unlike Apparent Power ($S = V_{\mathrm{RMS}} \times I_{\mathrm{RMS}}$), Real Active Power represents actual energy dissipated in the load (measured in Watts), inherently accounting for the displacement power factor ($\cos \phi$).

---

## Chapter 3 — System Architecture and Design

The complete system architecture separates the physical real-time data collection domain from the edge processing and presentation domain:

```
[230V AC Mains] ──► [Sensors: ZMPT101B / ACS712] ──► [ESP32 ADC1 (GPIO 35/34)]
                                                              │
                                                     (Dynamic Offset & RMS)
                                                              ▼
[DS3231 RTC] ◄────────(I2C Address 0x68)────────────► [ToU Tariff State Engine]
                                                              │
                                                     (Riemann Integration)
                                                              ▼
[16x2 LCD] ◄──────────(I2C Address 0x27)───────────── [Dual Screen Display]
                                                              │
                                                     (JSON Serial Stream)
                                                              ▼
[USB Virtual COM Port] ──────────────────────────────► [PySerial Thread @ 115200]
                                                              │
                                               ┌──────────────┴──────────────┐
                                               ▼                             ▼
                                   [SQLite: real_meter_readings]   [Flask REST Endpoints]
                                                                             │
                                                                   (HTTP JSON Polling)
                                                                             ▼
                                                                 [Dark Web Dashboard]
```

---

## Chapter 4 — Hardware Implementation

### 4.1 Hardware Connections
The verified hardware connections implemented on the 38-pin ESP32 development board are summarized below:

| Sensor / Module | Module Pin | ESP32 Pin | Mode / Peripheral | Function |
| :--- | :--- | :---: | :--- | :--- |
| **ZMPT101B** | Analog OUT | **GPIO 35** | ADC1_CH7 (Input only) | AC Voltage Waveform |
| **ACS712-20A** | Analog OUT | **GPIO 34** | ADC1_CH6 (Input only) | AC Current Waveform |
| **DS3231 RTC** | SDA / SCL | **GPIO 21 / 22** | Hardware I2C Master | Hardware Clock (`0x68`) |
| **16×2 LCD** | SDA / SCL | **GPIO 21 / 22** | Hardware I2C Master | Text Display (`0x27`) |
| **Relay Module** | IN | **GPIO 26** | Digital Output | Active-HIGH Load Gate |
| **Push Button** | Terminal 1 | **GPIO 4** | Digital Input (Pull-up) | Manual Screen Cycle |

---

## Chapter 5 — Software and Firmware Implementation

### 5.1 Dynamic DC Offset Subtraction
Because low-cost AC sensors produce an analog DC offset bias ($1.65\,\text{V}$ for ZMPT101B and $2.5\,\text{V}$ for ACS712) that drifts with temperature and supply voltage, hardcoded offset constants fail. The firmware dynamically calculates the exact arithmetic mean of each sensor signal over two complete 50Hz AC cycles ($40\,\text{ms}$, $N=200$ samples):

$$\mu_V = \frac{1}{N}\sum_{k=1}^{N} \text{rawV}[k], \quad \mu_I = \frac{1}{N}\sum_{k=1}^{N} \text{rawI}[k]$$

Instantaneous AC components are then isolated:
$$v_{\mathrm{inst}}[k] = (\text{rawV}[k] - \mu_V) \times V_{\mathrm{SCALE}}$$
$$i_{\mathrm{inst}}[k] = (\text{rawI}[k] - \mu_I) \times I_{\mathrm{SCALE}}$$

### 5.2 Time-of-Use Tariff Engine Formulation
The DS3231 RTC provides the current hardware hour and minute ($m = \text{hour} \times 60 + \text{minute}$), evaluated against the official project tariff schedule:
- **Off-Peak (OP):** $00:00 - 05:59:59$ and $22:00 - 23:59:59$ ($m < 360$ or $m \ge 1320$) $\to$ Rate: **₹4.00/kWh**
- **Normal Period (NP):** $06:00 - 17:59:59$ ($360 \le m < 1080$) $\to$ Rate: **₹6.00/kWh**
- **Peak Period (PP):** $18:00 - 21:59:59$ ($1080 \le m < 1320$) $\to$ Rate: **₹9.00/kWh**

Energy is numerically integrated every measurement period $\Delta t$ using double precision:
$$\Delta E = \frac{P \times \Delta t}{3,600,000} \quad [\text{kWh}]$$

Cumulative cost is evaluated directly from tariff accumulators:
$$\text{Bill} = (E_{\mathrm{off}} \times 4.0) + (E_{\mathrm{norm}} \times 6.0) + (E_{\mathrm{peak}} \times 9.0) \quad [\text{₹}]$$

### 5.3 LCD Dual-Screen Alternation
To present all electrical metrics on a compact $16 \times 2$ character display without visual flicker:
- **Screen 1 (5 seconds):** Shows Voltage ($V$), Current ($I$), Power ($P$), and active Tariff Code (`OP`, `NP`, `PP`):
  ```text
  V: 225.0V TOU:OP 
  I: 0.44A P: 100W 
  ```
- **Screen 2 (5 seconds):** Shows Cumulative Energy and Estimated Bill:
  ```text
  E: 0.0012kWh   
  Bill: Rs. 0.01 
  ```
I2C communication is throttled at $500\,\text{ms}$ refresh intervals to eliminate bus contention.

---

## Chapter 6 — Backend and Database

### 6.1 Flask Framework & PySerial Concurrency
The edge backend (`backend/app.py`) runs on Python 3.11 with Flask and Flask-CORS. A dedicated background daemon thread (`serial_service.py`) manages the USB virtual COM port connection, automatically detecting the CP210x bridge and parsing newline-delimited JSON packets.

### 6.2 SQLite Edge Persistence
Readings are stored in `backend/meter_data.db` within the `real_meter_readings` table. Writes are rate-limited to exactly once every 3.0 seconds to prevent database write locks and micro-SD/SSD fatigue, while the live in-memory telemetry buffer responds instantaneously to web polling requests.

---

## Chapter 7 — Web Dashboard & Simulation Sandbox

### 7.1 Dashboard Design
The dashboard frontend (`frontend/index.html`, `styles.css`, `dashboard.js`) is constructed in vanilla HTML5, CSS3, and JavaScript, leveraging Chart.js for real-time trend visualization. The interface features a modern dark theme (`#0b0f19` background) with high-contrast metric cards and color-coded tariff badges.

### 7.2 Independent Simulation Sandbox
A dedicated section of the dashboard provides a completely isolated **Laptop-Only Simulation Sandbox**:
- Allows setting simulated clock time to any arbitrary hour to demonstrate Off-Peak, Normal, or Peak tariff switching without modifying the physical DS3231 RTC.
- Enables selecting discrete load models ($100\,\text{W}$ Bulb, $500\,\text{W}$ PC, $1000\,\text{W}$ Heater, $2000\,\text{W}$ Heavy Appliance).
- Computes simulated energy and billing stored strictly in the separate `simulation_records` database table, maintaining total isolation from the physical meter records.

---

## Chapter 8 — Results and Testing

### 8.1 Automated Test Suite
The project includes a 20-test automated suite executed via `pytest`:
- **Database Initialization & Isolation:** 3 tests verifying table creation and isolation.
- **Energy & Riemann Math:** 4 tests verifying steady-state integration, zero power, and boundary crossing.
- **Serial JSON Parser:** 3 tests verifying message validation and ACK processing.
- **Tariff Boundary Schedule:** 10 parameterized tests verifying all transition hours across 24 hours.
- **Result:** $20 / 20$ tests passed in $0.32\,\text{seconds}$.

### 8.2 Hardware Bench Calibration Progression
Experimental testing was performed on a $230\,\text{V}$ AC mains test bench with an enclosed $100\,\text{W}$ incandescent lamp:

| State | Configured Parameter | Measured Voltage | Measured Current | Measured Real Power | Status |
| :--- | :--- | :---: | :---: | :---: | :---: |
| **No Load** | Noise floor clamp | $0.0\,\text{V}$ | $0.00\,\text{A}$ | $0.0\,\text{W}$ | Calibrated |
| **Initial 100W** | `V_SCALE=245, I_SCALE=/0.1` | $42.0\,\text{V}$ | $3.88\,\text{A}$ | $0.0\,\text{W}$ | Raw Baseline |
| **Iteration 2** | `V_SCALE=1342, I_SCALE=/8.92` | $130.0\,\text{V}$ | $1.26\,\text{A}$ | $137.0\,\text{W}$ | Progression |
| **Iteration 3** | `V_SCALE=2323, I_SCALE=/25.5` | $295.0\,\text{V}$ | $0.40\,\text{A}$ | $115.0\,\text{W}$ | Current Aligned |
| **Final Calibrated** | `V_SCALE=1772, I_SCALE=/25.5` | **$225.0\,\text{V}$** | **$0.44\,\text{A}$** | **$98.5\,\text{W} - 100.0\,\text{W}$** | **Optimal Validation** |

---

## Chapter 9 — Limitations & Future Scope

### 9.1 Academic Prototype Limitations
1. **ADC Linearity:** ESP32 SAR ADCs exhibit non-linear response near $0\,\text{V}$ and $3.3\,\text{V}$ rails. While mitigated by software dynamic DC offset subtraction and deadbanding, low currents ($< 50\,\text{mA}$) cannot be resolved accurately.
2. **Temperature Drift:** ACS712 Hall sensors experience thermal drift in ambient conditions, requiring periodic offset recalibration.
3. **No Revenue Certification:** This prototype is not sealed or certified under ANSI C12.20 or IEC 62053 standards and must not be used for legal utility billing.

### 9.2 Future Enhancements
1. **Dedicated Metering ASIC:** Migration to a dedicated metering IC (e.g., Analog Devices ADE7758 or Microchip ATM90E32) featuring 24-bit $\Sigma\Delta$ ADCs and on-chip active, reactive, and apparent power computation.
2. **Current Transformer (CT) Clamps:** Replacing inline Hall sensors with split-core current transformers to measure high-amperage whole-home circuits up to $100\,\text{A}$ safely.
3. **Utility AMI Protocols:** Integration of open smart grid protocols (e.g., DLMS/COSEM or OpenADR) for automated demand-response signaling.

---

## Chapter 10 — Conclusion

This project has successfully demonstrated the design, firmware implementation, and empirical validation of an IoT-enabled **Time-of-Use Smart Energy Meter**. By combining high-frequency RMS sampling, dynamic DC offset removal, hardware RTC synchronization, an edge Python/SQLite database pipeline, and a modern web dashboard, the system provides transparent, accurate, and actionable energy metrics. The addition of an independent simulation sandbox provides a compelling, risk-free educational platform for demonstrating the economic and environmental benefits of dynamic tariff management.

---

## References

1. **Espressif Systems**, *"ESP32 Series Datasheet"*, Document Version 4.3, 2024. [https://www.espressif.com/sites/default/files/documentation/esp32_datasheet_en.pdf](https://www.espressif.com/sites/default/files/documentation/esp32_datasheet_en.pdf)
2. **Allegro MicroSystems**, *"ACS712: Fully Integrated, Hall Effect-Based Linear Current Sensor IC"*, Datasheet 119-0024-001, Rev. 16. [https://www.allegromicro.com/en/products/sense/current-sensor-ics/zero-to-fifty-amp-integrated-conductor-sensor-ics/acs712](https://www.allegromicro.com/en/products/sense/current-sensor-ics/zero-to-fifty-amp-integrated-conductor-sensor-ics/acs712)
3. **Analog Devices / Maxim Integrated**, *"DS3231: Extremely Accurate I2C-Integrated RTC/TCXO/Crystal"*, 19-5418, Rev. 10. [https://www.analog.com/media/en/technical-documentation/data-sheets/DS3231.pdf](https://www.analog.com/media/en/technical-documentation/data-sheets/DS3231.pdf)
4. **Bureau of Indian Standards (BIS)**, *"IS 16444: A.C. Static Direct Connected Watt-Hour Smart Meter, Class 1 and 2 — Specification"*, 2015.
5. **International Electrotechnical Commission (IEC)**, *"IEC 62053-21: Electricity metering equipment — Particular requirements — Part 21: Static meters for AC active energy (classes 0,5, 1 and 2)"*, 2020.
6. **Pallets Projects**, *"Flask Documentation (Version 3.1.x)"*, 2024. [https://flask.palletsprojects.com/](https://flask.palletsprojects.com/)
7. **Chart.js Authors**, *"Chart.js Open Source HTML5 Charts"*, Version 4.x. [https://www.chartjs.org/docs/latest/](https://www.chartjs.org/docs/latest/)
