"""
AFCADITOR — MSFS 2024 Direct BGL Binary Parser, Patcher & AI Doctor Engine.
Preserves all scenery objects, aprons, painted lines, projected meshes, and custom subrecords untouched
while decoding and patching Airport, Runway, Parking, Taxiway, and Comms records with byte-accurate
offset recalculation.
"""

from __future__ import annotations
import os
import re
import math
import shutil
import struct
from typing import Any, Dict, List, Optional, Tuple


# ============================================================================
# BGL Coordinate & Identifier Encodings
# ============================================================================

def decode_lon(raw_lon: int) -> float:
    return (raw_lon * (360.0 / 805306368.0)) - 180.0


def encode_lon(lon_deg: float) -> int:
    val = int(round((lon_deg + 180.0) * (805306368.0 / 360.0)))
    return max(0, min(0xFFFFFFFF, val))


def decode_lat(raw_lat: int) -> float:
    return 90.0 - (raw_lat * (180.0 / 536870912.0))


def encode_lat(lat_deg: float) -> int:
    val = int(round((90.0 - lat_deg) * (536870912.0 / 180.0)))
    return max(0, min(0xFFFFFFFF, val))


def decode_icao(raw_icao: int, shifted: bool = True, bit_shift: int = 5) -> str:
    val = (raw_icao >> bit_shift) if shifted else (raw_icao >> bit_shift if bit_shift != 5 else raw_icao)
    chars: List[str] = []
    while val > 0:
        rem = val % 38
        val //= 38
        if rem == 0:
            continue
        elif 2 <= rem <= 11:
            chars.append(chr(ord('0') + rem - 2))
        elif 12 <= rem <= 37:
            chars.append(chr(ord('A') + rem - 12))
        else:
            chars.append('_')
    return ''.join(reversed(chars))


def haversine_meters(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    r = 6371000.0
    p1 = math.radians(lat1)
    p2 = math.radians(lat2)
    dp = math.radians(lat2 - lat1)
    dl = math.radians(lon2 - lon1)
    a = math.sin(dp / 2.0) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2.0) ** 2
    return 2.0 * r * math.atan2(math.sqrt(a), math.sqrt(max(0.0, 1.0 - a)))


# ============================================================================
# BGL Enumerations
# ============================================================================

PARKING_NAMES: Dict[int, str] = {
    0: "NONE",
    1: "PARKING",
    2: "N_PARKING",
    3: "NE_PARKING",
    4: "E_PARKING",
    5: "SE_PARKING",
    6: "S_PARKING",
    7: "SW_PARKING",
    8: "W_PARKING",
    9: "NW_PARKING",
    10: "GATE",
    11: "DOCK",
    12: "GATE_A", 13: "GATE_B", 14: "GATE_C", 15: "GATE_D", 16: "GATE_E",
    17: "GATE_F", 18: "GATE_G", 19: "GATE_H", 20: "GATE_I", 21: "GATE_J",
    22: "GATE_K", 23: "GATE_L", 24: "GATE_M", 25: "GATE_N", 26: "GATE_O",
    27: "GATE_P", 28: "GATE_Q", 29: "GATE_R", 30: "GATE_S", 31: "GATE_T",
    32: "GATE_U", 33: "GATE_V", 34: "GATE_W", 35: "GATE_X", 36: "GATE_Y",
    37: "GATE_Z",
}
PARKING_NAMES_REV: Dict[str, int] = {v: k for k, v in PARKING_NAMES.items()}

PARKING_SUFFIXES: Dict[int, str] = {
    0: "NONE",
    12: "A", 13: "B", 14: "C", 15: "D", 16: "E", 17: "F", 18: "G",
    19: "H", 20: "I", 21: "J", 22: "K", 23: "L", 24: "M", 25: "N",
    26: "O", 27: "P", 28: "Q", 29: "R", 30: "S", 31: "T", 32: "U",
    33: "V", 34: "W", 35: "X", 36: "Y", 37: "Z",
}
# Support 1..26 fallback if a compiler writes 1..26 for A..Z
for _i in range(1, 12):
    PARKING_SUFFIXES.setdefault(_i, chr(ord('A') + _i - 1))
PARKING_SUFFIXES_REV: Dict[str, int] = {"NONE": 0, "": 0}
for _code in range(12, 38):
    PARKING_SUFFIXES_REV[chr(ord('A') + _code - 12)] = _code

PARKING_TYPES: Dict[int, str] = {
    0: "NONE",
    1: "RAMP_GA",
    2: "RAMP_GA_SMALL",
    3: "RAMP_GA_MEDIUM",
    4: "RAMP_GA_LARGE",
    5: "RAMP_CARGO",
    6: "RAMP_MIL_CARGO",
    7: "RAMP_MIL_COMBAT",
    8: "GATE_SMALL",
    9: "GATE_MEDIUM",
    10: "GATE_HEAVY",
    11: "DOCK_GA",
    12: "FUEL",
    13: "VEHICLE",
    14: "RAMP_GA_EXTRA",
    15: "GATE_EXTRA",
}
PARKING_TYPES_REV: Dict[str, int] = {v: k for k, v in PARKING_TYPES.items()}

PUSHBACK_TYPES: Dict[int, str] = {
    0: "NONE",
    1: "LEFT",
    2: "RIGHT",
    3: "BOTH",
}
PUSHBACK_TYPES_REV: Dict[str, int] = {v: k for k, v in PUSHBACK_TYPES.items()}

RUNWAY_DESIGNATORS: Dict[int, str] = {
    0: "",
    1: "L",
    2: "R",
    3: "C",
    4: "W",
    5: "A",
    6: "B",
}
RUNWAY_DESIGNATORS_REV: Dict[str, int] = {v: k for k, v in RUNWAY_DESIGNATORS.items()}

SURFACE_TYPES: Dict[int, str] = {
    0x00: "CONCRETE",
    0x01: "GRASS",
    0x02: "WATER",
    0x03: "CEMENT",
    0x04: "ASPHALT",
    0x07: "CLAY",
    0x08: "SNOW",
    0x09: "ICE",
    0x0C: "DIRT",
    0x0D: "CORAL",
    0x0E: "GRAVEL",
    0x0F: "OIL_TREATED",
    0x10: "STEEL_MATS",
    0x11: "BITUMINOUS",
    0x12: "BRICK",
    0x13: "MACADAM",
    0x14: "PLANKS",
    0x15: "SAND",
    0x16: "SHALE",
    0x17: "TARMAC",
    0xFE: "UNKNOWN",
}

COM_TYPES: Dict[int, str] = {
    0x0001: "ATIS",
    0x0002: "MULTICOM",
    0x0003: "UNICOM",
    0x0004: "CTAF",
    0x0005: "GROUND",
    0x0006: "TOWER",
    0x0007: "CLEARANCE",
    0x0008: "APPROACH",
    0x0009: "DEPARTURE",
    0x000A: "CENTER",
    0x000B: "FSS",
    0x000C: "AWOS",
    0x000D: "ASOS",
    0x000E: "CLEARANCE_PRE_TAXI",
    0x000F: "REMOTE_CLEARANCE_DELIVERY",
}
COM_TYPES_REV: Dict[str, int] = {v: k for k, v in COM_TYPES.items()}

TAXI_POINT_TYPES: Dict[int, str] = {
    0: "NONE",
    1: "NORMAL",
    2: "HOLD_SHORT",
    4: "ILS_HOLD_SHORT",
    5: "HOLD_SHORT_NO_DRAW",
    6: "ILS_HOLD_SHORT_NO_DRAW",
}

TAXI_PATH_TYPES: Dict[int, str] = {
    0: "NONE",
    1: "TAXI",
    2: "RUNWAY",
    3: "PARKING",
    4: "PATH",
    5: "CLOSED",
    6: "VEHICLE",
    7: "ROAD",
    8: "PAINTEDLINE",
}


def format_runway_end(num: int, des: int) -> str:
    compass = {37: "N", 38: "NE", 39: "E", 40: "SE", 41: "S", 42: "SW", 43: "W", 44: "NW"}
    n_str = compass.get(num, f"{num:02d}")
    d_str = RUNWAY_DESIGNATORS.get(des, "")
    return f"{n_str}{d_str}"


def format_parking_display_name(name_str: str, number: int, suffix_str: str) -> str:
    prefix_map = {
        "NONE": "Stand",
        "PARKING": "Parking",
        "N_PARKING": "N Parking",
        "NE_PARKING": "NE Parking",
        "E_PARKING": "E Parking",
        "SE_PARKING": "SE Parking",
        "S_PARKING": "S Parking",
        "SW_PARKING": "SW Parking",
        "W_PARKING": "W Parking",
        "NW_PARKING": "NW Parking",
        "GATE": "Gate",
        "DOCK": "Dock",
    }
    if name_str in prefix_map:
        base = f"{prefix_map[name_str]} {number}"
    elif name_str.startswith("GATE_"):
        letter = name_str.split("_")[1]
        base = f"Gate {letter}{number}"
    else:
        base = f"{name_str} {number}"
    if suffix_str and suffix_str != "NONE":
        base = f"{base}{suffix_str}"
    return base


