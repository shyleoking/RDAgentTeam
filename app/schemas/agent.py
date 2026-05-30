from datetime import date, datetime, timezone
from typing import Literal

from pydantic import BaseModel, Field

Role = Literal[
    "frontend",
    "backend",
    "designer",
    "data_analyst",
    "project_manager",
]
ConversationSpeaker = Literal[
    "user",
    "frontend",
    "backend",
    "designer",
    "data_analyst",
    "project_manager",
]
Priority = Literal["low", "medium", "high"]
TaskStatus = Literal["todo", "in_progress", "blocked", "done"]
ExecutionState = Literal["pending", "running", "retrying", "completed", "blocked"]
FollowupTone = Literal["normal", "delayed", "risk"]
OutputSource = Literal["rule", "mock_llm", "openai_llm", "dashscope_llm", "rule_fallback"]
LLMProviderName = Literal["rule", "mock", "openai", "dashscope"]


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


class RequirementParseRequest(BaseModel):
    conversation: str = Field(..., min_length=1, description="群聊需求文本")
    project_name: str | None = Field(None, description="项目名称")


class ParsedRequirement(BaseModel):
    summary: str
    goals: list[str]
    constraints: list[str]
    risks: list[str]
    questions: list[str]
    source: OutputSource = "rule"


class TaskItem(BaseModel):
    id: str
    title: str
    description: str
    role: Role
    priority: Priority
    estimated_days: int = Field(..., ge=1)
    dependencies: list[str] = Field(default_factory=list)
    acceptance_criteria: list[str] = Field(default_factory=list)
    status: TaskStatus = "todo"


class TaskBreakdownRequest(BaseModel):
    requirement_summary: str = Field(..., min_length=1)
    roles: list[Role] | None = None


class TaskBreakdownResponse(BaseModel):
    tasks: list[TaskItem]


class RoleAssignmentItem(BaseModel):
    role: Role
    role_name: str
    responsibilities: list[str]
    task_ids: list[str]


class GanttPlanRequest(BaseModel):
    tasks: list[TaskItem] | None = None
    start_date: date | None = None


class GanttItem(BaseModel):
    id: str
    name: str
    owner_role: Role
    start_date: date
    end_date: date
    progress: int = Field(..., ge=0, le=100)
    dependencies: list[str] = Field(default_factory=list)


class GanttPlanResponse(BaseModel):
    items: list[GanttItem]


class DailyFollowupRequest(BaseModel):
    tasks: list[TaskItem] | None = None


class DailyFollowupMessage(BaseModel):
    task_id: str
    role: Role
    tone: FollowupTone
    content: str


class DailyFollowupResponse(BaseModel):
    messages: list[DailyFollowupMessage]


class WeeklyReportRequest(BaseModel):
    tasks: list[TaskItem] | None = None
    questions: list[str] = Field(default_factory=list)
    week: str | None = None


class WeeklyReport(BaseModel):
    week: str
    completed: list[str]
    in_progress: list[str]
    risks: list[str]
    next_week_plan: list[str]


class BankingMarketingRequest(BaseModel):
    message: str | None = None
    project_name: str | None = None


class BankingAnalysisPlan(BaseModel):
    data_scope: list[str]
    methods: list[str]
    metrics: list[str]


class BankingMarketingScenarioResponse(BaseModel):
    analysis_plan: BankingAnalysisPlan
    execution_tasks: list[TaskItem]


class BankingMarketingAgentPlan(BaseModel):
    objective: str
    data_scope: list[str]
    analysis_methods: list[str]
    execution_tasks: list[TaskItem]
    success_metrics: list[str]
    risks: list[str]


class AnalyzeRequirementRequest(BaseModel):
    message: str = Field(..., min_length=1, description="用户输入的群聊需求文本")


class RequirementAnalysisResponse(BaseModel):
    requirement_summary: str
    clarification_questions: list[str]
    task_breakdown: list[TaskItem]
    role_assignment: list[RoleAssignmentItem]
    gantt_items: list[GanttItem]
    daily_followup_messages: list[DailyFollowupMessage]
    weekly_report: WeeklyReport
    banking_marketing_agent_plan: BankingMarketingAgentPlan


class SimulateTeamRequest(BaseModel):
    message: str = Field(..., min_length=1, description="用户输入的群聊需求文本")


class TeamConversationLog(BaseModel):
    step: int
    role: Role
    role_name: str
    content: str


