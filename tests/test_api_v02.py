import json
import shutil
import subprocess
import sys
import time
import zipfile
from pathlib import Path
from uuid import uuid4

from fastapi.testclient import TestClient
import pytest

from app.main import app
from app.core import settings_store
import app.services.code_workspace as code_workspace
import app.services.project_repository as project_repository
import app.services.project_store as project_store
from app.services import llm_client
from app.services import clear_projects


client = TestClient(app)


BANKING_MESSAGE = (
    "客户想做一个银行信用卡营销活动分析，要看哪些客户适合推权益包，"
    "并生成活动执行计划、团队任务、甘特图、每日催办话术和周报。"
)


def _extract_json_result(stdout: str) -> dict[str, object]:
    start_marker = "JSON_RESULT_START"
    end_marker = "JSON_RESULT_END"
    if start_marker in stdout and end_marker in stdout:
        payload = stdout.split(start_marker, 1)[1].split(end_marker, 1)[0].strip()
        return json.loads(payload)
    return json.loads(stdout)


@pytest.fixture(autouse=True)
def default_env(monkeypatch) -> None:
    monkeypatch.setenv("RD_AGENT_USE_LLM", "false")
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    monkeypatch.delenv("DASHSCOPE_API_KEY", raising=False)
    monkeypatch.delenv("RD_AGENT_MODEL", raising=False)
    monkeypatch.delenv("RD_AGENT_LLM_PROVIDER", raising=False)
    monkeypatch.setenv("RD_AGENT_SIMULATION_AUTO_START", "false")
    monkeypatch.delenv("RD_AGENT_SIMULATION_INTERVAL_SECONDS", raising=False)
    projects_file = Path(".pytest_data") / f"projects_{uuid4().hex}.json"
    settings_file = Path(".pytest_data") / f"settings_{uuid4().hex}.json"
    generated_dir = Path(".pytest_data") / f"generated_{uuid4().hex}"
    project_repository.set_projects_file_path(projects_file)
    settings_store.set_settings_file_path(settings_file)
    code_workspace.set_generated_projects_dir(generated_dir)
    project_store.clear_projects()
    yield
    project_store.clear_projects()
    if projects_file.exists():
        projects_file.unlink()
    if settings_file.exists():
        settings_file.unlink()
    if generated_dir.exists():
        shutil.rmtree(generated_dir, ignore_errors=True)


def test_health_check() -> None:
    response = client.get("/health")

    assert response.status_code == 200
    assert response.json()["status"] == "ok"


def test_index_page() -> None:
    response = client.get("/")

    assert response.status_code == 200
    assert "RD Agent Team" in response.text


def test_static_frontend_assets() -> None:
    index = client.get("/")
    app_js = client.get("/static/app.js")
    style_css = client.get("/static/style.css")

    assert index.status_code == 200
    assert app_js.status_code == 200
    assert style_css.status_code == 200
    assert "projectList" in index.text
    assert "projectMessageInput" in index.text
    assert "globalStatusBanner" in index.text
    assert "AI Team Status" in index.text
    assert "/api/v1/projects" in app_js.text
    assert "/api/v1/projects/${projectId}/messages" in app_js.text
    assert "/api/v1/projects/${projectId}/deliverables/generate" in app_js.text
    assert "/api/v1/projects/${projectId}/workspace/generate" in app_js.text
    assert "/api/v1/projects/${projectId}/workspace/download" in app_js.text
    assert "/api/v1/debug/compare" in app_js.text
    assert "/api/v1/settings/llm" in app_js.text
    assert 'method: "DELETE"' in app_js.text
    assert "createProjectBtn" in app_js.text
    assert "refreshBtn" in app_js.text
    assert "sendMessageBtn" in app_js.text
    assert "generateDeliverableBtn" in app_js.text
    assert "generateWorkspaceBtn" in app_js.text
    assert "downloadWorkspaceBtn" in app_js.text
    assert "saveLlmSettingsBtn" in app_js.text
    assert "testLlmSettingsBtn" in app_js.text
    assert "renderTaskStats" in app_js.text
    assert "renderBlockedRisks" in app_js.text
    assert "renderGlobalStatusBanner" in app_js.text
    assert "deriveGlobalStatus" in app_js.text
    assert "globalStatusConfig" in app_js.text
    assert "agentPersonas" in app_js.text
    assert "personaForRole" in app_js.text
    assert "Sophia" in app_js.text
    assert "Alex" in app_js.text
    assert "Emma" in app_js.text
    assert "Daniel" in app_js.text
    assert "Olivia" in app_js.text
    assert "PM Lead" in app_js.text
    assert "Backend Engineer" in app_js.text
    assert "Frontend Engineer" in app_js.text
    assert "QA Engineer" in app_js.text
    assert "renderDeliverable" in app_js.text
    assert "银行业务场景" in app_js.text
    assert "renderWorkspaceResult" in app_js.text
    assert "Execution Timeline" in app_js.text
    assert "AI Team Console" in app_js.text
    assert "console-time" in app_js.text
    assert "console-agent" in app_js.text
    assert "console-message" in app_js.text
    assert "console-status" in app_js.text
    assert "formatTime" in app_js.text
    assert "scrollExecutionConsoleToBottom" in app_js.text
    assert '"retrying"' in app_js.text
    assert '"success"' in app_js.text
    assert "模型配置" in index.text
    assert "Agent Builder 交付物" in index.text
    assert "生成代码工作区" in index.text
    assert ".sidebar" in style_css.text
    assert ".project-list" in style_css.text
    assert ".global-status-banner" in style_css.text
    assert ".global-status-banner.completed" in style_css.text
    assert "statusCompletePulse" in style_css.text
    assert ".stat.complete" in style_css.text
    assert ".persona-dot" in style_css.text
    assert ".persona-row" in style_css.text
    assert ".console-persona-dot" in style_css.text
    assert ".deliverable-section" in style_css.text
    assert ".button-link" in style_css.text
    assert ".execution-console-section" in style_css.text
    assert ".console-time" in style_css.text
    assert ".console-agent" in style_css.text
    assert ".console-message" in style_css.text
    assert ".console-status" in style_css.text
    assert ".execution-line.retrying" in style_css.text
    assert ".execution-line.success" in style_css.text
    assert "consoleFadeIn" in style_css.text
    assert "consoleLatest" in style_css.text


