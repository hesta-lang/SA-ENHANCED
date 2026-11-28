#!/usr/bin/env python3
"""Strict, read-only parser for GTA San Andreas ANP3 IFP animation packages."""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import struct
from collections import Counter
from pathlib import Path

HEADER_SIZE = 36
ANIMATION_HEADER_SIZE = 36
BONE_HEADER_SIZE = 36
FRAME_BYTES = {3: 10, 4: 16}
QUATERNION_SCALE = 4096.0
TRANSLATION_SCALE = 4096.0
TIME_SCALE = 60.0


class IFPError(ValueError):
    pass


class Reader:
    def __init__(self, data: bytes, path: str):
        self.data = data
        self.path = path
        self.pos = 0

    def take(self, size: int, label: str) -> bytes:
        if size < 0 or self.pos + size > len(self.data):
            raise IFPError(
                f"{self.path}: truncated {label} at 0x{self.pos:X}; "
                f"need {size} bytes, have {len(self.data) - self.pos}"
            )
        result = self.data[self.pos:self.pos + size]
        self.pos += size
        return result

    def u32(self, label: str) -> int:
        return struct.unpack("<I", self.take(4, label))[0]

    def i16s(self, count: int, label: str) -> tuple[int, ...]:
        return struct.unpack("<" + "h" * count, self.take(2 * count, label))

    def fixed_string(self, size: int, label: str) -> str:
        raw = self.take(size, label)
        return raw.split(b"\0", 1)[0].decode("ascii", "replace").strip()


def parse_ifp(data: bytes, path: str = "<memory>") -> dict:
    r = Reader(data, path)
    magic = r.take(4, "magic")
    if magic != b"ANP3":
        raise IFPError(f"{path}: expected ANP3, got {magic!r}")

    declared_size = r.u32("declared file size")
    package_name = r.fixed_string(24, "package name")
    animation_count = r.u32("animation count")
    if animation_count > 100000:
        raise IFPError(f"{path}: unreasonable animation count {animation_count}")

    animations = []
    total_bones = total_frames = 0
    for animation_index in range(animation_count):
        anim_offset = r.pos
        name = r.fixed_string(24, f"animation[{animation_index}] name")
        bone_count = r.u32(f"{name}: bone count")
        declared_frame_bytes = r.u32(f"{name}: frame-data byte count")
        unknown = r.u32(f"{name}: unknown header field")
        if bone_count > 10000:
            raise IFPError(f"{path}: {name}: unreasonable bone count {bone_count}")

        bones = []
        actual_frame_bytes = 0
        anim_frame_count = 0
        max_time = 0.0
        for bone_index in range(bone_count):
            bone_name = r.fixed_string(24, f"{name}: bone[{bone_index}] name")
            key_type = r.u32(f"{name}/{bone_name}: keyframe type")
            frame_count = r.u32(f"{name}/{bone_name}: frame count")
            bone_id = r.u32(f"{name}/{bone_name}: bone ID")
            if key_type not in FRAME_BYTES:
                raise IFPError(
                    f"{path}: {name}/{bone_name}: unsupported keyFrameType {key_type}"
                )
            if frame_count > 1000000:
                raise IFPError(f"{path}: {name}/{bone_name}: unreasonable frame count")
            frame_size = FRAME_BYTES[key_type]
            byte_count = frame_count * frame_size
            if r.pos + byte_count > len(data):
                raise IFPError(
                    f"{path}: {name}/{bone_name}: frame block exceeds file bounds"
                )

            first_time = None
            last_time = None
            quaternion_norm_min = None
            quaternion_norm_max = None
            for frame_index in range(frame_count):
                values = r.i16s(5, f"{name}/{bone_name} frame[{frame_index}]")
                qx, qy, qz, qw, raw_time = values
                qnorm = math.sqrt(qx*qx + qy*qy + qz*qz + qw*qw) / QUATERNION_SCALE
                quaternion_norm_min = qnorm if quaternion_norm_min is None else min(quaternion_norm_min, qnorm)
                quaternion_norm_max = qnorm if quaternion_norm_max is None else max(quaternion_norm_max, qnorm)
                timestamp = raw_time / TIME_SCALE
                first_time = timestamp if first_time is None else first_time
                last_time = timestamp
                if key_type == 4:
                    r.i16s(3, f"{name}/{bone_name} frame[{frame_index}] translation")
            duration = last_time if last_time is not None else 0.0
            max_time = max(max_time, duration)
            actual_frame_bytes += byte_count
            anim_frame_count += frame_count
            bones.append({
                "bone_name": bone_name,
                "bone_id": bone_id,
                "track_type": key_type,
                "track_type_name": "rotation+translation" if key_type == 4 else "rotation-only",
                "frame_count": frame_count,
                "frame_bytes": byte_count,
                "first_time_seconds": first_time,
                "last_time_seconds": last_time,
                "duration_seconds": duration,
                "quaternion_norm_min": quaternion_norm_min,
                "quaternion_norm_max": quaternion_norm_max,
            })

        warnings = []
        if actual_frame_bytes != declared_frame_bytes:
            warnings.append(
                f"declared frame bytes {declared_frame_bytes} != parsed {actual_frame_bytes}"
            )
        if unknown != 1:
            warnings.append(f"unknown animation header field is {unknown}, expected observed value 1")
        duplicate_ids = [bone_id for bone_id, count in Counter(b["bone_id"] for b in bones).items() if count > 1]
        if duplicate_ids:
            warnings.append(f"duplicate bone IDs: {duplicate_ids}")
        animations.append({
            "name": name,
            "offset": anim_offset,
            "bone_count": bone_count,
            "declared_frame_bytes": declared_frame_bytes,
            "parsed_frame_bytes": actual_frame_bytes,
            "unknown_header_value": unknown,
            "frame_count_total": anim_frame_count,
            "duration_seconds_max_track": max_time,
            "warnings": warnings,
            "bones": bones,
        })
        total_bones += bone_count
        total_frames += anim_frame_count

    trailing_bytes = len(data) - r.pos
    return {
        "path": path,
        "bytes": len(data),
        "sha256": hashlib.sha256(data).hexdigest(),
        "magic": magic.decode("ascii"),
        "declared_size_field": declared_size,
        "package_name": package_name,
        "animation_count_declared": animation_count,
        "animation_count_parsed": len(animations),
        "bone_tracks_total": total_bones,
        "keyframes_total": total_frames,
        "trailing_bytes": trailing_bytes,
        "animations": animations,
        "warnings": (
            [f"{trailing_bytes} unparsed trailing bytes remain"] if trailing_bytes else []
        ),
    }


