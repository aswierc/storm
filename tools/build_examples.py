"""Build or check the offline boards in the public example gallery."""

import argparse
from pathlib import Path
import subprocess
import sys
import tempfile


ROOT = Path(__file__).resolve().parents[1]
EXAMPLES = ROOT / "examples"
WORKSHOP = ROOT / "storm" / "workshop.py"
PUBLIC_EXAMPLES = (
    "cart-coupon",
    "gift-box",
    "order-fulfillment",
    "order-pickup",
    "podcast-release",
    "shopping-cart",
    "theater-seats",
)


def build_examples(check):
    if EXAMPLES.is_symlink() or not EXAMPLES.is_dir():
        raise ValueError(f"Expected a local examples directory at {EXAMPLES}")
    changes = []
    with tempfile.TemporaryDirectory(dir=None if check else EXAMPLES) as temporary:
        for slug in PUBLIC_EXAMPLES:
            source = EXAMPLES / f"{slug}.json"
            target = EXAMPLES / f"{slug}.html"
            if source.is_symlink() or not source.is_file():
                raise ValueError(f"Expected a local public fixture at {source}")
            if target.is_symlink() or (target.exists() and not target.is_file()):
                raise ValueError(f"Cannot replace {target}")

            work = Path(temporary) / slug
            work.mkdir()
            model = work / "model.json"
            model.write_bytes(source.read_bytes())
            result = subprocess.run(
                [sys.executable, "-B", str(WORKSHOP), str(model)],
                stdout=subprocess.DEVNULL,
            )
            if result.returncode:
                raise ValueError(f"Workshop generation failed for {source.name}")
            generated = work / "board.html"
            rendered = generated.read_bytes()
            current = target.read_bytes() if target.exists() else None
            if current == rendered:
                continue
            # The workshop CLI places its generated-file marker on the last line.
            if current is not None and not check:
                marker = rendered.splitlines()[-1]
                if not current.startswith(b"<!doctype html>") or not current.rstrip().endswith(marker):
                    raise ValueError(f"Cannot replace an unrelated file at {target}")
            changes.append((generated, target))

        for generated, target in changes:
            if check:
                print(f"Missing or outdated: {target.relative_to(ROOT)}", file=sys.stderr)
            else:
                generated.replace(target)
                print(target.relative_to(ROOT))
    return 1 if check and changes else 0


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true", help="Compare the existing boards without updating them")
    args = parser.parse_args()
    try:
        return build_examples(args.check)
    except (OSError, ValueError) as error:
        parser.exit(1, f"Storm examples: {error}\n")


if __name__ == "__main__":
    sys.exit(main())
