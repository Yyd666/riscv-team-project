"""Audit an EVAL-02 external batch and generate its separate evidence report.

This script is deliberately separate from the 12-program M2 verifier: the
external registry has its own fixed manifest, three programs, six comparisons
and a mandatory human-review boundary that machine checks cannot close.
"""
from __future__ import annotations

import argparse
from collections import Counter
from copy import deepcopy
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from backend.app.execution.engine import atomic_json
from backend.app.reporting.viewer import ASSETS, write_view
from scripts.check_external_bundle import verify_bundle
from scripts.evaluate_attribution import evaluate
from scripts.evidence_hashes import sha256_file as sha
from scripts.external_registry import EXTERNAL_CORPUS, load_external_registry


def require(condition: bool, message: str) -> None:
    if not condition:
        raise ValueError(message)


def check_summary(summary: dict) -> dict:
    expected = {
        "program_count": 3, "attempted_variants": 9, "passed_variants": 9,
        "executed_cases": 27, "failed_cases": 0, "comparison_count": 6,
        "independent_byte_error_denominator": 6, "byte_error_exact_rate": 1.0,
        "claimed_verified_rules": 12, "independently_correct_verified_rules": 12,
    }
    metrics = summary["metrics"]
    for key, value in expected.items():
        require(metrics.get(key) == value,
                f"Unexpected {key}: observed={metrics.get(key)!r}, expected={value!r}")
    require(metrics.get("status_counts") == {"complete": 6}, "A comparison is not complete")
    require(metrics.get("rejection_rate") == 0.0, "External comparison was rejected")
    require(summary.get("automated_checks_passed") is True, "Independent GNU checks failed")
    require(summary.get("corpus_issues") == [], "External corpus has unresolved issues")
    require(summary.get("formal_ineligible_programs") == [], "External batch is not eligible")
    require(summary.get("missing_programs") == [], "Missing external program")
    require(summary.get("acceptance_ready") is False, "Unexpected acceptance claim")
    require(summary.get("independent_human_review") == "not_assessed",
            "External human review must remain unassessed")
    complete_rules = 0
    for row in summary["comparisons"]:
        require(row["status"] == "complete", f"{row['program_id']}/{row['candidate_profile']} not complete")
        require(row["byte_error"] == 0, f"{row['program_id']}/{row['candidate_profile']} byte error")
        for rule in ("R001", "R002"):
            if row.get(rule.lower() + "_status") == "verified":
                require(rule in row["independently_correct_rules"],
                        f"{row['program_id']}/{row['candidate_profile']} {rule} not independently correct")
                complete_rules += 1
    require(complete_rules >= 1, "No independently verified R001/R002 comparison")
    for row in summary["programs"]:
        require(row["regret_bytes"] == 0, f"{row['program_id']} recommendation is not the minimum")
        require(row["selected_profile"] == row["exhaustive_profile"],
                f"{row['program_id']} does not match the exhaustive minimum")
    return expected


