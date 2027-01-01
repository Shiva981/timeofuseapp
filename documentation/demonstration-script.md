# Smart Energy Meter — 5–7 Minute Demonstration Script

## Overview
This script is designed for an academic project viva, trade show demonstration, or technical evaluation. It systematically presents the **Time-of-Use Smart Energy Meter** prototype across 7 structured phases totaling 6 minutes.

---

### Phase 1: Introduction & Problem Context (0:00 – 0:45)
**Presenter Speaking Points:**
> "Good morning/afternoon, esteemed examiners and faculty members. Today I am presenting our **Time-of-Use Smart Energy Meter with Edge Database Logging, Web Analytics, and Independent Simulation**.
>
> Conventional electricity meters measure electrical energy on a flat tariff, meaning power consumed during peak evening grid strain is billed identically to power consumed during overnight valleys. Our project implements a complete edge-capable smart meter based on the 38-pin ESP32 microcontroller that performs True RMS voltage and current sampling, real active power calculation, multi-tier Time-of-Use tariff accounting using an onboard DS3231 Real-Time Clock, and local SQLite database persistence with real-time web visualization."

---

### Phase 2: Hardware Prototype & Sensing Walkthrough (0:45 – 1:45)
**Action:** Point out physical components on the test bench.
**Presenter Speaking Points:**
> "Here on the bench is our physical prototype:
> 1. At the center is the **ESP32 38-pin Development Module**, powered by a dual-core 240MHz Xtensa processor.
> 2. For voltage sensing, we use the **ZMPT101B micro-transformer** on GPIO 35, providing 4000V galvanic isolation between 230V AC mains and our 3.3V logic.
> 3. For current sensing, we utilize the **ACS712-20A Hall-effect sensor** on GPIO 34, which measures conduction magnetic fields with zero direct electrical connection.
> 4. To ensure that tariff schedules never lose tracking when the network or laptop is disconnected, we interface a **DS3231 precision RTC** on I2C pins 21 and 22, backed by a CR2032 battery.
> 5. For local display, we have a **16×2 character LCD** with an I2C backpack sharing the bus at address `0x27`.
> 6. Finally, we have an enclosed **100W incandescent lamp** as our known resistive test load."

---

### Phase 3: Live LCD Operation & Standalone Metering (1:45 – 2:45)
**Action:** Direct examiner attention to the 16×2 LCD screen.
**Presenter Speaking Points:**
> "Notice the LCD display operating independently of the laptop:
> - **Screen 1 (5 seconds):** Shows True RMS Voltage ($225.0\,\text{V}$), True RMS Current ($0.44\,\text{A}$), Real Active Power ($99\,\text{W}$), and the current active tariff code: **`TOU: OP`** for Off-Peak. Notice that our $100\,\text{W}$ bulb drawing $0.44\,\text{A}$ at $225\,\text{V}$ calculates exact $99\,\text{W}$ active power.
> - **Screen 2 (5 seconds):** The screen automatically rotates to display cumulative energy in kilowatt-hours ($0.0012\,\text{kWh}$) and the estimated bill in rupees.
> - We can also press this **hardware push button on GPIO 4** to immediately toggle between screens on demand.
> - This proves that the meter functions completely standalone even if all computers and networks are shut down."

---

### Phase 4: USB Serial Telemetry & Edge SQLite Logging (2:45 – 3:30)
**Action:** Transition attention to the laptop monitor showing the running backend terminal.
**Presenter Speaking Points:**
> "To enable local smart-home and industrial analytics without relying on external cloud servers, the ESP32 streams structured JSON telemetry over USB serial at 115,200 baud.
>
> Our edge **Python/Flask backend** features a PySerial background worker thread that auto-reconnects to the virtual COM port. It parses every packet and commits readings to a local **SQLite database (`meter_data.db`)** rate-limited to 3-second intervals. This preserves solid-state storage while maintaining sub-second transient caches for the browser."

---

### Phase 5: Web Dashboard & Real-Time Analytics (3:30 – 4:30)
**Action:** Open browser at `http://127.0.0.1:5000` and demonstrate Section 1.
**Presenter Speaking Points:**
> "Here on **[http://127.0.0.1:5000](http://127.0.0.1:5000)** is our modern dark energy dashboard:
> - Across the top, our high-contrast cards display live RMS Voltage, Current, Real Power, Cumulative Energy, and the live Estimated Bill.
> - Notice this prominent badge showing **`OP` — Off-Peak Period (₹4.00/kWh)**, matching the live DS3231 RTC timestamp.
> - Below, **Chart.js** renders real-time trendlines for power and voltage.
> - At the bottom, our **SQLite Records Table** displays the latest 10 persistent readings logged in the database, updating automatically every 10 seconds."

---

### Phase 6: Laptop-Only Simulation Sandbox (4:30 – 5:30)
**Action:** Scroll down to Section 2 (Simulation Sandbox).
**Presenter Speaking Points:**
> "A unique contribution of this project is our **Laptop-Only Simulation Sandbox**.
>
> In an academic or demonstration environment, an examiner cannot wait 12 hours to observe a tariff transition from Off-Peak to Peak. 
> - Using this panel, we can select an arbitrary time — for example, **19:30 in the evening**. Notice the sandbox immediately switches the tariff badge to **`PP` (Peak Period @ ₹9.00/kWh)**.
> - We can select a $1000\,\text{W}$ Room Heater or $2000\,\text{W}$ Air Conditioner load model and observe rapid simulated energy accumulation and billing.
> - **Crucial Engineering Verification:** This simulation is strictly decoupled from the physical meter. It stores data exclusively in the `simulation_records` SQLite table. If we scroll back up to Section 1, our real meter readings, physical RTC time, and physical database remain 100% authentic and untouched."

---

### Phase 7: Summary & Conclusion (5:30 – 6:00)
**Presenter Speaking Points:**
> "In conclusion, our prototype demonstrates:
> 1. True RMS AC sensing with dynamic DC offset removal and phase compensation.
> 2. Standalone 3-tier Time-of-Use energy accounting with hardware RTC autonomy.
> 3. Edge-level database logging and web analytics independent of cloud subscriptions.
> 4. A verified 20-test automated software suite confirming Riemann integration and database isolation.
>
> Thank you. I welcome your questions."