# ============================================================================
# BGL Airport Parser & Binary Patcher
# ============================================================================

class BglAirportParser:
    """
    Parses and directly patches MSFS 2024 & 2020 BGL files containing Airport (0x0003) sections.
    """

    @staticmethod
    def quick_inspect_bgl(file_path: str) -> Optional[Dict[str, Any]]:
        """
        Fast header inspection to check if a BGL file contains an Airport section (0x0003)
        and extract its ICAO, Name, Coordinates, and counts without parsing all geometry.
        """
        try:
            file_size = os.path.getsize(file_path)
            if file_size < 56:
                return None
            with open(file_path, "rb") as f:
                header_data = f.read(4096)
                if len(header_data) < 56:
                    return None
                magic, magic2, hdr_size = struct.unpack_from("<HHI", header_data, 0)
                if magic != 0x0201 or magic2 != 0x1992 or hdr_size < 56:
                    return None
                num_sections = struct.unpack_from("<I", header_data, 20)[0]
                if num_sections == 0 or num_sections > 500:
                    return None

                if hdr_size + num_sections * 20 > len(header_data):
                    f.seek(0)
                    header_data = f.read(hdr_size + num_sections * 20)

                for s in range(num_sections):
                    sec_off = hdr_size + s * 20
                    if sec_off + 20 > len(header_data):
                        break
                    sec_type, sec_unk, sub_count, first_sub_off, _ = struct.unpack_from("<IIIII", header_data, sec_off)
                    if sec_type == 0x0003 and sub_count > 0:
                        f.seek(first_sub_off)
                        sub_hdr = f.read(20)
                        if len(sub_hdr) < 16:
                            return None
                        sub_hdr_sz = 16 if ((sec_unk & 0x10000) == 0) else 20
                        if sub_hdr_sz == 16:
                            _, num_recs, rec_off, rec_size = struct.unpack_from("<IIII", sub_hdr, 0)
                        else:
                            _, _, num_recs, rec_off, rec_size = struct.unpack_from("<IIIII", sub_hdr, 0)
                        if num_recs == 0 or rec_off + 96 > file_size:
                            return None
                        f.seek(rec_off)
                        ap_chunk = f.read(min(rec_size, 65536))
                        if len(ap_chunk) < 68:
                            return None
                        ap_id, ap_size = struct.unpack_from("<HI", ap_chunk, 0)
                        if ap_id not in (0x0056, 0x0113, 0x003C):
                            return None
                        ap_hdr_len = 68 if ap_id == 0x0056 else (92 if ap_id == 0x0113 else 56)
                        n_rwy, n_com, n_start = struct.unpack_from("<BBB", ap_chunk, 6)
                        lon_r, lat_r, alt_r = struct.unpack_from("<IIi", ap_chunk, 12)
                        if ap_id == 0x0113:
                            icao_raw = struct.unpack_from("<Q", ap_chunk, 76)[0]
                            icao = decode_icao(icao_raw, shifted=False, bit_shift=6)
                        else:
                            icao_raw = struct.unpack_from("<I", ap_chunk, 40)[0]
                            icao = decode_icao(icao_raw, shifted=True)
                        # Find name subrecord (0x0019)
                        ap_name = ""
                        cur = ap_hdr_len
                        while cur + 6 <= len(ap_chunk):
                            sid, ssz = struct.unpack_from("<HI", ap_chunk, cur)
                            if ssz < 6 or cur + ssz > ap_size:
                                break
                            if sid == 0x0019 and cur + ssz <= len(ap_chunk):
                                ap_name = ap_chunk[cur + 6 : cur + ssz].rstrip(b"\x00").decode("utf-8", errors="replace")
                                break
                            cur += ssz

                        return {
                            "filePath": file_path,
                            "fileName": os.path.basename(file_path),
                            "fileSize": file_size,
                            "hasBackup": os.path.isfile(file_path + ".afcaditor.bak"),
                            "airportIdHex": f"0x{ap_id:04X}",
                            "isNative2024": ap_id == 0x0113,
                            "icao": icao,
                            "name": ap_name,
                            "lat": round(decode_lat(lat_r), 6),
                            "lon": round(decode_lon(lon_r), 6),
                            "altMeters": round(alt_r / 1000.0, 2),
                            "numRunways": n_rwy,
                            "numComms": n_com,
                            "numStarts": n_start,
                        }
        except Exception:
            return None
        return None

    @staticmethod
    def parse_bgl(file_path: str) -> Dict[str, Any]:
        """
        Full byte-accurate parse of an MSFS 2024 / 2020 Airport BGL file.
        Returns complete structured JSON ready for the 2D Map Canvas, Inspector Table, and AI Doctor.
        """
        with open(file_path, "rb") as f:
            data = f.read()

        if len(data) < 56:
            raise ValueError("File is too small to be a valid BGL file.")

        magic, magic2, hdr_size = struct.unpack_from("<HHI", data, 0)
        if magic != 0x0201 or magic2 != 0x1992:
            raise ValueError(f"Invalid BGL magic header: 0x{magic:04X} 0x{magic2:04X}")

        num_sections = struct.unpack_from("<I", data, 20)[0]

        # Locate Section 0x0003 (AIRPORT)
        airport_sec = None
        sections_summary = []
        for s in range(num_sections):
            sec_off = hdr_size + s * 20
            sec_type, sec_unk, sub_count, first_sub_off, total_sub_size = struct.unpack_from("<IIIII", data, sec_off)
            sections_summary.append({
                "index": s,
                "typeHex": f"0x{sec_type:04X}",
                "subCount": sub_count,
                "firstSubOff": first_sub_off,
                "totalSubSize": total_sub_size,
            })
            if sec_type == 0x0003 and airport_sec is None and sub_count > 0:
                airport_sec = (s, sec_unk, sub_count, first_sub_off, total_sub_size)

        if airport_sec is None:
            raise ValueError("This BGL file does not contain an Airport (0x0003) section.")

        _, sec_unk, sub_count, first_sub_off, _ = airport_sec
        sub_hdr_sz = 16 if ((sec_unk & 0x10000) == 0) else 20

        # Find the primary airport record (with subrecords) across subsections
        target_rec_off = None
        target_ap_id = None
        target_ap_size = 0
        for sub_i in range(sub_count):
            sub_off = first_sub_off + sub_i * sub_hdr_sz
            if sub_hdr_sz == 16:
                qmid, num_recs, rec_off, rec_size = struct.unpack_from("<IIII", data, sub_off)
            else:
                qmid, _, num_recs, rec_off, rec_size = struct.unpack_from("<IIIII", data, sub_off)
            cur_rec = rec_off
            for _ in range(num_recs):
                if cur_rec + 6 > len(data):
                    break
                ap_id, ap_size = struct.unpack_from("<HI", data, cur_rec)
                if ap_id in (0x0056, 0x0113, 0x003C) and ap_size > target_ap_size:
                    target_rec_off = cur_rec
                    target_ap_id = ap_id
                    target_ap_size = ap_size
                cur_rec += ap_size

        if target_rec_off is None:
            raise ValueError("Could not locate a valid Airport record (0x0056 / 0x0113) inside Section 0x0003.")

        roff = target_rec_off
        ap_id = target_ap_id
        ap_size = target_ap_size
        ap_hdr_len = 68 if ap_id == 0x0056 else (92 if ap_id == 0x0113 else 56)

        n_rwy, n_com, n_start, n_app, n_apron_del, n_heli = struct.unpack_from("<BBBBBB", data, roff + 6)
        lon_r, lat_r, alt_r, tlon_r, tlat_r, talt_r, magvar = struct.unpack_from("<IIiIIif", data, roff + 12)
        if ap_id == 0x0113:
            icao_raw = struct.unpack_from("<Q", data, roff + 76)[0]
            icao = decode_icao(icao_raw, shifted=False, bit_shift=6)
        else:
            icao_raw = struct.unpack_from("<I", data, roff + 40)[0]
            icao = decode_icao(icao_raw, shifted=True)

        traffic_scalar = data[roff + 0x35]
        msfs_flags = data[roff + 0x36]

        airport_info: Dict[str, Any] = {
            "filePath": file_path,
            "fileName": os.path.basename(file_path),
            "fileSize": len(data),
            "hasBackup": os.path.isfile(file_path + ".afcaditor.bak"),
            "recordOffset": roff,
            "recordSize": ap_size,
            "recordIdHex": f"0x{ap_id:04X}",
            "isNative2024": ap_id == 0x0113,
            "headerLength": ap_hdr_len,
            "icao": icao,
            "name": "",
            "lat": decode_lat(lat_r),
            "lon": decode_lon(lon_r),
            "altMeters": round(alt_r / 1000.0, 2),
            "towerLat": decode_lat(tlat_r),
            "towerLon": decode_lon(tlon_r),
            "towerAltMeters": round(talt_r / 1000.0, 2),
            "magVar": round(magvar, 2),
            "trafficScalar": traffic_scalar,
            "starAirport": bool(msfs_flags & 0x01),
            "isOnTIN": bool(msfs_flags & 0x02),
            "closed": bool(msfs_flags & 0x04),
            "deleteAirportFlags": bool(n_apron_del & 0x80),
        }

        runways: List[Dict[str, Any]] = []
        parkings: List[Dict[str, Any]] = []
        comms: List[Dict[str, Any]] = []
        taxi_points: List[Dict[str, Any]] = []
        taxi_paths: List[Dict[str, Any]] = []
        taxi_names: List[str] = []
        starts: List[Dict[str, Any]] = []
        jetways: List[Dict[str, Any]] = []
        aprons: List[Dict[str, Any]] = []
        subrecord_inventory: Dict[str, int] = {}

        # Walk all subrecords inside the Airport record
        cur = roff + ap_hdr_len
        end = roff + ap_size

        while cur + 6 <= end:
            sid, ssz = struct.unpack_from("<HI", data, cur)
            if ssz < 6 or cur + ssz > end:
                break
            sid_hex = f"0x{sid:04X}"
            subrecord_inventory[sid_hex] = subrecord_inventory.get(sid_hex, 0) + 1

            if sid == 0x0019:  # Airport Name
                airport_info["name"] = data[cur + 6 : cur + ssz].rstrip(b"\x00").decode("utf-8", errors="replace")

            elif sid == 0x0012:  # Comms / Frequencies
                if ssz >= 12:
                    ctype, cfreq = struct.unpack_from("<HI", data, cur + 6)
                    cname = data[cur + 12 : cur + ssz].rstrip(b"\x00").decode("utf-8", errors="replace")
                    comms.append({
                        "index": len(comms),
                        "offset": cur,
                        "size": ssz,
                        "typeId": ctype,
                        "type": COM_TYPES.get(ctype, f"UNKNOWN_{ctype}"),
                        "freqHz": cfreq,
                        "freqMhz": round(cfreq / 1000000.0, 3),
                        "name": cname,
                    })

            elif sid == 0x0011:  # Start Location
                if ssz >= 24:
                    rnum, sflags, slon_r, slat_r, salt_r, shdg = struct.unpack_from("<BBIIif", data, cur + 6)
                    rdes = sflags & 0x0F
                    stype = (sflags >> 4) & 0x0F
                    starts.append({
                        "index": len(starts),
                        "runwayNumber": rnum,
                        "runwayDesignator": RUNWAY_DESIGNATORS.get(rdes, ""),
                        "label": format_runway_end(rnum, rdes),
                        "startType": stype,
                        "lat": decode_lat(slat_r),
                        "lon": decode_lon(slon_r),
                        "altMeters": round(salt_r / 1000.0, 2),
                        "heading": round(shdg, 2),
                    })

            elif sid in (0x00CE, 0x0004):  # Runway (MSFS 0x00CE or legacy 0x0004)
                if ssz >= 52:
                    (
                        surf, rnum_p, rdes_p, rnum_s, rdes_s,
                        prim_ils, sec_ils, rlon_r, rlat_r, ralt_r,
                        rlen, rwid, rhdg, rpat_alt, mark_flags, light_flags, pat_flags
                    ) = struct.unpack_from("<HBBBBIIIIIffffHBB", data, cur + 6)

                    surf_code = surf & 0x7F
                    prim_label = format_runway_end(rnum_p, rdes_p)
                    sec_label = format_runway_end(rnum_s, rdes_s)

                    runways.append({
                        "index": len(runways),
                        "offset": cur,
                        "size": ssz,
                        "name": f"{prim_label}/{sec_label}",
                        "primaryLabel": prim_label,
                        "secondaryLabel": sec_label,
                        "primaryNumber": rnum_p,
                        "primaryDesignator": rdes_p,
                        "primaryDesignatorStr": RUNWAY_DESIGNATORS.get(rdes_p, ""),
                        "secondaryNumber": rnum_s,
                        "secondaryDesignator": rdes_s,
                        "secondaryDesignatorStr": RUNWAY_DESIGNATORS.get(rdes_s, ""),
                        "primaryIls": decode_icao(prim_ils, shifted=False) if prim_ils else "",
                        "secondaryIls": decode_icao(sec_ils, shifted=False) if sec_ils else "",
                        "surfaceCode": surf_code,
                        "surface": SURFACE_TYPES.get(surf_code, f"SURF_{surf_code}"),
                        "transparent": bool(surf & 0x80),
                        "lat": decode_lat(rlat_r),
                        "lon": decode_lon(rlon_r),
                        "altMeters": round(ralt_r / 1000.0, 2),
                        "lengthMeters": round(rlen, 2),
                        "widthMeters": round(rwid, 2),
                        "heading": round(rhdg, 2),
                        "patternAltitudeMeters": round(rpat_alt, 2),
                        "patternAltitudeFeet": round(rpat_alt * 3.28084, 0),
                        "markingFlags": mark_flags,
                        "primaryClosedMarking": bool(mark_flags & 0x0200),
                        "secondaryClosedMarking": bool(mark_flags & 0x0400),
                        "lightFlags": light_flags,
                        "patternFlags": pat_flags,
                        # In BGL patternFlags: 0 = TRUE (Open/Allowed), 1 = FALSE (Closed/Prohibited)
                        "primaryTakeoff": not bool(pat_flags & 0x01),
                        "primaryLanding": not bool(pat_flags & 0x02),
                        "primaryRightPattern": bool(pat_flags & 0x04),
                        "secondaryTakeoff": not bool(pat_flags & 0x08),
                        "secondaryLanding": not bool(pat_flags & 0x10),
                        "secondaryRightPattern": bool(pat_flags & 0x20),
                    })

            elif sid == 0x001A:  # TaxiwayPoint Container
                cnt = struct.unpack_from("<H", data, cur + 6)[0]
                p = cur + 8
                for pt_idx in range(cnt):
                    if p + 12 > cur + ssz:
                        break
                    pt_type, pt_orient, _, pt_lon_r, pt_lat_r = struct.unpack_from("<BBHII", data, p)
                    taxi_points.append({
                        "index": pt_idx,
                        "offset": p,
                        "typeId": pt_type,
                        "type": TAXI_POINT_TYPES.get(pt_type, f"TYPE_{pt_type}"),
                        "orientation": pt_orient,
                        "lat": decode_lat(pt_lat_r),
                        "lon": decode_lon(pt_lon_r),
                    })
                    p += 12

            elif sid == 0x001D:  # TaxiwayName Container
                cnt = struct.unpack_from("<H", data, cur + 6)[0]
                p = cur + 8
                for _ in range(cnt):
                    if p + 8 > cur + ssz:
                        break
                    tname = data[p : p + 8].rstrip(b"\x00").decode("utf-8", errors="replace")
                    taxi_names.append(tname)
                    p += 8

            elif sid == 0x00D4:  # MSFS TaxiwayPath Container
                cnt = struct.unpack_from("<H", data, cur + 6)[0]
                p = cur + 8
                for path_idx in range(cnt):
                    if p + 48 > cur + ssz:
                        break
                    (
                        start_idx, end_and_des, type_flags, name_idx,
                        edge_lights, surf, width, weight_limit
                    ) = struct.unpack_from("<HHBBBBfI", data, p)
                    sub_mat_cnt = data[p + 44]
                    msfs_pflags = data[p + 45]
                    end_idx = struct.unpack_from("<H", data, p + 46)[0]

                    ptype_id = type_flags & 0x0F
                    entry_start = p
                    p += 48
                    for _ in range(sub_mat_cnt):
                        if p + 6 <= cur + ssz:
                            _, c_sz = struct.unpack_from("<HI", data, p)
                            if c_sz >= 6 and p + c_sz <= cur + ssz:
                                p += c_sz
                            else:
                                break

                    taxi_paths.append({
                        "index": path_idx,
                        "offset": entry_start,
                        "start": start_idx,
                        "end": end_idx,
                        "runwayDesignator": (end_and_des >> 12) & 0x0F,
                        "typeId": ptype_id,
                        "type": TAXI_PATH_TYPES.get(ptype_id, f"TYPE_{ptype_id}"),
                        "drawSurface": bool(type_flags & 0x20),
                        "drawDetail": bool(type_flags & 0x40),
                        "nameIndex": name_idx,
                        "centerline": bool(edge_lights & 0x01),
                        "centerlineLight": bool(edge_lights & 0x02),
                        "surfaceCode": surf & 0x7F,
                        "widthMeters": round(width, 2),
                        "weightLimit": weight_limit,
                        "msfsPathFlags": msfs_pflags,
                    })

            elif sid == 0x00E7:  # MSFS TaxiwayParking Container
                cnt = struct.unpack_from("<H", data, cur + 6)[0]
                p = cur + 8
                for park_idx in range(cnt):
                    if p + 56 > cur + ssz:
                        break
                    (
                        flags, radius, hdg,
                        tee1, tee2, tee3, tee4,
                        plon_r, plat_r
                    ) = struct.unpack_from("<IffffffII", data, p)

                    name_id = flags & 0x3F
                    push_id = (flags >> 6) & 0x03
                    type_id = (flags >> 8) & 0x0F
                    num_val = (flags >> 12) & 0xFFF
                    n_air = (flags >> 24) & 0xFF

                    num_marking = data[p + 36]
                    suffix_id = data[p + 37]
                    extra_6 = data[p + 38 : p + 44]
                    bias_x, bias_z, num_hdg = struct.unpack_from("<fff", data, p + 44)

                    airlines: List[str] = []
                    for a in range(n_air):
                        a_off = p + 56 + a * 4
                        if a_off + 4 <= cur + ssz:
                            code = data[a_off : a_off + 4].rstrip(b"\x00").decode("latin1", errors="replace").strip()
                            if code:
                                airlines.append(code)

                    name_str = PARKING_NAMES.get(name_id, f"NAME_{name_id}")
                    suffix_str = PARKING_SUFFIXES.get(suffix_id, "NONE")
                    type_str = PARKING_TYPES.get(type_id, f"TYPE_{type_id}")
                    push_str = PUSHBACK_TYPES.get(push_id, "NONE")

                    parkings.append({
                        "index": park_idx,
                        "offset": p,
                        "byteLength": 56 + n_air * 4,
                        "nameId": name_id,
                        "name": name_str,
                        "number": num_val,
                        "suffixId": suffix_id,
                        "suffix": suffix_str,
                        "displayName": format_parking_display_name(name_str, num_val, suffix_str),
                        "typeId": type_id,
                        "type": type_str,
                        "pushbackId": push_id,
                        "pushback": push_str,
                        "radiusMeters": round(radius, 2),
                        "heading": round(hdg, 2),
                        "lat": decode_lat(plat_r),
                        "lon": decode_lon(plon_r),
                        "teeOffset1": round(tee1, 2),
                        "teeOffset2": round(tee2, 2),
                        "teeOffset3": round(tee3, 2),
                        "teeOffset4": round(tee4, 2),
                        "airlines": airlines,
                        "numberMarking": bool(num_marking),
                        "extra6Hex": extra_6.hex(),
                        "numberBiasX": round(bias_x, 3),
                        "numberBiasZ": round(bias_z, 3),
                        "numberHeading": round(num_hdg, 2),
                        "hasJetway": False,
                    })
                    p += 56 + n_air * 4

            elif sid in (0x00DE, 0x003A):  # Jetway
                if ssz >= 10:
                    p_num, g_name = struct.unpack_from("<hh", data, cur + 6)
                    jetways.append({
                        "parkingNumber": p_num,
                        "gateNameId": g_name,
                        "gateName": PARKING_NAMES.get(g_name, f"NAME_{g_name}"),
                    })

            elif sid in (0x00D0, 0x00D3):  # MSFS Apron polygons (for 2D map background rendering)
                hdr_off = 0x30 if sid == 0x00D0 else 0x2C
                if cur + hdr_off + 4 <= cur + ssz:
                    n_verts, n_tris = struct.unpack_from("<HH", data, cur + hdr_off)
                    v_start = cur + hdr_off + 4
                    if v_start + n_verts * 8 <= cur + ssz and 3 <= n_verts <= 2000:
                        verts = []
                        for v_i in range(n_verts):
                            vlon_r, vlat_r = struct.unpack_from("<II", data, v_start + v_i * 8)
                            verts.append([round(decode_lat(vlat_r), 6), round(decode_lon(vlon_r), 6)])
                        aprons.append({"vertices": verts})

            cur += ssz

        # Resolve taxiway names on taxi_paths
        for tp in taxi_paths:
            if tp["type"] != "RUNWAY":
                n_idx = tp["nameIndex"]
                tp["name"] = taxi_names[n_idx] if 0 <= n_idx < len(taxi_names) else ""
            else:
                tp["name"] = format_runway_end(tp["nameIndex"], tp["runwayDesignator"])

        # Mark jetway associations on parkings
        jw_set = {(j["parkingNumber"], j["gateNameId"]) for j in jetways}
        for pk in parkings:
            if (pk["number"], pk["nameId"]) in jw_set:
                pk["hasJetway"] = True

        result = {
            "airport": airport_info,
            "runways": runways,
            "parkings": parkings,
            "comms": comms,
            "taxiPoints": taxi_points,
            "taxiPaths": taxi_paths,
            "taxiNames": taxi_names,
            "starts": starts,
            "jetways": jetways,
            "aprons": aprons[:450],  # cap apron polygons for crisp 60fps canvas rendering
            "subrecordInventory": subrecord_inventory,
            "sectionsSummary": sections_summary,
        }
        result["diagnostics"] = BglAirportParser.run_ai_doctor(result)
        return result

    # ============================================================================
    # AI Doctor — Automated AFCAD AI-Traffic Diagnostics
    # ============================================================================

    @staticmethod
    def run_ai_doctor(parsed: Dict[str, Any]) -> Dict[str, Any]:
        """
        Analyzes the parsed AFCAD for common MSFS 2024 AI traffic bugs:
        1. Orphaned Parking Spots (not linked to any type=PARKING TaxiwayPath)
        2. Undersized Gate / Ramp Radii (e.g. GATE_SMALL < 18m, GATE_MEDIUM < 24m, GATE_HEAVY < 36m)
        3. Duplicate Parking Identifiers (same Name + Number + Suffix)
        4. Missing Airline Codes on Commercial Gates
        5. Runway Taxiway Missing Hold-Short Nodes (runways without nearby HOLD_SHORT taxi points)
        6. Closed Runways Blocking AI (runways where both ends prohibit takeoff or landing)
        7. Missing Essential ATC Frequencies (GROUND or TOWER missing -> AI stuck at gate/hold-short)
        8. Disconnected / Zero-Width Taxiway Paths
        """
        parkings = parsed["parkings"]
        taxi_paths = parsed["taxiPaths"]
        taxi_points = parsed["taxiPoints"]
        runways = parsed["runways"]
        comms = parsed["comms"]

        issues: List[Dict[str, Any]] = []

        # 1. Check parking connectivity
        connected_parking_indices = set()
        for tp in taxi_paths:
            if tp["type"] == "PARKING":  # typeId == 3
                connected_parking_indices.add(tp["end"])

        orphaned_parkings = []
        for pk in parkings:
            if pk["type"] != "VEHICLE" and pk["index"] not in connected_parking_indices:
                orphaned_parkings.append(pk["index"])

        if orphaned_parkings:
            issues.append({
                "id": "orphaned_parkings",
                "severity": "error",
                "category": "Parking Connectivity",
                "title": f"{len(orphaned_parkings)} Orphaned Parking Spot(s) Without Taxi Link",
                "description": "AI aircraft spawned at unlinked parking spots cannot push back or taxi to the runway.",
                "affectedIndices": orphaned_parkings,
                "autoFixAvailable": False,
            })

        # 2. Check undersized gate/cargo radii for AI wingspans (FSLTL / AIG / MSFS 2024 Live Traffic)
        # Standard MSFS 2024 wingspan/2 requirements:
        # A320/B738 (36m wingspan -> 18m radius), B777/A350 (65m wingspan -> 33-36m radius)
        min_radius_by_type = {
            "GATE_SMALL": 18.0,
            "GATE_MEDIUM": 23.0,
            "GATE_HEAVY": 34.0,
            "GATE_EXTRA": 40.0,
            "RAMP_CARGO": 24.0,
            "RAMP_GA_LARGE": 14.0,
        }
        undersized_parkings = []
        for pk in parkings:
            req = min_radius_by_type.get(pk["type"])
            if req and pk["radiusMeters"] < req:
                undersized_parkings.append({
                    "index": pk["index"],
                    "displayName": pk["displayName"],
                    "type": pk["type"],
                    "currentRadius": pk["radiusMeters"],
                    "recommendedRadius": req,
                })

        if undersized_parkings:
            issues.append({
                "id": "undersized_gates",
                "severity": "warning",
                "category": "Gate Radii & Wingspan",
                "title": f"{len(undersized_parkings)} Gate(s) Have Too-Small Radius for AI Aircraft",
                "description": "Modded sceneries often set gate radii below 18m (A320/B737) or 34m (B777/A350), preventing FSLTL/AIG/Live AI from spawning.",
                "affectedIndices": [x["index"] for x in undersized_parkings],
                "details": undersized_parkings[:25],
                "autoFixId": "fix_undersized_gates",
                "autoFixLabel": "Auto-Upgrade Undersized Gate Radii (18m/24m/36m)",
                "autoFixAvailable": True,
            })

        # 3. Duplicate parking numbers (Name + Number + Suffix)
        seen_keys: Dict[Tuple[int, int, int], List[int]] = {}
        for pk in parkings:
            if pk["type"] == "VEHICLE":
                continue
            key = (pk["nameId"], pk["number"], pk["suffixId"])
            seen_keys.setdefault(key, []).append(pk["index"])

        duplicate_indices = []
        for key, idxs in seen_keys.items():
            if len(idxs) > 1:
                duplicate_indices.extend(idxs)

        if duplicate_indices:
            issues.append({
                "id": "duplicate_parking_numbers",
                "severity": "warning",
                "category": "Parking Numbering",
                "title": f"{len(duplicate_indices)} Parking Spot(s) Share Duplicate Gate Numbers",
                "description": "Duplicate gate/stand numbers confuse ATC ground routing and external traffic injectors.",
                "affectedIndices": duplicate_indices,
                "autoFixId": "fix_duplicate_parkings",
                "autoFixLabel": "Auto-Deduplicate Parking Numbers / Suffixes",
                "autoFixAvailable": True,
            })

        # 4. Commercial Gates without Airline Codes
        unassigned_gates = [
            pk["index"] for pk in parkings
            if pk["type"].startswith("GATE_") and len(pk["airlines"]) == 0
        ]
        if unassigned_gates and len(unassigned_gates) < len(parkings):
            issues.append({
                "id": "gates_missing_airlines",
                "severity": "info",
                "category": "Airline Assignments",
                "title": f"{len(unassigned_gates)} Commercial Gate(s) Have No Airline Codes",
                "description": "Gates without ICAO airline codes allow random airlines to park at dedicated terminals.",
                "affectedIndices": unassigned_gates,
                "autoFixAvailable": False,
            })

        # 5. Pushback set to NONE on Gates
        no_pushback_gates = [
            pk["index"] for pk in parkings
            if (pk["type"].startswith("GATE_") or pk["type"] == "RAMP_CARGO") and pk["pushback"] == "NONE"
        ]
        if no_pushback_gates:
            issues.append({
                "id": "gates_no_pushback",
                "severity": "warning",
                "category": "Parking Pushback",
                "title": f"{len(no_pushback_gates)} Gate/Cargo Stand(s) Have Pushback Set to NONE",
                "description": "Gates with Pushback=NONE may cause AI tugs or pushback logic to fail or taxi forward through terminals.",
                "affectedIndices": no_pushback_gates,
                "autoFixId": "fix_enable_pushback",
                "autoFixLabel": "Enable Pushback (BOTH) on All Gates & Cargo Stands",
                "autoFixAvailable": True,
            })

        # 6. Runway AI Takeoff / Landing Closures
        closed_runways = []
        for rwy in runways:
            if (not rwy["primaryTakeoff"] and not rwy["secondaryTakeoff"]) or (
                not rwy["primaryLanding"] and not rwy["secondaryLanding"]
            ):
                closed_runways.append(rwy["index"])

        if closed_runways:
            issues.append({
                "id": "runways_closed_to_ai",
                "severity": "warning",
                "category": "Runway AI Operations",
                "title": f"{len(closed_runways)} Runway(s) Have Takeoff or Landing Disabled on Both Ends",
                "description": "Runways closed for takeoff or landing on both ends cannot be assigned by MSFS ATC to AI traffic.",
                "affectedIndices": closed_runways,
                "autoFixId": "fix_open_runways",
                "autoFixLabel": "Enable AI Takeoff & Landing on Active Runways",
                "autoFixAvailable": True,
            })

        # 7. Hold-Short Check
        hold_shorts = [pt for pt in taxi_points if pt["typeId"] in (2, 4, 5, 6)]
        if runways and len(hold_shorts) == 0:
            issues.append({
                "id": "missing_hold_shorts",
                "severity": "error",
                "category": "Taxiway Network",
                "title": "No Hold-Short Taxiway Points Found at Airport",
                "description": "Without HOLD_SHORT nodes near runway entries, AI aircraft will never receive takeoff clearance.",
                "affectedIndices": [],
                "autoFixAvailable": False,
            })

        # 8. ATC Comms Check (Ground & Tower)
        com_types_present = {c["type"] for c in comms}
        missing_comms = []
        if "TOWER" not in com_types_present and "CTAF" not in com_types_present and "UNICOM" not in com_types_present:
            missing_comms.append("TOWER")
        if "GROUND" not in com_types_present and len(parkings) > 10:
            missing_comms.append("GROUND")

        if missing_comms:
            issues.append({
                "id": "missing_atc_comms",
                "severity": "info",
                "category": "ATC Frequencies",
                "title": f"Airport BGL Does Not Define {', '.join(missing_comms)} Frequency",
                "description": "If the modded airport overrides frequencies without defining Ground/Tower, AI traffic may fall back or stall during clearance.",
                "affectedIndices": [],
                "autoFixAvailable": False,
            })

        # Calculate overall AI Health Score (0-100)
        penalty = 0
        for iss in issues:
            if iss["severity"] == "error":
                penalty += 25
            elif iss["severity"] == "warning":
                penalty += 12
            else:
                penalty += 4
        health_score = max(10, 100 - penalty)

        return {
            "healthScore": health_score,
            "issueCount": len(issues),
            "issues": issues,
            "stats": {
                "totalParkings": len(parkings),
                "gateCount": sum(1 for p in parkings if p["type"].startswith("GATE_")),
                "rampCount": sum(1 for p in parkings if p["type"].startswith("RAMP_")),
                "cargoCount": sum(1 for p in parkings if "CARGO" in p["type"]),
                "connectedParkings": len(connected_parking_indices),
                "holdShortCount": len(hold_shorts),
                "taxiPointCount": len(taxi_points),
                "taxiPathCount": len(taxi_paths),
            },
        }

    # ============================================================================
    # Direct Binary BGL Patcher (Preserves all 3D Scenery, Aprons, Lines, Meshes)
    # ============================================================================

    @staticmethod
    def patch_bgl(
        file_path: str,
        edits: Dict[str, Any],
        create_backup: bool = True,
        output_path: Optional[str] = None,
    ) -> Dict[str, Any]:
        """
        Applies edits directly to the binary BGL file:
        - `parkings`: list of modified parking dicts (supports changing airline codes list, radius,
          type, name, number, suffix, heading, pushback, lat, lon, teeOffsets)
        - `runways`: list of modified runway dicts (primaryTakeoff, primaryLanding, secondaryTakeoff,
          secondaryLanding, primaryRightPattern, secondaryRightPattern, patternAltitudeMeters,
          primaryClosedMarking, secondaryClosedMarking)
        - `comms`: list of modified comm dicts (type, freqMhz, name)
        - `taxiPoints`: list of modified taxiPoint dicts (typeId, orientation, lat, lon)
        - `taxiPaths`: list of modified taxiPath dicts (widthMeters, weightLimit, typeId, nameIndex,
          centerline, centerlineLight, drawSurface)
        - `airport`: dict with optional `trafficScalar`, `closed`, `starAirport`

        Automatically rebuilds variable-length `0x00E7` (TaxiwayParking) and `0x00FC` (MSFS 2024
        Airline Designator table if present), updates `ap_size` and `rec_size`, and shifts any
        downstream Section/Subsection pointers by `delta_bytes`!
        """
        with open(file_path, "rb") as f:
            raw = bytearray(f.read())

        magic, magic2, hdr_size = struct.unpack_from("<HHI", raw, 0)
        if magic != 0x0201 or magic2 != 0x1992:
            raise ValueError("Invalid BGL file magic.")

        num_sections = struct.unpack_from("<I", raw, 20)[0]

        # Locate Airport Section (0x0003) and primary Airport record
        airport_sec_idx = None
        airport_sub_off = None
        airport_sub_hdr_sz = 16
        target_rec_off = None
        target_ap_id = None
        target_ap_size = 0

        for s in range(num_sections):
            sec_off = hdr_size + s * 20
            sec_type, sec_unk, sub_count, first_sub_off, _ = struct.unpack_from("<IIIII", raw, sec_off)
            if sec_type == 0x0003 and sub_count > 0:
                airport_sec_idx = s
                airport_sub_hdr_sz = 16 if ((sec_unk & 0x10000) == 0) else 20
                for sub_i in range(sub_count):
                    sub_off = first_sub_off + sub_i * airport_sub_hdr_sz
                    if airport_sub_hdr_sz == 16:
                        _, num_recs, rec_off, rec_size = struct.unpack_from("<IIII", raw, sub_off)
                    else:
                        _, _, num_recs, rec_off, rec_size = struct.unpack_from("<IIIII", raw, sub_off)
                    cur_rec = rec_off
                    for _ in range(num_recs):
                        if cur_rec + 6 > len(raw):
                            break
                        ap_id, ap_size = struct.unpack_from("<HI", raw, cur_rec)
                        if ap_id in (0x0056, 0x0113, 0x003C) and ap_size > target_ap_size:
                            airport_sub_off = sub_off
                            target_rec_off = cur_rec
                            target_ap_id = ap_id
                            target_ap_size = ap_size
                        cur_rec += ap_size
                break

        if target_rec_off is None or airport_sub_off is None:
            raise ValueError("Airport record not found in BGL.")

        roff = target_rec_off
        ap_id = target_ap_id
        old_ap_size = target_ap_size
        ap_hdr_len = 68 if ap_id == 0x0056 else (92 if ap_id == 0x0113 else 56)

        # Build lookup maps for requested edits by index
        parking_edits: Dict[int, Dict[str, Any]] = {
            int(p["index"]): p for p in edits.get("parkings", [])
        }
        runway_edits: Dict[int, Dict[str, Any]] = {
            int(r["index"]): r for r in edits.get("runways", [])
        }
        comm_edits: Dict[int, Dict[str, Any]] = {
            int(c["index"]): c for c in edits.get("comms", [])
        }
        taxipoint_edits: Dict[int, Dict[str, Any]] = {
            int(pt["index"]): pt for pt in edits.get("taxiPoints", [])
        }
        taxipath_edits: Dict[int, Dict[str, Any]] = {
            int(tp["index"]): tp for tp in edits.get("taxiPaths", [])
        }
        ap_meta_edits: Dict[str, Any] = edits.get("airport", {})

        # Slice the Airport Header
        ap_header = bytearray(raw[roff : roff + ap_hdr_len])
        if "trafficScalar" in ap_meta_edits:
            ap_header[0x35] = max(0, min(255, int(ap_meta_edits["trafficScalar"])))
        if any(k in ap_meta_edits for k in ("starAirport", "isOnTIN", "closed")):
            flags_b = ap_header[0x36]
            if "starAirport" in ap_meta_edits:
                flags_b = (flags_b | 0x01) if ap_meta_edits["starAirport"] else (flags_b & ~0x01)
            if "isOnTIN" in ap_meta_edits:
                flags_b = (flags_b | 0x02) if ap_meta_edits["isOnTIN"] else (flags_b & ~0x02)
            if "closed" in ap_meta_edits:
                flags_b = (flags_b | 0x04) if ap_meta_edits["closed"] else (flags_b & ~0x04)
            ap_header[0x36] = flags_b

        # Walk and rebuild subrecords
        new_subrecords = bytearray()
        cur = roff + ap_hdr_len
        end = roff + old_ap_size

        rwy_counter = 0
        comm_counter = 0
        all_unique_airlines: set[str] = set()
        fc_subrecord_index_in_list: Optional[Tuple[int, int]] = None  # (start_in_new_subrecords, old_len)

        # First pass: if parking edits exist, collect all unique airlines across all parkings
        while cur + 6 <= end:
            sid, ssz = struct.unpack_from("<HI", raw, cur)
            if ssz < 6 or cur + ssz > end:
                # Preserve any trailing bytes verbatim
                new_subrecords.extend(raw[cur:end])
                break

            sub_bytes = bytearray(raw[cur : cur + ssz])

            if sid in (0x00CE, 0x0004):  # Runway
                if rwy_counter in runway_edits and len(sub_bytes) >= 52:
                    re_item = runway_edits[rwy_counter]
                    mark_flags, light_flags, pat_flags = struct.unpack_from("<HBB", sub_bytes, 0x30)

                    # Pattern altitude
                    if "patternAltitudeMeters" in re_item:
                        struct.pack_into("<f", sub_bytes, 0x2C, float(re_item["patternAltitudeMeters"]))

                    # Marking closure flags (bit 9 = primary closed, bit 10 = secondary closed)
                    if "primaryClosedMarking" in re_item:
                        mark_flags = (mark_flags | 0x0200) if re_item["primaryClosedMarking"] else (mark_flags & ~0x0200)
                    if "secondaryClosedMarking" in re_item:
                        mark_flags = (mark_flags | 0x0400) if re_item["secondaryClosedMarking"] else (mark_flags & ~0x0400)

                    # Pattern flags (inverted closure bits: 0 = allowed, 1 = closed)
                    if "primaryTakeoff" in re_item:
                        pat_flags = (pat_flags & ~0x01) if re_item["primaryTakeoff"] else (pat_flags | 0x01)
                    if "primaryLanding" in re_item:
                        pat_flags = (pat_flags & ~0x02) if re_item["primaryLanding"] else (pat_flags | 0x02)
                    if "primaryRightPattern" in re_item:
                        pat_flags = (pat_flags | 0x04) if re_item["primaryRightPattern"] else (pat_flags & ~0x04)
                    if "secondaryTakeoff" in re_item:
                        pat_flags = (pat_flags & ~0x08) if re_item["secondaryTakeoff"] else (pat_flags | 0x08)
                    if "secondaryLanding" in re_item:
                        pat_flags = (pat_flags & ~0x10) if re_item["secondaryLanding"] else (pat_flags | 0x10)
                    if "secondaryRightPattern" in re_item:
                        pat_flags = (pat_flags | 0x20) if re_item["secondaryRightPattern"] else (pat_flags & ~0x20)

                    struct.pack_into("<HBB", sub_bytes, 0x30, mark_flags, light_flags, pat_flags)
                rwy_counter += 1
                new_subrecords.extend(sub_bytes)

            elif sid == 0x0012:  # Comms
                if comm_counter in comm_edits and len(sub_bytes) >= 12:
                    ce = comm_edits[comm_counter]
                    ctype, cfreq = struct.unpack_from("<HI", sub_bytes, 6)
                    if "type" in ce and ce["type"] in COM_TYPES_REV:
                        ctype = COM_TYPES_REV[ce["type"]]
                    elif "typeId" in ce:
                        ctype = int(ce["typeId"])
                    if "freqMhz" in ce:
                        cfreq = int(round(float(ce["freqMhz"]) * 1000000.0))
                    cname_bytes = sub_bytes[12:]
                    if "name" in ce:
                        raw_str = str(ce["name"]).encode("utf-8") + b"\x00"
                        # Pad to 4-byte boundary so subrecord remains 4-byte aligned
                        while (12 + len(raw_str)) % 4 != 0:
                            raw_str += b"\x00"
                        cname_bytes = bytearray(raw_str)
                    new_comm_sz = 12 + len(cname_bytes)
                    sub_bytes = bytearray(struct.pack("<HIHI", 0x0012, new_comm_sz, ctype, cfreq)) + cname_bytes
                comm_counter += 1
                new_subrecords.extend(sub_bytes)

            elif sid == 0x001A:  # TaxiwayPoint Container
                if taxipoint_edits:
                    cnt = struct.unpack_from("<H", sub_bytes, 6)[0]
                    for pt_idx, pte in taxipoint_edits.items():
                        if 0 <= pt_idx < cnt:
                            p_off = 8 + pt_idx * 12
                            if p_off + 12 <= len(sub_bytes):
                                pt_type, pt_orient, pad, pt_lon_r, pt_lat_r = struct.unpack_from("<BBHII", sub_bytes, p_off)
                                if "typeId" in pte:
                                    pt_type = int(pte["typeId"])
                                if "orientation" in pte:
                                    pt_orient = int(pte["orientation"])
                                if "lon" in pte:
                                    pt_lon_r = encode_lon(float(pte["lon"]))
                                if "lat" in pte:
                                    pt_lat_r = encode_lat(float(pte["lat"]))
                                struct.pack_into("<BBHII", sub_bytes, p_off, pt_type, pt_orient, pad, pt_lon_r, pt_lat_r)
                new_subrecords.extend(sub_bytes)

            elif sid == 0x00D4:  # MSFS TaxiwayPath Container
                if taxipath_edits:
                    cnt = struct.unpack_from("<H", sub_bytes, 6)[0]
                    p = 8
                    for path_idx in range(cnt):
                        if p + 48 > len(sub_bytes):
                            break
                        sub_mat_cnt = sub_bytes[p + 44]
                        if path_idx in taxipath_edits:
                            tpe = taxipath_edits[path_idx]
                            start_idx, end_and_des, type_flags, name_idx, edge_lights, surf, width, weight_limit = struct.unpack_from("<HHBBBBfI", sub_bytes, p)
                            if "widthMeters" in tpe:
                                width = float(tpe["widthMeters"])
                            if "weightLimit" in tpe:
                                weight_limit = int(tpe["weightLimit"])
                            if "typeId" in tpe:
                                type_flags = (type_flags & 0xF0) | (int(tpe["typeId"]) & 0x0F)
                            if "drawSurface" in tpe:
                                type_flags = (type_flags | 0x20) if tpe["drawSurface"] else (type_flags & ~0x20)
                            if "nameIndex" in tpe:
                                name_idx = int(tpe["nameIndex"]) & 0xFF
                            if "centerline" in tpe:
                                edge_lights = (edge_lights | 0x01) if tpe["centerline"] else (edge_lights & ~0x01)
                            if "centerlineLight" in tpe:
                                edge_lights = (edge_lights | 0x02) if tpe["centerlineLight"] else (edge_lights & ~0x02)
                            struct.pack_into("<HHBBBBfI", sub_bytes, p, start_idx, end_and_des, type_flags, name_idx, edge_lights, surf, width, weight_limit)
                        p += 48
                        for _ in range(sub_mat_cnt):
                            if p + 6 <= len(sub_bytes):
                                _, c_sz = struct.unpack_from("<HI", sub_bytes, p)
                                p += c_sz
                new_subrecords.extend(sub_bytes)

            elif sid == 0x00E7:  # MSFS TaxiwayParking Container
                cnt = struct.unpack_from("<H", sub_bytes, 6)[0]
                rebuilt_entries = bytearray()
                p = 8
                for park_idx in range(cnt):
                    if p + 56 > len(sub_bytes):
                        break
                    flags, radius, hdg, tee1, tee2, tee3, tee4, plon_r, plat_r = struct.unpack_from("<IffffffII", sub_bytes, p)
                    name_id = flags & 0x3F
                    push_id = (flags >> 6) & 0x03
                    type_id = (flags >> 8) & 0x0F
                    num_val = (flags >> 12) & 0xFFF
                    n_air = (flags >> 24) & 0xFF

                    trailing_20 = bytearray(sub_bytes[p + 36 : p + 56])
                    airlines: List[str] = []
                    for a in range(n_air):
                        a_off = p + 56 + a * 4
                        if a_off + 4 <= len(sub_bytes):
                            ac = sub_bytes[a_off : a_off + 4].rstrip(b"\x00").decode("latin1", errors="replace").strip()
                            if ac:
                                airlines.append(ac)

                    if park_idx in parking_edits:
                        pe = parking_edits[park_idx]
                        if "name" in pe and pe["name"] in PARKING_NAMES_REV:
                            name_id = PARKING_NAMES_REV[pe["name"]]
                        elif "nameId" in pe:
                            name_id = int(pe["nameId"]) & 0x3F

                        if "pushback" in pe and pe["pushback"] in PUSHBACK_TYPES_REV:
                            push_id = PUSHBACK_TYPES_REV[pe["pushback"]]
                        elif "pushbackId" in pe:
                            push_id = int(pe["pushbackId"]) & 0x03

                        if "type" in pe and pe["type"] in PARKING_TYPES_REV:
                            type_id = PARKING_TYPES_REV[pe["type"]]
                        elif "typeId" in pe:
                            type_id = int(pe["typeId"]) & 0x0F

                        if "number" in pe:
                            num_val = max(0, min(4095, int(pe["number"])))

                        if "suffix" in pe and pe["suffix"] in PARKING_SUFFIXES_REV:
                            trailing_20[1] = PARKING_SUFFIXES_REV[pe["suffix"]]
                        elif "suffixId" in pe:
                            trailing_20[1] = int(pe["suffixId"]) & 0xFF

                        if "numberMarking" in pe:
                            trailing_20[0] = 1 if pe["numberMarking"] else 0

                        if "radiusMeters" in pe:
                            radius = max(1.0, float(pe["radiusMeters"]))
                        if "heading" in pe:
                            hdg = float(pe["heading"]) % 360.0
                        if "lat" in pe:
                            plat_r = encode_lat(float(pe["lat"]))
                        if "lon" in pe:
                            plon_r = encode_lon(float(pe["lon"]))
                        if "teeOffset1" in pe:
                            tee1 = float(pe["teeOffset1"])
                        if "teeOffset2" in pe:
                            tee2 = float(pe["teeOffset2"])
                        if "teeOffset3" in pe:
                            tee3 = float(pe["teeOffset3"])
                        if "teeOffset4" in pe:
                            tee4 = float(pe["teeOffset4"])

                        if "airlines" in pe:
                            raw_list = pe["airlines"]
                            if isinstance(raw_list, str):
                                raw_list = [x.strip().upper() for x in re.split(r"[,;\s]+", raw_list) if x.strip()]
                            airlines = [str(x).strip().upper()[:3] for x in raw_list if str(x).strip()][:255]

                    for ac in airlines:
                        all_unique_airlines.add(ac)

                    new_n_air = len(airlines)
                    new_flags = (
                        (name_id & 0x3F)
                        | ((push_id & 0x03) << 6)
                        | ((type_id & 0x0F) << 8)
                        | ((num_val & 0xFFF) << 12)
                        | ((new_n_air & 0xFF) << 24)
                    )

                    entry_buf = bytearray(
                        struct.pack("<IffffffII", new_flags, radius, hdg, tee1, tee2, tee3, tee4, plon_r, plat_r)
                    )
                    entry_buf.extend(trailing_20)
                    for ac in airlines:
                        ac_bytes = ac.encode("latin1", errors="ignore")[:3].ljust(4, b"\x00")
                        entry_buf.extend(ac_bytes)

                    rebuilt_entries.extend(entry_buf)
                    p += 56 + n_air * 4

                new_00e7_size = 8 + len(rebuilt_entries)
                rebuilt_00e7 = bytearray(struct.pack("<HIH", 0x00E7, new_00e7_size, cnt)) + rebuilt_entries
                new_subrecords.extend(rebuilt_00e7)

            elif sid == 0x00FC:  # MSFS 2024 Unique Airline Table (8 bytes per code)
                fc_subrecord_index_in_list = (len(new_subrecords), len(sub_bytes))
                new_subrecords.extend(sub_bytes)

            else:
                # Preserve all other subrecords (Aprons, PaintedLines, Jetways, ProjectedMesh, Approaches, etc.) untouched!
                new_subrecords.extend(sub_bytes)

            cur += ssz

        # If this is a native MSFS 2024 airport with a 0x00FC unique airline table and parkings were edited,
        # synchronize 0x00FC so MSFS 2024 has every referenced airline code in its table!
        if fc_subrecord_index_in_list is not None and parking_edits:
            fc_start, fc_old_len = fc_subrecord_index_in_list
            # Also include any existing codes in 0x00FC so we don't drop anything
            old_fc_bytes = new_subrecords[fc_start : fc_start + fc_old_len]
            old_fc_cnt = struct.unpack_from("<H", old_fc_bytes, 6)[0]
            for i in range(old_fc_cnt):
                off_c = 8 + i * 8
                if off_c + 8 <= len(old_fc_bytes):
                    code = old_fc_bytes[off_c : off_c + 8].rstrip(b"\x00").decode("latin1", errors="ignore").strip()
                    if code:
                        all_unique_airlines.add(code)
            sorted_codes = sorted(c for c in all_unique_airlines if c)
            fc_body = bytearray()
            for code in sorted_codes:
                fc_body.extend(code.encode("latin1", errors="ignore")[:7].ljust(8, b"\x00"))
            new_fc_sz = 8 + len(fc_body)
            new_fc_rec = bytearray(struct.pack("<HIH", 0x00FC, new_fc_sz, len(sorted_codes))) + fc_body
            new_subrecords[fc_start : fc_start + fc_old_len] = new_fc_rec

        # Assemble new Airport record
        new_ap_size = ap_hdr_len + len(new_subrecords)
        struct.pack_into("<I", ap_header, 2, new_ap_size)
        new_airport_record = ap_header + new_subrecords

        delta_bytes = new_ap_size - old_ap_size

        # Replace the Airport record slice in `raw`
        raw[roff : roff + old_ap_size] = new_airport_record

        # Update Subsection Header for the Airport and shift any downstream section/subsection pointers!
        if delta_bytes != 0:
            for s in range(num_sections):
                sec_off = hdr_size + s * 20
                sec_type, sec_unk, sub_count, first_sub_off, total_sub_size = struct.unpack_from("<IIIII", raw, sec_off)
                sub_hdr_sz = 16 if ((sec_unk & 0x10000) == 0) else 20

                # If a section's subsection header table itself was located after the airport data (rare, usually at top of file)
                if first_sub_off > roff:
                    first_sub_off += delta_bytes
                    struct.pack_into("<I", raw, sec_off + 12, first_sub_off)

                for sub_i in range(sub_count):
                    sub_off = first_sub_off + sub_i * sub_hdr_sz
                    if sub_hdr_sz == 16:
                        qmid, num_recs, rec_off, rec_size = struct.unpack_from("<IIII", raw, sub_off)
                        if sub_off == airport_sub_off:
                            rec_size += delta_bytes
                            struct.pack_into("<I", raw, sub_off + 12, rec_size)
                        elif rec_off > roff:
                            rec_off += delta_bytes
                            struct.pack_into("<I", raw, sub_off + 8, rec_off)
                    else:
                        qmid, unk_s, num_recs, rec_off, rec_size = struct.unpack_from("<IIIII", raw, sub_off)
                        if sub_off == airport_sub_off:
                            rec_size += delta_bytes
                            struct.pack_into("<I", raw, sub_off + 16, rec_size)
                        elif rec_off > roff:
                            rec_off += delta_bytes
                            struct.pack_into("<I", raw, sub_off + 12, rec_off)

        # Create backup of original unmodified BGL if requested and not already backed up
        bak_path = file_path + ".afcaditor.bak"
        if create_backup and not os.path.isfile(bak_path) and (output_path is None or os.path.abspath(output_path) == os.path.abspath(file_path)):
            shutil.copy2(file_path, bak_path)

        target_out = output_path or file_path
        with open(target_out, "wb") as f:
            f.write(raw)

        return {
            "savedPath": target_out,
            "backupPath": bak_path if os.path.isfile(bak_path) else None,
            "oldAirportSize": old_ap_size,
            "newAirportSize": new_ap_size,
            "deltaBytes": delta_bytes,
            "newFileSize": len(raw),
        }

    @staticmethod
    def apply_ai_doctor_autofix(file_path: str, fix_ids: List[str]) -> Dict[str, Any]:
        """
        Computes and applies one or more AI Doctor One-Click Auto-Fixes directly to the BGL file:
        - `fix_undersized_gates`: Upgrades undersized gates/cargo radii to standard MSFS 2024 AI wingspan radii
        - `fix_duplicate_parkings`: Assigns unique suffix/number to duplicate parking spots
        - `fix_enable_pushback`: Sets pushback=BOTH on all gates/cargo stands that have pushback=NONE
        - `fix_open_runways`: Enables takeoff & landing on runways closed on both ends
        """
        parsed = BglAirportParser.parse_bgl(file_path)
        parking_edits: Dict[int, Dict[str, Any]] = {}
        runway_edits: Dict[int, Dict[str, Any]] = {}
        applied_Log: List[str] = []

        if "fix_undersized_gates" in fix_ids:
            min_radius_by_type = {
                "GATE_SMALL": 18.0,
                "GATE_MEDIUM": 24.0,
                "GATE_HEAVY": 36.0,
                "GATE_EXTRA": 40.0,
                "RAMP_CARGO": 25.0,
                "RAMP_GA_LARGE": 15.0,
            }
            cnt = 0
            for pk in parsed["parkings"]:
                req = min_radius_by_type.get(pk["type"])
                if req and pk["radiusMeters"] < req:
                    pe = parking_edits.setdefault(pk["index"], {"index": pk["index"]})
                    pe["radiusMeters"] = req
                    cnt += 1
            if cnt:
                applied_Log.append(f"Upgraded {cnt} undersized gate/stand radii.")

        if "fix_enable_pushback" in fix_ids:
            cnt = 0
            for pk in parsed["parkings"]:
                if (pk["type"].startswith("GATE_") or pk["type"] == "RAMP_CARGO") and pk["pushback"] == "NONE":
                    pe = parking_edits.setdefault(pk["index"], {"index": pk["index"]})
                    pe["pushback"] = "BOTH"
                    cnt += 1
            if cnt:
                applied_Log.append(f"Enabled pushback (BOTH) on {cnt} gate/cargo stands.")

        if "fix_duplicate_parkings" in fix_ids:
            used_keys = set()
            used_numbers_by_name: Dict[int, set[int]] = {}
            for pk in parsed["parkings"]:
                if pk["type"] == "VEHICLE":
                    continue
                used_numbers_by_name.setdefault(pk["nameId"], set()).add(pk["number"])

            cnt = 0
            suffix_cycle = [12, 13, 14, 15, 16, 17, 18, 19, 20]  # A..I
            for pk in parsed["parkings"]:
                if pk["type"] == "VEHICLE":
                    continue
                key = (pk["nameId"], pk["number"], pk["suffixId"])
                if key not in used_keys:
                    used_keys.add(key)
                else:
                    # Try assigning a letter suffix A..I first
                    resolved = False
                    for s_id in suffix_cycle:
                        cand_key = (pk["nameId"], pk["number"], s_id)
                        if cand_key not in used_keys:
                            used_keys.add(cand_key)
                            pe = parking_edits.setdefault(pk["index"], {"index": pk["index"]})
                            pe["suffixId"] = s_id
                            resolved = True
                            cnt += 1
                            break
                    if not resolved:
                        # Increment number until unique
                        n_cand = pk["number"] + 1
                        while (pk["nameId"], n_cand, pk["suffixId"]) in used_keys and n_cand < 4095:
                            n_cand += 1
                        used_keys.add((pk["nameId"], n_cand, pk["suffixId"]))
                        pe = parking_edits.setdefault(pk["index"], {"index": pk["index"]})
                        pe["number"] = n_cand
                        cnt += 1
            if cnt:
                applied_Log.append(f"Deduplicated {cnt} duplicate parking spot identifiers.")

        if "fix_open_runways" in fix_ids:
            cnt = 0
            for rwy in parsed["runways"]:
                if (not rwy["primaryTakeoff"] and not rwy["secondaryTakeoff"]) or (
                    not rwy["primaryLanding"] and not rwy["secondaryLanding"]
                ):
                    re_item = runway_edits.setdefault(rwy["index"], {"index": rwy["index"]})
                    re_item["primaryTakeoff"] = True
                    re_item["primaryLanding"] = True
                    re_item["secondaryTakeoff"] = True
                    re_item["secondaryLanding"] = True
                    cnt += 1
            if cnt:
                applied_Log.append(f"Opened {cnt} runway(s) for AI takeoff and landing.")

        patch_res = BglAirportParser.patch_bgl(
            file_path,
            {
                "parkings": list(parking_edits.values()),
                "runways": list(runway_edits.values()),
            },
            create_backup=True,
        )
        updated_parsed = BglAirportParser.parse_bgl(file_path)
        return {
            "patchResult": patch_res,
            "appliedLog": applied_Log,
            "airportData": updated_parsed,
        }