def test_llm_settings_save_and_get_masks_api_key() -> None:
    response = client.post(
        "/api/v1/settings/llm",
        json={
            "use_llm": True,
            "provider": "openai",
            "model": "gpt-4.1-mini",
            "api_key": "sk-test-abcd",
        },
    )

    assert response.status_code == 200
    saved = response.json()
    assert saved["use_llm"] is True
    assert saved["provider"] == "openai"
    assert saved["model"] == "gpt-4.1-mini"
    assert saved["api_key"] == "sk-****abcd"
    assert saved["has_api_key"] is True
    assert saved["api_key_source"] == "saved"
    assert "sk-test-abcd" not in json.dumps(saved)

    get_response = client.get("/api/v1/settings/llm")
    assert get_response.status_code == 200
    assert get_response.json()["api_key"] == "sk-****abcd"
    assert "sk-test-abcd" not in get_response.text


def test_llm_settings_rule_and_mock_do_not_need_key() -> None:
    rule_response = client.post(
        "/api/v1/settings/llm",
        json={
            "use_llm": True,
            "provider": "rule",
            "model": "gpt-4.1-mini",
            "api_key": "sk-should-not-be-saved",
        },
    )
    assert rule_response.status_code == 200
    rule_settings = rule_response.json()
    assert rule_settings["use_llm"] is False
    assert rule_settings["provider"] == "rule"
    assert rule_settings["has_api_key"] is False
    assert rule_settings["api_key"] is None

    rule_test = client.post("/api/v1/settings/llm/test")
    assert rule_test.status_code == 200
    assert rule_test.json()["ok"] is True

    mock_response = client.post(
        "/api/v1/settings/llm",
        json={"use_llm": True, "provider": "mock", "model": "mock"},
    )
    assert mock_response.status_code == 200
    mock_settings = mock_response.json()
    assert mock_settings["use_llm"] is True
    assert mock_settings["provider"] == "mock"
    assert mock_settings["has_api_key"] is False

    mock_test = client.post("/api/v1/settings/llm/test")
    assert mock_test.status_code == 200
    assert mock_test.json()["ok"] is True

    parsed = client.post(
        "/api/v1/requirements/parse",
        json={"conversation": BANKING_MESSAGE},
    )
    assert parsed.status_code == 200
    assert parsed.json()["source"] == "mock_llm"


@pytest.mark.parametrize(
    ("provider", "model"),
    [("openai", "gpt-4.1-mini"), ("dashscope", "qwen-turbo")],
)
def test_remote_llm_without_key_test_fails_but_business_falls_back(
    provider: str,
    model: str,
) -> None:
    settings_response = client.post(
        "/api/v1/settings/llm",
        json={"use_llm": True, "provider": provider, "model": model},
    )
    assert settings_response.status_code == 200

    test_response = client.post("/api/v1/settings/llm/test")
    assert test_response.status_code == 200
    assert test_response.json()["ok"] is False

    parsed = client.post(
        "/api/v1/requirements/parse",
        json={"conversation": BANKING_MESSAGE},
    )
    assert parsed.status_code == 200
    assert parsed.json()["source"] == "rule_fallback"

    simulation = client.post(
        "/api/v1/simulate-team",
        json={"message": BANKING_MESSAGE},
    )
    assert simulation.status_code == 200
    assert simulation.json()["source"] == "rule_fallback"


def test_readme_v02_api_flow() -> None:
    parse_response = client.post(
        "/api/v1/requirements/parse",
        json={
            "conversation": BANKING_MESSAGE,
            "project_name": "银行营销活动分析与执行",
        },
    )
    assert parse_response.status_code == 200
    parsed = parse_response.json()
    assert "银行营销活动" in parsed["summary"]
    assert parsed["source"] == "rule"
    assert parsed["questions"]

    tasks_response = client.post(
        "/api/v1/tasks/breakdown",
        json={
            "requirement_summary": parsed["summary"],
            "roles": [
                "frontend",
                "backend",
                "designer",
                "data_analyst",
                "project_manager",
            ],
        },
    )
    assert tasks_response.status_code == 200
    tasks = tasks_response.json()["tasks"]
    assert len(tasks) >= 5

    gantt_response = client.post(
        "/api/v1/plans/gantt",
        json={"tasks": tasks, "start_date": "2026-05-01"},
    )
    assert gantt_response.status_code == 200
    gantt_items = gantt_response.json()["items"]
    assert len(gantt_items) == len(tasks)
    assert gantt_items[0]["start_date"] == "2026-05-01"

    followup_response = client.post(
        "/api/v1/messages/daily-followup",
        json={"tasks": tasks},
    )
    assert followup_response.status_code == 200
    assert len(followup_response.json()["messages"]) == len(tasks)

    weekly_response = client.post(
        "/api/v1/reports/weekly",
        json={"tasks": tasks, "questions": parsed["questions"], "week": "2026-W18"},
    )
    assert weekly_response.status_code == 200
    assert weekly_response.json()["week"] == "2026-W18"

    scenario_response = client.post(
        "/api/v1/scenarios/bank-marketing",
        json={"message": BANKING_MESSAGE},
    )
    assert scenario_response.status_code == 200
    scenario = scenario_response.json()
    assert scenario["analysis_plan"]["data_scope"]
    assert scenario["execution_tasks"]


