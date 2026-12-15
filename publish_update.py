#!/usr/bin/env python3
"""One-click incremental update packager & publisher for 351papapa/VCRTXRemix-Updates.

Usage:
  python publish_update.py updates_src\\20261220_01_my_fix --summary "Fix XYZ"
  python publish_update.py updates_src\\20261230_01_rollup --rollup --summary "Major cumulative update"
  python publish_update.py updates_src\\20261222_01_fix --supersedes 20261215_01_cabbie_zebra_rtx_fix --summary "Replaces 1215"
"""

import argparse
import hashlib
import json
import re
import subprocess
import sys
import zipfile
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent
MANIFEST_PATH = REPO_ROOT / "manifest.json"
DIST_ZIPS = REPO_ROOT / "dist_zips"
REPO_SLUG = "351papapa/VCRTXRemix-Updates"

ALLOWED_TOP = {
    "common", "1024", "512", "delete.txt",
    "modloader", "rtx-remix", "vcrtxremix", "scripts", "models", "data",
}
SKIP_NAMES = {"thumbs.db", ".ds_store", "desktop.ini"}


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest().upper()


def run_cmd(cmd, cwd=REPO_ROOT):
    print("  $", " ".join(str(c) for c in cmd))
    res = subprocess.run(cmd, cwd=cwd, text=True)
    if res.returncode != 0:
        raise RuntimeError(f"Command failed (exit {res.returncode}): {' '.join(str(c) for c in cmd)}")


def build_zip(src_dir: Path, out_zip: Path) -> int:
    out_zip.parent.mkdir(parents=True, exist_ok=True)
    if out_zip.exists():
        out_zip.unlink()

    top_items = [p for p in src_dir.iterdir() if p.name.lower() not in SKIP_NAMES]
    if not top_items:
        raise RuntimeError(f"Source directory is empty: {src_dir}")

    unknown = [p.name for p in top_items if p.name.lower() not in ALLOWED_TOP]
    if unknown:
        print(f"  [WARN] Non-standard top-level entries in {src_dir.name}: {unknown} (will be extracted relative to game root)")

    count = 0
    with zipfile.ZipFile(out_zip, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=6, allowZip64=True) as zf:
        for item in sorted(src_dir.rglob("*")):
            if item.is_dir() or item.name.lower() in SKIP_NAMES:
                continue
            arc = item.relative_to(src_dir).as_posix()
            zf.write(item, arc)
            count += 1
    if count == 0:
        raise RuntimeError(f"No files packed from {src_dir}")
    return count


def main() -> None:
    ap = argparse.ArgumentParser(description="Package and publish an incremental update release.")
    ap.add_argument("src_dir", help="Path to dated update folder (e.g. updates_src\\20261215_01_fix)")
    ap.add_argument("--id", dest="update_id", default="", help="Override update ID (defaults to folder name)")
    ap.add_argument("--summary", required=True, help="Short English summary for manifest.json & release notes")
    ap.add_argument("--rollup", action="store_true", help="Mark replaces_all_before=true (cumulative rollup)")
    ap.add_argument("--supersedes", default="", help="Comma-separated earlier update IDs replaced by this release")
    ap.add_argument("--dry-run", action="store_true", help="Build zip and print manifest entry without uploading or pushing")
    args = ap.parse_args()

    src_dir = Path(args.src_dir).resolve()
    if not src_dir.is_dir():
        raise FileNotFoundError(f"Update folder not found: {src_dir}")

    update_id = (args.update_id or src_dir.name).strip()
    if not re.match(r"^\d{8}[A-Za-z0-9_.-]*$", update_id):
        raise ValueError(f"Update ID must start with YYYYMMDD (got '{update_id}')")

    zip_name = f"{update_id}.zip"
    out_zip = DIST_ZIPS / zip_name

    print(f"[1/4] Packing {src_dir} -> {out_zip} ...")
    file_count = build_zip(src_dir, out_zip)
    digest = sha256_file(out_zip)
    size = out_zip.stat().st_size
    print(f"      Packed {file_count} file(s), {size / (1024 * 1024):.2f} MB, SHA256={digest}")

    supersedes = [s.strip() for s in args.supersedes.split(",") if s.strip()]
    download_url = f"https://github.com/{REPO_SLUG}/releases/download/{update_id}/{zip_name}"

    entry = {
        "id": update_id,
        "file": zip_name,
        "url": download_url,
        "sha256": digest,
        "size": size,
        "replaces_all_before": bool(args.rollup),
        "supersedes": supersedes,
        "summary": args.summary.strip(),
    }

    manifest = json.loads(MANIFEST_PATH.read_text(encoding="utf-8"))
    updates = [u for u in manifest.get("updates", []) if u.get("id") != update_id]
    updates.append(entry)
    updates.sort(key=lambda u: u["id"])
    manifest["updates"] = updates

    if args.dry_run:
        print("\n[DRY-RUN] Manifest entry preview:")
        print(json.dumps(entry, indent=2, ensure_ascii=False))
        return

    print(f"[2/4] Updating {MANIFEST_PATH} ...")
    MANIFEST_PATH.write_text(json.dumps(manifest, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

    print(f"[3/4] Uploading GitHub Release {update_id} -> {REPO_SLUG} ...")
    notes = (
        f"{args.summary.strip()}\n\n"
        f"- File: `{zip_name}`\n"
        f"- Size: {size:,} bytes\n"
        f"- SHA-256: `{digest}`\n"
        f"- Cumulative rollup (`replaces_all_before`): `{str(bool(args.rollup)).lower()}`\n"
    )
    if supersedes:
        notes += f"- Supersedes: `{', '.join(supersedes)}`\n"

    # Check if release tag already exists
    check = subprocess.run(["gh", "release", "view", update_id, "--repo", REPO_SLUG], capture_output=True)
    if check.returncode == 0:
        run_cmd(["gh", "release", "upload", update_id, str(out_zip), "--clobber", "--repo", REPO_SLUG])
        run_cmd(["gh", "release", "edit", update_id, "--notes", notes, "--repo", REPO_SLUG])
    else:
        run_cmd([
            "gh", "release", "create", update_id, str(out_zip),
            "--repo", REPO_SLUG,
            "--title", update_id,
            "--notes", notes,
        ])

    print("[4/4] Committing and pushing manifest.json to main ...")
    run_cmd(["git", "add", "manifest.json"])
    st = subprocess.run(["git", "diff", "--cached", "--quiet"], cwd=REPO_ROOT)
    if st.returncode != 0:
        run_cmd(["git", "commit", "-m", f"Publish update {update_id}"])
    run_cmd(["git", "push", "origin", "main"])

    print(f"\n[DONE] Published {update_id}!")
    print(f"  Manifest URL : https://raw.githubusercontent.com/{REPO_SLUG}/main/manifest.json")
    print(f"  Release URL  : https://github.com/{REPO_SLUG}/releases/tag/{update_id}")
    print(f"  Asset URL    : {download_url}")


if __name__ == "__main__":
    main()
