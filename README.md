# AFCADITOR — MSFS 2024 Direct Binary BGL AFCAD & AI Traffic Editor

![AFCADITOR Feature Showcase](screenshots/06_AFCADITOR_Feature_Showcase_Banner.png)

**AFCADITOR** is a zero-dependency, direct binary `.bgl` AFCAD editor and automated AI traffic repair utility for **Microsoft Flight Simulator 2024** and **MSFS 2020** (supporting both native MSFS 2024 `0x0113` and MSFS `0x0056` compiled addon airport BGLs).

Unlike XML decompilers that strip out custom 3D scenery objects, projected meshes, terraforming, or painted lines upon recompilation, **AFCADITOR patches the binary `.bgl` container in-place**, automatically recalculating variable-length record sizes and shifting downstream section pointers (`0x0065` Terrain Vector, `0x002C` Airport Summary, `0x0025` Scenery Object placements, `0x0027` NameList) so **100% of the scenery developer's custom artwork and 3D models remain completely untouched**.

---

## 📦 Downloads & Official Releases

Pre-compiled Windows executables are published on the official [**GitHub Releases v1.0.0**](https://github.com/noamherman/AFCADITOR/releases/tag/v1.0.0) page:

* 📦 [**Download AFCADITOR v1.0 Release Package (.zip)**](https://github.com/noamherman/AFCADITOR/releases/download/v1.0.0/AFCADITOR_v1.0_Win64.zip)  
  *Recommended.* Complete pre-compiled application package with instant launch, assets, and sample sceneries. Extract and run `AFCADITOR.exe`.
* 🚀 [**Download AFCADITOR Standalone (.exe)**](https://github.com/noamherman/AFCADITOR/releases/download/v1.0.0/AFCADITOR-Standalone.exe)  
  Single portable executable you can run from any folder or USB drive with zero installation.

---

## 📸 Application Screenshots & Visuals

### 1. Interactive 2D Vector Airport Map & Element Inspector
Pan, zoom, and inspect Aprons, Runways, Taxiways, Hold-Short Nodes, and true-scale Parking Radii circles with live airline codes and wingspan fit indicators.

![Interactive 2D Airport Vector Map](screenshots/02_Interactive_2D_Airport_Vector_Map.png)

---

### 2. Automated "AI Doctor" Diagnostics & One-Click Repairs
Calculates a live AI Traffic Health Score (0–100) and automatically detects undersized gates, disabled pushback flags, duplicate gate numbers, orphaned stands, and runways closed to AI traffic.

![AI Doctor Diagnostics and One-Click Repairs](screenshots/03_AI_Doctor_Diagnostics_and_Repairs.png)

---

### 3. Parking & Gate Bulk Property Editor
Select multiple gates on the map (or concourses via Box Select `Shift + Drag`) to bulk-assign ICAO airline codes, wingspan radii, parking types, and pushback directions.

![Parking and Gate Property Editor](screenshots/04_Parking_and_Gate_Property_Editor.png)

---

### 4. Runway AI Operations Editor
Toggle Primary and Secondary Runway AI Takeoff and Landing permissions (`patternFlags` bitmask), Pattern Directions (`LEFT`/`RIGHT`), Pattern Altitudes, and Closed Runway `[X]` markings.

![Runway AI Operations Editor](screenshots/05_Runway_AI_Operations_Editor.png)

---

### 5. First-Run Setup & Mandatory Risk Disclaimer
Prompts on first launch for terms acceptance and automatically scans for your MSFS 2024 or MSFS 2020 Community folder (including Addon Linker junction links).

![First-Run Setup and Terms Disclaimer](screenshots/01_First_Use_Setup_and_Disclaimer.png)

---

## 🔒 Terms of Use & Safety Guarantee

* **Strictly for Personal Simulation Use**: Modifying third-party airport scenery files is intended solely for personal, private simulator use. **Redistributing, repackaging, or re-uploading modified 3rd-party scenery BGL files or packages is strictly prohibited.**
* **Automatic Backup Guarantee**: AFCADITOR automatically creates a safety backup (`.afcaditor.bak`) before modifying any file, with instant one-click restoration available directly in the top bar.

---

## 🛠 Key Features Summary

1. **Direct Binary `.BGL` Container Patching (`0x0056` & Native MSFS 2024 `0x0113`)**
   * Preserves 100% of custom 3D scenery models, aprons, painted lines, projected meshes, and terrain vectors.
   * Auto-synchronizes native MSFS 2024 `0x00FC` unique airline designator tables.
2. **Interactive 2D Airport Vector Canvas**
   * Real-time vector rendering with multi-layer toggles and Box Select (`Shift + Drag`).
3. **Automated AI Doctor Diagnostics**
   * Instant detection and one-click auto-fixes for common AI traffic issues.
4. **Runway AI Operations Control**
   * Independent primary and secondary AI landing/takeoff clearance flags.
5. **Direct Binary ATC Frequency Editing (`0x0012`)**
   * Edit ATIS, Ground, Tower, and Clearance frequencies and station callsigns directly inside compiled BGLs.
