from __future__ import annotations

import os
import re
import shutil
import subprocess
import sys
import zipfile
from pathlib import Path

from app.schemas.agent import (
    CodeWorkspaceResponse,
    CodeWorkspaceTestResult,
    ExecutionLogEntry,
    ProjectDetailResponse,
)
from app.services.agent_builder import generate_agent_deliverable

_GENERATED_ROOT = Path(os.getenv("RD_AGENT_GENERATED_PROJECTS_DIR", "generated_projects"))


def set_generated_projects_dir(path: str | Path) -> None:
    global _GENERATED_ROOT
    _GENERATED_ROOT = Path(path)


def get_generated_projects_dir() -> Path:
    return _GENERATED_ROOT


def generate_code_workspace(
    project: ProjectDetailResponse,
    run_tests: bool = False,
) -> CodeWorkspaceResponse:
    deliverable = generate_agent_deliverable(project)
    project_dir = _project_dir(project.project_id)
    execution_logs: list[ExecutionLogEntry] = []

    _append_log(
        execution_logs,
        "Project Manager",
        "确认交付目标",
        f"Confirmed {deliverable.agent_name}; detected scenario is {deliverable.scenario}.",
    )

    if project_dir.exists():
        shutil.rmtree(project_dir)
    project_dir.mkdir(parents=True, exist_ok=True)
    (project_dir / "tests").mkdir(exist_ok=True)

    test_filename = f"tests/test_{Path(deliverable.prototype_filename).stem}.py"
    files = {
        deliverable.prototype_filename: deliverable.prototype_code,
        "requirements.txt": _requirements_text(),
        "README.md": _readme_text(
            project,
            deliverable.agent_name,
            deliverable.agent_goal,
            deliverable.prototype_filename,
            deliverable.scenario,
        ),
        test_filename: _test_file_text(
            Path(deliverable.prototype_filename).stem,
            deliverable.scenario,
        ),
    }

    for relative_path, content in files.items():
        target = project_dir / relative_path
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(content, encoding="utf-8")
        _append_file_log(execution_logs, relative_path)

    if run_tests:
        test_result = _run_tests(project_dir)
        _append_log(
            execution_logs,
            "QA Agent",
            "运行测试",
            (
                "测试通过，生成的 Agent 原型可以运行。"
                if test_result.ok
                else "测试失败，请查看 stdout/stderr 后修复原型。"
            ),
            status="done" if test_result.ok else "failed",
        )
    else:
        test_result = None
        _append_log(
            execution_logs,
            "QA Agent",
            "运行测试",
            "未勾选运行测试，已跳过自动验证。",
            status="skipped",
        )

    _append_log(
        execution_logs,
        "Project Manager",
        "总结交付结果",
        _summary_message(project_dir, files, test_result),
        status="done" if test_result is None or test_result.ok else "failed",
    )

    return CodeWorkspaceResponse(
        project_id=project.project_id,
        output_dir=str(project_dir),
        files=list(files),
        download_url=f"/api/v1/projects/{project.project_id}/workspace/download",
        test_result=test_result,
        execution_logs=execution_logs,
    )


def build_workspace_zip(project_id: str) -> Path:
    project_dir = _project_dir(project_id)
    if not project_dir.exists():
        raise WorkspaceNotFoundError(project_id)

    zip_path = _zip_path(project_id)
    zip_path.parent.mkdir(parents=True, exist_ok=True)
    if zip_path.exists():
        zip_path.unlink()

    with zipfile.ZipFile(zip_path, "w", compression=zipfile.ZIP_DEFLATED) as archive:
        for file_path in sorted(project_dir.rglob("*")):
            if file_path.is_file() and _should_package(file_path):
                archive.write(file_path, file_path.relative_to(project_dir))
    return zip_path


class WorkspaceNotFoundError(FileNotFoundError):
    pass


def _append_file_log(
    execution_logs: list[ExecutionLogEntry],
    relative_path: str,
) -> None:
    if relative_path.endswith(".py") and not relative_path.startswith("tests/"):
        _append_log(
            execution_logs,
            "Backend Agent",
            "生成原型代码文件",
            f"已写入 {relative_path}。",
        )
    elif relative_path == "requirements.txt":
        _append_log(
            execution_logs,
            "Backend Agent",
            "生成 requirements.txt",
            "已写入 Python 原型运行依赖说明。",
        )
    elif relative_path == "README.md":
        _append_log(
            execution_logs,
            "Tech Writer",
            "生成 README.md",
            "已写入运行方式、文件清单和原型说明。",
        )
    elif relative_path.startswith("tests/"):
        _append_log(
            execution_logs,
            "QA Agent",
            "生成测试文件",
            f"已写入 {relative_path}。",
        )


