"""Synchronize skill launchers and workshop guidance. The runtime has one source."""

import argparse
from pathlib import Path
from shutil import copyfile


ROOT = Path(__file__).resolve().parents[1]
SKILLS = ROOT / "skills"
SOURCE = SKILLS / "big-picture"
SHARED = (Path("scripts/workshop.py"), Path("references/workshop.md"))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true", help="Report mismatches without updating files")
    args = parser.parse_args()
    runtime_sources = {path.name for root in (ROOT / "storm", ROOT / "board")
                       for path in root.rglob("*")
                       if path.suffix in {".py", ".css", ".js"}}
    success = True
    for skill in sorted(path.parent for path in SKILLS.glob("*/SKILL.md")):
        for path in sorted((skill / "scripts").rglob("*")):
            if path.name in runtime_sources and path.relative_to(skill) not in SHARED:
                print(f"Runtime file belongs outside skills: {path.relative_to(ROOT)}")
                success = False
        for relative in SHARED:
            original, destination = SOURCE / relative, skill / relative
            if destination.is_file() and destination.read_bytes() == original.read_bytes():
                continue
            if args.check:
                print(f"Different or missing: {destination.relative_to(SKILLS)}")
                success = False
            else:
                destination.parent.mkdir(parents=True, exist_ok=True)
                copyfile(original, destination)
                print(f"Updated: {destination.relative_to(SKILLS)}")
    return 0 if success else 1


if __name__ == "__main__":
    raise SystemExit(main())
