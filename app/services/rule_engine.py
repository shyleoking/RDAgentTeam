from __future__ import annotations

from collections import defaultdict
from datetime import date, timedelta

from app.schemas.agent import (
    BankingAnalysisPlan,
    BankingMarketingAgentPlan,
    BankingMarketingScenarioResponse,
    DailyFollowupMessage,
    GanttItem,
    ParsedRequirement,
    RequirementAnalysisResponse,
    Role,
    RoleAssignmentItem,
    SimulateTeamResponse,
    TaskItem,
    TeamConversationLog,
    WeeklyReport,
)

ROLE_ORDER: list[Role] = [
    "frontend",
    "backend",
    "designer",
    "data_analyst",
    "project_manager",
]

ROLE_NAMES: dict[Role, str] = {
    "frontend": "前端",
    "backend": "后端",
    "designer": "设计",
    "data_analyst": "数据分析",
    "project_manager": "项目经理",
}

ROLE_RESPONSIBILITIES: dict[Role, list[str]] = {
    "frontend": ["实现用户界面", "接入后端 API", "展示任务、甘特图和报告结果"],
    "backend": ["设计 API", "组织业务数据结构", "封装规则版分析服务"],
    "designer": ["梳理信息架构", "设计关键页面流程", "统一交付物表达"],
    "data_analyst": ["确认数据口径", "设计分析方法", "输出业务洞察和指标体系"],
    "project_manager": ["确认范围", "拆解计划", "跟进风险、进度和周报"],
}


def parse_requirement(conversation: str, project_name: str | None = None) -> ParsedRequirement:
    message = _normalize_message(conversation)
    is_banking = _is_banking_marketing(message)
    project_label = project_name or ("银行营销活动分析与执行" if is_banking else "开发团队智能体 MVP")

    if is_banking:
        return ParsedRequirement(
            summary=(
                f"{project_label}：围绕银行营销活动完成客户分析、策略设计、执行任务拆解、"
                "甘特图排期、每日催办话术和周报生成。"
            ),
            goals=[
                "识别适合营销触达的目标客户",
                "设计银行营销活动分析方案和执行计划",
                "把需求拆解为前端、后端、设计、数据分析、项目经理任务",
                "生成项目管理所需的甘特图、催办话术和周报",
            ],
            constraints=[
                "客户数据字段、脱敏规则和使用权限需要确认",
                "营销触达内容需要满足银行合规要求",
                "MVP 阶段先使用规则模板生成结果，不接入真实 LLM",
            ],
            risks=[
                "数据质量不足会影响客户分层和营销判断",
                "缺少历史活动数据时，转化效果只能先用假设口径评估",
                "业务目标不清晰会导致任务拆解和验收标准漂移",
            ],
            questions=[
                "本次营销活动的核心目标是转化、活跃、交叉销售还是客户召回？",
                "可用数据包含哪些字段，是否有历史触达和转化结果？",
                "触达渠道、权益包和合规边界是否已经确认？",
                "项目期望上线或交付的具体日期是什么？",
            ],
        )

    return ParsedRequirement(
        summary=(
            f"{project_label}：将群聊式需求转化为结构化项目计划，并输出任务、角色分配、"
            "甘特图、每日催办话术和周报。原始需求摘要：{message[:120]}"
        ),
        goals=[
            "解析群聊需求并提炼项目目标",
            "拆解任务并分配到团队角色",
            "生成甘特图、催办话术和周报",
            "保持 API 输出结构稳定，方便后续前端和 LLM 接入",
        ],
        constraints=[
            "MVP 阶段先使用规则模板生成结果",
            "暂不接入真实 LLM、数据库和权限系统",
            "所有接口需要返回可被前端直接消费的 JSON",
        ],
        risks=[
            "规则模板对复杂需求的理解能力有限",
            "未确认项目周期时，排期只能使用默认工期估算",
            "角色任务需要后续结合真实团队能力继续校准",
        ],
        questions=[
            "MVP 的首要演示场景是什么？",
            "是否有固定交付日期和里程碑？",
            "任务输出需要偏产品演示、开发排期还是客户交付方案？",
        ],
    )


