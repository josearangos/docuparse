"""One-time model download. This is the only step that uses the network.

    uv run python scripts/fetch_models.py ocria                  # -> $DOCUPARSE_OCRIA_MODEL or models/ocria-1
    uv run python scripts/fetch_models.py ocria --from /path     # copy from a local directory (offline machines)
    uv run python scripts/fetch_models.py ocria_nano             # LiteParse model store
    uv run python scripts/fetch_models.py ocria_nano --from /path

The OCRia models are published by LlamaIndex under their own license, which restricts use in
competing services and requires attribution. Read it before any commercial use.
"""

import argparse
import os
import shutil
import sys
from pathlib import Path

NOTICES = {
    "ocria": ("llamaindex/OCRia-1", "https://huggingface.co/llamaindex/OCRia-1"),
    "ocria_nano": ("OCRia-nano-1", "https://huggingface.co/llamaindex"),
}


def _copy(source: Path, target: Path) -> None:
    if not source.is_dir():
        sys.exit(f"--from must be an existing directory: {source}")
    shutil.copytree(source, target, dirs_exist_ok=True)


def fetch_ocria(source: Path | None) -> None:
    target = Path(os.environ.get("DOCUPARSE_OCRIA_MODEL", "models/ocria-1"))
    if source:
        _copy(source, target)
    else:
        from huggingface_hub import snapshot_download

        snapshot_download("llamaindex/OCRia-1", local_dir=target)
    if not (target / "prompt.txt").is_file():
        sys.exit(f"prompt.txt is missing in {target}")
    print(f"OCRia-1 files are in {target}")


def fetch_ocria_nano(source: Path | None) -> None:
    from liteparse import models

    if source:
        _copy(source, Path(os.environ.get("DOCUPARSE_OCRIA_NANO_MODEL", "models/ocria-nano-1")))
        print("Copied. Point the LiteParse model store at it if it does not find the model.")
    else:
        models.pull("ocria-nano")
        print("ocria-nano is in the LiteParse model store")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("target", choices=sorted(NOTICES))
    ap.add_argument("--from", dest="source", type=Path, help="copy from a local directory instead")
    args = ap.parse_args()
    name, link = NOTICES[args.target]
    print(f"License notice: {name} is licensed by LlamaIndex. See {link}. Check it before commercial use.")
    (fetch_ocria if args.target == "ocria" else fetch_ocria_nano)(args.source)


if __name__ == "__main__":
    main()
