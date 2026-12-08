#!/usr/bin/env python3
"""Environment audit script for The White Fox of the Four Seasons (Gate 0)."""

import argparse
import datetime
import json
import os
import platform
import shutil
import subprocess
import sys
from pathlib import Path
from urllib.request import Request, urlopen


def run_cmd(cmd: list[str], timeout: int = 30) -> dict:
    try:
        res = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout)
        return {
            "ok": res.returncode == 0,
            "returncode": res.returncode,
            "stdout": res.stdout.strip(),
            "stderr": res.stderr.strip(),
        }
    except Exception as exc:
        return {"ok": False, "error": str(exc)}


def check_url(url: str, timeout: int = 10) -> dict:
    try:
        req = Request(url, headers={"User-Agent": "FoxSeasonsAudit/1.0"})
        with urlopen(req, timeout=timeout) as resp:
            return {"ok": 200 <= resp.status < 400, "status": resp.status}
    except Exception as exc:
        return {"ok": False, "error": str(exc)}


def get_mem_info() -> dict:
    info = {}
    try:
        with open("/proc/meminfo", "r", encoding="utf-8") as fh:
            for line in fh:
                parts = line.split()
                if parts[0] in ("MemTotal:", "MemAvailable:", "SwapTotal:"):
                    info[parts[0].rstrip(":")] = round(int(parts[1]) / (1024 * 1024), 2)
    except Exception as exc:
        info["error"] = str(exc)
    return info


def main() -> int:
    parser = argparse.ArgumentParser(description="Audit runtime environment and Blender 5.2.5 LTS")
    parser.add_argument("--blender", default=os.environ.get("BLENDER_BIN", os.path.expanduser("~/.local/blender-5.2.5/blender")))
    parser.add_argument("--output", required=True, help="Output JSON path")
    args = parser.parse_args()

    disk = shutil.disk_usage("/")
    py_mods = {}
    for mod in ("numpy", "OpenImageIO", "skimage", "PIL", "gradio_client"):
        try:
            m = __import__(mod)
            py_mods[mod] = {"ok": True, "version": getattr(m, "__version__", "unknown")}
        except Exception as exc:
            py_mods[mod] = {"ok": False, "error": str(exc)}

    blender_probe = run_cmd([
        args.blender, "-b", "--factory-startup", "--python-expr",
        (
            "import bpy, json; s=bpy.context.scene; s.render.engine='CYCLES'; s.cycles.device='CPU'; "
            "mat=bpy.data.materials.new('AuditHair'); n=mat.node_tree.nodes.new('ShaderNodeBsdfHairPrincipled'); "
            "print('AUDIT_JSON:' + json.dumps({"
            "'version': bpy.app.version_string, "
            "'working_spaces': [i.identifier for i in bpy.data.colorspace.bl_rna.properties['working_space'].enum_items], "
            "'has_path_guiding': hasattr(s.cycles, 'use_guiding'), "
            "'has_light_tree': hasattr(s.cycles, 'use_light_tree'), "
            "'has_texture_cache': hasattr(s.render, 'use_texture_cache'), "
            "'denoiser': s.cycles.denoiser, "
            "'hair_models': [i.identifier for i in n.bl_rna.properties['model'].enum_items]"
            "}))"
        ),
    ], timeout=60)

    blender_info = {"ok": False, "binary": args.blender}
    if blender_probe["ok"]:
        for line in blender_probe["stdout"].splitlines():
            if line.startswith("AUDIT_JSON:"):
                blender_info = {"ok": True, "binary": args.blender, **json.loads(line[len("AUDIT_JSON:"):])}
                break

    ffmpeg_res = run_cmd(["ffmpeg", "-version"])
    gh_res = run_cmd(["gh", "auth", "status"])

    report = {
        "timestamp_utc": datetime.datetime.now(datetime.timezone.utc).isoformat(),
        "host": {
            "platform": platform.platform(),
            "machine": platform.machine(),
            "cpu_count": os.cpu_count(),
            "memory_gib": get_mem_info(),
            "disk_root_gib": {
                "total": round(disk.total / (1024**3), 2),
                "free": round(disk.free / (1024**3), 2),
            },
            "gpu_present": shutil.which("nvidia-smi") is not None,
        },
        "python": {
            "version": platform.python_version(),
            "packages": py_mods,
        },
        "ffmpeg": {
            "ok": ffmpeg_res["ok"],
            "header": ffmpeg_res.get("stdout", "").splitlines()[0] if ffmpeg_res.get("stdout") else "",
        },
        "blender": blender_info,
        "github_cli": {
            "authenticated": gh_res["ok"],
        },
        "huggingface": {
            "token_configured": bool(os.environ.get("HF_TOKEN")),
            "trellis_2_api": check_url("https://huggingface.co/api/spaces/microsoft/TRELLIS.2"),
            "hunyuan3d_2_1_api": check_url("https://huggingface.co/api/spaces/tencent/Hunyuan3D-2.1"),
        },
        "network": {
            "blender_org": check_url("https://download.blender.org/release/Blender5.2/"),
            "polyhaven_api": check_url("https://api.polyhaven.com/types"),
            "blender_extensions": check_url("https://extensions.blender.org/api/v1/extensions/?q=modular+tree"),
        },
    }

    out_path = Path(args.output)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(f"Wrote audit report to {out_path}")

    all_ok = (
        blender_info.get("ok", False)
        and ffmpeg_res["ok"]
        and all(p["ok"] for p in py_mods.values())
        and report["network"]["blender_org"]["ok"]
        and report["network"]["polyhaven_api"]["ok"]
    )
    return 0 if all_ok else 1


if __name__ == "__main__":
    sys.exit(main())