def break_down_tasks(requirement_summary: str, roles: list[Role] | None = None) -> list[TaskItem]:
    is_banking = _is_banking_marketing(requirement_summary)
    tasks = _banking_tasks() if is_banking else _generic_mvp_tasks()
    if roles:
        tasks = [task for task in tasks if task.role in roles]
        task_ids = {task.id for task in tasks}
        tasks = [
            task.model_copy(
                update={
                    "dependencies": [
                        dependency for dependency in task.dependencies if dependency in task_ids
                    ]
                }
            )
            for task in tasks
        ]
    return tasks


def assign_roles(tasks: list[TaskItem]) -> list[RoleAssignmentItem]:
    task_ids_by_role: dict[Role, list[str]] = defaultdict(list)
    for task in tasks:
        task_ids_by_role[task.role].append(task.id)

    return [
        RoleAssignmentItem(
            role=role,
            role_name=ROLE_NAMES[role],
            responsibilities=ROLE_RESPONSIBILITIES[role],
            task_ids=task_ids_by_role.get(role, []),
        )
        for role in ROLE_ORDER
    ]


def generate_gantt_items(
    tasks: list[TaskItem] | None = None,
    start_date: date | None = None,
) -> list[GanttItem]:
    planned_tasks = tasks or _generic_mvp_tasks()
    base_date = start_date or date.today()
    task_ids = {task.id for task in planned_tasks}
    end_dates: dict[str, date] = {}
    items: list[GanttItem] = []

    for task in planned_tasks:
        dependencies = [dependency for dependency in task.dependencies if dependency in task_ids]
        known_dependency_end_dates = [
            end_dates[dependency] for dependency in dependencies if dependency in end_dates
        ]
        task_start_date = (
            max(known_dependency_end_dates) + timedelta(days=1)
            if known_dependency_end_dates
            else base_date
        )
        task_end_date = task_start_date + timedelta(days=task.estimated_days - 1)
        end_dates[task.id] = task_end_date
        items.append(
            GanttItem(
                id=task.id,
                name=task.title,
                owner_role=task.role,
                start_date=task_start_date,
                end_date=task_end_date,
                progress=_progress_for_status(task.status),
                dependencies=dependencies,
            )
        )

    return items


def generate_daily_followup_messages(
    tasks: list[TaskItem] | None = None,
) -> list[DailyFollowupMessage]:
    planned_tasks = tasks or _generic_mvp_tasks()
    messages: list[DailyFollowupMessage] = []

    for task in planned_tasks:
        tone = _followup_tone(task)
        content = (
            f"请今天同步【{task.title}】的进展，包括已完成内容、当前阻塞和下一步计划。"
            "如果需要其他角色配合，请直接写清楚依赖事项和期望完成时间。"
        )
        if tone == "risk":
            content = (
                f"【风险提醒】{task.title} 是高优先级且存在前置依赖，请优先确认阻塞是否解除，"
                "并同步是否会影响整体排期。"
            )
        elif tone == "delayed":
            content = (
                f"【延期提醒】{task.title} 当前仍未完成，请今天给出剩余工作、预计完成时间和需要协助的事项。"
            )

        messages.append(
            DailyFollowupMessage(
                task_id=task.id,
                role=task.role,
                tone=tone,
                content=content,
            )
        )

    return messages


def generate_weekly_report(
    tasks: list[TaskItem] | None = None,
    questions: list[str] | None = None,
    week: str | None = None,
) -> WeeklyReport:
    planned_tasks = tasks or _generic_mvp_tasks()
    current_week = week or _current_week_label()

    completed = [
        task.title for task in planned_tasks if task.status == "done"
    ] or [
        "完成规则版需求解析、任务拆解和角色分配设计",
        "完成甘特图、每日催办话术和周报 JSON 结构设计",
    ]
    in_progress = [
        task.title
        for task in planned_tasks
        if task.status in {"todo", "in_progress"} and task.priority in {"high", "medium"}
    ][:5]
    risks = [task.title for task in planned_tasks if task.status == "blocked"]
    risks.extend((questions or [])[:3])
    if not risks:
        risks = ["项目关键数据、时间计划和验收口径仍需业务方确认"]

    return WeeklyReport(
        week=current_week,
        completed=completed,
        in_progress=in_progress,
        risks=risks,
        next_week_plan=[task.title for task in planned_tasks[2:7]],
    )


