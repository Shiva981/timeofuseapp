# Smart Energy Meter — User & Operator Manual

## 1. System Overview & Component Checklist

The **Time-of-Use Smart Energy Meter** system monitors single-phase 230V AC mains electrical parameters and logs consumption to a local web dashboard and SQLite database.

### Hardware Components Checklist
- 1× ESP32 Development Module (38-pin version, CP210x USB bridge)
- 1× ZMPT101B Active AC Voltage Sensor Module
- 1× ACS712-20A Hall-Effect Current Sensor Module
- 1× DS3231 Precision I2C RTC Module (with CR2032 backup battery)
- 1× 16×2 Character LCD with PCF8574 I2C Backpack (Address `0x27`)
- 1× 1-Channel 5V Opto-isolated Relay Module
- 1× Push Button (Momentary tactile switch)
- 1× 100W Incandescent Test Bulb in an insulated safety socket
- 1× Micro-USB Data Cable (High-quality data + power)
- Assorted breadboard jumper wires (Male-to-Female, Male-to-Male)

---

## 2. High-Voltage Electrical Safety & Wiring Procedure

> [!CAUTION]
> **DANGER: 230V AC Mains Hazard.** Working with live alternating current involves risk of severe shock, electrocution, and fire. Strictly adhere to these safety steps:

1. **De-energize Before Wiring:** Always unplug the AC power cord from the wall outlet before connecting or touching any high-voltage terminal screws.
2. **Phase (Live) Conductor Path:**
   - Connect the mains Phase wire through the `IP+` and `IP-` screw terminals of the **ACS712 current sensor** in series with the 100W bulb.
   - Tap Phase and Neutral across the primary screw terminals of the **ZMPT101B voltage transformer**.
3. **Physical Isolation:** Ensure low-voltage microcontroller jumper wires never cross or make contact with uninsulated high-voltage AC screw terminals.

### Interfacing Pinout Reference
| Module | Module Pin | ESP32 Pin Connection | Wire Color Recommendation |
| :--- | :--- | :---: | :--- |
| **ZMPT101B** | OUT | **GPIO 35 (D35)** | Yellow |
| | VCC / GND | **VIN (5V) / GND** | Red / Black |
| **ACS712-20A** | OUT | **GPIO 34 (D34)** | Blue |
| | VCC / GND | **VIN (5V) / GND** | Red / Black |
| **DS3231 RTC** | SDA / SCL | **GPIO 21 / GPIO 22** | Green / White |
| | VCC / GND | **3.3V / GND** | Orange / Black |
| **16×2 LCD** | SDA / SCL | **GPIO 21 / GPIO 22** | Green / White (Shared Bus) |
| | VCC / GND | **VIN (5V) / GND** | Red / Black |
| **Relay** | IN | **GPIO 26 (G26)** | Purple |
| | VCC / GND | **VIN (5V) / GND** | Red / Black |
| **Push Button** | Pin 1 / Pin 2 | **GPIO 4 / GND** | Gray / Black |

---

## 3. Firmware Compilation and Upload Guide

The firmware is developed using **PlatformIO Core**.

### Step 1: Open Terminal in VS Code
Open PowerShell and navigate to the project directory:
```powershell
cd D:\timeofuseapp\timeofuse
```

### Step 2: Compile Firmware
To verify that all libraries and C++ sources compile cleanly without uploading:
```powershell
& "C:\Users\hp\.platformio\penv\Scripts\platformio.exe" run
```
Expected output: `[SUCCESS]` with approximately 29.5% Flash and 7.2% RAM utilization.

### Step 3: Upload Firmware to ESP32
Connect the ESP32 to your laptop via micro-USB, verify the port (typically `COM7`), and execute:
```powershell
& "C:\Users\hp\.platformio\penv\Scripts\platformio.exe" run -t upload
```

> [!TIP]
> If PlatformIO reports `Access is denied` or `PermissionError: [Errno 13]`, ensure the Flask backend server or any serial terminal software is stopped, as Windows locks active COM ports.

---

## 4. Edge Backend Setup & Startup

The backend is built in **Python 3.11** with Flask, PySerial, and SQLite.

### Method 1: Using the Automated Batch Script
Double-click `D:\timeofuseapp\run_meter_system.bat` or run:
```cmd
D:\timeofuseapp\run_meter_system.bat
```
This automatically activates the virtual environment, starts the background serial listener on `COM7`, and launches the web server at port 5000.

