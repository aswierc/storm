"""Install selected Storm skills with a shared local runtime."""

import argparse
from hashlib import sha256
import json
from pathlib import Path
import re
import tempfile


ROOT = Path(__file__).resolve().parents[1]
SKILLS = ROOT / "skills"
RUNTIME = Path(".storm-runtime")
MANIFEST = RUNTIME / "installed.json"
SKILL_FILES = ("SKILL.md", "agents/openai.yaml", "references/workshop.md", "scripts/workshop.py")


def _digest(content):
    return sha256(content).hexdigest()


def _runtime_files(with_board):
    paths = sorted((ROOT / "storm").glob("*.py"))
    if with_board:
        paths.extend(sorted((ROOT / "board").glob("*.py")))
        paths.extend(sorted(path for path in (ROOT / "board/assets").iterdir()
                            if path.suffix in {".css", ".js"}))
    return {RUNTIME / path.relative_to(ROOT): path.read_bytes() for path in paths if path.is_file()}


def _skill_files(skills, prefix):
    files = {}
    for skill in skills:
        name = prefix + skill
        for relative in SKILL_FILES:
            content = (SKILLS / skill / relative).read_bytes()
            if relative == "SKILL.md" and prefix:
                content = content.replace(f"name: {skill}\n".encode(), f"name: {name}\n".encode(), 1)
            elif relative == "agents/openai.yaml" and prefix:
                content = content.replace(f"${skill}".encode(), f"${name}".encode())
            files[Path(name) / relative] = content
    return files


def _safe_path(destination, relative):
    path = destination
    for part in relative.parts:
        if path.exists() and not path.is_dir():
            raise ValueError(f"Installation directory is occupied by a file: {path}")
        path = path / part
        if path.is_symlink():
            raise ValueError(f"Cannot install through a symbolic link: {path}")
    if path.exists() and not path.is_file():
        raise ValueError(f"Installation file is occupied: {path}")
    return path


def _replace(path, content):
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=path.parent) as staging:
        fresh = Path(staging) / path.name
        fresh.write_bytes(content)
        fresh.replace(path)


def install(destination, skills, prefix="", with_board=True):
    """Update pristine managed files and leave other local files in place."""
    if prefix and not re.fullmatch(r"[a-zA-Z0-9][a-zA-Z0-9_-]*", prefix):
        raise ValueError("Skill prefix must start with a letter or number and contain only letters, numbers, - or _")
    available = {path.parent.name for path in SKILLS.glob("*/SKILL.md")}
    selected = sorted(set(skills) if skills else available)
    if set(selected) - available:
        raise ValueError("Unknown skill: " + ", ".join(sorted(set(selected) - available)))

    destination = destination.resolve()
    files = {**_runtime_files(with_board), **_skill_files(selected, prefix)}
    manifest_path = _safe_path(destination, MANIFEST)
    if manifest_path.exists():
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        if (not isinstance(manifest, dict) or manifest.get("version") != 1
                or not isinstance(manifest.get("files"), dict)):
            raise ValueError(f"Unrecognized Storm installation manifest: {manifest_path}")
        managed = manifest["files"]
    else:
        managed = {}

    changes = []
    for relative, content in files.items():
        path = _safe_path(destination, relative)
        if path.exists():
            existing = path.read_bytes()
            if existing == content:
                continue
            if managed.get(relative.as_posix()) != _digest(existing):
                raise ValueError(f"Local file has changes or is unmanaged: {path}. Back it up or choose a new destination.")
        changes.append((path, content))

    for path, content in changes:
        _replace(path, content)
    managed.update({relative.as_posix(): _digest(content) for relative, content in files.items()})
    _replace(manifest_path, (json.dumps({"version": 1, "files": managed}, indent=2, sort_keys=True) + "\n").encode())
    return selected


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("skills", nargs="*", metavar="SKILL", help="Skill names. Omit to install all five.")
    parser.add_argument("--dest", required=True, type=Path, help="Agent skills directory")
    parser.add_argument("--prefix", default="", help="Optional prefix for installed skill names")
    parser.add_argument("--no-board", action="store_true", help="Skip the HTML renderer when installing")
    args = parser.parse_args()
    try:
        selected = install(args.dest, args.skills, args.prefix, with_board=not args.no_board)
    except (OSError, ValueError) as error:
        parser.exit(1, f"Storm install: {error}\n")
    for skill in selected:
        print(args.dest / (args.prefix + skill))


if __name__ == "__main__":
    main()
