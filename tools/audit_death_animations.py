#!/usr/bin/env python3
"""Read-only audit of Death Anims ANP3 and optional pedestrian DFF HAnim IDs."""
from __future__ import annotations
import argparse, json
from collections import defaultdict
from pathlib import Path

PREFIXES = ("SF", "HF", "HB", "F", "H", "B", "R", "L")
AUXILIARY_NUB_IDS = {303, 304, 305, 306, 307}

def classify_hanim_id(bone_id):
    return "auxiliary_nub" if bone_id in AUXILIARY_NUB_IDS else "regular_hierarchy"

LABELS = {
 "F":"front-impact group (inferred from original script)",
 "HF":"heavy-front group (inferred from original script)",
 "B":"rear-impact group (inferred from original script)",
 "HB":"heavy-rear group (inferred from original script)",
 "SF":"front-shot group (inferred from original script)",
 "H":"head-impact group (inferred from original script)",
 "R":"right-side group (inferred from original script)",
 "L":"left-side group (inferred from original script)",
}

def animation_group(name):
    for prefix in PREFIXES:
        suffix = name[len(prefix):] if name.startswith(prefix) else ""
        if suffix.isdigit():
            return prefix
    return "OTHER"

def build_audit(ifp_path, ped_dff_path=None):
    try:
        from rwfury import Dff, Ifp
    except ImportError as exc:
        raise RuntimeError("Install rwfury with: pip install rwfury") from exc
    ifp = Ifp.from_file(ifp_path)
    generic = ifp.to_generic_animation_set()
    names = ifp.get_animation_names()
    groups, tags, all_tracks, issues = defaultdict(list), defaultdict(set), [], []
    for issue in ifp.validate():
        issues.append({"code":str(getattr(issue,"code","unknown")),
          "animation":str(getattr(issue,"animation_name","")),
          "object":str(getattr(issue,"object_name","")),
          "message":str(getattr(issue,"message",""))})
    for name in names:
        clip = generic.get_animation(name)
        tracks = []
        for track in clip.tracks:
            bone_id = int(track.bone_id)
            count = len(track.times)
            duration = float(track.times[-1]) if count else 0.0
            item = {"name":str(track.name),"bone_id":bone_id,
              "source_bone_id":getattr(track,"source_bone_id",None),
              "frames":count,"duration_seconds":duration,
              "has_translation":getattr(track,"translations",None) is not None}
            tracks.append(item); all_tracks.append(item); tags[bone_id].add(str(track.name))
        duration = max((t["duration_seconds"] for t in tracks), default=0.0)
        groups[animation_group(name)].append({"name":name,"track_count":len(tracks),
          "duration_seconds":duration,"bone_ids":sorted({t["bone_id"] for t in tracks})})
    required = sorted(tags)
    dff_result = {"status":"not_checked","path":None,"matched_ids":[],"missing_ids":[],"matched_regular_ids":[],"missing_regular_ids":[],"missing_auxiliary_nub_ids":[]}
    if ped_dff_path:
        try:
            dff = Dff.from_file(ped_dff_path)
            for bone_id in required:
                node_index = dff.get_hanim_bone_index(bone_id)
                item = {"bone_id":bone_id,"node_index":node_index,"classification":classify_hanim_id(bone_id)}
                target = dff_result["matched_ids"] if node_index is not None else dff_result["missing_ids"]
                target.append(item)
                if classify_hanim_id(bone_id) == "regular_hierarchy":
                    regular_target = dff_result["matched_regular_ids"] if node_index is not None else dff_result["missing_regular_ids"]
                    regular_target.append(item)
                elif node_index is None:
                    dff_result["missing_auxiliary_nub_ids"].append(item)
            dff_result.update(status="compared",path=ped_dff_path)
        except Exception as exc:
            dff_result.update(status="parse_error",path=ped_dff_path,
                              error=f"{type(exc).__name__}: {exc}")
    summary = {}
    for prefix in PREFIXES:
        entries = groups.get(prefix, [])
        ds = [e["duration_seconds"] for e in entries]
        summary[prefix] = {"label":LABELS[prefix],"count":len(entries),
          "min_duration_seconds":min(ds) if ds else None,
          "max_duration_seconds":max(ds) if ds else None,
          "animation_names":[e["name"] for e in entries]}
    return {"package":getattr(ifp,"internal_name",""),"ifp_path":ifp_path,
      "animation_count":len(names),"track_count":len(all_tracks),
      "keyframe_count":sum(t["frames"] for t in all_tracks),"groups":summary,
      "required_hanim_ids":[{"bone_id":i,"track_names":sorted(tags[i])} for i in required],
      "ped_dff_comparison":dff_result,"ifp_validation_issues":issues,
      "scope_warning":"Static IFP/DFF audit only; does not prove AML Android runtime compatibility."}

def render_markdown(report):
    lines=["# Death Anims — NPC port audit","",f"- Package: `{report['package']}`",
      f"- Animations: **{report['animation_count']}**",f"- Bone tracks: **{report['track_count']}**",
      f"- Keyframes: **{report['keyframe_count']}**","","## Animation groups","","| Prefix | Inferred group | Count | Duration range |","|---|---|---:|---:|"]
    for prefix, info in report["groups"].items():
        if info["count"]:
            span=f"{info['min_duration_seconds']:.2f}–{info['max_duration_seconds']:.2f}s"
            lines.append(f"| `{prefix}` | {info['label']} | {info['count']} | {span} |")
    lines += ["","","## Pedestrian skeleton check",""]
    dff=report["ped_dff_comparison"]
    if dff["status"]=="compared":
        regular_total = len(dff["matched_regular_ids"]) + len(dff["missing_regular_ids"])
        lines.append("DFF `" + dff["path"] + "`: " + str(len(dff["matched_regular_ids"])) + "/" + str(regular_total) + " regular hierarchy IDs matched.")
        if dff["missing_regular_ids"]:
            lines.append("Missing regular IDs: "+", ".join(str(x["bone_id"]) for x in dff["missing_regular_ids"]))
        if dff["missing_auxiliary_nub_ids"]:
            ids = ", ".join(str(x["bone_id"]) for x in dff["missing_auxiliary_nub_ids"])
            lines.append("Auxiliary Nub/end-site IDs absent from this HAnim hierarchy: " + ids + ". Their absence alone does not establish incompatibility; runtime handling of tracks for absent nodes still needs validation.")
    elif dff["status"]=="parse_error":
        lines.append(f"**Parser error:** `{dff['error']}`. No skeleton compatibility conclusion can be drawn.")
    else:
        lines.append("**Pending:** no vanilla ped.dff was provided. Required HAnim IDs and track names are in the JSON report.")
    lines += ["",f"rwfury validation issues: **{len(report['ifp_validation_issues'])}**","",f"> {report['scope_warning']}",""]
    return "\n".join(lines)

def main():
    p=argparse.ArgumentParser()
    p.add_argument("ifp"); p.add_argument("--ped-dff")
    p.add_argument("--json",default="death-animation-audit.json")
    p.add_argument("--markdown",default="death-animation-audit.md")
    a=p.parse_args(); report=build_audit(a.ifp,a.ped_dff)
    Path(a.json).write_text(json.dumps(report,indent=2),encoding="utf-8")
    md=render_markdown(report); Path(a.markdown).write_text(md,encoding="utf-8")
    print(md)

if __name__=="__main__":
    main()
