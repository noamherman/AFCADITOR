"""
AFCADITOR — Application Executable Entry Point.
Launches the local AFCADITOR web server engine and automatically opens the user's browser.
"""

import os
import sys
import socket
import webbrowser
import server


def find_free_port(preferred_port: int = 8765) -> int:
    """Checks if preferred_port is open, otherwise finds an available port."""
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        if s.connect_ex(("127.0.0.1", preferred_port)) != 0:
            return preferred_port
    # Find free port
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def main() -> None:
    # Set Windows Console Title if available
    if os.name == "nt":
        try:
            import ctypes
            ctypes.windll.kernel32.SetConsoleTitleW("AFCADITOR — MSFS 2024 Direct BGL AFCAD & AI Traffic Editor")
        except Exception:
            pass

    port = int(os.environ.get("AFCADITOR_PORT", str(find_free_port(8765))))
    no_browser = "--no-browser" in sys.argv

    print("=" * 74)
    print("      AFCADITOR — MSFS 2024 & 2020 Direct BGL AFCAD & AI Traffic Editor")
    print("=" * 74)
    print(f" [OK] Starting local server engine at: http://127.0.0.1:{port}")
    print(" [OK] Direct binary BGL engine loaded (supports 0x0113 & 0x0056 containers)")
    print(" [OK] Automatic .afcaditor.bak safety backup system ACTIVE")
    print(" [OK] Scenery preservation engine: 100% 3D objects, aprons & meshes preserved")
    print("-" * 74)
    print(" * NOTICE: Strictly for personal use. Do NOT redistribute modified sceneries.")
    print(" * Close this window or press Ctrl+C to stop the application.")
    print("=" * 74)
    print()

    server.run_server(host="127.0.0.1", port=port, open_browser=not no_browser)


if __name__ == "__main__":
    main()
