#!/usr/bin/env python3
"""Deterministic CC0 Poly Haven asset fetcher & cache manager.

Downloads pinned CC0 PBR textures, Pure Sky/Studio HDRIs, and scanned mossy granite
boulder assets into `build/assets/polyhaven/` (gitignored; cached in GitHub Actions
via `actions/cache@v4`). Every asset is CC0 1.0 Universal (public domain) and logged
in `LICENSES.md`.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
import urllib.request
from pathlib import Path

API_BASE = "https://api.polyhaven.com"
UA = {"User-Agent": "FoxFourSeasons/1.0 (https://github.com/raycoding1-collab/Fox-)"}

ASSET_MANIFEST = {
    "textures": {
        "mossy_rock": {"res": "4k", "maps": ["Diffuse", "nor_gl", "Rough", "Displacement"]},
        "rock_boulder_cracked": {"res": "4k", "maps": ["Diffuse", "nor_gl", "Rough", "Displacement"]},
        "ganges_river_pebbles": {"res": "2k", "maps": ["Diffuse", "nor_gl", "Rough", "Displacement"]},
        "sakura_bark": {"res": "4k", "maps": ["Diffuse", "nor_gl", "Rough", "Displacement"]},
        "snow_02": {"res": "4k", "maps": ["Diffuse", "nor_gl", "Rough", "Displacement"]},
        "aerial_rocks_04": {"res": "2k", "maps": ["Diffuse", "nor_gl", "Rough", "Displacement"]},
        "forest_ground_04": {"res": "2k", "maps": ["Diffuse", "nor_gl", "Rough", "Displacement"]},
    },
    "hdris": {
        "kloofendal_misty_morning_puresky": {"res": "4k"},
        "kloofendal_48d_partly_cloudy_puresky": {"res": "4k"},
        "belfast_sunset_puresky": {"res": "4k"},
        "kloppenheim_02_puresky": {"res": "4k"},
        "studio_small_09": {"res": "2k"},
        "kloofendal_overcast_puresky": {"res": "2k"},
    },
    "models": {
        "rock_moss_set_01": {"res": "2k"},
        "rock_moss_set_02": {"res": "2k"},
        "rock_07": {"res": "1k"},
        "rock_09": {"res": "1k"},
        "rock_face_01": {"res": "1k"},
        "fern_02": {"res": "1k"},
        "grass_medium_01": {"res": "1k"},
        "grass_medium_02": {"res": "1k"},
        "moss_01": {"res": "1k"},
        "shrub_02": {"res": "1k"},
        "shrub_04": {"res": "1k"},
    },
}


def _http_get_json(url: str) -> dict:
    req = urllib.request.Request(url, headers=UA)
    with urllib.request.urlopen(req, timeout=30) as resp:
        return json.loads(resp.read().decode("utf-8"))


def _download_file(url: str, dst: Path, expected_md5: str | None = None) -> bool:
    dst.parent.mkdir(parents=True, exist_ok=True)
    if dst.exists() and dst.stat().st_size > 0:
        if expected_md5:
            h = hashlib.md5(dst.read_bytes()).hexdigest()
            if h == expected_md5:
                return False
        else:
            return False
    req = urllib.request.Request(url, headers=UA)
    tmp = dst.with_suffix(dst.suffix + ".part")
    with urllib.request.urlopen(req, timeout=120) as resp, open(tmp, "wb") as out:
        while True:
            chunk = resp.read(1024 * 256)
            if not chunk:
                break
            out.write(chunk)
    if expected_md5:
        got = hashlib.md5(tmp.read_bytes()).hexdigest()
        if got != expected_md5:
            tmp.unlink(missing_ok=True)
            raise RuntimeError(f"MD5 mismatch for {url}: expected {expected_md5}, got {got}")
    tmp.replace(dst)
    return True


def fetch_all(cache_dir: Path, include_models: bool = True) -> dict:
    cache_dir.mkdir(parents=True, exist_ok=True)
    index: dict = {"textures": {}, "hdris": {}, "models": {}, "license": "CC0 1.0 Universal"}

    # 1. PBR Textures
    for asset_id, cfg in ASSET_MANIFEST["textures"].items():
        res = cfg["res"]
        files_api = _http_get_json(f"{API_BASE}/files/{asset_id}")
        entry = {"id": asset_id, "url": f"https://polyhaven.com/a/{asset_id}", "license": "CC0", "files": {}}
        for map_key in cfg["maps"]:
            if map_key not in files_api or res not in files_api[map_key]:
                continue
            fmt_dict = files_api[map_key][res]
            # Prefer jpg for albedo/rough/disp/nor_gl to stay lightweight & crisp, exr for displacement if jpg absent
            pref = ["jpg", "png", "exr"] if map_key != "Displacement" else ["png", "jpg", "exr"]
            chosen = next((f for f in pref if f in fmt_dict), next(iter(fmt_dict)))
            info = fmt_dict[chosen]
            dst = cache_dir / "textures" / asset_id / f"{asset_id}_{map_key}_{res}.{chosen}"
            _download_file(info["url"], dst, expected_md5=info.get("md5"))
            entry["files"][map_key] = str(dst)
        index["textures"][asset_id] = entry
        print(f"  [TEX] {asset_id} ({res}): {list(entry['files'].keys())}")

    # 2. HDRIs
    for asset_id, cfg in ASSET_MANIFEST["hdris"].items():
        res = cfg["res"]
        files_api = _http_get_json(f"{API_BASE}/files/{asset_id}")
        fmt_dict = files_api["hdri"][res]
        chosen = "exr" if "exr" in fmt_dict else "hdr"
        info = fmt_dict[chosen]
        dst = cache_dir / "hdris" / f"{asset_id}_{res}.{chosen}"
        _download_file(info["url"], dst, expected_md5=info.get("md5"))
        index["hdris"][asset_id] = {
            "id": asset_id,
            "url": f"https://polyhaven.com/a/{asset_id}",
            "license": "CC0",
            "file": str(dst),
        }
        print(f"  [HDRI] {asset_id} ({res}.{chosen})")

    # 3. 3D Models (glTF + textures)
    if include_models:
        for asset_id, cfg in ASSET_MANIFEST["models"].items():
            res = cfg["res"]
            files_api = _http_get_json(f"{API_BASE}/files/{asset_id}")
            gltf_info = files_api["gltf"][res]["gltf"]
            model_dir = cache_dir / "models" / asset_id
            gltf_dst = model_dir / Path(gltf_info["url"]).name
            _download_file(gltf_info["url"], gltf_dst, expected_md5=gltf_info.get("md5"))
            for rel_path, inc in gltf_info.get("include", {}).items():
                inc_dst = model_dir / rel_path
                _download_file(inc["url"], inc_dst, expected_md5=inc.get("md5"))
            index["models"][asset_id] = {
                "id": asset_id,
                "url": f"https://polyhaven.com/a/{asset_id}",
                "license": "CC0",
                "gltf": str(gltf_dst),
            }
            print(f"  [MODEL] {asset_id} ({res} glTF)")

    total_bytes = sum(p.stat().st_size for p in cache_dir.rglob("*") if p.is_file())
    index["total_mb"] = round(total_bytes / (1024 * 1024), 2)
    (cache_dir / "asset_index.json").write_text(json.dumps(index, indent=2) + "\n", encoding="utf-8")
    print(f"Asset fetch complete: {cache_dir} ({index['total_mb']} MB total)")
    return index


def main() -> int:
    parser = argparse.ArgumentParser(description="Fetch pinned CC0 Poly Haven assets into local build cache")
    parser.add_argument("--cache-dir", default="build/assets/polyhaven")
    parser.add_argument("--no-models", action="store_true")
    args = parser.parse_args()
    fetch_all(Path(args.cache_dir), include_models=not args.no_models)
    return 0


if __name__ == "__main__":
    sys.exit(main())