def generate_banking_marketing_scenario() -> BankingMarketingScenarioResponse:
    return BankingMarketingScenarioResponse(
        analysis_plan=BankingAnalysisPlan(
            data_scope=[
                "客户基础信息",
                "账户与产品持有情况",
                "信用卡消费与交易行为",
                "历史营销触达记录",
                "权益领取与使用记录",
            ],
            methods=[
                "客户价值分层",
                "消费行为与权益偏好分析",
                "营销响应率分析",
                "转化漏斗分析",
                "活动 ROI 评估",
            ],
            metrics=[
                "触达率",
                "点击率",
                "转化率",
                "客单价",
                "活动 ROI",
                "目标客群活跃提升率",
            ],
        ),
        execution_tasks=_banking_execution_tasks(),
    )


def generate_banking_marketing_agent_plan() -> BankingMarketingAgentPlan:
    scenario = generate_banking_marketing_scenario()
    return BankingMarketingAgentPlan(
        objective="为银行营销活动提供客户分析、策略设计、执行拆解和效果评估方案。",
        data_scope=scenario.analysis_plan.data_scope,
        analysis_methods=scenario.analysis_plan.methods,
        execution_tasks=scenario.execution_tasks,
        success_metrics=scenario.analysis_plan.metrics,
        risks=[
            "客户数据质量或字段口径不一致会影响分析准确性",
            "营销触达需要满足银行合规和隐私要求",
            "缺少历史活动数据时，响应率预测只能先用规则假设",
        ],
    )


def analyze_requirement(message: str) -> RequirementAnalysisResponse:
    parsed = parse_requirement(message)
    tasks = break_down_tasks(parsed.summary)
    return RequirementAnalysisResponse(
        requirement_summary=parsed.summary,
        clarification_questions=parsed.questions,
        task_breakdown=tasks,
        role_assignment=assign_roles(tasks),
        gantt_items=generate_gantt_items(tasks),
        daily_followup_messages=generate_daily_followup_messages(tasks),
        weekly_report=generate_weekly_report(tasks, parsed.questions),
        banking_marketing_agent_plan=generate_banking_marketing_agent_plan(),
    )


def simulate_team_conversation(message: str) -> SimulateTeamResponse:
    parsed = parse_requirement(message)
    final_plan = analyze_requirement(message)
    banking_plan = final_plan.banking_marketing_agent_plan
    is_banking = _is_banking_marketing(message)
    data_requirements = (
        banking_plan.data_scope[:5]
        if is_banking
        else [
            "原始群聊需求文本",
            "项目目标与交付物清单",
            "团队角色与可用工期",
            "关键里程碑和验收标准",
            "已有业务数据或客户输入材料",
        ]
    )

    conversation_logs = [
        TeamConversationLog(
            step=1,
            role="project_manager",
            role_name=ROLE_NAMES["project_manager"],
            content=(
                "我先确认范围："
                + "；".join(parsed.questions[:3])
                + "。确认后我会把需求拆成可执行任务和排期。"
            ),
        ),
        TeamConversationLog(
            step=2,
            role="data_analyst",
            role_name=ROLE_NAMES["data_analyst"],
            content=(
                "数据侧需要先确认可用数据、字段口径和历史结果。建议准备："
                + "、".join(data_requirements)
                + "，并明确脱敏和合规要求。"
            ),
        ),
        TeamConversationLog(
            step=3,
            role="backend",
            role_name=ROLE_NAMES["backend"],
            content=(
                "后端需要确认接口边界：输入只收群聊文本，还是还要接收项目名称、开始日期和角色列表；"
                "输出会保持结构化 JSON，包含需求摘要、任务、角色分配、甘特图、催办话术和周报。"
            ),
        ),
        TeamConversationLog(
            step=4,
            role="frontend",
            role_name=ROLE_NAMES["frontend"],
            content=(
                "前端展示需要按模块组织结果：顶部展示需求摘要和待确认问题，中间展示任务表和角色分配，"
                "下方展示甘特图、每日催办话术、周报和银行营销分析方案。"
            ),
        ),
        TeamConversationLog(
            step=5,
            role="project_manager",
            role_name=ROLE_NAMES["project_manager"],
            content=(
                f"汇总：本次需求可先按 {len(final_plan.task_breakdown)} 个任务推进，"
                f"覆盖 {len(final_plan.role_assignment)} 类角色；当前优先确认业务目标、数据口径、"
                "交付日期和验收标准，然后进入规则版 MVP 实现。"
            ),
        ),
    ]

    return SimulateTeamResponse(
        conversation_logs=conversation_logs,
        final_plan=final_plan,
    )


