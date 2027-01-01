# Hardware Connections & Interfacing Specification

## 1. Microcontroller Hardware Profile

The smart energy meter core is built on a **38-Pin ESP32 Development Module**:
- **Processor:** Espressif ESP32-D0WD-V3 (Revision 3.1)
- **Core Architecture:** Dual-Core Tensilica Xtensa 32-bit LX6 @ 240 MHz
- **Internal RAM:** 520 KB SRAM (320 KB usable application RAM)
- **Flash Memory:** 4 MB Quad-SPI (32 Mbit) External Flash
- **ADC Architecture:** Two 12-bit SAR ADCs (ADC1: 8 channels; ADC2: 10 channels). Metering uses **ADC1** exclusively to avoid conflicts with WiFi/Bluetooth subsystem.
- **I2C Bus:** Master mode @ 100 kHz standard clock frequency.
- **USB-UART Bridge:** Silicon Labs CP210x Virtual COM Port (`COM7` on test workstation).

---

## 2. Complete Hardware Interfacing Pinout Table

The following table reflects the physical wiring verified on the bench prototype:

| Component | Pin / Interface | ESP32 Pin Assignment | Pin Type | Voltage Level | Functional Purpose |
| :--- | :--- | :---: | :---: | :---: | :--- |
| **ZMPT101B** | Analog OUT | **GPIO 35 (D35)** | ADC1_CH7 | 0 – 3.3V AC Signal | AC Voltage Waveform Acquisition (Input only) |
| | VCC | **5V (VIN)** | Power | +5.0V DC | Power supply for onboard TL072/LM358 op-amp |
| | GND | **GND** | Ground | 0V | Common Ground reference |
| **ACS712-20A** | Analog OUT | **GPIO 34 (D34)** | ADC1_CH6 | 0 – 3.3V AC Signal | AC Current Waveform Acquisition (Input only) |
| | VCC | **5V (VIN)** | Power | +5.0V DC | Power supply for internal Hall sensor IC |
| | GND | **GND** | Ground | 0V | Common Ground reference |
| **DS3231 RTC** | SDA (Data) | **GPIO 21 (D21)** | Bi-directional | 3.3V (I2C) | I2C Calendar/Clock Data Bus (Address `0x68`) |
| | SCL (Clock) | **GPIO 22 (D22)** | Output | 3.3V (I2C) | I2C Clock Bus (100 kHz) |
| | VCC | **3.3V / 5V** | Power | +3.3V / +5V DC | Power supply with backup CR2032 coin cell |
| | GND | **GND** | Ground | 0V | Common Ground reference |
| **16×2 LCD** | SDA (Data) | **GPIO 21 (D21)** | Bi-directional | 5.0V/3.3V (I2C) | Shared I2C Data Bus (Address `0x27`) |
| | SCL (Clock) | **GPIO 22 (D22)** | Output | 5.0V/3.3V (I2C) | Shared I2C Clock Bus (Address `0x27`) |
| | VCC | **5V (VIN)** | Power | +5.0V DC | Liquid Crystal Driver & Backlight Supply |
| | GND | **GND** | Ground | 0V | Common Ground reference |
| **Relay Module** | IN (Control) | **GPIO 26 (G26)** | Digital Output | 3.3V Logic | Load switching gate (`HIGH = ON`, `LOW = OFF`) |
| | VCC | **5V (VIN)** | Power | +5.0V DC | Relay coil & optocoupler driver power |
| | GND | **GND** | Ground | 0V | Common Ground reference |
| **Push Button** | Terminal 1 | **GPIO 4 (D4)** | Digital Input | 3.3V (Pull-up) | Manual LCD Screen Rotation (Active LOW) |
| | Terminal 2 | **GND** | Ground | 0V | Common Ground |
| **USB Serial** | Micro-USB | **TX0 / RX0** | Serial UART | USB 5V Differential | 115200 Baud structured JSON Telemetry |

> [!IMPORTANT]
> **GPIO 34 and GPIO 35 Input-Only Constraint:** On the ESP32 architecture, GPIOs 34, 35, 36 (VP), and 39 (VN) are strictly input-only pins without internal software pull-up or pull-down resistors. They are ideally suited for analog sensor acquisition and cannot be configured as digital outputs.

---

## 3. Electrical Interfacing Circuit Topology