def test_compat_analyze_requirement_api() -> None:
    response = client.post("/analyze-requirement", json={"message": BANKING_MESSAGE})

    assert response.status_code == 200
    data = response.json()
    expected_keys = {
        "requirement_summary",
        "clarification_questions",
        "task_breakdown",
        "role_assignment",
        "gantt_items",
        "daily_followup_messages",
        "weekly_report",
        "banking_marketing_agent_plan",
    }
    assert expected_keys == set(data)
    assert len(data["task_breakdown"]) == len(data["gantt_items"])


def test_v1_analyze_requirement_api() -> None:
    response = client.post("/api/v1/analyze-requirement", json={"message": BANKING_MESSAGE})

    assert response.status_code == 200
    data = response.json()
    assert "银行营销活动" in data["requirement_summary"]
    assert data["banking_marketing_agent_plan"]["success_metrics"]


def test_simulate_team_api() -> None:
    response = client.post("/api/v1/simulate-team", json={"message": BANKING_MESSAGE})

    assert response.status_code == 200
    data = response.json()
    assert set(data) == {"conversation_logs", "final_plan", "source"}
    assert data["source"] == "rule"

    logs = data["conversation_logs"]
    assert [log["role"] for log in logs] == [
        "project_manager",
        "data_analyst",
        "backend",
        "frontend",
        "project_manager",
    ]
    assert [log["step"] for log in logs] == [1, 2, 3, 4, 5]
    assert data["final_plan"]["task_breakdown"]


def test_project_status_tracking_flow() -> None:
    clear_projects()

    create_response = client.post("/api/v1/projects", json={"message": BANKING_MESSAGE})
    assert create_response.status_code == 200
    created = create_response.json()
    assert set(created) == {
        "project_id",
        "team_conversation",
        "conversation_history",
        "final_plan",
        "execution_state",
        "execution_progress",
        "execution_timeline",
    }
    assert created["execution_state"] == "pending"
    assert created["execution_progress"] == 0
    assert created["execution_timeline"] == []
    assert created["conversation_history"][0]["speaker"] == "user"
    assert len(created["conversation_history"]) == len(created["team_conversation"]) + 1

    project_id = created["project_id"]
    first_task_id = created["final_plan"]["task_breakdown"][0]["id"]
    second_task_id = created["final_plan"]["task_breakdown"][1]["id"]

    detail_response = client.get(f"/api/v1/projects/{project_id}")
    assert detail_response.status_code == 200
    detail = detail_response.json()
    assert detail["project_id"] == project_id
    assert detail["message"] == BANKING_MESSAGE
    assert detail["conversation_history"] == created["conversation_history"]

    blocked_response = client.patch(
        f"/api/v1/projects/{project_id}/tasks/{second_task_id}",
        json={"status": "blocked"},
    )
    assert blocked_response.status_code == 200
    assert blocked_response.json()["task"]["status"] == "blocked"

    done_response = client.patch(
        f"/api/v1/projects/{project_id}/tasks/{first_task_id}",
        json={"status": "done"},
    )
    assert done_response.status_code == 200
    assert done_response.json()["task"]["status"] == "done"

    followups_response = client.get(f"/api/v1/projects/{project_id}/followups")
    assert followups_response.status_code == 200
    followups = followups_response.json()["messages"]
    blocked_followups = [
        message for message in followups if message["task_id"] == second_task_id
    ]
    assert blocked_followups
    assert blocked_followups[0]["tone"] == "delayed"

    weekly_response = client.get(f"/api/v1/projects/{project_id}/weekly-report")
    assert weekly_response.status_code == 200
    weekly = weekly_response.json()
    assert created["final_plan"]["task_breakdown"][0]["title"] in weekly["completed"]
    assert created["final_plan"]["task_breakdown"][1]["title"] in weekly["risks"]


