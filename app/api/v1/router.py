from fastapi import APIRouter, Body, HTTPException
from fastapi.responses import FileResponse

from app.schemas.agent import (
    AnalyzeRequirementRequest,
    AgentDeliverableResponse,
    BankingMarketingRequest,
    BankingMarketingScenarioResponse,
    CodeWorkspaceGenerateRequest,
    CodeWorkspaceResponse,
    DailyFollowupRequest,
    DailyFollowupResponse,
    DebugCompareRequest,
    DebugCompareResponse,
    GanttPlanRequest,
    GanttPlanResponse,
    LLMConnectionTestResponse,
    LLMSettingsRequest,
    LLMSettingsResponse,
    ParsedRequirement,
    ProjectCreateRequest,
    ProjectDeleteResponse,
    ProjectDetailResponse,
    ProjectListResponse,
    ProjectMessageRequest,
    ProjectMessageResponse,
    ProjectResponse,
    RequirementAnalysisResponse,
    RequirementParseRequest,
    SimulateTeamRequest,
    SimulateTeamResponse,
    TaskBreakdownRequest,
    TaskBreakdownResponse,
    TaskStatusUpdateRequest,
    TaskStatusUpdateResponse,
    WeeklyReport,
    WeeklyReportRequest,
)
from app.core.llm_settings import (
    get_llm_settings,
    save_llm_settings,
    test_llm_settings,
)
from app.services.project_store import (
    ProjectNotFoundError,
    TaskNotFoundError,
    add_project_message,
    create_project,
    delete_project,
    get_project,
    get_project_followups,
    get_project_weekly_report,
    list_projects,
    update_task_status,
    update_workspace_related_tasks,
)
from app.services import llm_client
from app.services.agent_builder import generate_agent_deliverable
from app.services.code_workspace import (
    WorkspaceNotFoundError,
    build_workspace_zip,
    generate_code_workspace,
)
from app.services.debug_compare import compare_rule_and_enhanced_outputs
from app.services.rule_engine import (
    analyze_requirement,
    break_down_tasks,
    generate_banking_marketing_scenario,
    generate_daily_followup_messages,
    generate_gantt_items,
    generate_weekly_report,
)

router = APIRouter(prefix="/api/v1")


@router.post("/requirements/parse", response_model=ParsedRequirement)
def parse_requirement_endpoint(request: RequirementParseRequest) -> ParsedRequirement:
    return llm_client.parse_requirement(request.conversation, request.project_name)


@router.post("/tasks/breakdown", response_model=TaskBreakdownResponse)
def task_breakdown_endpoint(request: TaskBreakdownRequest) -> TaskBreakdownResponse:
    tasks = break_down_tasks(request.requirement_summary, request.roles)
    return TaskBreakdownResponse(tasks=tasks)


@router.post("/plans/gantt", response_model=GanttPlanResponse)
def gantt_plan_endpoint(request: GanttPlanRequest) -> GanttPlanResponse:
    items = generate_gantt_items(request.tasks, request.start_date)
    return GanttPlanResponse(items=items)


@router.post("/messages/daily-followup", response_model=DailyFollowupResponse)
def daily_followup_endpoint(request: DailyFollowupRequest) -> DailyFollowupResponse:
    messages = generate_daily_followup_messages(request.tasks)
    return DailyFollowupResponse(messages=messages)


@router.post("/reports/weekly", response_model=WeeklyReport)
def weekly_report_endpoint(request: WeeklyReportRequest) -> WeeklyReport:
    return generate_weekly_report(request.tasks, request.questions, request.week)


@router.post("/scenarios/bank-marketing", response_model=BankingMarketingScenarioResponse)
def bank_marketing_endpoint(
    request: BankingMarketingRequest,
) -> BankingMarketingScenarioResponse:
    return generate_banking_marketing_scenario()


@router.post("/analyze-requirement", response_model=RequirementAnalysisResponse)
def analyze_requirement_v1_endpoint(
    request: AnalyzeRequirementRequest,
) -> RequirementAnalysisResponse:
    return analyze_requirement(request.message)


@router.post("/simulate-team", response_model=SimulateTeamResponse)
def simulate_team_endpoint(request: SimulateTeamRequest) -> SimulateTeamResponse:
    return llm_client.simulate_team_conversation(request.message)


@router.post("/debug/compare", response_model=DebugCompareResponse)
def debug_compare_endpoint(request: DebugCompareRequest) -> DebugCompareResponse:
    return compare_rule_and_enhanced_outputs(request.message)


@router.get("/settings/llm", response_model=LLMSettingsResponse)
def get_llm_settings_endpoint() -> LLMSettingsResponse:
    return get_llm_settings()


