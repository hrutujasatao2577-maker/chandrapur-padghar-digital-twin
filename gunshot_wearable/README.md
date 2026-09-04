# 🎯 AcouShield — Gunshot Detection Wearable & Virtual Simulator

[![GitHub Pages](https://img.shields.io/badge/Live%20Simulation-Running-00e5ff?style=for-the-badge&logo=github)](https://hrutujasatao2577-maker.github.io/chandrapur-padghar-digital-twin/)
[![iDEX Ready](https://img.shields.io/badge/Defence%20India-iDEX%20DISC--11-00e676?style=for-the-badge)](https://idex.gov.in)
[![Made in India](https://img.shields.io/badge/Made%20in-India%20%F0%9F%87%AE%F0%9F%87%B3-ff9933?style=for-the-badge)](#)

> **AcouShield** is an indigenous, soldier-wearable acoustic shooter localization system. Using Time Difference of Arrival (**TDOA**) across 4 synchronized MEMS microphones on tactical body armor, it calculates bullet azimuth, elevation, range, and caliber in **under 4 milliseconds** at **₹7,650 BOM** (100× cheaper than imported systems).

---

## 🎮 Live Virtual Combat Battlefield Simulator

Experience the live interactive simulation in your browser:
* 🌐 **Live Website:** [https://hrutujasatao2577-maker.github.io/chandrapur-padghar-digital-twin/](https://hrutujasatao2577-maker.github.io/chandrapur-padghar-digital-twin/)
* 📋 **Startup Blueprint & BOM:** [https://hrutujasatao2577-maker.github.io/chandrapur-padghar-digital-twin/blueprint.html](https://hrutujasatao2577-maker.github.io/chandrapur-padghar-digital-twin/blueprint.html)

---

## ⚡ Key Features

1. **Interactive 2.5D Tactical Radar Map:**
   * Dynamic drag-and-drop hostile shooter placement across $360^\circ$ and $30\text{ m}$ to $900\text{ m}$ range.
   * Dual acoustic wave simulation: Supersonic Mach shockwave (Whitham N-wave) + spherical muzzle blast (Friedlander profile).
2. **Tactical Wrist-Mounted OLED HUD:**
   * $360^\circ$ rotating compass threat needle pointing directly at the hostile vector.
   * Clock-face direction (`1:30 O'CLOCK`), azimuth (`045.2°`), elevation (`+12.0°`), and dual-event range estimation.
   * Caliber identification (SVD Dragunov, AK-47, INSAS 5.56, .50 BMG).
3. **4-Channel I²S Oscilloscope:**
   * Live waveforms sampled at $192\text{ kHz}$ across 4 microphones with microsecond time delay measurements ($\Delta t_{12}, \Delta t_{13}, \Delta t_{14}$).
4. **False Alarm Filtering (Edge ML):**
   * Rejects non-ballistic events (e.g. firecrackers, thunder, vehicle backfires) in $< 3.5\text{ ms}$.
5. **Squad Mesh Network:**
   * AES-128 encrypted $2.4\text{ GHz}$ BLE 5.2 mesh coordinates threat alerts across all squad members in real time.

---

## 📦 Hardware Bill of Materials (₹7,650 / Unit)

| Component | Part / Spec | Function | Source in India | Cost (₹) |
|---|---|---|---|---|
| **4× MEMS Microphones** | SPH0645LM4H | Synchronous I²S acoustic capture | Mouser India | ₹800 (₹200 ea) |
| **Microcontroller** | STM32H743VIT6 | 480 MHz ARM Cortex-M7; TDOA & ML | STMicro India | ₹1,200 |
| **IMU Sensor** | ICM-42688-P | Orientation tracking | Mouser India | ₹600 |
| **NavIC/GPS Module** | LC29H (Quectel) | Indigenous Indian NavIC positioning | Quectel India | ₹1,500 |
| **BLE Radio Module** | nRF52840 | Squad mesh networking | Nordic Semi | ₹800 |
| **Wrist Display** | 0.96" SSD1306 OLED | Tactical bearing & range readout | Robu.in | ₹400 |
| **LiPo Battery** | 2000mAh flat pack | 72-hour tactical runtime | Local | ₹350 |
| **Custom PCB** | 4-layer integration | Main electronics board | PCBWay / JLCPCB | ₹800 |
| **IP67 Enclosure** | 3D Printed PETG | Weatherproof tactical casing | In-house | ₹600 |
| **Haptic + Buzzer** | ERM Motor + Piezo | Eyes-free tactile warning | Local | ₹200 |
| **Passives & Wiring** | Connectors, caps | Circuit support passives | Local | ₹400 |
| **TOTAL BOM COST** | | | | **₹7,650** |

---

## 🛠️ Local Development & Running
To run the simulation locally on your machine:
```bash
cd gunshot_wearable
python -m http.server 8080
```
Open [http://localhost:8080](http://localhost:8080) in your web browser.