def test_project_agent_deliverable_generation() -> None:
    create_response = client.post("/api/v1/projects", json={"message": BANKING_MESSAGE})
    assert create_response.status_code == 200
    project_id = create_response.json()["project_id"]
    prototype_path = Path("marketing_agent.py")
    existed_before = prototype_path.exists()

    response = client.post(f"/api/v1/projects/{project_id}/deliverables/generate")

    assert response.status_code == 200
    data = response.json()
    assert set(data) == {
        "scenario",
        "bank_business_scene",
        "prototype_filename",
        "agent_name",
        "agent_goal",
        "agent_capabilities",
        "input_schema",
        "output_schema",
        "workflow_steps",
        "sample_prompt",
        "sample_response",
        "implementation_plan",
        "prototype_code",
    }
    assert data["scenario"] == "marketing"
    assert data["bank_business_scene"] == "marketing"
    assert data["prototype_filename"] == "marketing_agent.py"
    assert data["agent_name"] == "Bank Marketing Campaign Agent"
    assert data["agent_capabilities"]
    assert data["input_schema"]["required"] == ["campaign_name", "channels"]
    assert "low_efficiency_channels" in data["output_schema"]["required"]
    assert "marketing_agent.py" not in data["prototype_code"]
    assert "def analyze_channels(data):" in data["prototype_code"]
    assert "def identify_low_efficiency_channels(data):" in data["prototype_code"]
    assert "def recommend_actions(data):" in data["prototype_code"]
    assert "def generate_report(data):" in data["prototype_code"]
    assert 'if __name__ == "__main__":' in data["prototype_code"]
    assert "from rich.console import Console" in data["prototype_code"]
    assert "_run_demo(sample_data)" in data["prototype_code"]
    assert prototype_path.exists() is existed_before


@pytest.mark.parametrize(
    ("message", "scenario", "filename", "schema_key", "code_marker"),
    [
        (
            "需要一个贷款营销 Agent，识别适合信用卡权益包的客户。",
            "marketing",
            "marketing_agent.py",
            "channels",
            "def analyze_channels(data):",
        ),
        (
            "需要一个银行风控 Agent，识别欺诈交易和信用风险。",
            "risk_control",
            "risk_control_agent.py",
            "cases",
            "def score_risk_cases(data):",
        ),
        (
            "需要一个银行客户运营 Agent，识别客户流失风险并生成挽留动作。",
            "customer_ops",
            "customer_ops_agent.py",
            "customers",
            "def analyze_customer_segments(data):",
        ),
        (
            "需要一个银行网点指标分析 Agent，汇总目标完成情况。",
            "bank_general",
            "bank_general_agent.py",
            "items",
            "def analyze_bank_items(data):",
        ),
        (
            "需要一个商品推荐 Agent，根据订单和浏览数据推荐商品。",
            "ecommerce",
            "ecommerce_recommendation_agent.py",
            "products",
            "def analyze_products(data):",
        ),
        (
            "需要一个通用分析 Agent，汇总多部门指标并生成优先级建议。",
            "generic",
            "general_analysis_agent.py",
            "records",
            "def summarize_records(data):",
        ),
    ],
)
def test_project_agent_deliverable_generation_scenarios(
    message: str,
    scenario: str,
    filename: str,
    schema_key: str,
    code_marker: str,
) -> None:
    create_response = client.post("/api/v1/projects", json={"message": message})
    assert create_response.status_code == 200
    project_id = create_response.json()["project_id"]

    response = client.post(f"/api/v1/projects/{project_id}/deliverables/generate")

    assert response.status_code == 200
    data = response.json()
    assert data["scenario"] == scenario
    assert data["bank_business_scene"] == scenario
    assert data["prototype_filename"] == filename
    assert schema_key in data["input_schema"]["properties"]
    assert code_marker in data["prototype_code"]
    assert 'if __name__ == "__main__":' in data["prototype_code"]
    assert "from rich.console import Console" in data["prototype_code"]
    assert "_run_demo(sample_data)" in data["prototype_code"]


def test_project_agent_deliverable_generation_404() -> None:
    response = client.post("/api/v1/projects/not-exist/deliverables/generate")

    assert response.status_code == 404


def test_project_code_workspace_generation_files_tests_and_download() -> None:
    create_response = client.post("/api/v1/projects", json={"message": BANKING_MESSAGE})
    assert create_response.status_code == 200
    project_id = create_response.json()["project_id"]

    response = client.post(
        f"/api/v1/projects/{project_id}/workspace/generate",
        json={"run_tests": True},
    )

    assert response.status_code == 200
    data = response.json()
    assert data["project_id"] == project_id
    assert data["download_url"] == f"/api/v1/projects/{project_id}/workspace/download"
    assert data["files"] == [
        "marketing_agent.py",
        "requirements.txt",
        "README.md",
        "tests/test_marketing_agent.py",
    ]
    assert data["test_result"]["ok"] is True
    assert data["test_result"]["exit_code"] == 0
    assert [log["role"] for log in data["execution_logs"]] == [
        "Project Manager",
        "Backend Agent",
        "Backend Agent",
        "Tech Writer",
        "QA Agent",
        "QA Agent",
        "Project Manager",
    ]
    assert [log["action"] for log in data["execution_logs"]] == [
        "确认交付目标",
        "生成原型代码文件",
        "生成 requirements.txt",
        "生成 README.md",
        "生成测试文件",
        "运行测试",
        "总结交付结果",
    ]
    assert data["execution_logs"][5]["status"] == "done"
    assert data["execution_logs"][5]["timestamp"]
    for log in data["execution_logs"]:
        assert {"role", "action", "message", "status", "timestamp"} == set(log)
        assert log["message"]

    output_dir = Path(data["output_dir"])
    assert (output_dir / "marketing_agent.py").exists()
    assert (output_dir / "requirements.txt").exists()
    assert (output_dir / "README.md").exists()
    assert (output_dir / "tests" / "test_marketing_agent.py").exists()
    prototype_text = (output_dir / "marketing_agent.py").read_text(
        encoding="utf-8"
    )
    assert "def analyze_channels(data):" in prototype_text
    assert "def identify_low_efficiency_channels(data):" in prototype_text
    assert "def recommend_actions(data):" in prototype_text
    assert "def generate_report(data):" in prototype_text
    assert "from rich.console import Console" in prototype_text
    assert "_run_demo(sample_data)" in prototype_text
    requirements_text = (output_dir / "requirements.txt").read_text(encoding="utf-8")
    assert "rich" in requirements_text
    assert "pandas" in requirements_text
    readme_text = (output_dir / "README.md").read_text(encoding="utf-8")
    assert "python -m pip install -r requirements.txt" in readme_text
    assert "python -m unittest discover -s tests" in readme_text
    assert "Detected scenario: `marketing`" in readme_text
    assert "JSON_RESULT_START" in readme_text
    assert "Key Metrics" in readme_text
    run_response = subprocess.run(
        [sys.executable, "marketing_agent.py"],
        cwd=output_dir,
        capture_output=True,
        text=True,
        timeout=20,
        check=False,
    )
    assert run_response.returncode == 0
    assert "JSON_RESULT_START" in run_response.stdout
    assert "JSON_RESULT_END" in run_response.stdout
    assert "Key Metrics" in run_response.stdout
    printed_report = _extract_json_result(run_response.stdout)
    assert printed_report["campaign_name"] == "Credit card benefits campaign"
    assert printed_report["channel_metrics"]
    assert printed_report["recommended_actions"]

    download_response = client.get(data["download_url"])
    assert download_response.status_code == 200
    assert download_response.headers["content-type"] == "application/zip"

    zip_path = code_workspace.build_workspace_zip(project_id)
    with zipfile.ZipFile(zip_path) as archive:
        assert set(archive.namelist()) == set(data["files"])

    detail_response = client.get(f"/api/v1/projects/{project_id}")
    assert detail_response.status_code == 200
    tasks = detail_response.json()["final_plan"]["task_breakdown"]
    backend_tasks = [task for task in tasks if task["role"] == "backend"]
    assert all(task["status"] == "done" for task in backend_tasks)

    weekly_response = client.get(f"/api/v1/projects/{project_id}/weekly-report")
    assert weekly_response.status_code == 200
    weekly = weekly_response.json()
    assert any(task["title"] in weekly["completed"] for task in backend_tasks)