def render_text(report: dict) -> str:
    lines = [
        "GTA SAN ANDREAS ANP3 IFP REPORT",
        "Static parser only; this does NOT prove Android runtime compatibility.",
        f"File: {report['path']}",
        f"Package: {report['package_name']}",
        f"Bytes: {report['bytes']}",
        f"SHA256: {report['sha256']}",
        f"Declared size field: {report['declared_size_field']}",
        f"Animations: {report['animation_count_parsed']}",
        f"Bone tracks: {report['bone_tracks_total']}",
        f"Keyframes: {report['keyframes_total']}",
        f"Unparsed trailing bytes: {report['trailing_bytes']}",
        "",
    ]
    for animation in report["animations"]:
        lines.append(
            f"ANIMATION {animation['name']}: bones={animation['bone_count']} "
            f"frames={animation['frame_count_total']} "
            f"max_track_duration={animation['duration_seconds_max_track']:.3f}s "
            f"frame_bytes={animation['parsed_frame_bytes']}/{animation['declared_frame_bytes']}"
        )
        for bone in animation["bones"]:
            lines.append(
                f"  BONE id={bone['bone_id']:>3} name={bone['bone_name']!r} "
                f"type={bone['track_type']} frames={bone['frame_count']} "
                f"duration={bone['duration_seconds']:.3f}s"
            )
        for warning in animation["warnings"]:
            lines.append(f"  WARNING: {warning}")
    for warning in report["warnings"]:
        lines.append(f"WARNING: {warning}")
    return "\n".join(lines) + "\n"


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("files", nargs="+", type=Path)
    parser.add_argument("--json", default="ifp-report.json")
    parser.add_argument("--text", default="ifp-report.txt")
    args = parser.parse_args()

    reports = []
    for path in args.files:
        report = parse_ifp(path.read_bytes(), str(path))
        reports.append(report)

    payload = {
        "scope": "Static ANP3 parsing only; runtime compatibility is not tested.",
        "files": reports,
    }
    Path(args.json).write_text(json.dumps(payload, indent=2), encoding="utf-8")
    text = "\n\n".join(render_text(report) for report in reports)
    Path(args.text).write_text(text, encoding="utf-8")
    print(text)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
