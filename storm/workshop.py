"""Validate a workshop and generate its local views."""
import argparse
from pathlib import Path
import sys
import tempfile

sys.dont_write_bytecode = True
from documentation import MARK, document
from impact_analysis import compare_report, impact_report
from model_migration import migration_preview, write_migration
from model_validation import need, read_model, validate
from process_audit import audit_model_process

def count_label(items, noun):
    count = len(items)
    return f"{count} {noun}" if count == 1 else f"{count} {noun}s"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("model", type=Path)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--check", action="store_true", help="Validate the model without generating files")
    mode.add_argument("--audit-context", action="store_true", help="Report context mapping review points")
    mode.add_argument("--audit-design", action="store_true", help="Report Design evidence and example review points")
    mode.add_argument("--audit-process", action="store_true", help="Report process gaps without generating files")
    mode.add_argument("--impact", metavar="CARD", help="Trace where a domain definition is used")
    mode.add_argument("--compare", type=Path, metavar="PREVIOUS", help="Review the changes since another model")
    mode.add_argument("--migration-preview", action="store_true", help="Review a model's migration to v2")
    mode.add_argument("--migrate-v2", action="store_true", help="Export a lossless version 2 model")
    mode.add_argument("--no-board", action="store_true", help="Generate model.md without a board renderer")
    parser.add_argument("--previous", type=Path, help="Compare Reviewed evidence with an earlier model in a Design audit")
    parser.add_argument("--scenario", help="Limit the process audit to this scenario")
    parser.add_argument("--output", type=Path, help="New model file to create when migrating")
    args = parser.parse_args()
    if args.scenario and not args.audit_process:
        parser.error("--scenario requires --audit-process")
    if args.previous and not args.audit_design:
        parser.error("--previous requires --audit-design")
    if args.migrate_v2 != bool(args.output):
        parser.error("--migrate-v2 and --output must be used together")
    path = args.model
    try:
        model = read_model(path)
        for warning in validate(model):
            print("Warning:", warning, file=sys.stderr)
        if args.audit_process:
            for heading, findings in audit_model_process(model, args.scenario):
                if heading:
                    print(heading)
                for finding in findings:
                    prefix = "Business review:" if " — review " in finding else "Review:"
                    print(prefix, finding)
                if not findings:
                    print("No structural process warnings.")
        elif args.audit_context:
            from context_mapping import audit_model_context

            findings = audit_model_context(model)
            for finding in findings:
                print("Review:", finding)
            if not findings:
                print("No Context Mapping audit findings.")
        elif args.audit_design:
            from design_audit import audit_model_design

            previous = read_model(args.previous) if args.previous else None
            if previous is not None:
                validate(previous)
            findings = audit_model_design(model, previous)
            for finding in findings:
                print("Review:", finding)
            if not findings:
                print("No Design audit findings.")
        elif args.impact is not None:
            print(impact_report(model, args.impact))
        elif args.compare:
            previous = read_model(args.compare)
            validate(previous)
            print(compare_report(model, previous))
        elif args.migration_preview:
            print(migration_preview(model))
        elif args.migrate_v2:
            need(args.output.resolve() != path.resolve(), "Migration requires a separate output file")
            write_migration(model, args.output)
            print(args.output)
        elif not args.check:
            work = path.parent
            outputs = {work / "model.md": document(model)}
            if not args.no_board:
                renderer = Path(__file__).resolve().parents[1] / "board"
                need((renderer / "board_view.py").is_file(),
                     "Board renderer is unavailable. Use --no-board for Markdown output.")
                sys.path.insert(0, str(renderer))
                from board_view import render

                outputs[work / "board.html"] = render(model) + '\n' + MARK + '\n'
            for target in outputs:
                need(not target.is_symlink() and (not target.exists() or
                     MARK in target.read_text(encoding="utf-8").splitlines()),
                     f"Cannot overwrite {target}. Use a separate directory.")
                need(target.resolve() != path.resolve(), "The model path conflicts with a generated view")
            with tempfile.TemporaryDirectory(dir=work) as temporary:
                for target, content in outputs.items():
                    (Path(temporary) / target.name).write_text(content, encoding="utf-8")
                for target in outputs:
                    (Path(temporary) / target.name).replace(target)
                    print(target)
        counts = [count_label(model["cards"], "card"), count_label(model["links"], "link")]
        if model["version"] == 2:
            for field in ("scenario", "occurrence", "connection", "refinement"):
                counts.append(count_label(model.get(field + "s", ()), field))
        print("OK · " + " · ".join(counts))
    except (OSError, ValueError, RecursionError) as exc:
        parser.exit(1, f"Workshop error: {exc}\n")


if __name__ == "__main__":
    main()