def render_report(corpus: dict, summary: dict, record: dict) -> str:
    lines = [
        "# EVAL-02 外部来源补充验证",
        "",
        "## 范围与结论边界",
        "",
        "本报告只覆盖登记在 `evaluation/external/corpus.json` 的 3 个外部程序。"
        "它不替换现有 12 程序冻结清单，不重新标注历史批次，也不构成外部金标准验收。"
        "双人人工复核尚未完成，当前结论只能标记为“外部来源机器补充验证通过”。"
        "QEMU 宿主耗时仅作诊断；不宣称目标处理器性能、普遍优化收益或自研编译算法收益。",
        "",
        f"- 批次：`{record['batch_id']}`",
        f"- 实现提交：`{record['implementation_commit']}`",
        f"- 生成时间：{record['created_at']}",
        f"- `acceptance_ready`：`false`；`human_identity_verified`：`false`；"
        "`official_upload_verified`：`false`",
        "",
        "## 外部来源与适配",
        "",
        "| 程序 | 家族 | 上游项目 | 固定提交 | 上游文件 | 许可 | 适配差异 |",
        "| --- | --- | --- | --- | --- | --- | --- |",
    ]
    for entry in corpus["entries"]:
        upstream = entry["upstream"]
        lines.append(
            f"| `{entry['program_id']}` | {entry['family']} | [{upstream['project']}]({upstream['url']}) | "
            f"`{upstream['commit'][:12]}` | `{upstream['path']}` | {entry['license']} | "
            f"[diff](../{upstream['adaptation_file']}) |"
        )
    lines += [
        "",
        "适配只包含：把上游计算函数重命名为 `kernel`（`noinline`），补一个注册的 stdin/stdout `main`；"
        "上游原件、许可证和 unified diff 均单独保存并被清单哈希。三个程序都是单文件编译，"
        "被分析的 `kernel` 就是上游计算函数本身，不是只调用上游函数的包装器。",
        "",
        "家族重叠说明：`base58` 是编码家族，原 12 程序中没有同族；`crc32` 与 `xor_checksum` 同属校验/异或类，"
        "`siphash` 与 `rolling_hash` 同属哈希类。外部来源不自动等于家族隔离，本报告不把 3 个外部程序当作 3 个全新家族样本。",
        "",
        "## 用例与独立 oracle",
        "",
        "| 程序 | 用例数 | 方法 |",
        "| --- | --- | --- |",
    ]
    for entry in corpus["entries"]:
        lines.append(f"| `{entry['program_id']}` | {len(entry['cases'])} | {entry['oracle']['method']} |")
    lines += [
        "",
        "每个程序登记 3 组输入（normal / boundary / special），共 9 组、27 次用例执行（3 配置 × 9 用例）。"
        "预期输出由独立 Python 参考实现重新计算；`seal_external_corpus.py --check` 会在每次冻结检查中比对 oracle 与 `.out`，"
        "不把 C 程序输出或 O0 输出当作唯一正确答案。",
        "",
        "## 实验结果",
        "",
        "| 程序 | 固定 O2 (.text B) | 固定 Os (.text B) | 三档穷举最小 | 选择 | regret (B) |",
        "| --- | --- | --- | --- | --- | --- |",
    ]
    for row in summary["programs"]:
        lines.append(
            f"| `{row['program_id']}` | {row['fixed_O2_bytes']} | {row['fixed_Os_bytes']} | "
            f"{row['exhaustive_profile']} ({row['exhaustive_text_bytes']}) | {row['selected_profile']} | {row['regret_bytes']} |"
        )
    lines += [
        "",
        "### kernel 诊断",
        "",
        "| 程序 | O2 kernel B / 指令 | Os kernel B / 指令 | 选择档 kernel B / 指令 |",
        "| --- | --- | --- | --- |",
    ]
    for row in summary["programs"]:
        metrics = record["kernel_metrics"][row["program_id"]]
        def cell(profile):
            item = metrics[profile]
            return f"{item['kernel_code_bytes']} / {item['kernel_static_instruction_count']}"
        lines.append(
            f"| `{row['program_id']}` | {cell('O2')} | {cell('Os')} | "
            f"{cell(row['selected_profile'])} |"
        )
    metrics = summary["metrics"]
    lines += [
        "",
        f"- 程序数：{metrics['program_count']}；配置数：{metrics['attempted_variants']}；"
        f"用例执行：{metrics['executed_cases']}；比较数：{metrics['comparison_count']}。",
        f"- 通过配置：{metrics['passed_variants']}/{metrics['attempted_variants']}；"
        f"失败用例：{metrics['failed_cases']}；超时：{metrics['timeout_cases']}。",
        f"- 比较状态：{json.dumps(metrics['status_counts'], ensure_ascii=False)}；"
        f"字节精确率：{metrics['byte_error_exact_rate']}；"
        f"规则正确数：{metrics['independently_correct_verified_rules']}/{metrics['claimed_verified_rules']}。",
        "",
        "## R001/R002 与独立 GNU 核对",
        "",
        "| 程序 | 比较 | 状态 | byte error | R001 | R002 | 独立正确规则 |",
        "| --- | --- | --- | --- | --- | --- | --- |",
    ]
    for row in summary["comparisons"]:
        lines.append(
            f"| `{row['program_id']}` | O2→{row['candidate_profile']} | {row['status']} | "
            f"{row['byte_error']} | {row['r001_status']} | {row['r002_status']} | "
            f"{', '.join(row['independently_correct_rules']) or '—'} |"
        )
    lines += [
        "",
        "所有 6 个比较都是 complete，R001/R002 均通过独立 GNU ELF 字节核对；至少一个外部程序（实际为全部）有完整 R001/R002。"
        "`verified` 只在独立字节差额为零时计数，缺失分母不补 0。",
        "",
        "## 证据与复现",
        "",
        f"- 原始批次：`{record['batch_path']}`",
        f"- 归档清单：`bundle-sha256.json`（{record['bundle_files']} 个文件）",
        f"- UI：`ui/` 下 {record['ui_pages']} 份离线页面",
        f"- 校验记录：`external-verification.json`",
        "",
        "```sh",
        "python -B scripts/seal_external_corpus.py --check",
        "python -B scripts/build_external_cases.py --check",
        "python -B scripts/run_evaluation_corpus.py --mode external \\",
        "  --corpus evaluation/external/corpus.json --output artifacts/external-evaluation",
        "python -B scripts/verify_external_evaluation.py --output artifacts/external-evaluation",
        "```",
        "",
        "## 人工复核状态",
        "",
        "- yyd 的原始 ELF 复核记录：待提交。",
        "- sjs 在不读取 yyd 标注内容前提下独立复核，再对照并记录分歧与裁决：待完成。",
        "- 在双人复核完成前，只能标记为“外部来源机器补充验证通过”，不能写成外部金标准验收完成；"
        "`acceptance_ready=false`、`human_identity_verified=false`、`official_upload_verified=false` 保留。",
        "",
    ]
    return "\n".join(lines)


