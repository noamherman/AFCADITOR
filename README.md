# AFCADITOR — MSFS 2024 Direct Binary BGL AFCAD & AI Traffic Editor

**AFCADITOR** is a zero-dependency, direct binary `.bgl` AFCAD editor and automated AI traffic repair utility for **Microsoft Flight Simulator 2024** and **MSFS 2020** (supporting both native MSFS 2024 `0x0113` and MSFS `0x0056` compiled addon airport BGLs).

Unlike XML decompilers that strip out custom 3D scenery objects, projected meshes, terraforming, or painted lines upon recompilation, **AFCADITOR patches the binary `.bgl` container in-place**, automatically recalculating variable-length record sizes and shifting downstream section pointers (`0x0065` Terrain Vector, `0x002C` Airport Summary, `0x0025` Scenery Object placements, `0x0027` NameList) so **100% of the scenery developer's custom artwork and 3D models remain completely untouched**.

---

## 🚀 Running the Executable App

AFCADITOR is compiled into standalone Windows executables that can be launched immediately with zero setup or Python required:

1. **Option A (Recommended — Instant Launch)**:
   - Double-click **`dist\AFCADITOR\AFCADITOR.exe`**
   - Launches instantly with all assets and native Windows folder picker pre-bundled.
2. **Option B (Single Portable File)**:
   - Double-click **`dist\AFCADITOR-Standalone.exe`**
   - Single standalone executable you can copy to any folder or drive.
3. **Option C (Launcher Script)**:
   - Double-click **`run_afcaditor.bat`**
   - Automatically detects and runs the compiled executable or python launcher.

When executed, AFCADITOR starts its local engine, opens your default web browser to **`http://127.0.0.1:8765`**, and handles all requests locally and securely.

---

## 🔒 First-Use Setup & Legal Notice

On first launch, AFCADITOR presents the **First-Run Setup & Risk Disclaimer Modal**:

### 1. Mandatory Terms & Risk Acceptance
- **Strictly for Personal Simulation Use**: Modifying third-party sceneries (payware or freeware) is intended solely for personal, private simulator enjoyment. **Users are strictly prohibited from redistributing, repackaging, re-uploading, or publishing modified 3rd-party scenery BGL files or packages** to any public or private service (e.g. Flightsim.to, Discord, cloud shares). Modifying and redistributing third-party content infringes upon developers' intellectual property and End-User License Agreements (EULA).
- **Risk Acceptance & In-Place Safety Backups**: Modifying compiled simulator binaries in-place carries inherent risks of scenery visual glitches or simulator instability if an unhandled format is encountered. AFCADITOR automatically creates a safety backup (`.afcaditor.bak`) before any file modification and provides one-click instant restoration. Users acknowledge and accept responsibility for their simulator modifications.

