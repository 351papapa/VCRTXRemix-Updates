# GTA: Vice City RTX Remix Edition — Incremental Updates

This repository hosts the update rule manifest (`manifest.json`) and incremental GitHub Releases for **Grand Theft Auto: Vice City RTX Remix Edition**.

The official installer automatically checks `manifest.json` first, computes the minimal set of update packages needed (respecting rollup and supersede rules), reuses any valid local `.zip` files already inside `updates\`, downloads only missing packages from GitHub Releases with SHA-256 verification, and applies them in chronological order.

## Update Package Layout

Each date-named release `.zip` (e.g. `20261215_01_cabbie_zebra_rtx_fix.zip`) may contain:

- `common/` — Files applied to all installations (e.g. `modloader/`, `VCRTXRemix/`, `rtx-remix/mods/RTXVC/layers/...`)
- `1024/` — Files applied only when the installed RTXMOD pack uses 1024px/FullRes textures (8GB / 12GB+ VRAM)
- `512/` — Files applied only when the installed RTXMOD pack uses 512px textures (6GB VRAM)
- `delete.txt` — Optional list of relative game paths to remove (one per line)

## Manifest Rules (`manifest.json`)

Top-level fields in `manifest.json`:

- `schema` — Manifest schema version (`1`)
- `repo` — Updates repository (`351papapa/VCRTXRemix-Updates`)
- `github_mirrors` — Optional ordered list of public GitHub download mirrors (used by the ZH installer with automatic fallback to direct GitHub)
- `runtime` — Optional pointer to the latest standalone Runtime archive (`tag`, `file`, `url`, `sha256`, `size`) from [`351papapa/dxvk-remix`](https://github.com/351papapa/dxvk-remix/releases), verified by SHA-256 before extraction
- `updates` — Chronological array of incremental/rollup update packages

Each entry in `updates` (chronological order) supports:

- `id` — Chronological update identifier (`YYYYMMDD_NN_short_name`)
- `file` — Exact `.zip` archive filename stored in `updates\`
- `url` — Direct GitHub Release asset download URL
- `sha256` — Uppercase SHA-256 digest verified before extraction
- `size` — File size in bytes
- `replaces_all_before` — When `true`, this cumulative rollup replaces all earlier updates before it (fresh installs skip older packages)
- `supersedes` — Optional list of specific earlier update `id`s replaced by this package
- `summary` — Short human-readable changelog line

## Publishing a New Update (Maintainer)

1. Drop modified files into a dated folder under `updates_src/`:
   ```text
   updates_src/20261220_01_my_fix/
     common/...
     1024/...      (optional)
     512/...       (optional)
     delete.txt    (optional)
   ```
2. Run the one-click publish script:
   ```powershell
   python publish_update.py updates_src\20261220_01_my_fix --summary "Describe your fix"
   ```
   - Add `--rollup` if this release includes all previous updates (`replaces_all_before: true`).
   - Add `--supersedes id1,id2` if this release replaces specific earlier update IDs.
   - Add `--dry-run` to build the `.zip` and preview `manifest.json` without uploading or pushing.

## Related Repositories

- Runtime (`dxvk-remix` Remix Plus fork): https://github.com/351papapa/dxvk-remix
- Core Plugin (`RemixCoreVC`): https://github.com/351papapa/RemixCoreVC
- Vehicle Compatibility (`MVLFixes`): https://github.com/351papapa/MVLFixes