def audit(output: Path) -> dict:
    require(sys.platform == "linux", "External evidence generation requires Linux/WSL2")
    output = output.resolve(strict=True)
    corpus, raw, programs, licenses = load_external_registry(ROOT, EXTERNAL_CORPUS)
    paths = list(output.glob("evaluation-*/batch.json"))
    require(len(paths) == 1, "Expected exactly one external batch")
    batch_path = paths[0]
    destinations = ["external-summary.json", "external-report.md", "external-verification.json",
                    "ui", "bundle-sha256.json"]
    require(not any((output / name).exists() for name in destinations),
            "External audit outputs already exist; choose a fresh run directory")
    batch_sha = sha(batch_path)
    batch = json.loads(batch_path.read_bytes())
    require(batch.get("mode") == "external" and batch.get("external") is True,
            "Batch is not an external mode run")
    require(batch.get("completed") is True and batch.get("all_passed") is True
            and batch.get("is_mock") is False and batch.get("exit_code") == 0,
            "External batch did not complete successfully")
    require(batch.get("corpus_status") == "frozen" and batch.get("acceptance_ready") is False,
            "External batch status is invalid")
    require(batch.get("corpus_sha256") == sha(batch_path.parent / "corpus.json")
            and (batch_path.parent / "corpus.json").read_bytes() == raw,
            "Batch corpus is not the sealed external manifest")

    manifest = batch.get("artifact_sha256")
    require(isinstance(manifest, dict) and manifest, "Batch artifact manifest is missing")
    for relative, digest in manifest.items():
        pointer = batch_path.parent / relative
        require(pointer.is_file() and sha(pointer) == digest,
                f"Batch artifact hash mismatch: {relative}")
    implementation = json.loads((batch_path.parent / "implementation.json").read_bytes())
    require(implementation.get("modified_files") == [], "External implementation has uncommitted edits")
    require(len(implementation.get("git_commit", "")) == 40, "External implementation commit is invalid")

    evidence_manifest = json.loads(
        (batch_path.parent / "registry-repository/external/MANIFEST.json").read_bytes())
    require(evidence_manifest.get("programs", {}).keys() == {entry["program_id"] for entry in corpus["entries"]},
            "External evidence manifest does not cover the three programs")
    by_entry = {entry["program_id"]: entry for entry in corpus["entries"]}
    for program, copied in evidence_manifest["programs"].items():
        entry = by_entry[program]
        for kind, expected in (
            ("upstream", entry["upstream"]["file_sha256"]),
            ("adaptation", entry["upstream"]["adaptation_sha256"]),
            ("oracle", entry["oracle"]["sha256"]),
            ("license", entry["upstream"]["license_sha256"]),
            ("compiled_source", entry["source_sha256"]),
        ):
            require(kind in copied, f"{program}: external evidence kind missing: {kind}")
            path = (batch_path.parent / "registry-repository" / copied[kind]["path"]).resolve(strict=True)
            require(path.is_relative_to(batch_path.parent / "registry-repository"),
                    f"{program}/{kind}: external evidence path escapes")
            require(sha(path) == expected == copied[kind]["sha256"],
                    f"{program}/{kind}: external evidence hash mismatch")

    rows = batch.get("programs")
    require(isinstance(rows, list) and len(rows) == 3, "External batch must contain three programs")
    expected_ids = [entry["program_id"] for entry in corpus["entries"]]
    require(sorted(row["program_id"] for row in rows) == sorted(expected_ids),
            "External batch program IDs differ from the registry")
    by_id = {row["program_id"]: row for row in rows}
    kernel_metrics = {}
    for program in programs:
        row = by_id[program.program_id]
        require(row.get("status") == "passed" and row.get("exit_code") == 0,
                f"{program.program_id}: external program did not pass")
        result_path = Path(row["result_path"]).resolve(strict=True)
        require(result_path.is_relative_to(batch_path.parent) and result_path.name == "result.json",
                f"{program.program_id}: result path escapes the batch")
        result = json.loads(result_path.read_bytes())
        require(result.get("is_mock") is False, f"{program.program_id}: mock result")
        require(result.get("source_sha256") == hashlib.sha256(program.source).hexdigest(),
                f"{program.program_id}: source hash differs from the sealed registry")
        require(result.get("inputs") == program.input_hashes(),
                f"{program.program_id}: input hashes differ from the external registry")
        variants = {variant["optimization"]: variant for variant in result["variants"]}
        require(set(variants) == {"O0", "O2", "Os"}, f"{program.program_id}: profile set")
        kernel_metrics[program.program_id] = {}
        for profile, variant in variants.items():
            require(variant["status"] == "passed", f"{program.program_id}/{profile}: not passed")
            require(len(variant["runs"]) == 3, f"{program.program_id}/{profile}: case count")
            metrics = variant["metrics"]
            kernel_metrics[program.program_id][profile] = {
                "text_section_bytes": metrics["text_section_bytes"],
                "kernel_code_bytes": metrics["kernel_code_bytes"],
                "kernel_static_instruction_count": metrics["kernel_static_instruction_count"],
                "kernel_compressed_instruction_count": metrics["kernel_compressed_instruction_count"],
            }

    summary = evaluate(EXTERNAL_CORPUS, batch_path.parent / "experiments", external=True)
    expected = check_summary(summary)
    # Keep the published summary portable: result paths are relative to the
    # evidence root, not host-specific absolute paths.
    portable_summary = deepcopy(summary)
    for row in portable_summary["comparisons"]:
        if "result_path" in row:
            candidate = Path(row["result_path"]).resolve()
            row["result_path"] = (candidate.relative_to(output).as_posix()
                                  if candidate.is_relative_to(output) else candidate.name)
    summary = portable_summary
    ui = {}
    for program in programs:
        result_path = Path(by_id[program.program_id]["result_path"]).resolve(strict=True)
        page = write_view(result_path, output / "ui" / f"{program.program_id}.html")
        ui[program.program_id] = {"path": page.relative_to(output).as_posix(), "sha256": sha(page)}
    require(len(ui) == 3, "External UI must cover all three programs")
    assets = {path.relative_to(ROOT).as_posix(): sha(path)
              for path in sorted(ASSETS.rglob("*")) if path.is_file()}
    for relative, digest in assets.items():
        require(sha(batch_path.parent / "implementation" / relative) == digest,
                "External UI assets differ from the frozen implementation")
    require(assets, "External UI asset binding is missing")

    record = {
        "schema_version": "0.1.0", "is_mock": False,
        "created_at": datetime.now(timezone.utc).isoformat().replace("+00:00", "Z"),
        "batch_id": batch["batch_id"], "batch_sha256": batch_sha,
        "batch_path": str(batch_path.parent.relative_to(output)),
        "corpus_sha256": sha(EXTERNAL_CORPUS),
        "implementation_commit": implementation["git_commit"],
        "github_repository": os.environ.get("GITHUB_REPOSITORY"),
        "github_run_id": os.environ.get("GITHUB_RUN_ID"),
        "event_sha": os.environ.get("GITHUB_SHA"),
        "metrics": summary["metrics"], "expected_metrics": expected,
        "programs": summary["programs"], "comparisons": summary["comparisons"],
        "kernel_metrics": kernel_metrics,
        "ui": ui, "ui_source_sha256": assets,
        "bundle_files": 0, "ui_pages": len(ui),
        "automated_checks_passed": True,
        "external_human_review": "not_assessed",
        "human_identity_verified": False, "official_upload_verified": False,
        "acceptance_ready": False,
        "scope": "Registered EVAL-02 external programs only; machine checks and independent GNU byte reads do not replace two-member human review, external gold-standard acceptance or target-performance claims.",
    }
    atomic_json(output / "external-summary.json", summary)
    # The report and verification records are about to be added; the bundle
    # inventory excludes only bundle-sha256.json itself.
    record["bundle_files"] = sum(1 for path in output.rglob("*") if path.is_file()) + 2
    (output / "external-report.md").write_text(render_report(corpus, summary, record), encoding="utf-8")
    atomic_json(output / "external-verification.json", record)
    inventory = {path.relative_to(output).as_posix(): sha(path) for path in sorted(output.rglob("*"))
                 if path.is_file() and path.name != "bundle-sha256.json"}
    record["bundle_files"] = len(inventory)
    atomic_json(output / "external-verification.json", record)
    inventory = {path.relative_to(output).as_posix(): sha(path) for path in sorted(output.rglob("*"))
                 if path.is_file() and path.name != "bundle-sha256.json"}
    atomic_json(output / "bundle-sha256.json", inventory)
    verified = verify_bundle(output)
    require(verified == record["bundle_files"], "Bundle count differs from the verification record")
    return record


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    try:
        result = audit(args.output)
    except Exception as error:
        print(f"FAIL: {error}", file=sys.stderr)
        return 1
    print(json.dumps({key: value for key, value in result.items()
                      if key not in ("programs", "comparisons", "ui")}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
