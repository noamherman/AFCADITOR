"""
AFCADITOR — Local Web UI & REST API Server for MSFS 2024 Direct BGL AFCAD Editing.
Zero third-party dependencies required (runs on standard Python 3.10+ library).
"""

from __future__ import annotations
import os
import sys
import json
import shutil
import datetime
import subprocess
import webbrowser
import urllib.parse
from http.server import ThreadingHTTPServer, SimpleHTTPRequestHandler
from typing import Any, Dict, List, Optional

from bgl_core import (
    BglAirportParser,
    detect_msfs2024_community_folders,
    scan_folder_for_airport_bgls,
    PARKING_NAMES,
    PARKING_TYPES,
    PARKING_SUFFIXES_REV,
    PUSHBACK_TYPES,
    COM_TYPES,
)

# Determine root directories (support PyInstaller frozen binary & standard python execution)
if getattr(sys, "frozen", False):
    BASE_DIR = getattr(sys, "_MEIPASS", os.path.dirname(sys.executable))
    APP_EXE_DIR = os.path.dirname(sys.executable)
else:
    BASE_DIR = os.path.dirname(os.path.abspath(__file__))
    APP_EXE_DIR = BASE_DIR

STATIC_DIR = os.path.join(BASE_DIR, "static")
if not os.path.isdir(STATIC_DIR):
    local_static = os.path.join(APP_EXE_DIR, "static")
    if os.path.isdir(local_static):
        STATIC_DIR = local_static

SAMPLE_DIR = os.path.join(APP_EXE_DIR, "sample_airports")
if not os.path.isdir(SAMPLE_DIR):
    bundled_samples = os.path.join(BASE_DIR, "sample_airports")
    if os.path.isdir(bundled_samples):
        SAMPLE_DIR = bundled_samples

# Persistent user configuration
APPDATA_DIR = os.path.join(os.environ.get("APPDATA", os.path.expanduser("~")), "AFCADITOR")
SETTINGS_FILE = os.path.join(APPDATA_DIR, "settings.json")


def load_settings() -> Dict[str, Any]:
    default_settings: Dict[str, Any] = {
        "disclaimerAccepted": False,
        "disclaimerAcceptedDate": None,
        "communityFolder": "",
        "recentFolders": [],
    }
    if os.path.isfile(SETTINGS_FILE):
        try:
            with open(SETTINGS_FILE, "r", encoding="utf-8") as f:
                data = json.load(f)
                default_settings.update(data)
        except Exception:
            pass
    return default_settings


def save_settings(new_data: Dict[str, Any]) -> Dict[str, Any]:
    os.makedirs(APPDATA_DIR, exist_ok=True)
    current = load_settings()
    current.update(new_data)
    try:
        with open(SETTINGS_FILE, "w", encoding="utf-8") as f:
            json.dump(current, f, indent=2)
    except Exception as e:
        sys.stderr.write(f"[AFCADITOR] Failed to save settings: {e}\n")
    return current


def pick_windows_folder(initial_dir: str = "") -> str:
    """Invokes the native Windows Folder Picker dialog."""
    # 1. Try Tkinter
    try:
        import tkinter as tk
        from tkinter import filedialog
        root = tk.Tk()
        root.withdraw()
        root.attributes("-topmost", True)
        root.focus_force()
        idir = initial_dir if (initial_dir and os.path.isdir(initial_dir)) else None
        folder = filedialog.askdirectory(title="Select MSFS Community Folder", initialdir=idir)
        root.destroy()
        if folder:
            return os.path.normpath(folder)
    except Exception:
        pass

    # 2. PowerShell FolderBrowserDialog fallback
    try:
        ps_cmd = (
            "[System.Reflection.Assembly]::LoadWithPartialName('System.Windows.Forms') | Out-Null; "
            "$f = New-Object System.Windows.Forms.FolderBrowserDialog; "
            "$f.Description = 'Select MSFS Community Folder'; "
            "if ($f.ShowDialog() -eq [System.Windows.Forms.DialogResult]::OK) { Write-Output $f.SelectedPath }"
        )
        res = subprocess.run(
            ["powershell", "-NoProfile", "-Command", ps_cmd],
            capture_output=True,
            text=True,
            timeout=30,
        )
        out = res.stdout.strip()
        if out and os.path.isdir(out):
            return os.path.normpath(out)
    except Exception:
        pass

    return ""