def _append_log(
    execution_logs: list[ExecutionLogEntry],
    role: str,
    action: str,
    message: str,
    status: str = "done",
) -> None:
    execution_logs.append(
        ExecutionLogEntry(
            role=role,
            action=action,
            message=message,
            status=status,  # type: ignore[arg-type]
        )
    )


def _summary_message(
    project_dir: Path,
    files: dict[str, str],
    test_result: CodeWorkspaceTestResult | None,
) -> str:
    if test_result is None:
        return f"已生成 {len(files)} 个文件到 {project_dir}，测试未运行。"
    if test_result.ok:
        return f"已生成 {len(files)} 个文件到 {project_dir}，测试通过。"
    return f"已生成 {len(files)} 个文件到 {project_dir}，测试失败，相关开发任务已标记为 blocked。"


def _project_dir(project_id: str) -> Path:
    safe_project_id = _safe_project_id(project_id)
    root = _GENERATED_ROOT.resolve()
    target = (root / safe_project_id).resolve()
    if root != target and root not in target.parents:
        raise ValueError("Generated project path escaped the workspace root.")
    return target


def _zip_path(project_id: str) -> Path:
    safe_project_id = _safe_project_id(project_id)
    root = _GENERATED_ROOT.resolve()
    target = (root / f"{safe_project_id}.zip").resolve()
    if root != target.parent:
        raise ValueError("Generated zip path escaped the workspace root.")
    return target


def _safe_project_id(project_id: str) -> str:
    if not re.fullmatch(r"[A-Za-z0-9_-]+", project_id):
        raise ValueError("Invalid project id for generated workspace.")
    return project_id


def _should_package(file_path: Path) -> bool:
    if "__pycache__" in file_path.parts:
        return False
    if file_path.suffix in {".pyc", ".pyo"}:
        return False
    return True


def _run_tests(project_dir: Path) -> CodeWorkspaceTestResult:
    command = [sys.executable, "-m", "unittest", "discover", "-s", "tests"]
    try:
        completed = subprocess.run(
            command,
            cwd=project_dir,
            capture_output=True,
            text=True,
            timeout=20,
            check=False,
        )
        return CodeWorkspaceTestResult(
            ok=completed.returncode == 0,
            command=[Path(sys.executable).name, "-m", "unittest", "discover", "-s", "tests"],
            exit_code=completed.returncode,
            stdout=completed.stdout,
            stderr=completed.stderr,
        )
    except subprocess.TimeoutExpired as exc:
        return CodeWorkspaceTestResult(
            ok=False,
            command=[Path(sys.executable).name, "-m", "unittest", "discover", "-s", "tests"],
            exit_code=124,
            stdout=exc.stdout or "",
            stderr=exc.stderr or "Test run timed out.",
        )


def _requirements_text() -> str:
    return """# Runtime dependencies
rich>=13.0.0

# Optional for larger tabular-data demos:
pandas>=2.0.0

# Optional if you prefer running tests with pytest instead of unittest:
pytest>=8.0.0
"""


def _readme_text(
    project: ProjectDetailResponse,
    agent_name: str,
    agent_goal: str,
    prototype_filename: str,
    scenario: str,
) -> str:
    return f"""# {agent_name}

Generated from RD Agent Team project `{project.project_id}`.

Detected scenario: `{scenario}`

## Goal

{agent_goal}

## Files

- `{prototype_filename}`: single-file Agent prototype.
- `tests/test_{Path(prototype_filename).stem}.py`: generated regression tests.
- `requirements.txt`: local demo dependencies including Rich console output.

## Install

```bash
python -m pip install -r requirements.txt
```

## Run The Prototype

```bash
python {prototype_filename}
```

The prototype includes built-in `sample_data`, runs the analysis automatically,
prints a Rich console summary, then emits JSON between `JSON_RESULT_START` and
`JSON_RESULT_END`.

## Example Output

```text
RD Agent Team Demo
Summary: Analyzed sample data and generated recommendations.
Key Metrics: channel_metrics
Risk highlight: 1 attention item(s) need review.
JSON_RESULT_START
{{
  "summary": "...",
  "recommended_actions": []
}}
JSON_RESULT_END
```

## Run Tests

```bash
python -m unittest discover -s tests
```

## Prototype Scope

This workspace is a local demo scaffold. It can be extended with real data
loading, configurable thresholds, API endpoints, and UI integration.
"""