### 2. MSFS Community Folder Detection
- AFCADITOR automatically searches:
  - MSFS 2024 (Steam & Microsoft Store / Game Pass)
  - MSFS 2020 (Steam & Microsoft Store / Game Pass)
  - Common drive roots (`C:\`, `D:\`, `E:\`, `F:\`) for standalone or MSFS Addon Linker community folders.
- If automatically found, it displays the path and allows you to confirm or change it.
- If not automatically found, you are prompted to locate your Community folder:
  - Click **📁 Browse...** to open the native Windows Folder Picker dialog.
  - Or click **📂 Try Bundled Sample Scenery (Demo Mode)** to immediately explore pre-bundled airports (`KJFK` and `EGLL`) offline.

---

## 📸 Screenshots & Visuals

High-resolution 1080p screenshots and promotional graphics are available in the **[`screenshots/`](file:///c:/Users/noamh/Documents/Tools/AFCADITOR/AFCADITOR/screenshots)** directory:

| Visual / Screenshot | Description |
| :--- | :--- |
| **[`01_First_Use_Setup_and_Disclaimer.png`](file:///c:/Users/noamh/Documents/Tools/AFCADITOR/AFCADITOR/screenshots/01_First_Use_Setup_and_Disclaimer.png)** | First-Run Setup modal: Terms of Use, Risk Disclaimer, and Community folder detector/selector. |
| **[`02_Interactive_2D_Airport_Vector_Map.png`](file:///c:/Users/noamh/Documents/Tools/AFCADITOR/AFCADITOR/screenshots/02_Interactive_2D_Airport_Vector_Map.png)** | 2D interactive airport vector canvas: Aprons, runways, taxiways, hold-shorts, gate radii, airline callouts, and live coordinate inspector. |
| **[`03_AI_Doctor_Diagnostics_and_Repairs.png`](file:///c:/Users/noamh/Documents/Tools/AFCADITOR/AFCADITOR/screenshots/03_AI_Doctor_Diagnostics_and_Repairs.png)** | AI Doctor tab: Live AI Traffic Health Score (0–100), issue breakdown, and One-Click Automated AI Fixes. |
| **[`04_Parking_and_Gate_Property_Editor.png`](file:///c:/Users/noamh/Documents/Tools/AFCADITOR/AFCADITOR/screenshots/04_Parking_and_Gate_Property_Editor.png)** | Parking & Gate bulk property editor: ICAO airline codes, wingspan radii, parking types, and pushback directions. |
| **[`05_Runway_AI_Operations_Editor.png`](file:///c:/Users/noamh/Documents/Tools/AFCADITOR/AFCADITOR/screenshots/05_Runway_AI_Operations_Editor.png)** | Runway AI operations: Primary & Secondary AI Takeoff and Landing toggles, pattern directions, and closed runway markings. |
| **[`06_AFCADITOR_Feature_Showcase_Banner.png`](file:///c:/Users/noamh/Documents/Tools/AFCADITOR/AFCADITOR/screenshots/06_AFCADITOR_Feature_Showcase_Banner.png)** | High-resolution feature showcase banner summarizing capabilities, architecture, and legal terms. |

---

## 🛠 Key Features

1. **Direct Binary `.BGL` Parsing & Patching (`0x0056` & Native MSFS 2024 `0x0113`)**
   - Supports variable-length edits (adding/removing unlimited 4-byte ICAO airline codes per gate in `0x00E7` and automatically synchronizing the native MSFS 2024 `0x00FC` unique airline table).
   - Creates an automatic `.afcaditor.bak` backup before patching and supports one-click backup restoration.
2. **Interactive 2D Airport Vector Map Canvas**
   - Pan, zoom, and inspect Aprons (`0x00D0`/`0x00D3`), Runways (`0x00CE`), Taxiway Paths (`0x00D4`), Hold-Short Nodes (`0x001A`), and true-scale Parking Radius circles (`0x00E7`) with heading indicators and airline tags.
   - **Box Selection (`Shift + Drag` or Box Select mode)** to select entire terminals or concourses on the map and bulk-assign airline codes, wingspan radii, gate types, or pushback flags.
3. **Parking & Gate AI Property Editor (`0x00E7`)**
   - Edit ICAO Airline Codes (e.g. `ELY, BAW, DLH, AAL`), Radius (with live AI wingspan fit readout & FSLTL/AIG presets: 18m A320/B737, 24m B757/B767, 34m B787/A330, 38m B777/A350, 42m A380/B748), Parking Type (`GATE_SMALL`, `GATE_MEDIUM`, `GATE_HEAVY`, `GATE_EXTRA`, `RAMP_CARGO`, `RAMP_GA_*`), Gate Prefix (`GATE_A`..`GATE_Z`, `PARKING`, `DOCK`), Spot Number, Letter Suffix (`A`..`Z`), Heading, Pushback (`NONE`, `LEFT`, `RIGHT`, `BOTH`), and Coordinates.
4. **Runway AI Operations Editor (`0x00CE`)**
   - Toggle Primary and Secondary Runway **AI Takeoff Allowed** and **AI Landing Allowed** flags (`patternFlags` bitmask), Pattern Direction (`LEFT`/`RIGHT`), Pattern Altitude, and Closed Runway `[X]` markings.
5. **ATC Comms & Frequencies Editor (`0x0012`)**
   - Edit ATIS, Ground, Tower, Clearance, Approach, Departure, and Unicom frequencies and callsigns directly inside the BGL.
6. **Automated "AI Doctor" Diagnostics & One-Click Repairs**
   - Calculates an **AI Traffic Health Score (0–100)** and detects:
     - **Undersized Gate Radii** (One-Click Auto-Upgrade to 18m / 24m / 36m / 40m by gate class)
     - **Disabled Gate/Cargo Pushback** (One-Click Auto-Fix to enable `BOTH` pushback on commercial gates)
     - **Duplicate Gate Numbers & Suffixes** (One-Click Auto-Deduplication)
     - **Runways Closed to AI Traffic** (One-Click Auto-Open)
     - **Orphaned Parking Stands** (unlinked to any `PARKING` taxiway path, with one-click map highlighting)
     - **Missing Hold-Short Nodes & Missing Ground/Tower ATC Frequencies**