@pytest.mark.parametrize(
    ("message", "filename", "test_filename", "report_key", "section_key"),
    [
        (
            "需要一个银行风控 Agent，识别欺诈交易和信用风险。",
            "risk_control_agent.py",
            "tests/test_risk_control_agent.py",
            "portfolio_name",
            "risk_cases",
        ),
        (
            "需要一个银行客户运营 Agent，识别客户流失风险并生成挽留动作。",
            "customer_ops_agent.py",
            "tests/test_customer_ops_agent.py",
            "segment_name",
            "customer_segments",
        ),
    ],
)
def test_project_code_workspace_generation_bank_entrypoints(
    message: str,
    filename: str,
    test_filename: str,
    report_key: str,
    section_key: str,
) -> None:
    create_response = client.post("/api/v1/projects", json={"message": message})
    assert create_response.status_code == 200
    project_id = create_response.json()["project_id"]

    response = client.post(
        f"/api/v1/projects/{project_id}/workspace/generate",
        json={"run_tests": True},
    )

    assert response.status_code == 200
    data = response.json()
    assert filename in data["files"]
    assert test_filename in data["files"]
    assert data["test_result"]["ok"] is True

    output_dir = Path(data["output_dir"])
    run_response = subprocess.run(
        [sys.executable, filename],
        cwd=output_dir,
        capture_output=True,
        text=True,
        timeout=20,
        check=False,
    )

    assert run_response.returncode == 0
    assert "JSON_RESULT_START" in run_response.stdout
    assert "Key Metrics" in run_response.stdout
    printed_report = _extract_json_result(run_response.stdout)
    assert report_key in printed_report
    assert section_key in printed_report
    assert printed_report["recommended_actions"]


def test_project_code_workspace_generation_failed_tests_blocks_related_tasks(monkeypatch) -> None:
    create_response = client.post("/api/v1/projects", json={"message": BANKING_MESSAGE})
    assert create_response.status_code == 200
    project_id = create_response.json()["project_id"]

    def failed_tests(project_dir: Path):
        return code_workspace.CodeWorkspaceTestResult(
            ok=False,
            command=["python", "-m", "unittest", "discover", "-s", "tests"],
            exit_code=1,
            stdout="",
            stderr="AssertionError: generated prototype failed",
        )

    monkeypatch.setattr(code_workspace, "_run_tests", failed_tests)

    response = client.post(
        f"/api/v1/projects/{project_id}/workspace/generate",
        json={"run_tests": True},
    )

    assert response.status_code == 200
    data = response.json()
    assert data["test_result"]["ok"] is False
    assert "generated prototype failed" in data["test_result"]["stderr"]
    assert data["execution_logs"][5]["role"] == "QA Agent"
    assert data["execution_logs"][5]["status"] == "failed"
    assert data["execution_logs"][-1]["status"] == "failed"

    detail_response = client.get(f"/api/v1/projects/{project_id}")
    assert detail_response.status_code == 200
    tasks = detail_response.json()["final_plan"]["task_breakdown"]
    backend_tasks = [task for task in tasks if task["role"] == "backend"]
    assert all(task["status"] == "blocked" for task in backend_tasks)

    followups_response = client.get(f"/api/v1/projects/{project_id}/followups")
    assert followups_response.status_code == 200
    followups = followups_response.json()["messages"]
    assert all(
        message["tone"] == "delayed"
        for message in followups
        if message["role"] == "backend"
    )

    weekly_response = client.get(f"/api/v1/projects/{project_id}/weekly-report")
    assert weekly_response.status_code == 200
    weekly = weekly_response.json()
    assert any(task["title"] in weekly["risks"] for task in backend_tasks)


