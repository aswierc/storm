"""Synchronize the board generator and workshop guide from the Big Picture skill."""

import argparse
from pathlib import Path
from shutil import copyfile


SKILLS = Path(__file__).resolve().parents[1] / "skills"
SOURCE = SKILLS / "big-picture"
REQUIRED = (
    "scripts/board_layout.py",
    "scripts/board_view.py",
    "scripts/design_layout.py",
    "scripts/process_layout.py",
    "scripts/process_audit.py",
    "scripts/workshop.py",
    "references/workshop.md",
)


def assets(skill):
    return {path.relative_to(skill) for path in (skill / "scripts/board").glob("*")
            if path.is_file() and path.suffix in {".css", ".js"}}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true", help="Report mismatches without updating files")
    args = parser.parse_args()
    shared_assets = assets(SOURCE)
    resources = sorted(set(map(Path, REQUIRED)) | shared_assets)
    succeeded = True
    targets = sorted(skill.parent for skill in SKILLS.glob("*/SKILL.md") if skill.parent != SOURCE)
    for target in targets:
        for relative in resources:
            original, destination = SOURCE / relative, target / relative
            if destination.is_file() and original.read_bytes() == destination.read_bytes():
                continue
            if args.check:
                print(f"Different or missing: {target.name}/{relative}")
                succeeded = False
            else:
                destination.parent.mkdir(parents=True, exist_ok=True)
                copyfile(original, destination)
                print(f"Updated: {target.name}/{relative}")
        for relative in sorted(assets(target) - shared_assets):
            print(f"Unexpected board asset: {target.name}/{relative}")
            succeeded = False
    return 0 if succeeded else 1


if __name__ == "__main__":
    raise SystemExit(main())
