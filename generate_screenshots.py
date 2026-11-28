"""
Captures high-resolution application screenshots and creates promotional visual assets for AFCADITOR.
"""

import os
import subprocess
import tempfile
from PIL import Image, ImageDraw, ImageFont


def capture_screenshot(url: str, output_path: str):
    chrome_path = r"C:\Program Files\Google\Chrome\Application\chrome.exe"
    edge_path = r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe"
    browser = chrome_path if os.path.isfile(chrome_path) else edge_path

    temp_user_data = tempfile.mkdtemp()
    abs_out = os.path.abspath(output_path)
    os.makedirs(os.path.dirname(abs_out), exist_ok=True)

    cmd = [
        browser,
        "--headless=new",
        f"--user-data-dir={temp_user_data}",
        f"--screenshot={abs_out}",
        "--window-size=1920,1080",
        "--hide-scrollbars",
        "--virtual-time-budget=3500",
        "--run-all-compositor-stages-before-draw",
        url,
    ]
    subprocess.run(cmd, capture_output=True, timeout=30)
    if os.path.isfile(abs_out):
        print(f"Captured: {output_path} ({os.path.getsize(abs_out):,} bytes)")
    else:
        print(f"Failed to capture: {output_path}")


def create_showcase_banner(output_path: str):
    """Creates a high-resolution marketing showcase banner for forums/Discord."""
    w, h = 1920, 1080
    banner = Image.new("RGBA", (w, h), (10, 14, 23, 255))
    draw = ImageDraw.Draw(banner)

    # Gradient-style subtle background accents
    for y in range(h):
        r = int(10 + (y / h) * 10)
        g = int(14 + (y / h) * 14)
        b = int(23 + (y / h) * 25)
        draw.line([(0, y), (w, y)], fill=(r, g, b, 255))

    # Header section
    draw.rounded_rectangle([60, 40, 1860, 210], radius=16, fill=(19, 27, 46, 255), outline=(59, 130, 246, 255), width=2)
    
    # Badge
    draw.rounded_rectangle([90, 70, 230, 125], radius=10, fill=(37, 99, 235, 255))
    draw.text((115, 82), "AFCAD", fill=(255, 255, 255, 255))

    # Title & Subtitle
    draw.text((255, 65), "AFCADITOR — MSFS 2024 & 2020 Direct BGL AFCAD Editor", fill=(241, 245, 249, 255))
    draw.text((255, 110), "Direct Binary .BGL Patcher • AI Traffic Repair Utility • 100% 3D Scenery Preservation Engine", fill=(6, 182, 212, 255))
    draw.text((255, 150), "Zero XML decompilation loss: Patches gate radii, airline codes, runways, and frequencies in-place with auto-backup.", fill=(148, 163, 184, 255))

    # 4 Main Feature Cards
    cards = [
        (
            "1. Direct Binary BGL Patching",
            "#3b82f6",
            [
                "• Supports native MSFS 2024 (0x0113) & MSFS (0x0056) formats",
                "• In-place container patching shifts section pointers automatically",
                "• 100% of custom 3D models, aprons, painted lines & meshes stay intact",
                "• Automatic .afcaditor.bak backup with one-click restore",
            ],
            60, 240, 930, 570
        ),
        (
            "2. Interactive 2D Vector Canvas",
            "#06b6d4",
            [
                "• Real-time pan & zoom with Aprons, Runways, Taxiways & Hold-Shorts",
                "• True-scale gate radius circles with live wingspan fit readouts",
                "• Box Select (Shift + Drag) for bulk gate editing across terminals",
                "• Live cursor coordinates, heading indicators & airline callout tags",
            ],
            960, 240, 1860, 570
        ),
        (
            "3. Automated 'AI Doctor' Repairs",
            "#10b981",
            [
                "• Calculates live AI Traffic Health Score (0 to 100) on any addon",
                "• Detects undersized gates (auto-upgrades to 18m / 24m / 36m / 40m)",
                "• Auto-enables pushback=BOTH on commercial gates with pushback=NONE",
                "• Auto-deduplicates duplicate gate numbers & highlights orphaned stands",
            ],
            60, 600, 930, 930
        ),
        (
            "4. Runway AI Operations & ATC Comms",
            "#f59e0b",
            [
                "• Toggle Primary & Secondary AI Takeoff and AI Landing clearances",
                "• Set Pattern directions (Left/Right) & closed runway [X] markings",
                "• Direct binary editing of ATIS, Ground, Tower, and Clearance frequencies",
                "• Fully standalone executable: Zero installation or dependencies needed",
            ],
            960, 600, 1860, 930
        ),
    ]

    for title, color, bullets, x1, y1, x2, y2 in cards:
        draw.rounded_rectangle([x1, y1, x2, y2], radius=14, fill=(17, 24, 39, 255), outline=(36, 49, 74, 255), width=2)
        draw.rounded_rectangle([x1 + 15, y1 + 15, x1 + 440, y1 + 55], radius=8, fill=(13, 20, 36, 255), outline=color, width=1)
        draw.text((x1 + 30, y1 + 25), title, fill=(241, 245, 249, 255))

        line_y = y1 + 75
        for bullet in bullets:
            draw.text((x1 + 30, line_y), bullet, fill=(203, 213, 225, 255))
            line_y += 35

    # Footer section
    draw.rounded_rectangle([60, 960, 1860, 1040], radius=10, fill=(13, 20, 36, 255), outline=(36, 49, 74, 255), width=1)
    draw.text((90, 985), "NOTICE: Licensed strictly for personal flight simulation use. Do NOT redistribute or re-publish modified 3rd-party sceneries.", fill=(245, 158, 11, 255))
    draw.text((1400, 985), "AFCADITOR v1.0 • Executable Standalone Edition", fill=(148, 163, 184, 255))

    banner.save(output_path, "PNG")
    print(f"Created showcase banner: {output_path} ({os.path.getsize(output_path):,} bytes)")