class SimulateTeamResponse(BaseModel):
    conversation_logs: list[TeamConversationLog]
    final_plan: RequirementAnalysisResponse
    source: OutputSource = "rule"


class ProjectConversationEntry(BaseModel):
    turn: int
    speaker: ConversationSpeaker
    role_name: str
    content: str


class ProjectCreateRequest(BaseModel):
    message: str = Field(..., min_length=1, description="用户输入的群聊需求文本")


class ExecutionLogEntry(BaseModel):
    role: str
    action: str
    message: str
    status: Literal["pending", "running", "retrying", "success", "done", "failed", "skipped"] = "done"
    timestamp: datetime = Field(default_factory=utc_now)


class ProjectResponse(BaseModel):
    project_id: str
    team_conversation: list[TeamConversationLog]
    conversation_history: list[ProjectConversationEntry] = Field(default_factory=list)
    final_plan: RequirementAnalysisResponse
    execution_state: ExecutionState = "pending"
    execution_progress: int = Field(default=0, ge=0, le=100)
    execution_timeline: list[ExecutionLogEntry] = Field(default_factory=list)


class ProjectDetailResponse(ProjectResponse):
    message: str
    project_name: str = ""
    created_at: datetime = Field(default_factory=utc_now)
    updated_at: datetime = Field(default_factory=utc_now)


class ProjectSummary(BaseModel):
    project_id: str
    project_name: str
    created_at: datetime
    updated_at: datetime
    task_count: int
    done_count: int
    blocked_count: int


class ProjectListResponse(BaseModel):
    projects: list[ProjectSummary]


class ProjectDeleteResponse(BaseModel):
    project_id: str
    deleted: bool = True


class TaskStatusUpdateRequest(BaseModel):
    status: TaskStatus


class TaskStatusUpdateResponse(BaseModel):
    project_id: str
    task: TaskItem


class ProjectMessageRequest(BaseModel):
    message: str = Field(..., min_length=1, description="项目内追加的用户消息")


class ProjectMessageResponse(BaseModel):
    project_id: str
    user_message: ProjectConversationEntry
    team_response: list[ProjectConversationEntry]
    conversation_history: list[ProjectConversationEntry]
    final_plan: RequirementAnalysisResponse


class DebugCompareRequest(BaseModel):
    message: str = Field(..., min_length=1, description="用户输入的群聊需求文本")


class DebugCompareResponse(BaseModel):
    rule_parse: ParsedRequirement
    enhanced_parse: ParsedRequirement
    rule_team_conversation: SimulateTeamResponse
    enhanced_team_conversation: SimulateTeamResponse
    differences_summary: list[str]
    quality_score: int = Field(..., ge=0, le=100)
    reasons: list[str]


class LLMSettingsRequest(BaseModel):
    use_llm: bool = False
    provider: LLMProviderName = "rule"
    model: str = Field(default="gpt-4.1-mini", min_length=1)
    api_key: str | None = None


class LLMSettingsResponse(BaseModel):
    use_llm: bool
    provider: LLMProviderName
    model: str
    api_key: str | None = None
    has_api_key: bool = False
    api_key_source: Literal["none", "env", "saved"] = "none"


class LLMConnectionTestResponse(BaseModel):
    ok: bool
    provider: LLMProviderName
    model: str
    message: str


class AgentDeliverableResponse(BaseModel):
    scenario: Literal[
        "marketing",
        "risk_control",
        "customer_ops",
        "bank_general",
        "ecommerce",
        "generic",
    ]
    bank_business_scene: Literal[
        "marketing",
        "risk_control",
        "customer_ops",
        "bank_general",
        "ecommerce",
        "generic",
    ]
    prototype_filename: str
    agent_name: str
    agent_goal: str
    agent_capabilities: list[str]
    input_schema: dict[str, object]
    output_schema: dict[str, object]
    workflow_steps: list[str]
    sample_prompt: str
    sample_response: dict[str, object]
    implementation_plan: list[str]
    prototype_code: str


class CodeWorkspaceGenerateRequest(BaseModel):
    run_tests: bool = False


class CodeWorkspaceTestResult(BaseModel):
    ok: bool
    command: list[str]
    exit_code: int
    stdout: str = ""
    stderr: str = ""


class CodeWorkspaceResponse(BaseModel):
    project_id: str
    output_dir: str
    files: list[str]
    download_url: str
    test_result: CodeWorkspaceTestResult | None = None
    execution_logs: list[ExecutionLogEntry] = Field(default_factory=list)
