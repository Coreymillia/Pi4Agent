#!/usr/bin/env python3
"""Download GGUF models listed in models.json.

Uses curl so partial downloads can be resumed and progress is visible.
Existing files with the expected size are skipped.

Examples:
    ./scripts/download-models.py                # download all missing models
    ./scripts/download-models.py qwen-0.5b      # download one model
    ./scripts/download-models.py --list
    ./scripts/download-models.py --force qwen-0.5b
"""

from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
MANIFEST = REPO_ROOT / "models.json"
GGUF_MAGIC = b"GGUF"


def load_manifest() -> dict:
    with MANIFEST.open("r", encoding="utf-8") as fh:
        return json.load(fh)


def models_dir(manifest: dict, override: str | None) -> Path:
    raw = (
        override
        or os.environ.get("PI4AGENT_MODELS_DIR")
        or manifest.get("defaults", {}).get("models_dir")
        or "~/AI/models"
    )
    return Path(raw).expanduser().resolve()


def is_valid_gguf(path: Path) -> bool:
    if not path.is_file() or path.stat().st_size < 4:
        return False
    with path.open("rb") as fh:
        return fh.read(4) == GGUF_MAGIC


def model_path(base: Path, model: dict) -> Path:
    return base / model["file"]


def already_installed(path: Path, model: dict) -> bool:
    if not path.is_file():
        return False
    expected = model.get("size")
    if expected and path.stat().st_size != expected:
        return False
    return is_valid_gguf(path)


def download(model: dict, path: Path, force: bool) -> bool:
    path.parent.mkdir(parents=True, exist_ok=True)
    part = path.with_name(path.name + ".part")

    if force:
        for stale in (path, part):
            if stale.exists():
                stale.unlink()

    if already_installed(path, model):
        print(f"[skip] {model['id']}: already installed at {path}")
        return True

    if path.exists() and not force:
        # Wrong size or not a GGUF -> treat as broken and restart.
        print(f"[warn] {model['id']}: existing file looks incomplete, re-downloading")
        path.unlink()

    url = model["url"]
    cmd = [
        "curl",
        "-L",
        "--fail",
        "--retry",
        "3",
        "--retry-delay",
        "2",
        "-C",
        "-",
        "-o",
        str(part),
        url,
    ]
    print(f"[get ] {model['id']}: {url}")
    print(f"       -> {part}")
    result = subprocess.run(cmd)
    if result.returncode != 0:
        print(
            f"[fail] {model['id']}: curl exited {result.returncode}; "
            f"partial file kept at {part}",
            file=sys.stderr,
        )
        return False

    expected = model.get("size")
    actual = part.stat().st_size if part.exists() else -1
    if expected and actual != expected:
        print(
            f"[fail] {model['id']}: size mismatch (got {actual}, expected {expected})",
            file=sys.stderr,
        )
        return False
    if not is_valid_gguf(part):
        print(f"[fail] {model['id']}: downloaded file is not a GGUF file", file=sys.stderr)
        return False

    part.replace(path)
    print(f"[done] {model['id']}: {path} ({actual / (1024 * 1024):.1f} MiB)")
    return True


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("models", nargs="*", help="model ids to download (default: all)")
    parser.add_argument("--all", action="store_true", help="download all models (default)")
    parser.add_argument("--force", action="store_true", help="re-download even if installed")
    parser.add_argument("--list", action="store_true", help="list model ids and install status")
    parser.add_argument("--models-dir", help="override models directory")
    args = parser.parse_args()

    manifest = load_manifest()
    base = models_dir(manifest, args.models_dir)
    all_models = manifest["models"]
    by_id = {m["id"]: m for m in all_models}

    if args.list:
        print(f"Models directory: {base}\n")
        for m in all_models:
            p = model_path(base, m)
            status = "installed" if already_installed(p, m) else "missing"
            print(f"  {m['id']:<22} {status:<10} {m['name']} ({m['quant']})")
        return 0

    selected_ids = args.models
    if not selected_ids or args.all:
        selected = all_models
    else:
        unknown = [mid for mid in selected_ids if mid not in by_id]
        if unknown:
            print(f"Unknown model id(s): {', '.join(unknown)}", file=sys.stderr)
            print("Available: " + ", ".join(by_id), file=sys.stderr)
            return 2
        selected = [by_id[mid] for mid in selected_ids]

    ok = True
    for model in selected:
        if not download(model, model_path(base, model), args.force):
            ok = False
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