def _test_file_text(module_name: str, scenario: str) -> str:
    sample_data = _sample_data_for_scenario(scenario)
    required_sections = _required_sections_for_scenario(scenario)
    return f'''import importlib
import unittest

agent_module = importlib.import_module("{module_name}")

SAMPLE_DATA = {sample_data!r}
REQUIRED_SECTIONS = {required_sections!r}


class GeneratedAgentTest(unittest.TestCase):
    def test_generate_report_returns_required_sections(self):
        report = agent_module.generate_report(SAMPLE_DATA)

        self.assertIsInstance(report, dict)
        self.assertIn("summary", report)
        for section in REQUIRED_SECTIONS:
            self.assertIn(section, report)

    def test_report_contains_actions(self):
        report = agent_module.generate_report(SAMPLE_DATA)
        action_sections = [
            report.get("recommended_actions"),
            report.get("recommendation_actions"),
        ]

        self.assertTrue(any(action_sections))


if __name__ == "__main__":
    unittest.main()
'''


def _sample_data_for_scenario(scenario: str) -> dict[str, object]:
    if scenario == "risk_control":
        return {
            "portfolio_name": "Loan risk review",
            "risk_threshold": 0.55,
            "cases": [
                {"customer_id": "C001", "credit_score": 760, "overdue_days": 0, "transaction_amount": 12000, "device_risk": 0.1},
                {"customer_id": "C002", "credit_score": 520, "overdue_days": 45, "transaction_amount": 88000, "device_risk": 0.8},
            ],
        }
    if scenario == "customer_ops":
        return {
            "segment_name": "VIP retention",
            "customers": [
                {"customer_id": "U001", "balance": 180000, "active_days": 26, "product_count": 4, "complaints": 0},
                {"customer_id": "U002", "balance": 220000, "active_days": 3, "product_count": 1, "complaints": 2},
            ],
        }
    if scenario == "bank_general":
        return {
            "analysis_name": "Branch performance review",
            "items": [
                {"name": "Branch A", "value": 72, "target": 90, "owner": "Alice", "risk_level": "high"},
                {"name": "Branch B", "value": 96, "target": 88, "owner": "Bob", "risk_level": "normal"},
            ],
        }
    if scenario == "ecommerce":
        return {
            "analysis_name": "Spring recommendation review",
            "min_conversion_rate": 0.04,
            "low_stock_threshold": 20,
            "products": [
                {"product_id": "P001", "name": "Wireless Headphones", "category": "Electronics", "views": 12000, "orders": 240, "revenue": 48000, "stock": 180},
                {"product_id": "P002", "name": "Coffee Beans", "category": "Grocery", "views": 5000, "orders": 420, "revenue": 21000, "stock": 16},
            ],
        }
    if scenario == "generic":
        return {
            "analysis_name": "Operations review",
            "records": [
                {"name": "Process A", "value": 72, "target": 90, "owner": "Alice", "risk_level": "high"},
                {"name": "Process B", "value": 96, "target": 88, "owner": "Bob", "risk_level": "normal"},
            ],
        }
    return {
        "campaign_name": "Credit card benefits campaign",
        "thresholds": {"min_cvr": 0.03, "max_cpa": 120, "min_roi": 0.2},
        "channels": [
            {"name": "Mobile App", "impressions": 50000, "clicks": 4200, "conversions": 260, "cost": 18000, "revenue": 42000},
            {"name": "SMS", "impressions": 80000, "clicks": 900, "conversions": 35, "cost": 9000, "revenue": 8500},
        ],
    }


def _required_sections_for_scenario(scenario: str) -> list[str]:
    if scenario == "risk_control":
        return ["risk_cases", "high_risk_cases", "recommended_actions"]
    if scenario == "customer_ops":
        return ["customer_segments", "churn_risk_customers", "recommended_actions"]
    if scenario == "bank_general":
        return ["item_metrics", "priority_items", "recommended_actions"]
    if scenario == "ecommerce":
        return ["product_metrics", "recommendation_opportunities", "recommended_actions"]
    if scenario == "generic":
        return ["record_metrics", "priority_items", "recommended_actions"]
    return ["channel_metrics", "low_efficiency_channels", "recommended_actions"]