# ============================================================================
# MSFS 2024 Community Folder Auto-Discovery & Airport BGL Scanner
# ============================================================================

def detect_msfs2024_community_folders() -> List[str]:
    """
    Auto-detects MSFS 2024 and MSFS 2020 Community folders from UserCfg.opt,
    standard Steam/MS Store paths, common drive locations, and bundled sample folders.
    """
    candidates: List[str] = []
    user_cfgs = [
        # MSFS 2024
        os.path.expandvars(r"%APPDATA%\Microsoft Flight Simulator 2024\UserCfg.opt"),
        os.path.expandvars(r"%LOCALAPPDATA%\Packages\Microsoft.Limitless_8wekyb3d8bbwe\LocalCache\UserCfg.opt"),
        # MSFS 2020
        os.path.expandvars(r"%APPDATA%\Microsoft Flight Simulator\UserCfg.opt"),
        os.path.expandvars(r"%LOCALAPPDATA%\Packages\Microsoft.FlightSimulator_8wekyb3d8bbwe\LocalCache\UserCfg.opt"),
    ]
    for cfg in user_cfgs:
        if os.path.isfile(cfg):
            try:
                with open(cfg, "r", encoding="utf-8", errors="ignore") as f:
                    for line in f:
                        if "InstalledPackagesPath" in line:
                            m = re.search(r'InstalledPackagesPath\s+"([^"]+)"', line)
                            if m:
                                base_pkg = m.group(1)
                                for sub in ("Community", "Community2024", "Packages\\Community"):
                                    p = os.path.join(base_pkg, sub)
                                    if os.path.isdir(p) and p not in candidates:
                                        candidates.append(p)
                                # Also check parent directory for MSFS2024_Community (e.g. Addon Linker target)
                                parent_dir = os.path.dirname(base_pkg)
                                if os.path.isdir(parent_dir):
                                    for d in os.listdir(parent_dir):
                                        if "community" in d.lower():
                                            full_d = os.path.join(parent_dir, d)
                                            if os.path.isdir(full_d) and full_d not in candidates:
                                                candidates.append(full_d)
            except Exception:
                pass

    # Check common drives for standalone or Addon Linker Community folders
    for drive in ("C:", "D:", "E:", "F:", "G:"):
        common_candidates = [
            rf"{drive}\MSFS2024\Community",
            rf"{drive}\MSFS 2024\Community",
            rf"{drive}\MSFS\Community",
            rf"{drive}\MSFS 2020\Community",
            rf"{drive}\Community",
            rf"{drive}\MSFS_Addons\Community",
            rf"{drive}\MSFS Addons\Community",
        ]
        for c in common_candidates:
            if os.path.isdir(c) and c not in candidates:
                candidates.append(c)

    return candidates