def test_project_code_workspace_generation_uses_detected_scenario_filename() -> None:
    create_response = client.post(
        "/api/v1/projects",
        json={"message": "基于商品订单和浏览数据生成电商推荐策略。"},
    )
    assert create_response.status_code == 200
    project_id = create_response.json()["project_id"]

    response = client.post(f"/api/v1/projects/{project_id}/workspace/generate")

    assert response.status_code == 200
    data = response.json()
    assert "ecommerce_recommendation_agent.py" in data["files"]
    assert "tests/test_ecommerce_recommendation_agent.py" in data["files"]
    output_dir = Path(data["output_dir"])
    assert (output_dir / "ecommerce_recommendation_agent.py").exists()
    assert "Detected scenario: `ecommerce`" in (output_dir / "README.md").read_text(encoding="utf-8")


def test_project_code_workspace_generation_404s() -> None:
    generate_response = client.post("/api/v1/projects/not-exist/workspace/generate")
    download_response = client.get("/api/v1/projects/not-exist/workspace/download")

    assert generate_response.status_code == 404
    assert download_response.status_code == 404


def test_live_execution_simulation_progresses_project(monkeypatch) -> None:
    monkeypatch.setenv("RD_AGENT_SIMULATION_AUTO_START", "true")
    monkeypatch.setenv("RD_AGENT_SIMULATION_INTERVAL_SECONDS", "0.05")

    create_response = client.post("/api/v1/projects", json={"message": BANKING_MESSAGE})
    assert create_response.status_code == 200
    project_id = create_response.json()["project_id"]

    detail = None
    snapshots = []
    for _ in range(120):
        response = client.get(f"/api/v1/projects/{project_id}")
        assert response.status_code == 200
        detail = response.json()
        snapshots.append(detail)
        if detail["execution_state"] == "completed":
            break
        time.sleep(0.01)

    assert detail is not None
    assert detail["execution_state"] == "completed"
    assert detail["execution_progress"] == 100
    observed_states = {snapshot["execution_state"] for snapshot in snapshots}
    assert "retrying" in observed_states
    observed_progress = {snapshot["execution_progress"] for snapshot in snapshots}
    assert {0, 20, 40, 60, 80, 100}.issubset(observed_progress)
    assert any(
        any(task["role"] == "data_analyst" and task["status"] == "in_progress" for task in snapshot["final_plan"]["task_breakdown"])
        for snapshot in snapshots
    )
    assert any(
        any(task["role"] == "backend" and task["status"] == "in_progress" for task in snapshot["final_plan"]["task_breakdown"])
        for snapshot in snapshots
    )
    assert any(
        any(task["role"] == "backend" and task["status"] == "blocked" for task in snapshot["final_plan"]["task_breakdown"])
        for snapshot in snapshots
    )
    assert any(
        any(task["role"] == "frontend" and task["status"] == "in_progress" for task in snapshot["final_plan"]["task_breakdown"])
        for snapshot in snapshots
    )
    assert all(task["status"] == "done" for task in detail["final_plan"]["task_breakdown"])
    messages = [item["message"] for item in detail["execution_timeline"]]
    actions = [item["action"] for item in detail["execution_timeline"]]
    statuses = [item["status"] for item in detail["execution_timeline"]]
    assert "发现测试失败" in actions
    assert "正在修复问题" in actions
    assert "重新运行测试" in actions
    assert any("Self-healing completed" in message for message in messages)
    assert {"failed", "retrying", "success"}.issubset(set(statuses))
    assert any("Backend Agent 正在生成 marketing_agent.py" in message for message in messages)
    assert any("QA Agent 正在运行测试" in message for message in messages)
    assert any("✅ QA Agent 测试通过" in message for message in messages)
    assert any("Project Manager 更新周报" in message for message in messages)


def test_project_message_adds_multi_round_conversation_and_persists() -> None:
    create_response = client.post("/api/v1/projects", json={"message": BANKING_MESSAGE})
    assert create_response.status_code == 200
    created = create_response.json()
    project_id = created["project_id"]
    initial_history_len = len(created["conversation_history"])
    initial_question_len = len(created["final_plan"]["clarification_questions"])

    message_response = client.post(
        f"/api/v1/projects/{project_id}/messages",
        json={"message": "客户补充：需要增加手机银行 App 触达渠道，并关注合规审批。"},
    )

    assert message_response.status_code == 200
    data = message_response.json()
    assert set(data) == {
        "project_id",
        "user_message",
        "team_response",
        "conversation_history",
        "final_plan",
    }
    assert data["project_id"] == project_id
    assert data["user_message"]["speaker"] == "user"
    assert data["user_message"]["turn"] == initial_history_len + 1
    assert [item["speaker"] for item in data["team_response"]] == [
        "project_manager",
        "data_analyst",
        "backend",
        "frontend",
    ]
    assert len(data["conversation_history"]) == initial_history_len + 5
    assert (
        len(data["final_plan"]["clarification_questions"])
        == initial_question_len + 1
    )

    detail_response = client.get(f"/api/v1/projects/{project_id}")
    assert detail_response.status_code == 200
    assert (
        detail_response.json()["conversation_history"]
        == data["conversation_history"]
    )

    payload = json.loads(
        project_repository.get_projects_file_path().read_text(encoding="utf-8")
    )
    saved_project = next(
        item for item in payload["projects"] if item["project_id"] == project_id
    )
    assert saved_project["conversation_history"] == data["conversation_history"]

    project_store.load_projects_from_repository()
    reloaded_response = client.get(f"/api/v1/projects/{project_id}")
    assert reloaded_response.status_code == 200
    assert (
        reloaded_response.json()["conversation_history"]
        == data["conversation_history"]
    )


