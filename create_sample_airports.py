"""
Generates realistic sample MSFS addon airport BGL files for instant demonstration,
screenshot generation, and offline testing of AFCADITOR.
"""

import os
import struct
import bgl_core


def create_sample_kjfk(out_path: str):
    os.makedirs(os.path.dirname(os.path.abspath(out_path)), exist_ok=True)
    
    # KJFK Center Coordinates
    lat = 40.639722
    lon = -73.778889
    lat_r = bgl_core.encode_lat(lat)
    lon_r = bgl_core.encode_lon(lon)
    
    # 1. Airport Name (0x0019)
    name_bytes = "John F. Kennedy Intl (Sample Scenery)".encode("utf-8") + b"\x00"
    name_sub = struct.pack("<HI", 0x0019, 6 + len(name_bytes)) + name_bytes
    
    # 2. Runways (0x00CE)
    # Runway 1: 04L / 22R (Length: 3682m, Width: 45m, Heading: 44°)
    rwy1_payload = struct.pack(
        "<HBBBBIIIIIffffHBB",
        0, 4, 1, 22, 2, # ASPHALT, 04L, 22R
        0, 0, bgl_core.encode_lon(lon - 0.005), bgl_core.encode_lat(lat - 0.005), 4000,
        3682.0, 45.0, 44.0, 305.0,
        0, 0, 0 # Open for AI takeoff & landing on both ends
    )
    rwy1_sub = struct.pack("<HI", 0x00CE, 6 + len(rwy1_payload)) + rwy1_payload

    # Runway 2: 13R / 31L (Length: 4423m, Width: 60m, Heading: 134°)
    rwy2_payload = struct.pack(
        "<HBBBBIIIIIffffHBB",
        1, 13, 2, 31, 1, # CONCRETE, 13R, 31L
        0, 0, bgl_core.encode_lon(lon + 0.005), bgl_core.encode_lat(lat + 0.002), 4000,
        4423.0, 60.0, 134.0, 305.0,
        0, 0, 0x08 # Secondary Takeoff closed (31L takeoff closed) to test AI operations editor!
    )
    rwy2_sub = struct.pack("<HI", 0x00CE, 6 + len(rwy2_payload)) + rwy2_payload

    # 3. Comms / Frequencies (0x0012)
    comms_sub = bytearray()
    comms_data = [
        (0x0001, 128725000, "KENNEDY ATIS"),
        (0x0007, 135050000, "KENNEDY DELIVERY"),
        (0x0005, 121900000, "KENNEDY GROUND"),
        (0x0006, 119100000, "KENNEDY TOWER"),
        (0x0008, 125700000, "NEW YORK APPROACH"),
        (0x0009, 135900000, "NEW YORK DEPARTURE"),
    ]
    for ct, cf, cn in comms_data:
        c_bytes = cn.encode("utf-8") + b"\x00"
        comms_sub += struct.pack("<HIHI", 0x0012, 6 + 2 + 4 + len(c_bytes), ct, cf) + c_bytes

    # 4. TaxiwayPoints (0x001A): taxiway nodes, intersections, hold shorts
    pts = [
        # Runway 04L/22R centerline nodes
        (1, 0, lon - 0.015, lat - 0.015), # 0: Rwy 04L threshold
        (1, 0, lon - 0.005, lat - 0.005), # 1: Rwy mid
        (1, 0, lon + 0.005, lat + 0.005), # 2: Rwy 22R threshold
        # Hold shorts
        (2, 0, lon - 0.006, lat - 0.003), # 3: Hold short A1
        (2, 0, lon + 0.004, lat + 0.007), # 4: Hold short B1
        # Taxiway Alpha nodes
        (1, 0, lon - 0.008, lat - 0.002), # 5: Taxiway A node 1
        (1, 0, lon - 0.002, lat + 0.004), # 6: Taxiway A node 2
        (1, 0, lon + 0.002, lat + 0.008), # 7: Taxiway A node 3
        # Gate connection nodes
        (1, 0, lon - 0.009, lat + 0.001), # 8: Terminal 4 lead-in
        (1, 0, lon - 0.004, lat + 0.006), # 9: Terminal 8 lead-in
    ]
    pts_payload = bytearray(struct.pack("<H", len(pts)))
    for p_type, p_orient, p_lon, p_lat in pts:
        pts_payload += struct.pack("<BBHII", p_type, p_orient, 0, bgl_core.encode_lon(p_lon), bgl_core.encode_lat(p_lat))
    pts_sub = struct.pack("<HI", 0x001A, 6 + len(pts_payload)) + pts_payload

    # 5. TaxiwayNames (0x001D)
    tnames = ["", "A", "B", "C", "D", "K", "T"]
    tnames_payload = bytearray(struct.pack("<H", len(tnames)))
    for tn in tnames:
        tnames_payload += tn.encode("utf-8").ljust(8, b"\x00")[:8]
    tnames_sub = struct.pack("<HI", 0x001D, 6 + len(tnames_payload)) + tnames_payload

    # 6. TaxiwayPaths (0x00D4)
    # Types: 1=RUNWAY, 2=TAXI, 3=TAXILINE
    paths = [
        # Runway paths
        (0, 1, 1, 0, 45.0), # Rwy 04L
        (1, 2, 1, 0, 45.0), # Rwy 22R
        # Exit to hold short
        (1, 3, 2, 1, 23.0), # Exit to HS A1
        (3, 5, 2, 1, 23.0), # HS to Twy A
        (2, 4, 2, 2, 23.0), # Exit to HS B1
        (4, 7, 2, 2, 23.0), # HS to Twy B
        # Twy A spine
        (5, 6, 2, 1, 25.0),
        (6, 7, 2, 1, 25.0),
        # Twy to terminals
        (5, 8, 2, 3, 20.0),
        (6, 9, 2, 4, 20.0),
    ]
    paths_payload = bytearray(struct.pack("<H", len(paths)))
    for s_idx, e_idx, p_type, name_idx, width in paths:
        type_flags = (p_type & 0x0F) | 0x20 # drawSurface
        p_entry = struct.pack(
            "<HHBBBBfI",
            s_idx, e_idx, type_flags, name_idx,
            3, # centerline + centerlineLight
            0, # asphalt
            width,
            500000 # weight limit
        )
        p_entry += b"\x00" * 32
        p_entry += struct.pack("<BBB H", 0, 0, 0, e_idx)
        paths_payload += p_entry
    paths_sub = struct.pack("<HI", 0x00D4, 6 + len(paths_payload)) + paths_payload

    # 7. Apron Polygons (0x00D0)
    # Main Terminal Ramp Polygon
    apron_verts = [
        (lat - 0.005, lon - 0.012),
        (lat + 0.008, lon - 0.008),
        (lat + 0.012, lon + 0.002),
        (lat + 0.006, lon + 0.010),
        (lat - 0.002, lon + 0.005),
        (lat - 0.006, lon - 0.004),
    ]
    apron_payload = bytearray(b"\x00" * 48)
    apron_payload += struct.pack("<HH", len(apron_verts), len(apron_verts) - 2)
    for a_lat, a_lon in apron_verts:
        apron_payload += struct.pack("<II", bgl_core.encode_lon(a_lon), bgl_core.encode_lat(a_lat))
    apron_sub = struct.pack("<HI", 0x00D0, 6 + len(apron_payload)) + apron_payload

    # 8. TaxiwayParking (0x00E7)
    # Gates at Terminal 4 & Terminal 8 with varied airlines, radii, and AI Doctor issues:
    # 1. Gate A1: GATE_HEAVY (38m, AAL, BAW, DLH, pushback=BOTH)
    # 2. Gate A2: GATE_HEAVY (36m, ELY, AFR, pushback=BOTH)
    # 3. Gate A3: GATE_MEDIUM (24m, DAL, pushback=BOTH)
    # 4. Gate A4: GATE_MEDIUM (14m -> Undersized! Needs 24m, pushback=NONE -> Issue!)
    # 5. Gate B1: GATE_HEAVY (34m, UAL, ACA, pushback=BOTH)
    # 6. Gate B2: GATE_MEDIUM (24m, JBU, pushback=LEFT)
    # 7. Gate B3: GATE_SMALL (18m, SWA, pushback=RIGHT)
    # 8. Gate B4: GATE_HEAVY (38m, UAE, QTR, pushback=BOTH)
    # 9. Gate C1: GATE_MEDIUM (24m, KLM, pushback=BOTH)
    # 10. Gate C2: GATE_SMALL (18m, ENY, pushback=BOTH)
    # 11. Cargo Ramp 1: RAMP_CARGO (36m, FDX, pushback=BOTH)
    # 12. Cargo Ramp 2: RAMP_CARGO (20m -> Undersized! Needs 36m, UPS, pushback=NONE)
    # 13. Duplicate Gate: Gate A1 duplicate number to trigger AI Doctor duplicate gate detection!
    gates = [
        # name_id, number, type_id, radius, hdg, pushback_id, airlines, lat, lon
        (12, 1, 14, 38.0, 95.0, 3, ["AAL", "BAW", "DLH"], lat + 0.002, lon - 0.010), # Gate A1
        (12, 2, 14, 36.0, 95.0, 3, ["ELY", "AFR"], lat + 0.003, lon - 0.010),        # Gate A2
        (12, 3, 13, 24.0, 95.0, 3, ["DAL"], lat + 0.004, lon - 0.010),               # Gate A3
        (12, 4, 13, 14.0, 95.0, 0, ["DAL"], lat + 0.005, lon - 0.010),               # Gate A4 (Undersized 14m & No pushback)
        (13, 1, 14, 34.0, 275.0, 3, ["UAL", "ACA"], lat + 0.002, lon - 0.006),       # Gate B1
        (13, 2, 13, 24.0, 275.0, 1, ["JBU"], lat + 0.003, lon - 0.006),              # Gate B2
        (13, 3, 12, 18.0, 275.0, 2, ["SWA"], lat + 0.004, lon - 0.006),              # Gate B3
        (13, 4, 14, 38.0, 275.0, 3, ["UAE", "QTR"], lat + 0.005, lon - 0.006),       # Gate B4
        (14, 1, 13, 24.0, 180.0, 3, ["KLM", "SAS"], lat + 0.007, lon - 0.004),       # Gate C1
        (14, 2, 12, 18.0, 180.0, 3, ["ENY", "RPA"], lat + 0.007, lon - 0.002),       # Gate C2
        (1, 1, 6, 36.0, 0.0, 3, ["FDX"], lat - 0.004, lon - 0.008),                  # Cargo 1
        (1, 2, 6, 20.0, 0.0, 0, ["UPS"], lat - 0.004, lon - 0.006),                  # Cargo 2 (Undersized 20m & No pushback)
        (12, 1, 14, 36.0, 95.0, 3, ["BAW"], lat + 0.001, lon - 0.010),               # Gate A1 (Duplicate!)
    ]

    p_entries = bytearray()
    for g_name, g_num, g_type, g_rad, g_hdg, g_push, g_airs, g_lat, g_lon in gates:
        n_air = len(g_airs)
        flags = (g_name & 0x3F) | ((g_push & 0x03) << 6) | ((g_type & 0x0F) << 8) | ((g_num & 0xFFF) << 12) | ((n_air & 0xFF) << 24)
        entry = struct.pack(
            "<IffffffII",
            flags, g_rad, g_hdg,
            0.0, 0.0, 0.0, 0.0,
            bgl_core.encode_lon(g_lon), bgl_core.encode_lat(g_lat)
        )
        entry += struct.pack("<BB6sfff", 1, 0, b"\x00" * 6, 0.0, 0.0, g_hdg)
        for code in g_airs:
            entry += code.encode("latin1").ljust(4, b"\x00")[:4]
        p_entries += entry

    park_payload = struct.pack("<H", len(gates)) + p_entries
    park_sub = struct.pack("<HI", 0x00E7, 6 + len(park_payload)) + park_payload

    # Assemble all subrecords
    subrecords = name_sub + rwy1_sub + rwy2_sub + comms_sub + pts_sub + tnames_sub + paths_sub + apron_sub + park_sub

    # Build Airport record (0x0056)
    ap_size = 68 + len(subrecords)
    icao_val = 0
    for ch in "KJFK":
        icao_val = icao_val * 38 + (ord(ch) - ord("A") + 12)
    icao_raw = icao_val << 5

    ap_hdr = bytearray(68)
    struct.pack_into("<HI", ap_hdr, 0, 0x0056, ap_size)
    struct.pack_into("<BBBBBB", ap_hdr, 6, 2, len(comms_data), 0, 0, 0, 0)
    struct.pack_into("<IIiIIif", ap_hdr, 12, lon_r, lat_r, 4000, lon_r, lat_r, 4000, -13.0)
    struct.pack_into("<I", ap_hdr, 40, icao_raw)
    ap_hdr[0x35] = 100 # traffic scalar
    ap_hdr[0x36] = 0x01 # star airport

    airport_record = ap_hdr + subrecords

    # Section 0x0003 Subsection (16 bytes)
    sub_off = 56 + 20 + 16 # 92
    sub_hdr = struct.pack("<IIII", 0x0003, 1, sub_off, len(airport_record))

    # Section 0x0003 entry (20 bytes)
    sec_entry = struct.pack("<IIIII", 0x0003, 0, 1, 56 + 20, 16 + len(airport_record))

    # File Header (56 bytes)
    hdr = bytearray(56)
    struct.pack_into("<HHI", hdr, 0, 0x0201, 0x1992, 56)
    struct.pack_into("<I", hdr, 20, 1)

    bgl_data = hdr + sec_entry + sub_hdr + airport_record
    with open(out_path, "wb") as f:
        f.write(bgl_data)
    print(f"Created sample airport BGL: {out_path} ({len(bgl_data)} bytes)")


if __name__ == "__main__":
    create_sample_kjfk("sample_airports/KJFK_Sample_Addon.bgl")