def _normalize_message(message: str) -> str:
    return " ".join(message.strip().split())


def _is_banking_marketing(message: str) -> bool:
    keywords = ["银行", "营销", "信用卡", "客户", "活动", "权益", "转化", "ROI"]
    return sum(1 for keyword in keywords if keyword in message) >= 2


def _progress_for_status(status: str) -> int:
    if status == "done":
        return 100
    if status == "in_progress":
        return 50
    return 0


def _followup_tone(task: TaskItem) -> str:
    if task.status == "blocked":
        return "delayed"
    if task.priority == "high" and task.dependencies:
        return "risk"
    return "normal"


def _current_week_label() -> str:
    year, week, _ = date.today().isocalendar()
    return f"{year}-W{week:02d}"


def _generic_mvp_tasks() -> list[TaskItem]:
    return [
        TaskItem(
            id="T001",
            title="确认需求范围与 MVP 边界",
            description="从群聊需求中提炼业务目标、交付物、限制条件和待确认问题。",
            role="project_manager",
            priority="high",
            estimated_days=1,
            dependencies=[],
            acceptance_criteria=["完成需求摘要、目标和待确认问题列表"],
        ),
        TaskItem(
            id="T002",
            title="设计规则版需求解析服务",
            description="用模板和关键词规则生成结构化需求分析结果。",
            role="backend",
            priority="high",
            estimated_days=2,
            dependencies=["T001"],
            acceptance_criteria=["接口可以返回稳定 JSON 结构"],
        ),
        TaskItem(
            id="T003",
            title="定义任务拆解与角色分配模板",
            description="沉淀前端、后端、设计、数据分析、项目经理的任务模板。",
            role="project_manager",
            priority="high",
            estimated_days=1,
            dependencies=["T001"],
            acceptance_criteria=["每个角色至少有一个明确任务"],
        ),
        TaskItem(
            id="T004",
            title="设计数据分析任务模板",
            description="为客户分析类需求提供数据范围、分析方法和指标模板。",
            role="data_analyst",
            priority="medium",
            estimated_days=2,
            dependencies=["T001"],
            acceptance_criteria=["输出分析字段、方法和指标建议"],
        ),
        TaskItem(
            id="T005",
            title="设计结果展示结构",
            description="规划需求摘要、任务列表、甘特图、催办话术和周报的展示方式。",
            role="designer",
            priority="medium",
            estimated_days=1,
            dependencies=["T002"],
            acceptance_criteria=["形成清晰的信息层级和展示结构"],
        ),
        TaskItem(
            id="T006",
            title="实现前端对接预留页面",
            description="预留前端展示结构，便于后续接入 API 返回结果。",
            role="frontend",
            priority="low",
            estimated_days=2,
            dependencies=["T005"],
            acceptance_criteria=["页面结构可以承载接口返回字段"],
        ),
    ]