def get_detected_community_folders() -> List[str]:
    """Returns detected Community folders including sample airports and user configured folder."""
    folders = detect_msfs2024_community_folders()
    settings = load_settings()
    saved = settings.get("communityFolder", "").strip()
    if saved and os.path.isdir(saved) and saved not in folders:
        folders.insert(0, saved)
    
    # Add sample_airports if available for instant demo
    if os.path.isdir(SAMPLE_DIR) and SAMPLE_DIR not in folders:
        folders.append(os.path.normpath(SAMPLE_DIR))
        
    return folders


class AfcaditorRequestHandler(SimpleHTTPRequestHandler):
    """Handles static frontend assets and JSON API routes for AFCADITOR."""

    def __init__(self, *args: Any, **kwargs: Any) -> None:
        super().__init__(*args, directory=STATIC_DIR, **kwargs)

    def log_message(self, format: str, *args: Any) -> None:
        sys.stdout.write(f"[AFCADITOR] {self.address_string()} - {format % args}\n")

    def end_headers(self) -> None:
        self.send_header("Cache-Control", "no-cache, no-store, must-revalidate")
        self.send_header("Pragma", "no-cache")
        self.send_header("Expires", "0")
        super().end_headers()

    def _send_json(self, payload: Any, status: int = 200) -> None:
        body = json.dumps(payload).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def _read_json_body(self) -> Dict[str, Any]:
        length = int(self.headers.get("Content-Length", "0"))
        if length <= 0:
            return {}
        raw = self.rfile.read(length)
        return json.loads(raw.decode("utf-8"))

    def do_GET(self) -> None:
        parsed_url = urllib.parse.urlparse(self.path)
        path = parsed_url.path
        qs = urllib.parse.parse_qs(parsed_url.query)

        try:
            if path == "/api/settings":
                settings = load_settings()
                detected = get_detected_community_folders()
                # Determine default folder
                default_folder = settings.get("communityFolder", "")
                if not default_folder or not os.path.isdir(default_folder):
                    default_folder = detected[0] if detected else ""

                is_first_run = not bool(settings.get("disclaimerAccepted")) or not bool(settings.get("communityFolder"))
                self._send_json({
                    "ok": True,
                    "settings": settings,
                    "detectedFolders": detected,
                    "defaultFolder": default_folder,
                    "sampleFolder": os.path.normpath(SAMPLE_DIR) if os.path.isdir(SAMPLE_DIR) else "",
                    "isFirstRun": is_first_run,
                })
                return

            if path == "/api/config":
                folders = get_detected_community_folders()
                settings = load_settings()
                default_f = settings.get("communityFolder", "")
                if not default_f or not os.path.isdir(default_f):
                    default_f = folders[0] if folders else ""

                self._send_json({
                    "ok": True,
                    "communityFolders": folders,
                    "defaultFolder": default_f,
                    "sampleFolder": os.path.normpath(SAMPLE_DIR) if os.path.isdir(SAMPLE_DIR) else "",
                    "enums": {
                        "parkingNames": list(PARKING_NAMES.values()),
                        "parkingTypes": list(PARKING_TYPES.values()),
                        "parkingSuffixes": [k for k in PARKING_SUFFIXES_REV.keys() if k != ""],
                        "pushbackTypes": list(PUSHBACK_TYPES.values()),
                        "comTypes": list(COM_TYPES.values()),
                    },
                })
                return

            if path == "/api/scan":
                folder = qs.get("folder", [""])[0].strip()
                if not folder:
                    folders = get_detected_community_folders()
                    folder = folders[0] if folders else ""
                if not folder or not os.path.isdir(folder):
                    self._send_json({"ok": False, "error": f"Directory not found: {folder}"}, status=400)
                    return
                airports = scan_folder_for_airport_bgls(folder)
                self._send_json({
                    "ok": True,
                    "folder": folder,
                    "count": len(airports),
                    "airports": airports,
                })
                return

            if path == "/api/airport":
                bgl_path = qs.get("path", [""])[0].strip()
                if not bgl_path or not os.path.isfile(bgl_path):
                    self._send_json({"ok": False, "error": f"BGL file not found: {bgl_path}"}, status=404)
                    return
                parsed_data = BglAirportParser.parse_bgl(bgl_path)
                self._send_json({"ok": True, "data": parsed_data})
                return

            # Serve static frontend files
            if path == "/":
                self.path = "/index.html"
            return super().do_GET()

        except Exception as e:
            self._send_json({"ok": False, "error": str(e)}, status=500)

    def do_POST(self) -> None:
        parsed_url = urllib.parse.urlparse(self.path)
        path = parsed_url.path

        try:
            body = self._read_json_body()

            if path == "/api/settings":
                updates: Dict[str, Any] = {}
                if "disclaimerAccepted" in body:
                    updates["disclaimerAccepted"] = bool(body["disclaimerAccepted"])
                    if updates["disclaimerAccepted"]:
                        updates["disclaimerAcceptedDate"] = datetime.datetime.now().isoformat()
                if "communityFolder" in body:
                    cf = body["communityFolder"].strip()
                    updates["communityFolder"] = cf
                    if cf and os.path.isdir(cf):
                        recents = load_settings().get("recentFolders", [])
                        if cf not in recents:
                            recents.insert(0, cf)
                        updates["recentFolders"] = recents[:10]

                saved = save_settings(updates)
                self._send_json({"ok": True, "settings": saved})
                return

            if path == "/api/browse-folder":
                initial = body.get("initialFolder", "").strip()
                chosen = pick_windows_folder(initial)
                self._send_json({"ok": True, "folder": chosen})
                return

            if path == "/api/airport/save":
                bgl_path = body.get("filePath", "").strip()
                if not bgl_path or not os.path.isfile(bgl_path):
                    self._send_json({"ok": False, "error": f"BGL file not found: {bgl_path}"}, status=404)
                    return
                edits = body.get("edits", {})
                create_backup = bool(body.get("createBackup", True))
                output_path = body.get("outputPath") or None

                patch_res = BglAirportParser.patch_bgl(
                    bgl_path,
                    edits,
                    create_backup=create_backup,
                    output_path=output_path,
                )
                updated_data = BglAirportParser.parse_bgl(output_path or bgl_path)
                self._send_json({
                    "ok": True,
                    "patchResult": patch_res,
                    "data": updated_data,
                })
                return

            if path == "/api/airport/autofix":
                bgl_path = body.get("filePath", "").strip()
                if not bgl_path or not os.path.isfile(bgl_path):
                    self._send_json({"ok": False, "error": f"BGL file not found: {bgl_path}"}, status=404)
                    return
                fix_ids = body.get("fixIds", [])
                res = BglAirportParser.apply_ai_doctor_autofix(bgl_path, fix_ids)
                self._send_json({
                    "ok": True,
                    "patchResult": res["patchResult"],
                    "appliedLog": res["appliedLog"],
                    "data": res["airportData"],
                })
                return

            if path == "/api/airport/restore":
                bgl_path = body.get("filePath", "").strip()
                bak_path = bgl_path + ".afcaditor.bak"
                if not bgl_path or not os.path.isfile(bak_path):
                    self._send_json({"ok": False, "error": "Backup file (.afcaditor.bak) not found."}, status=404)
                    return
                shutil.copy2(bak_path, bgl_path)
                restored_data = BglAirportParser.parse_bgl(bgl_path)
                self._send_json({
                    "ok": True,
                    "message": "Restored original BGL from .afcaditor.bak backup.",
                    "data": restored_data,
                })
                return

            self._send_json({"ok": False, "error": f"Unknown API endpoint: {path}"}, status=404)

        except Exception as e:
            self._send_json({"ok": False, "error": str(e)}, status=500)


def run_server(host: str = "127.0.0.1", port: int = 8765, open_browser: bool = True) -> None:
    os.makedirs(STATIC_DIR, exist_ok=True)
    server = ThreadingHTTPServer((host, port), AfcaditorRequestHandler)
    url = f"http://{host}:{port}"
    print("=" * 72)
    print("  AFCADITOR — MSFS 2024 & 2020 Direct BGL AFCAD & AI Traffic Editor")
    print(f"  Server running at: {url}")
    print(f"  Static directory:  {STATIC_DIR}")
    print(f"  App settings:      {SETTINGS_FILE}")
    print("=" * 72)
    if open_browser:
        try:
            webbrowser.open(url)
        except Exception:
            pass
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nShutting down AFCADITOR server...")
        server.server_close()


if __name__ == "__main__":
    port_num = int(os.environ.get("AFCADITOR_PORT", "8765"))
    no_browser = "--no-browser" in sys.argv
    run_server(port=port_num, open_browser=not no_browser)