def test_project_list_summaries_and_delete_persists() -> None:
    first_response = client.post("/api/v1/projects", json={"message": BANKING_MESSAGE})
    second_response = client.post(
        "/api/v1/projects",
        json={"message": "创建一个活动运营看板，展示客户触达、转化和任务状态。"},
    )
    assert first_response.status_code == 200
    assert second_response.status_code == 200

    first_project = first_response.json()
    second_project = second_response.json()
    first_project_id = first_project["project_id"]
    second_project_id = second_project["project_id"]
    first_done_task_id = first_project["final_plan"]["task_breakdown"][0]["id"]
    first_blocked_task_id = first_project["final_plan"]["task_breakdown"][1]["id"]

    done_response = client.patch(
        f"/api/v1/projects/{first_project_id}/tasks/{first_done_task_id}",
        json={"status": "done"},
    )
    blocked_response = client.patch(
        f"/api/v1/projects/{first_project_id}/tasks/{first_blocked_task_id}",
        json={"status": "blocked"},
    )
    assert done_response.status_code == 200
    assert blocked_response.status_code == 200

    list_response = client.get("/api/v1/projects")
    assert list_response.status_code == 200
    data = list_response.json()
    assert set(data) == {"projects"}
    summaries = data["projects"]
    assert len(summaries) == 2

    first_summary = next(
        item for item in summaries if item["project_id"] == first_project_id
    )
    assert set(first_summary) == {
        "project_id",
        "project_name",
        "created_at",
        "updated_at",
        "task_count",
        "done_count",
        "blocked_count",
    }
    assert first_summary["project_name"]
    assert first_summary["created_at"]
    assert first_summary["updated_at"]
    assert first_summary["task_count"] == len(first_project["final_plan"]["task_breakdown"])
    assert first_summary["done_count"] == 1
    assert first_summary["blocked_count"] == 1

    delete_response = client.delete(f"/api/v1/projects/{first_project_id}")
    assert delete_response.status_code == 200
    assert delete_response.json() == {"project_id": first_project_id, "deleted": True}

    missing_detail = client.get(f"/api/v1/projects/{first_project_id}")
    assert missing_detail.status_code == 404

    remaining_response = client.get("/api/v1/projects")
    assert remaining_response.status_code == 200
    remaining_ids = {
        item["project_id"] for item in remaining_response.json()["projects"]
    }
    assert remaining_ids == {second_project_id}

    payload = json.loads(
        project_repository.get_projects_file_path().read_text(encoding="utf-8")
    )
    saved_ids = {item["project_id"] for item in payload["projects"]}
    assert saved_ids == {second_project_id}

    missing_delete = client.delete(f"/api/v1/projects/{first_project_id}")
    assert missing_delete.status_code == 404


def test_project_status_tracking_404s() -> None:
    clear_projects()

    missing_project = client.get("/api/v1/projects/not-exist")
    assert missing_project.status_code == 404

    missing_message = client.post(
        "/api/v1/projects/not-exist/messages",
        json={"message": "补充一条需求"},
    )
    assert missing_message.status_code == 404

    create_response = client.post("/api/v1/projects", json={"message": BANKING_MESSAGE})
    project_id = create_response.json()["project_id"]

    missing_task = client.patch(
        f"/api/v1/projects/{project_id}/tasks/not-exist",
        json={"status": "done"},
    )
    assert missing_task.status_code == 404


def test_project_persistence_file_created_and_reloaded() -> None:
    create_response = client.post("/api/v1/projects", json={"message": BANKING_MESSAGE})
    assert create_response.status_code == 200
    project_id = create_response.json()["project_id"]

    projects_file = project_repository.get_projects_file_path()
    assert projects_file.exists()

    payload = json.loads(projects_file.read_text(encoding="utf-8"))
    assert any(project["project_id"] == project_id for project in payload["projects"])

    project_store.load_projects_from_repository()
    detail_response = client.get(f"/api/v1/projects/{project_id}")
    assert detail_response.status_code == 200
    assert detail_response.json()["project_id"] == project_id


def test_project_persistence_task_status_update_is_saved() -> None:
    create_response = client.post("/api/v1/projects", json={"message": BANKING_MESSAGE})
    project = create_response.json()
    project_id = project["project_id"]
    task_id = project["final_plan"]["task_breakdown"][0]["id"]

    update_response = client.patch(
        f"/api/v1/projects/{project_id}/tasks/{task_id}",
        json={"status": "done"},
    )
    assert update_response.status_code == 200

    payload = json.loads(
        project_repository.get_projects_file_path().read_text(encoding="utf-8")
    )
    saved_project = next(
        item for item in payload["projects"] if item["project_id"] == project_id
    )
    saved_task = next(
        item for item in saved_project["final_plan"]["task_breakdown"] if item["id"] == task_id
    )
    assert saved_task["status"] == "done"


