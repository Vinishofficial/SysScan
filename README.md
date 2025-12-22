# 🖥️ SysScan

**SysScan** is a professional **Windows system diagnostics and hardware inspection application** built using **Python and PyQt5**.  
It combines a **hardware integrity scanner** with a **real-time system specification dashboard**, delivering a clean, modern, and production-grade desktop experience.

SysScan is designed for **system analysis, diagnostics, demonstrations, and internal tooling**, with an emphasis on accuracy, usability, and visual clarity.

---

##  Key Features & Samples

###  Hardware Integrity Scanner
- Sequential validation of critical hardware components:
  - BIOS
  - Motherboard
  - CPU
  - RAM
  - GPU
  - Storage Drives
  - Network Adapters
- Animated scan progress with visual status indicators
- Clear result states: **OK / Warning / Error**
- Runs with **administrator privileges** for accurate system access
- Acts as a secure pre-check before launching the main dashboard

---
![alt text](<scanner.png>)

---

###  System Specification Viewer
- Dedicated panels for:
  - System & Operating System
  - CPU (cores, frequency, usage)
  - GPU (VRAM, temperature, utilization, drivers)
  - Memory (RAM & Swap)
  - Storage (logical partitions & physical drives)
  - Network (interfaces, addresses, I/O statistics)
- Auto-refresh for GPU metrics
- Copy-to-clipboard support per panel
- Search-enabled navigation sidebar

---
![alt text](<app.png>)

---

###  Modern UI & Theming
- Multiple professionally designed themes:
  - Midnight (default)
  - Cyberpunk
  - Ocean
  - Forest
  - Sunset
  - Royal Purple
- Card-based information layout
- Smooth animations and transitions
- Icon-driven navigation using Font Awesome

---
![alt text](<Theme.png>)

---

##  Technology Stack

- **Python 3.9+**
- **PyQt5** – Desktop GUI framework
- **psutil** – System metrics and resource usage
- **WMI** – Windows hardware interrogation
- **qtawesome** – Font Awesome icons
- **pynvml** (optional) – NVIDIA GPU monitoring
- **Windows OS** (required)

---

##  Installation Dependencies
```
pip install psutil pyqt5 wmi qtawesome pynvml

```

> **Notes**
> - `pynvml` is optional and only required for advanced NVIDIA GPU metrics.
> - Ensure Python is added to your system PATH.

---


## Administrator Privileges

SysScan relies heavily on **Windows Management Instrumentation (WMI)**.  
For full functionality:
- Run `scanner.py` as **Administrator**
- Required for BIOS, motherboard, GPU, and network adapter inspection

---

## Design Principles

- **Offline-first** – No internet dependency
- **Performance-aware** – Lazy-loaded panels and background threads
- **User-focused UX** – Clear layouts, searchable panels, copyable data
- **Professional quality** – Comparable to commercial system utilities

---

##  Known Limitations

- Windows-only (WMI dependency)
- macOS and Linux are not supported
- Some GPU features require NVIDIA drivers and `pynvml`

---

##  Planned Enhancements

- System report export (PDF / JSON)
- Overall system health scoring
- Tray-mode background monitoring
- Modular plugin architecture
- Partial cross-platform support

---


## Open source 

**Anyone can use it**  
SysScan – System Diagnostics & Hardware Analysis Tool