@router.post("/settings/llm", response_model=LLMSettingsResponse)
def save_llm_settings_endpoint(request: LLMSettingsRequest) -> LLMSettingsResponse:
    return save_llm_settings(request)


@router.post("/settings/llm/test", response_model=LLMConnectionTestResponse)
def test_llm_settings_endpoint(
    request: LLMSettingsRequest | None = Body(default=None),
) -> LLMConnectionTestResponse:
    return test_llm_settings(request)


@router.post("/projects", response_model=ProjectResponse)
def create_project_endpoint(request: ProjectCreateRequest) -> ProjectResponse:
    return create_project(request.message)


@router.get("/projects", response_model=ProjectListResponse)
def list_projects_endpoint() -> ProjectListResponse:
    return list_projects()


@router.get("/projects/{project_id}", response_model=ProjectDetailResponse)
def get_project_endpoint(project_id: str) -> ProjectDetailResponse:
    try:
        return get_project(project_id)
    except ProjectNotFoundError as exc:
        raise HTTPException(status_code=404, detail="Project not found") from exc


@router.post(
    "/projects/{project_id}/deliverables/generate",
    response_model=AgentDeliverableResponse,
)
def generate_project_deliverable_endpoint(project_id: str) -> AgentDeliverableResponse:
    try:
        project = get_project(project_id)
    except ProjectNotFoundError as exc:
        raise HTTPException(status_code=404, detail="Project not found") from exc
    return generate_agent_deliverable(project)


@router.post(
    "/projects/{project_id}/workspace/generate",
    response_model=CodeWorkspaceResponse,
)
def generate_project_workspace_endpoint(
    project_id: str,
    request: CodeWorkspaceGenerateRequest | None = Body(default=None),
) -> CodeWorkspaceResponse:
    try:
        project = get_project(project_id)
    except ProjectNotFoundError as exc:
        raise HTTPException(status_code=404, detail="Project not found") from exc
    response = generate_code_workspace(project, run_tests=bool(request and request.run_tests))
    if response.test_result is not None:
        update_workspace_related_tasks(
            project_id,
            "done" if response.test_result.ok else "blocked",
        )
    return response


@router.get("/projects/{project_id}/workspace/download")
def download_project_workspace_endpoint(project_id: str) -> FileResponse:
    try:
        zip_path = build_workspace_zip(project_id)
    except WorkspaceNotFoundError as exc:
        raise HTTPException(status_code=404, detail="Workspace not generated") from exc
    return FileResponse(
        zip_path,
        media_type="application/zip",
        filename=f"{project_id}_agent_workspace.zip",
    )


@router.delete("/projects/{project_id}", response_model=ProjectDeleteResponse)
def delete_project_endpoint(project_id: str) -> ProjectDeleteResponse:
    try:
        return delete_project(project_id)
    except ProjectNotFoundError as exc:
        raise HTTPException(status_code=404, detail="Project not found") from exc


@router.post(
    "/projects/{project_id}/messages",
    response_model=ProjectMessageResponse,
)
def add_project_message_endpoint(
    project_id: str,
    request: ProjectMessageRequest,
) -> ProjectMessageResponse:
    try:
        return add_project_message(project_id, request.message)
    except ProjectNotFoundError as exc:
        raise HTTPException(status_code=404, detail="Project not found") from exc


@router.patch(
    "/projects/{project_id}/tasks/{task_id}",
    response_model=TaskStatusUpdateResponse,
)
def update_task_status_endpoint(
    project_id: str,
    task_id: str,
    request: TaskStatusUpdateRequest,
) -> TaskStatusUpdateResponse:
    try:
        return update_task_status(project_id, task_id, request.status)
    except ProjectNotFoundError as exc:
        raise HTTPException(status_code=404, detail="Project not found") from exc
    except TaskNotFoundError as exc:
        raise HTTPException(status_code=404, detail="Task not found") from exc


@router.get("/projects/{project_id}/followups", response_model=DailyFollowupResponse)
def project_followups_endpoint(project_id: str) -> DailyFollowupResponse:
    try:
        messages = get_project_followups(project_id)
    except ProjectNotFoundError as exc:
        raise HTTPException(status_code=404, detail="Project not found") from exc
    return DailyFollowupResponse(messages=messages)


@router.get("/projects/{project_id}/weekly-report", response_model=WeeklyReport)
def project_weekly_report_endpoint(project_id: str) -> WeeklyReport:
    try:
        return get_project_weekly_report(project_id)
    except ProjectNotFoundError as exc:
        raise HTTPException(status_code=404, detail="Project not found") from exc