def test_llm_fallback_without_api_key(monkeypatch) -> None:
    monkeypatch.setenv("RD_AGENT_USE_LLM", "true")
    monkeypatch.delenv("RD_AGENT_MODEL", raising=False)
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)

    parsed = llm_client.parse_requirement(BANKING_MESSAGE)
    assert "银行营销活动" in parsed.summary
    assert parsed.source == "rule_fallback"

    simulation = llm_client.simulate_team_conversation(BANKING_MESSAGE)
    assert len(simulation.conversation_logs) == 5
    assert simulation.final_plan.task_breakdown
    assert simulation.source == "rule_fallback"


def test_mock_llm_parse_and_simulate_are_validated(monkeypatch) -> None:
    monkeypatch.setenv("RD_AGENT_USE_LLM", "true")
    monkeypatch.setenv("RD_AGENT_MODEL", "mock")
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)

    parsed = llm_client.parse_requirement(BANKING_MESSAGE)
    assert parsed.summary.startswith("Mock LLM")
    assert parsed.source == "mock_llm"
    assert len(parsed.questions) >= 5

    simulation = llm_client.simulate_team_conversation(BANKING_MESSAGE)
    assert simulation.conversation_logs[0].content.startswith("Mock LLM")
    assert simulation.final_plan.requirement_summary.startswith("Mock LLM")
    assert simulation.final_plan.task_breakdown
    assert simulation.source == "mock_llm"


def test_llm_validation_failure_falls_back(monkeypatch) -> None:
    class InvalidMockProvider:
        def generate_json(self, system_prompt: str, user_prompt: str) -> str:
            return '{"summary": "missing required fields"}'

    monkeypatch.setenv("RD_AGENT_USE_LLM", "true")
    monkeypatch.setenv("RD_AGENT_MODEL", "mock")
    monkeypatch.setattr(llm_client, "_get_provider", lambda settings: InvalidMockProvider())

    parsed = llm_client.parse_requirement(BANKING_MESSAGE)
    assert "银行营销活动" in parsed.summary
    assert parsed.source == "rule_fallback"


def test_openai_success_source_without_network(monkeypatch) -> None:
    class ValidOpenAIProvider:
        def generate_json(self, system_prompt: str, user_prompt: str) -> str:
            return llm_client._mock_requirement_parse_json()

    monkeypatch.setenv("RD_AGENT_USE_LLM", "true")
    monkeypatch.setenv("OPENAI_API_KEY", "test-key")
    monkeypatch.setenv("RD_AGENT_MODEL", "gpt-4.1-mini")
    monkeypatch.setattr(llm_client, "_get_provider", lambda settings: ValidOpenAIProvider())

    parsed = llm_client.parse_requirement(BANKING_MESSAGE)
    assert parsed.summary.startswith("Mock LLM")
    assert parsed.source == "openai_llm"


def test_dashscope_success_source_without_network(monkeypatch) -> None:
    class ValidDashScopeProvider:
        def generate_json(self, system_prompt: str, user_prompt: str) -> str:
            return llm_client._mock_requirement_parse_json()

    monkeypatch.setenv("RD_AGENT_USE_LLM", "true")
    monkeypatch.setenv("DASHSCOPE_API_KEY", "test-key")
    monkeypatch.setenv("RD_AGENT_MODEL", "qwen-turbo")
    monkeypatch.setenv("RD_AGENT_LLM_PROVIDER", "dashscope")
    monkeypatch.setattr(llm_client, "_get_provider", lambda settings: ValidDashScopeProvider())

    parsed = llm_client.parse_requirement(BANKING_MESSAGE)
    assert parsed.summary.startswith("Mock LLM")
    assert parsed.source == "dashscope_llm"


def test_debug_compare_api_rule_mode() -> None:
    response = client.post("/api/v1/debug/compare", json={"message": BANKING_MESSAGE})

    assert response.status_code == 200
    data = response.json()
    assert set(data) == {
        "rule_parse",
        "enhanced_parse",
        "rule_team_conversation",
        "enhanced_team_conversation",
        "differences_summary",
        "quality_score",
        "reasons",
    }
    assert data["rule_parse"]["source"] == "rule"
    assert data["enhanced_parse"]["source"] == "rule"
    assert data["rule_team_conversation"]["source"] == "rule"
    assert data["enhanced_team_conversation"]["source"] == "rule"
    assert any(item.startswith("summary:") for item in data["differences_summary"])
    assert any(item.startswith("questions:") for item in data["differences_summary"])
    assert any(item.startswith("conversation_logs:") for item in data["differences_summary"])
    assert 0 <= data["quality_score"] <= 100
    assert len(data["reasons"]) == 4


def test_debug_compare_api_mock_mode(monkeypatch) -> None:
    monkeypatch.setenv("RD_AGENT_USE_LLM", "true")
    monkeypatch.setenv("RD_AGENT_MODEL", "mock")

    response = client.post("/api/v1/debug/compare", json={"message": BANKING_MESSAGE})

    assert response.status_code == 200
    data = response.json()
    assert data["rule_parse"]["source"] == "rule"
    assert data["enhanced_parse"]["source"] == "mock_llm"
    assert data["rule_team_conversation"]["source"] == "rule"
    assert data["enhanced_team_conversation"]["source"] == "mock_llm"
    assert any("enhanced_parse=mock_llm" in item for item in data["differences_summary"])
    assert data["quality_score"] >= 70
    assert any("任务拆解完整度" in reason for reason in data["reasons"])