def main():
    screenshots_dir = "screenshots"
    os.makedirs(screenshots_dir, exist_ok=True)

    # 1. First-Use Setup & Risk Disclaimer Modal
    capture_screenshot(
        "http://127.0.0.1:8765/?firstRun=1",
        os.path.join(screenshots_dir, "01_First_Use_Setup_and_Disclaimer.png"),
    )

    # 2. 2D Interactive Airport Vector Map & Inspector
    capture_screenshot(
        "http://127.0.0.1:8765/?bgl=sample_airports/KJFK_Sample_Addon.bgl&inspectParking=0",
        os.path.join(screenshots_dir, "02_Interactive_2D_Airport_Vector_Map.png"),
    )

    # 3. AI Doctor Diagnostics & One-Click Repairs
    capture_screenshot(
        "http://127.0.0.1:8765/?bgl=sample_airports/KJFK_Sample_Addon.bgl&tab=tabDoctor",
        os.path.join(screenshots_dir, "03_AI_Doctor_Diagnostics_and_Repairs.png"),
    )

    # 4. Parking & Gate Property Editor (Bulk Toolbar & Airlines)
    capture_screenshot(
        "http://127.0.0.1:8765/?bgl=sample_airports/KJFK_Sample_Addon.bgl&tab=tabParkings",
        os.path.join(screenshots_dir, "04_Parking_and_Gate_Property_Editor.png"),
    )

    # 5. Runway AI Operations Editor
    capture_screenshot(
        "http://127.0.0.1:8765/?bgl=sample_airports/KJFK_Sample_Addon.bgl&tab=tabRunways",
        os.path.join(screenshots_dir, "05_Runway_AI_Operations_Editor.png"),
    )

    # 6. High-Resolution Visual Showcase Banner
    create_showcase_banner(
        os.path.join(screenshots_dir, "06_AFCADITOR_Feature_Showcase_Banner.png")
    )


if __name__ == "__main__":
    main()
