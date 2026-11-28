"""Command line entry point for the real OptiPilot experiment path."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
import sys

from backend.app.attribution import AttributionError
from backend.app.execution_types import ExecutionError
from backend.app.selection import SelectionInputError, validate_baseline_policy
from backend.app.pipeline import load_baseline, run_experiment
from backend.app.reporting import ReportInputError, load_attribution, load_result, write_report

REPO_ROOT = Path(__file__).resolve().parents[1]


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="optipilot")
    commands = parser.add_subparsers(dest="command", required=True)
    run = commands.add_parser("run", help="compile, execute, analyze and select")
    run.add_argument("--benchmark", required=True)
    run.add_argument("--optimizations", nargs="+", choices=("O0", "O2", "Os"), required=True)
    run.add_argument("--output", type=Path, default=Path("artifacts"))
    run.add_argument("--require-attribution", action="store_true")
    report = commands.add_parser("report", help="render a saved experiment report")
    report.add_argument("--experiment", required=True)
    report.add_argument("--output", required=True)
    report.add_argument("--attribution", action="append", default=[])
    view = commands.add_parser("view", help="build an offline, evidence-checked HTML results UI")
    view.add_argument("--experiment", type=Path, required=True)
    view.add_argument("--output", type=Path, required=True)
    view.add_argument("--attribution", type=Path, action="append", default=None)
    return parser


def _error_code(code: str) -> int:
    if code in {"INVALID_REQUEST", "UNKNOWN_BENCHMARK"}:
        return 2
    if code in {"TOOLCHAIN_UNAVAILABLE", "EXPERIMENT_BUSY", "REQUEST_TIMEOUT",
                "INTERNAL_ERROR", "EXPERIMENT_CANCELLED"}:
        return 5
    return 5


def main(argv: list[str] | None = None) -> int:
    args = _parser().parse_args(argv)
    if args.command == "view":
        from backend.app.reporting.viewer import write_view
        try:
            output = write_view(args.experiment, args.output, attribution_paths=args.attribution)
            print(f"view_path={output}", file=sys.stderr)
            return 0
        except (ReportInputError, ValueError) as error:
            print(json.dumps({"error": {"code": "INVALID_REQUEST", "message": str(error), "details": {}}}, ensure_ascii=False), file=sys.stderr)
            return 2
        except OSError as error:
            print(json.dumps({"error": {"code": "INTERNAL_ERROR", "message": str(error), "details": {}}}, ensure_ascii=False), file=sys.stderr)
            return 5
    if args.command == "report":
        try:
            source = Path(args.experiment).resolve()
            document = load_result(source)
            raw = source.read_bytes()
            attributions = [load_attribution(Path(path), document, raw, workspace=source.parent) for path in args.attribution]
            if Path(args.output).resolve() in {Path(path).resolve() for path in args.attribution}:
                raise ReportInputError("Report output must differ from attribution inputs")
            output = write_report(document, Path(args.output), source_path=source, attributions=attributions)
            print(f"report_path={output}", file=sys.stderr)
            return 0
        except ReportInputError as error:
            print(json.dumps({"error": {"code": "INVALID_REQUEST",
                                         "message": str(error), "details": {}}},
                             ensure_ascii=False), file=sys.stderr)
            return 2
        except OSError as error:
            print(json.dumps({"error": {"code": "INTERNAL_ERROR",
                                         "message": str(error), "details": {}}},
                             ensure_ascii=False), file=sys.stderr)
            return 5
    try:
        baseline = load_baseline(REPO_ROOT)
        validate_baseline_policy(baseline)
        if len(set(args.optimizations)) != len(args.optimizations):
            raise ExecutionError("INVALID_REQUEST", "Duplicate optimization profile")
        result, result_path, code = run_experiment(
            REPO_ROOT, args.output, args.benchmark,
            tuple(args.optimizations), baseline,
            require_attribution=args.require_attribution,
        )
        print(json.dumps(result, ensure_ascii=False, indent=2))
        print(f"result_path={result_path}", file=sys.stderr)
        return code
    except (ExecutionError, SelectionInputError, AttributionError) as error:
        document = {
            "error": {
                "code": getattr(error, "code", "INVALID_REQUEST"),
                "message": str(error),
                "details": getattr(error, "details", {}),
            }
        }
        print(json.dumps(document, ensure_ascii=False), file=sys.stderr)
        return _error_code(document["error"]["code"])
    except KeyboardInterrupt:
        print(json.dumps({"error": {"code": "EXPERIMENT_CANCELLED",
                                     "message": "Experiment cancelled",
                                     "details": {}}}), file=sys.stderr)
        return 5
    except Exception as error:
        print(json.dumps({"error": {"code": "INTERNAL_ERROR",
                                     "message": str(error),
                                     "details": {}}}), file=sys.stderr)
        return 5


if __name__ == "__main__":
    raise SystemExit(main())
