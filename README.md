# Time-of-Use (ToU) Smart Energy Meter

[![ESP32](https://img.shields.io/badge/Microcontroller-ESP32--38Pin-000000?style=for-the-badge&logo=espressif)](https://www.espressif.com/)
[![PlatformIO](https://img.shields.io/badge/Firmware-PlatformIO-orange?style=for-the-badge&logo=platformio)](https://platformio.org/)
[![Python](https://img.shields.io/badge/Backend-Python%203.11%20%7C%20Flask-3776AB?style=for-the-badge&logo=python&logoColor=white)](https://flask.palletsprojects.com/)
[![SQLite](https://img.shields.io/badge/Database-SQLite3-003B57?style=for-the-badge&logo=sqlite&logoColor=white)](https://www.sqlite.org/)
[![Tests](https://img.shields.io/badge/Tests-20%2F20%20Passing-success?style=for-the-badge&logo=pytest)](documentation/test-results.md)

An end-to-end, edge-capable **Time-of-Use (ToU) Smart Energy Meter** built with an **ESP32 (38-pin)** microcontroller, **ZMPT101B voltage transformer**, **ACS712-20A Hall-effect current sensor**, and **DS3231 precision RTC**.

The system performs true RMS voltage/current sampling, instantaneous real active power calculation, multi-tier Time-of-Use tariff accounting, throttled dual-screen 16×2 LCD display, edge SQLite logging at 3-second intervals, and live web visualization through a responsive dark-themed dashboard. It also features a **strictly isolated laptop-only simulation sandbox** for evaluating arbitrary time and load scenarios.

---

## Table of Contents
1. [Key Features](#key-features)
2. [System Architecture](#system-architecture)
3. [Hardware Requirements & Bill of Materials](#hardware-requirements--bill-of-materials)
4. [Pin Assignment & Wiring Table](#pin-assignment--wiring-table)
5. [Software Architecture & Dependencies](#software-architecture--dependencies)
6. [Installation & Setup Guide](#installation--setup-guide)
7. [Operating the Dashboard & Simulation](#operating-the-dashboard--simulation)
8. [Automated Testing & Hardware Validation](#automated-testing--hardware-validation)
9. [Project Documentation Directory](#project-documentation-directory)
10. [Known Limitations & Future Scope](#known-limitations--future-scope)
11. [License](#license)

---

## Key Features

- **True RMS Electrical Measurement:** High-frequency ($5\,\text{kHz}$) synchronous waveform acquisition over integer $50\,\text{Hz}$ AC cycles with software dynamic mean DC offset subtraction, eliminating false quiescent offsets.
- **Real Active Power Calculation:** Computes instantaneous time-averaged real power $P = \frac{1}{N}\sum v_i i_i$ with op-amp phase lag compensation, cleanly separating active power from apparent power.
- **Hardware Calendar & Clock Autonomy:** Interfaces an I2C **DS3231 RTC** ($\pm 2\,\text{ppm}$ accuracy, battery-backed) ensuring accurate tariff evaluation without internet or host connectivity.
- **3-Tier Dynamic Time-of-Use (ToU) Engine:** Separate double-precision energy accumulators and live billing for:
  - **Off-Peak (`OP`):** ₹4.00/kWh ($00:00 - 06:00$ & $22:00 - 24:00$)
  - **Normal (`NP`):** ₹6.00/kWh ($06:00 - 18:00$)
  - **Peak (`PP`):** ₹9.00/kWh ($18:00 - 22:00$)
- **Flicker-Free 16×2 LCD Interface:** Automatically alternates every 5 seconds between electrical parameters (with live ToU code: `OP`, `NP`, `PP`) and cumulative billing counters.
- **Local Edge Persistence (SQLite):** Background PySerial listener streams 115200 baud JSON telemetry and records readings to `backend/meter_data.db` every 3 seconds.
- **Interactive Dark Web Dashboard:** Responsive desktop/mobile UI featuring real-time metric cards, dual Chart.js trendlines, and a live database table.
- **Laptop-Only Simulation Sandbox:** Completely decoupled software service allowing arbitrary time adjustment and load testing ($100\,\text{W}$ to $2000\,\text{W}$) without corrupting physical meter logs or physical RTC time.

---

## System Architecture

```
[230V AC Mains] ──► [ZMPT101B & ACS712] ──► [ESP32 ADC1 (GPIO 35/34)]
                                                    │
                                         (Dynamic Offset & RMS Math)
                                                    ▼
[DS3231 RTC] ◄──────(I2C Address 0x68)──────► [ToU Tariff State Engine]
                                                    │
                                         (Riemann Energy Integration)
                                                    ▼
[16x2 LCD] ◄────────(I2C Address 0x27)─────── [Dual Screen Rotation]
                                                    │
                                         (Structured JSON Telemetry)
                                                    ▼
[USB Serial Interface] ─────────────────────► [PySerial Daemon @ 115200]
                                                    │
                                     ┌──────────────┴──────────────┐
                                     ▼                             ▼
                        [SQLite: real_meter_readings]   [Flask REST Endpoints]
                                                                   │
                                                            (HTTP REST JSON)
                                                                   ▼
                                                         [Dark Web Dashboard]
```

Detailed architectural diagrams and sequence flows are documented in [`documentation/architecture.md`](documentation/architecture.md).

---

## Hardware Requirements & Bill of Materials

| Component | Specification | Quantity | Primary Purpose |
| :--- | :--- | :---: | :--- |
| **ESP32 Dev Module** | 38-Pin, CP210x USB Bridge, Dual-Core 240MHz | 1 | Master embedded compute engine |
| **ZMPT101B Module** | Active AC Voltage Transformer ($2\,\text{mA}:2\,\text{mA}$) | 1 | $4000\,\text{V}$ isolated AC voltage sensing |
| **ACS712-20A Module** | Hall-Effect Linear Current Sensor ($-20\text{A}$ to $+20\text{A}$) | 1 | $2100\,\text{V}_{\text{RMS}}$ isolated current sensing |
| **DS3231 RTC Module** | TCXO I2C Real-Time Clock with CR2032 battery | 1 | High-precision timekeeping ($\pm 2\,\text{ppm}$) |
| **16×2 LCD Module** | HD44780 LCD with PCF8574 I2C Backpack | 1 | Standalone local display (Address `0x27`) |
| **Relay Module** | 1-Channel 5V Opto-isolated Relay | 1 | High-voltage load control gate |
| **Push Button** | Tactile momentary switch | 1 | Manual display screen rotation |
| **Test Load** | 100W Incandescent bulb in safety socket | 1 | Known resistive benchmark load |

Full component datasheets and electrical characteristics are detailed in [`documentation/hardware-connections.md`](documentation/hardware-connections.md).

---

## Pin Assignment & Wiring Table

| Component | Pin | ESP32 Pin | Logic Level | Functional Mode |
| :--- | :--- | :---: | :--- | :--- |
| **ZMPT101B** | Analog OUT | **GPIO 35 (D35)** | 0 – 3.3V Analog | ADC1_CH7 (Input only) |
| **ACS712-20A** | Analog OUT | **GPIO 34 (D34)** | 0 – 3.3V Analog | ADC1_CH6 (Input only) |
| **DS3231 RTC** | SDA / SCL | **GPIO 21 / 22** | 3.3V (I2C) | Hardware I2C Master (`0x68`) |
| **16×2 LCD** | SDA / SCL | **GPIO 21 / 22** | 5.0V/3.3V (I2C) | Hardware I2C Master (`0x27`) |
| **Relay Module** | IN | **GPIO 26 (G26)** | 3.3V Digital Out | Active-HIGH Gate (`1 = ON`, `0 = OFF`) |
| **Push Button** | Terminal 1 | **GPIO 4 (D4)** | 3.3V Digital In | Internal Pull-up (Active-LOW) |
| **USB Virtual COM** | Micro-USB | **TX0 / RX0** | USB 5V Diff. | 115200 Baud JSON Serial Telemetry |

---

## Software Architecture & Dependencies

### Embedded Firmware
- **Platform:** PlatformIO / Arduino Framework for ESP32 (`espressif32 @ 8.0.0`)
- **Libraries:**
  - `adafruit/RTClib @ ^2.1.3`
  - `marcoschwartz/LiquidCrystal_I2C @ ^1.1.4`
  - `bblanchon/ArduinoJson @ ^6.21.3`
  - `blynkkk/Blynk @ ^1.3.2` *(Preserved in source, disabled to save cloud tokens)*

### Edge Backend & Analytics
- **Environment:** Python 3.11
- **Key Packages:**
  - `Flask >= 3.0.0`
  - `flask-cors >= 4.0.0`
  - `pyserial >= 3.5`
  - `pytest >= 7.4.0`

---

## Installation & Setup Guide

### 1. Clone the Repository & Configure Python Environment
```powershell
git clone https://github.com/your-username/time-of-use-smart-meter.git
cd time-of-use-smart-meter

# Activate existing virtual environment or create a new one
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r backend/requirements.txt
```

### 2. Build & Flash ESP32 Firmware
```powershell
cd timeofuse

# Compile firmware
& "C:\Users\hp\.platformio\penv\Scripts\platformio.exe" run

# Flash to ESP32 (Ensure COM port is connected, e.g., COM7)
& "C:\Users\hp\.platformio\penv\Scripts\platformio.exe" run -t upload
cd ..
```

### 3. Launch the Edge Server
Run the automated launcher:
```powershell
.\run_meter_system.bat
```
*Or execute directly with Python:*
```powershell
$env:PYTHONPATH='.'
.\.venv\Scripts\python.exe -m backend.app
```

---

## Operating the Dashboard & Simulation

Open your browser to:
👉 **[http://127.0.0.1:5000](http://127.0.0.1:5000)**

### Real Meter Dashboard (Section 1)
- Displays live RMS Voltage ($V$), RMS Current ($I$), Real Active Power ($P$), Cumulative Energy ($kWh$), and Total Estimated Bill ($₹$).
- **Dynamic Tariff Badge:** Displays active period abbreviation (`OP` for Off-Peak, `NP` for Normal, `PP` for Peak) synchronized to the physical DS3231 hardware clock.
- **Live Historical Table:** Displays the 10 most recent persistent database entries committed to SQLite.

### Laptop-Only Simulation Sandbox (Section 2)
- Interactive panel allowing demonstration of any tariff hour (e.g., jump to `19:00` to demonstrate Peak Period rates).
- Pre-configured load models: $100\,\text{W}$ Bulb, $500\,\text{W}$ PC, $1000\,\text{W}$ Heater, $2000\,\text{W}$ AC.
- **Strict Isolation Guarantee:** Operates entirely in edge memory and logs exclusively to `simulation_records`. It **never** modifies the physical DS3231 RTC, physical meter telemetry, or real database records.

---

## Automated Testing & Hardware Validation

### 1. Automated Test Suite (20/20 Passed)
Run the automated unit and integration tests:
```powershell
.\.venv\Scripts\pytest.exe tests -v
```
**Test Coverage:**
- Database schema creation, insertion, and query handling
- Strict table isolation between real telemetry and simulation
- Constant $100\,\text{W}$ 1-hour energy Riemann integration
- 3-tier Time-of-Use billing formula calculations
- Serial JSON packet deserialization and command ACK parsing
- 10 parameterized tariff schedule boundary test vectors covering all 24 hours

### 2. Physical Benchmark Validation ($100\,\text{W}$ Resistive Test Load)
| Parameter | Uncalibrated Baseline | Final Calibrated Reading | Theoretical Reference |
| :--- | :---: | :---: | :---: |
| **Mains Voltage ($V_{\text{RMS}}$)** | $42.0\,\text{V}$ | **$225.0\,\text{V}$** | $220.0\,\text{V} - 230.0\,\text{V}$ AC Mains |
| **Bulb Current ($I_{\text{RMS}}$)** | $3.88\,\text{A}$ | **$0.44\,\text{A}$** | $I = \frac{100\,\text{W}}{225\,\text{V}} = 0.444\,\text{A}$ |
| **Real Active Power ($P$)** | $0.0\,\text{W}$ | **$99.0\,\text{W}$** | Rated $100.0\,\text{W}$ Incandescent Lamp |
| **Active Tariff Code** | — | **`OP`** | Night Off-Peak Period |

Detailed calibration data and test records are available in [`documentation/test-results.md`](documentation/test-results.md).

---

## Project Documentation Directory

Comprehensive academic and engineering documentation files are located in [`documentation/`](documentation/):

- 📄 [`documentation/project-report.md`](documentation/project-report.md): Formal academic engineering technical report (Chapters 1 to 10 with equations and references).
- 📖 [`documentation/user-manual.md`](documentation/user-manual.md): Complete setup, wiring, software launch, and troubleshooting guide.
- 🎙️ [`documentation/demonstration-script.md`](documentation/demonstration-script.md): Timed 5–7 minute script for academic viva or practical demonstration.
- 🎓 [`documentation/viva-questions.md`](documentation/viva-questions.md): 30 core technical viva questions + 10 examiner-level interrogation questions with comprehensive answers.
- 📐 [`documentation/architecture.md`](documentation/architecture.md): System block diagrams, data flow pathways, and threading model.
- 🔌 [`documentation/hardware-connections.md`](documentation/hardware-connections.md): Pinout specifications, module operating principles, and safety guidelines.
- 📊 [`documentation/test-results.md`](documentation/test-results.md): Hardware calibration logs, automated pytest outputs, and verification tables.

---

## Known Limitations & Future Scope

### Limitations
- **Academic Prototype:** Designed for educational and demonstration purposes; not certified under ANSI C12.20 or IEC 62053 for legal utility revenue metering.
- **ADC Non-Linearity:** ESP32 internal SAR ADC has minor non-linearities below $0.1\,\text{V}$, limiting sub-$50\,\text{mA}$ current resolution.
- **Sensor Temperature Drift:** Hall-effect sensors (ACS712) exhibit minor thermal baseline drift over extreme temperature swings.

### Future Scope
- **Dedicated Metrology ASIC:** Migration to specialized metering chips (e.g., ADE7758 or ATM90E32) featuring 24-bit $\Sigma\Delta$ ADCs.
- **Split-Core CT Clamps:** Replacing inline Hall sensors with non-invasive current transformers for whole-building monitoring up to $100\,\text{A}$.
- **DLMS/COSEM Smart Grid Compliance:** Integrating standard utility telemetry protocols for smart demand-response automation.

---
## Links
- **Google drive :- (https://drive.google.com/drive/folders/1Ngj9xhnRgKTyY_HUA_yCqbbd-S4jJ-0C?usp=sharing)**
- **web :- (https://timeofuseapp.vercel.app)**

## License

This project is licensed under the [MIT License](LICENSE) — see the LICENSE file for details.
