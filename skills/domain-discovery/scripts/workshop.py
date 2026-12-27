"""Run the shared Storm workshop command from the repository or a skill install."""

import os
from pathlib import Path
import runpy
import sys


def main():
    directory = Path(__file__).resolve().parents[2]
    override = os.environ.get("STORM_HOME")
    if override:
        roots = [Path(override).expanduser().resolve()]
    else:
        roots = [directory / ".storm-runtime"]
        if directory.name == "skills":
            roots.append(directory.parent)

    for root in roots:
        entry = root / "storm" / "workshop.py"
        if entry.is_file():
            sys.path.insert(0, str(entry.parent))
            runpy.run_path(str(entry), run_name="__main__")
            return
    sys.exit("Storm runtime not found. Use tools/install_skills.py or set STORM_HOME to a Storm checkout.")


if __name__ == "__main__":
    main()