def scan_folder_for_airport_bgls(root_folder: str, max_results: int = 300) -> List[Dict[str, Any]]:
    """
    Scans a Community or scenery folder (following junctions/symlinks) for modded airport `.bgl` files
    containing an Airport (0x0003) section.
    """
    results: List[Dict[str, Any]] = []
    if not os.path.isdir(root_folder):
        return results

    skip_tokens = ("modellib", "vdgs", "taxisign", "people", "cars", "gse", "static", "interior", "clutter", "veg", "heightmap", "terrain", "poly")

    # Walk with followlinks=True so MSFS Addon Linker junctions in Community are traversed seamlessly!
    seen_realpaths: set[str] = set()
    for root, dirs, files in os.walk(root_folder, followlinks=True):
        # Prune non-scenery directories like texture / SimObjects / html_ui for speed
        dirs[:] = [
            d for d in dirs
            if d.lower() not in ("texture", "simobjects", "html_ui", "materialibs", "materiallibs", "sound", "effects", "missions")
        ]
        for file in files:
            fl = file.lower()
            if not fl.endswith(".bgl") or fl.endswith(".afcaditor.bak"):
                continue
            if any(tok in fl for tok in skip_tokens):
                continue
            full_path = os.path.join(root, file)
            real_p = os.path.realpath(full_path)
            if real_p in seen_realpaths:
                continue
            seen_realpaths.add(real_p)

            info = BglAirportParser.quick_inspect_bgl(full_path)
            if info and info["icao"]:
                # Extract package folder name
                rel = os.path.relpath(full_path, root_folder)
                pkg_name = rel.split(os.sep)[0] if os.sep in rel else os.path.basename(root_folder)
                info["packageName"] = pkg_name
                results.append(info)
                if len(results) >= max_results:
                    return sorted(results, key=lambda x: x["icao"])

    return sorted(results, key=lambda x: (x["icao"], x["fileName"]))
