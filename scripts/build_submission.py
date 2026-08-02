"""Build the ``code.zip`` and other artefacts required for submission.

Usage
-----

.. code:: bash

    python -m scripts.build_submission --out submission/

Produces the following alongside ``--out``:

* ``code.zip`` — zip of the runnable solution (excludes caches, venvs,
  ``node_modules``, ``dataset/``, ``.git``…).
* ``output.csv`` — predictions from ``dataset/messages.csv`` if the
  dataset directory is present.
* ``APPROACH.md`` — copy of :file:`docs/APPROACH.md` for the judges.

The zip is deterministic (sorted file list, fixed mtimes) so re-running
the builder produces byte-identical archives when inputs are unchanged.
"""

from __future__ import annotations

import argparse
import fnmatch
import logging
import os
import shutil
import sys
import zipfile
from datetime import UTC, datetime
from pathlib import Path

DEFAULT_EXCLUDES: tuple[str, ...] = (
    ".git",
    ".git/*",
    ".venv",
    ".venv/*",
    ".venv2",
    ".venv2/*",
    "node_modules",
    "node_modules/*",
    "frontend/node_modules/*",
    "__pycache__",
    "__pycache__/*",
    "*.pyc",
    ".mypy_cache",
    ".mypy_cache/*",
    ".pytest_cache",
    ".pytest_cache/*",
    ".ruff_cache",
    ".ruff_cache/*",
    ".next",
    ".next/*",
    "dataset",
    "dataset/*",
    "reports/*.json",
    "release/*",
    "*.tsbuildinfo",
    "ghost_runtime.egg-info",
    "ghost_runtime.egg-info/*",
    "submission",
    "submission/*",
    "output.csv",
    ".cursor",
    ".cursor/*",
    ".github/instructions/wmt-copilot.instructions.md",
)


def _is_excluded(rel_path: str, patterns: tuple[str, ...]) -> bool:
    parts = rel_path.split(os.sep)
    for pattern in patterns:
        if fnmatch.fnmatch(rel_path, pattern):
            return True
        if any(fnmatch.fnmatch(part, pattern.split("/", 1)[0]) for part in parts):
            return True
    return False


def _write_zip(root: Path, destination: Path, extra_excludes: tuple[str, ...] = ()) -> int:
    patterns = DEFAULT_EXCLUDES + extra_excludes
    files: list[Path] = []
    for path in sorted(root.rglob("*")):
        if not path.is_file():
            continue
        rel = path.relative_to(root).as_posix()
        if _is_excluded(rel, patterns):
            continue
        files.append(path)
    stable = datetime(2026, 1, 1, tzinfo=UTC).timetuple()[:6]
    with zipfile.ZipFile(destination, "w", compression=zipfile.ZIP_DEFLATED) as archive:
        for path in files:
            info = zipfile.ZipInfo(filename=path.relative_to(root).as_posix(), date_time=stable)
            info.external_attr = 0o644 << 16
            info.compress_type = zipfile.ZIP_DEFLATED
            archive.writestr(info, path.read_bytes())
    return len(files)


def _generate_output(root: Path, dataset_dir: Path, output_path: Path) -> bool:
    if not dataset_dir.is_dir():
        return False
    # Import lazily so this script also works if router deps aren't installed.
    from router.dataset import Dataset
    from router.pipeline import PipelineConfig, RouterPipeline

    dataset = Dataset.load(dataset_dir)
    pipeline = RouterPipeline(dataset, PipelineConfig(enable_media=True))
    pipeline.write_output(output_path)
    return True


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Build the notification-router submission bundle")
    parser.add_argument("--out", type=Path, default=Path("submission"))
    parser.add_argument("--dataset", type=Path, default=Path("dataset"))
    parser.add_argument("--skip-output", action="store_true", help="Do not run the pipeline")
    args = parser.parse_args(argv)

    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(name)s: %(message)s")
    logger = logging.getLogger("scripts.build_submission")

    root = Path(__file__).resolve().parents[1]
    args.out.mkdir(parents=True, exist_ok=True)

    code_zip = args.out / "code.zip"
    file_count = _write_zip(root, code_zip)
    logger.info("wrote code.zip with %d files → %s", file_count, code_zip)

    if not args.skip_output:
        try:
            produced = _generate_output(root, args.dataset, args.out / "output.csv")
        except Exception as exc:
            logger.error("output.csv generation failed: %s", exc)
            produced = False
        if produced:
            logger.info("wrote output.csv → %s", args.out / "output.csv")
        else:
            logger.warning("skipping output.csv (dataset directory missing: %s)", args.dataset)

    approach = root / "docs" / "APPROACH.md"
    if approach.is_file():
        shutil.copy2(approach, args.out / "APPROACH.md")
        logger.info("copied APPROACH.md → %s", args.out / "APPROACH.md")

    transcript = root / "chat_transcript.md"
    if transcript.is_file():
        shutil.copy2(transcript, args.out / "chat_transcript.md")
        logger.info("copied chat_transcript.md → %s", args.out / "chat_transcript.md")

    return 0


if __name__ == "__main__":
    sys.exit(main())