### Method 2: Manual PowerShell Command
```powershell
cd D:\timeofuseapp
$env:PYTHONPATH='D:\timeofuseapp'
& "D:\timeofuseapp\.venv\Scripts\python.exe" -m backend.app
```
Expected output:
```text
[*] Starting Time-of-Use Smart Energy Meter Server on http://127.0.0.1:5000
 * Serving Flask app 'app'
 * Running on http://127.0.0.1:5000
```

---

## 5. Web Dashboard Navigation & Operation

Open any modern browser and navigate to:
👉 **[http://127.0.0.1:5000](http://127.0.0.1:5000)**

### 5.1 Real-Time Metrics Panel (Section 1)
- **RMS Voltage (V):** True RMS mains voltage (nominally $220\,\text{V} - 230\,\text{V}$).
- **RMS Current (A):** True RMS load current (nominally $\approx 0.44\,\text{A}$ for a 100W bulb).
- **Real Power (W):** Active power calculated via synchronized $v(t) \cdot i(t)$ ($98\,\text{W} - 100\,\text{W}$).
- **Cumulative Energy (kWh):** Continuous Riemann integration of active power.
- **Estimated Total Bill (₹):** Total cost aggregated across separate ToU tariff buckets.
- **Active Tariff Period Badge:** Color-coded period indicator:
  - **`OP`** (Cyan): Off-Peak Period (₹4.00/kWh, 00:00–06:00 and 22:00–24:00)
  - **`NP`** (Green): Normal Period (₹6.00/kWh, 06:00–18:00)
  - **`PP`** (Amber): Peak Period (₹9.00/kWh, 18:00–22:00)

### 5.2 Historical Trends & SQLite Table
- **Chart 1:** Real-time Real Power (W) and RMS Voltage (V) plotted over time.
- **Chart 2:** Cumulative Energy (kWh) and Accumulated Bill (₹) trends.
- **Recent Records Table:** Displays the 10 most recent records stored in the SQLite database, refreshed every 10 seconds.

---

## 6. Operating the Laptop-Only Simulation Sandbox

Section 2 of the web dashboard provides an interactive **ToU Simulation Sandbox**:

1. **Adjust Simulated Time:** Select any arbitrary hour (e.g., set to `20:00` for Peak Period, or `14:00` for Normal Period).
2. **Select Load Model:** Choose from pre-configured electrical loads:
   - $100\,\text{W}$ Test Lamp
   - $500\,\text{W}$ Computer Workstation
   - $1000\,\text{W}$ Room Heater
   - $2000\,\text{W}$ Air Conditioner / Heavy Load
3. **Run Simulation:** Observe simulated energy accumulation and dynamic billing calculation in real time.
4. **Data Isolation:** All simulation records are stored in `simulation_records` and **never** modify the physical meter readings, physical RTC, or real SQLite table.

---

## 7. Database Backup & Data Export

The real meter records are stored in a standalone SQLite database file:
`D:\timeofuseapp\backend\meter_data.db`

### Exporting Records to CSV via Python
To dump all real readings to a CSV spreadsheet:
```powershell
& "D:\timeofuseapp\.venv\Scripts\python.exe" -c "import sqlite3, csv; conn = sqlite3.connect('D:/timeofuseapp/backend/meter_data.db'); c = conn.cursor(); data = c.execute('SELECT * FROM real_meter_readings').fetchall(); headers = [d[0] for d in c.description]; f = open('meter_export.csv', 'w', newline=''); w = csv.writer(f); w.writerow(headers); w.writerows(data); f.close(); print('Exported successfully to meter_export.csv')"
```

---

## 8. Troubleshooting Guide

| Issue / Symptom | Probable Cause | Corrective Action |
| :--- | :--- | :--- |
| **LCD displays blank / black boxes** | Contrast potentiometer on PCF8574 backpack misadjusted. | Using a small flathead screwdriver, gently turn the blue trimpot on the rear of the LCD backpack until text characters become sharp and clear. |
| **Voltage reads 0.0V with load connected** | ZMPT101B potentiometer sensitivity set below threshold or noise deadband active ($< 35\,\text{V}$). | Adjust onboard multi-turn potentiometer clockwise by 3–5 turns, or verify AC mains wiring to primary terminals. |
| **Current reads 0.00A under load** | ACS712 wiring connected to wrong analog pin or load not drawing through IP terminals. | Verify sensor OUT is wired to GPIO 34 (D34). Ensure Phase wire connects through terminal screws. |
| **Backend reports `COM port unavailable`** | ESP32 USB cable loose or port open in another process. | Unplug and reconnect micro-USB cable. Ensure no serial monitor (e.g., Arduino IDE, PuTTY) is open. |
| **Flask port 5000 in use** | An orphaned Python process is holding port 5000. | Run `Get-Process python | Stop-Process -Force` in PowerShell, then restart backend. |