def _banking_tasks() -> list[TaskItem]:
    return [
        TaskItem(
            id="T001",
            title="确认银行营销活动目标与交付范围",
            description="梳理客户业务目标、目标客群、触达渠道、交付物和验收口径。",
            role="project_manager",
            priority="high",
            estimated_days=1,
            dependencies=[],
            acceptance_criteria=["确认活动目标、目标客群、交付物和项目边界"],
        ),
        TaskItem(
            id="T002",
            title="盘点客户数据字段与分析口径",
            description="确认客户基础信息、交易行为、信用卡消费、活动触达等数据范围。",
            role="data_analyst",
            priority="high",
            estimated_days=2,
            dependencies=["T001"],
            acceptance_criteria=["形成数据字段清单、口径说明和缺口列表"],
        ),
        TaskItem(
            id="T003",
            title="设计客户分层与营销机会分析方案",
            description="设计客户分层、权益偏好、转化漏斗和 ROI 评估方法。",
            role="data_analyst",
            priority="high",
            estimated_days=3,
            dependencies=["T002"],
            acceptance_criteria=["输出分析方法、指标体系和样例结论结构"],
        ),
        TaskItem(
            id="T004",
            title="设计分析结果 API 与响应结构",
            description="定义需求分析、任务拆解、甘特图、催办话术和周报的接口结构。",
            role="backend",
            priority="high",
            estimated_days=2,
            dependencies=["T001"],
            acceptance_criteria=["完成接口字段、响应结构和错误处理约定"],
        ),
        TaskItem(
            id="T005",
            title="设计项目工作台信息架构",
            description="规划需求摘要、任务列表、角色分配、甘特图和周报的展示结构。",
            role="designer",
            priority="medium",
            estimated_days=2,
            dependencies=["T001"],
            acceptance_criteria=["完成核心页面结构和关键模块布局"],
        ),
        TaskItem(
            id="T006",
            title="开发分析结果展示页面",
            description="实现前端页面展示需求摘要、任务拆解、角色分配和甘特图数据。",
            role="frontend",
            priority="medium",
            estimated_days=3,
            dependencies=["T004", "T005"],
            acceptance_criteria=["页面可展示接口返回的完整结构化结果"],
        ),
        TaskItem(
            id="T007",
            title="整理执行任务清单与每日跟进机制",
            description="将分析方案转化为执行任务，生成项目经理可直接使用的跟进话术。",
            role="project_manager",
            priority="medium",
            estimated_days=1,
            dependencies=["T003"],
            acceptance_criteria=["输出执行任务清单、催办话术和周报初稿"],
        ),
        TaskItem(
            id="T008",
            title="制定营销效果评估与复盘指标",
            description="定义触达率、点击率、转化率、客单价、ROI 等指标和复盘方式。",
            role="data_analyst",
            priority="medium",
            estimated_days=1,
            dependencies=["T003"],
            acceptance_criteria=["形成可用于活动复盘的指标清单和计算口径"],
        ),
    ]


def _banking_execution_tasks() -> list[TaskItem]:
    return [
        TaskItem(
            id="BM001",
            title="确认活动目标、目标客群和合规边界",
            description="明确本次银行营销活动的业务目标、客户范围、触达渠道和合规要求。",
            role="project_manager",
            priority="high",
            estimated_days=1,
            dependencies=[],
            acceptance_criteria=["活动目标、客群范围、渠道和限制条件均已确认"],
        ),
        TaskItem(
            id="BM002",
            title="完成客户分层与营销机会分析",
            description="基于客户价值、活跃度、消费行为和权益偏好识别重点营销人群。",
            role="data_analyst",
            priority="high",
            estimated_days=3,
            dependencies=["BM001"],
            acceptance_criteria=["输出客户分层结果、推荐客群和分析结论"],
        ),
        TaskItem(
            id="BM003",
            title="配置营销执行任务与触达节奏",
            description="将分析结果转化为活动名单、权益策略、触达话术和执行排期。",
            role="project_manager",
            priority="medium",
            estimated_days=2,
            dependencies=["BM002"],
            acceptance_criteria=["形成可执行的营销任务清单和排期"],
        ),
        TaskItem(
            id="BM004",
            title="设计活动效果复盘指标",
            description="定义触达率、点击率、转化率、客单价、ROI 和留存表现的复盘方式。",
            role="data_analyst",
            priority="medium",
            estimated_days=1,
            dependencies=["BM002"],
            acceptance_criteria=["复盘指标、计算口径和数据来源明确"],
        ),
    ]