```
             230V AC Phase (L) ───────────────────────────────┐
                                                               │
                                                       ┌───────┴───────┐
                                                       │ ACS712 Sensor │
                                                       │  Terminal IP+ │
                                                       │               │
                                                       │  Terminal IP- │
                                                       └───────┬───────┘
                                                               │
                     ┌─────────────────────────────────────────┴───────────────┐
                     │                                                         │
             ┌───────┴───────┐                                         ┌───────┴───────┐
             │   ZMPT101B    │                                         │   Test Load   │
             │ Voltage Sens. │                                         │  (100W Bulb)  │
             │ Primary (L)   │                                         │               │
             │ Primary (N)   │                                         └───────┬───────┘
             └───────┬───────┘                                                 │
                     │                                                         │
             230V AC Neutral (N) ──────────────────────────────────────────────┘

             ====================== GALVANIC ISOLATION BARRIER ======================

             ZMPT101B Sec OUT ──────────────────────────► ESP32 GPIO 35 (ADC1_CH7)
             ACS712 Sec OUT   ──────────────────────────► ESP32 GPIO 34 (ADC1_CH6)
             
             DS3231 SDA & LCD SDA ─────────────────────► ESP32 GPIO 21 (I2C SDA)
             DS3231 SCL & LCD SCL ─────────────────────► ESP32 GPIO 22 (I2C SCL)
             
             Relay Module IN ──────────────────────────► ESP32 GPIO 26 (Digital Out)
             Push Button ──────────────────────────────► ESP32 GPIO 4  (Pull-up In)
             ESP32 GND ────────────────────────────────► Common DC Ground
             ESP32 VIN ────────────────────────────────► +5V DC Supply Rail
```

---

## 4. Component Technical Specifications & Operating Principles

### 4.1 ZMPT101B Active Single-Phase AC Voltage Sensor Module
- **Operating Principle:** Employs a high-accuracy micro-voltage transformer with an onboard multi-turn potentiometer and operational amplifier conditioning circuit to step down and bias high-voltage AC mains into a safe 0–3.3V centered pseudo-sine wave.
- **Galvanic Isolation:** Dielectric strength up to 4000V between primary winding and secondary conditioning electronics.
- **Rated Input Current:** $2\,\text{mA}$ nominal.
- **Secondary Output:** Analog sinusoidal voltage proportional to AC mains voltage with a calibrated DC midpoint offset ($\sim 1.65\,\text{V}$).
- **Phase Shift:** Micro-transformer and feedback filter introduce a native phase displacement ($\sim 25^\circ - 33^\circ$), compensated mathematically in firmware via active power scaling.

### 4.2 ACS712-20A Linear Hall-Effect Current Sensor
- **Operating Principle:** Galvanically isolated Hall-effect sensor. Current flowing through the low-resistance copper conduction path ($1.2\,\text{m}\Omega$) generates a magnetic field detected by the internal Hall IC and converted into an analog proportional voltage.
- **Rated Range:** $-20\,\text{A}$ to $+20\,\text{A}$ AC/DC.
- **Nominal Sensitivity:** $100\,\text{mV/A}$ at $5.0\,\text{V}$ $V_{CC}$.
- **Quiescent Output Voltage:** $V_{CC} / 2 \approx 2.5\,\text{V}$ at zero current.
- **Dynamic Sampling Treatment:** Due to the $2.5\,\text{V}$ nominal DC quiescent center operating against the ESP32's $3.3\,\text{V}$ ADC ceiling, firmware implements dynamic mean subtraction over 40 ms ($2 \times 50\,\text{Hz}$ cycles) to isolate purely the alternating RMS component, eliminating static DC offset bias.

### 4.3 DS3231 High-Precision Real-Time Clock
- **Operating Principle:** Low-cost, extremely accurate I2C real-time clock with an integrated temperature-compensated crystal oscillator (TCXO) and crystal.
- **Timing Accuracy:** $\pm 2\,\text{ppm}$ from $0^\circ\text{C}$ to $+40^\circ\text{C}$ ($< 1\,\text{minute/year}$ drift).
- **Communication Protocol:** Fast I2C interface (address `0x68`).
- **Power Failure Autonomy:** Operates from an onboard CR2032 lithium button cell during system power loss, ensuring continuous tariff boundary tracking without network connectivity.

### 4.4 16×2 Liquid Crystal Display with PCF8574 I2C Backpack
- **Display Matrix:** 16 characters $\times$ 2 lines, HD44780 standard controller.
- **Backpack Driver:** NXP PCF8574 8-bit I/O expander configured for I2C communication at hexadecimal slave address `0x27`.
- **Operating Voltage:** $5.0\,\text{V}$ for optimal contrast and LED backlight brightness.

---

## 5. Electrical Safety & Isolation Protocols

> [!CAUTION]
> **High Voltage Hazard:** AC mains ($230\,\text{V}_{\text{RMS}}$, $50\,\text{Hz}$) carries lethal electrical shock potential. The following design and testing rules must be strictly maintained:

1. **Galvanic Isolation:** The ZMPT101B voltage transformer and the ACS712 Hall-effect sensor provide galvanic separation between the lethal 230V AC conductor loops and the low-voltage 3.3V/5V DC microcontroller domain.
2. **Physical Enclosure & Separation:** Low-voltage DC jumper wiring and high-voltage AC mains cabling must maintain a minimum creepage distance of $6.0\,\text{mm}$.
3. **Common Ground Integrity:** All sensor module ground pins (ZMPT101B GND, ACS712 GND, DS3231 GND, LCD GND) must terminate at the ESP32 common ground bus to maintain zero relative ground potential across analog conversion cycles.
4. **Bench Test Load:** Load testing is executed using an enclosed $100\,\text{W}$ incandescent lamp socket with thermal clearance and screw-terminal barrier blocks.
