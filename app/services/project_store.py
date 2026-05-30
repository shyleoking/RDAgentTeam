from __future__ import annotations

import os
import random
import time
from threading import Lock, Thread
from uuid import uuid4

from app.schemas.agent import (
    DailyFollowupMessage,
    ExecutionLogEntry,
    ExecutionState,
    ProjectConversationEntry,
    ProjectDeleteResponse,
    ProjectDetailResponse,
    ProjectListResponse,
    ProjectMessageResponse,
    ProjectResponse,
    ProjectSummary,
    RequirementAnalysisResponse,
    TaskItem,
    TaskStatus,
    TaskStatusUpdateResponse,
    utc_now,
    WeeklyReport,
)
from app.services import project_repository
from app.services.agent_builder import generate_agent_deliverable
from app.services.rule_engine import (
    generate_daily_followup_messages,
    generate_gantt_items,
    generate_weekly_report,
)


class ProjectNotFoundError(KeyError):
    pass


class TaskNotFoundError(KeyError):
    pass


_PROJECTS: dict[str, ProjectDetailResponse] = {}
_LOCK = Lock()
_SIMULATION_THREADS: set[str] = set()


def create_project(message: str) -> ProjectResponse:
    from app.services.llm_client import simulate_team_conversation

    simulation = simulate_team_conversation(message)
    project_id = f"proj_{uuid4().hex[:12]}"
    now = utc_now()
    record = ProjectDetailResponse(
        project_id=project_id,
        message=message,
        project_name=_derive_project_name(simulation.final_plan, message),
        created_at=now,
        updated_at=now,
        team_conversation=simulation.conversation_logs,
        conversation_history=_initial_conversation_history(
            message,
            simulation.conversation_logs,
        ),
        final_plan=simulation.final_plan,
    )

    with _LOCK:
        _PROJECTS[project_id] = record
        _save_projects_locked()

    if _simulation_auto_start_enabled():
        start_project_simulation(project_id)

    return _project_response(record)


def list_projects() -> ProjectListResponse:
    with _LOCK:
        summaries = [
            _project_summary(record)
            for record in sorted(
                _PROJECTS.values(),
                key=lambda item: item.updated_at,
                reverse=True,
            )
        ]
    return ProjectListResponse(projects=summaries)


def get_project(project_id: str) -> ProjectDetailResponse:
    return _get_record(project_id)


def delete_project(project_id: str) -> ProjectDeleteResponse:
    with _LOCK:
        if project_id not in _PROJECTS:
            raise ProjectNotFoundError(project_id)
        del _PROJECTS[project_id]
        _save_projects_locked()

    return ProjectDeleteResponse(project_id=project_id)


def update_task_status(
    project_id: str,
    task_id: str,
    status: TaskStatus,
) -> TaskStatusUpdateResponse:
    with _LOCK:
        record = _PROJECTS.get(project_id)
        if record is None:
            raise ProjectNotFoundError(project_id)

        updated_task: TaskItem | None = None
        updated_tasks: list[TaskItem] = []
        for task in record.final_plan.task_breakdown:
            if task.id == task_id:
                updated_task = task.model_copy(update={"status": status})
                updated_tasks.append(updated_task)
            else:
                updated_tasks.append(task)

        if updated_task is None:
            raise TaskNotFoundError(task_id)

        updated_record = record.model_copy(
            update={
                "final_plan": _refresh_plan(record.final_plan, updated_tasks),
                "updated_at": utc_now(),
            }
        )
        _PROJECTS[project_id] = updated_record
        _save_projects_locked()

    return TaskStatusUpdateResponse(project_id=project_id, task=updated_task)


def update_workspace_related_tasks(
    project_id: str,
    status: TaskStatus,
) -> ProjectDetailResponse:
    with _LOCK:
        record = _PROJECTS.get(project_id)
        if record is None:
            raise ProjectNotFoundError(project_id)

        updated_tasks = [
            task.model_copy(update={"status": status})
            if _is_workspace_related_task(task)
            else task
            for task in record.final_plan.task_breakdown
        ]
        updated_record = record.model_copy(
            update={
                "final_plan": _refresh_plan(record.final_plan, updated_tasks),
                "execution_state": "completed" if status == "done" else "blocked",
                "execution_progress": 100 if status == "done" else record.execution_progress,
                "updated_at": utc_now(),
            }
        )
        _PROJECTS[project_id] = updated_record
        _save_projects_locked()
        return updated_record


def start_project_simulation(project_id: str) -> None:
    with _LOCK:
        if project_id in _SIMULATION_THREADS:
            return
        if project_id not in _PROJECTS:
            raise ProjectNotFoundError(project_id)
        _SIMULATION_THREADS.add(project_id)

    thread = Thread(target=_run_project_simulation, args=(project_id,), daemon=True)
    thread.start()


def add_project_message(project_id: str, message: str) -> ProjectMessageResponse:
    clean_message = " ".join(message.strip().split())
    with _LOCK:
        record = _PROJECTS.get(project_id)
        if record is None:
            raise ProjectNotFoundError(project_id)

        next_turn = _next_turn(record.conversation_history)
        user_message = ProjectConversationEntry(
            turn=next_turn,
            speaker="user",
            role_name="用户",
            content=clean_message,
        )
        team_response = _generate_followup_team_response(
            clean_message,
            record.final_plan,
            start_turn=next_turn + 1,
        )
        updated_history = [
            *record.conversation_history,
            user_message,
            *team_response,
        ]
        updated_plan = _append_plan_suggestion(record.final_plan, clean_message)
        updated_record = record.model_copy(
            update={
                "conversation_history": updated_history,
                "final_plan": updated_plan,
                "updated_at": utc_now(),
            }
        )
        _PROJECTS[project_id] = updated_record
        _save_projects_locked()

    return ProjectMessageResponse(
        project_id=project_id,
        user_message=user_message,
        team_response=team_response,
        conversation_history=updated_history,
        final_plan=updated_plan,
    )


def get_project_followups(project_id: str) -> list[DailyFollowupMessage]:
    record = _get_record(project_id)
    return generate_daily_followup_messages(record.final_plan.task_breakdown)


def get_project_weekly_report(project_id: str) -> WeeklyReport:
    record = _get_record(project_id)
    return generate_weekly_report(
        record.final_plan.task_breakdown,
        record.final_plan.clarification_questions,
    )


def clear_projects() -> None:
    with _LOCK:
        _PROJECTS.clear()
        _SIMULATION_THREADS.clear()
        _save_projects_locked()


def load_projects_from_repository() -> None:
    projects = project_repository.load_projects()
    with _LOCK:
        _PROJECTS.clear()
        _PROJECTS.update({project.project_id: project for project in projects})


def _get_record(project_id: str) -> ProjectDetailResponse:
    with _LOCK:
        record = _PROJECTS.get(project_id)
    if record is None:
        raise ProjectNotFoundError(project_id)
    return record


def _run_project_simulation(project_id: str) -> None:
    try:
        _advance_project(
            project_id,
            role="Project Manager",
            action="确认交付目标",
            message="Project Manager 确认交付目标，拆分研发执行节奏。",
            execution_state="running",
            progress=0,
            task_updates={"project_manager": "in_progress"},
        )
        _sleep_simulation_interval()
        _advance_project(
            project_id,
            role="Data Analyst",
            action="分析业务数据口径",
            message="Data Analyst 正在确认输入数据、指标口径和样例数据。",
            progress=20,
            task_updates={
                "project_manager": "done",
                "data_analyst": "in_progress",
            },
        )
        _sleep_simulation_interval()
        filename = _prototype_filename(project_id)
        _advance_project(
            project_id,
            role="Backend Agent",
            action="生成 Agent 原型",
            message=f"Backend Agent 正在生成 {filename}。",
            progress=40,
            task_updates={
                "data_analyst": "done",
                "backend": "in_progress",
            },
        )
        _sleep_simulation_interval()
        _advance_project(
            project_id,
            role="Backend Agent",
            action="完成系统开发",
            message=f"Backend Agent 已生成 {filename} 原型和接口契约，等待 QA 验证。",
            progress=60,
            task_updates={
                "frontend": "in_progress",
                "designer": "in_progress",
            },
        )
        _sleep_simulation_interval()
        _advance_project(
            project_id,
            role="Frontend Agent",
            action="刷新工作台展示",
            message="Frontend Agent 正在刷新任务状态、完成率和 Agent Builder 展示。",
            progress=60,
            task_updates={
                "frontend": "done",
                "designer": "done",
            },
        )
        _sleep_simulation_interval()
        _advance_project(
            project_id,
            role="QA Agent",
            action="运行测试",
            message="QA Agent 正在运行测试。",
            progress=60,
            status="running",
        )
        _sleep_simulation_interval()
        _advance_project(
            project_id,
            role="QA Agent",
            action="发现测试失败",
            message="QA Agent 发现测试失败：生成的原型输出缺少预期字段，进入自动修复重试。",
            status="failed",
            execution_state="retrying",
            progress=60,
            task_updates={"backend": "blocked"},
        )
        _sleep_simulation_interval()
        _advance_project(
            project_id,
            role="Backend Agent",
            action="正在修复问题",
            message=(
                "Backend Agent 正在修复问题。修复日志：补齐原型报告字段，"
                "同步推荐动作输出，并保持接口契约不变。"
            ),
            status="retrying",
            execution_state="retrying",
            progress=80,
            task_updates={"backend": "in_progress"},
        )
        _sleep_simulation_interval()
        _advance_project(
            project_id,
            role="QA Agent",
            action="重新运行测试",
            message="QA Agent 重新运行测试，验证修复后的原型输出。",
            status="retrying",
            execution_state="retrying",
            progress=80,
        )
        _sleep_simulation_interval()
        _advance_project(
            project_id,
            role="QA Agent",
            action="测试通过",
            message="✅ QA Agent 测试通过。",
            status="success",
            progress=100,
            task_status="done",
            all_tasks=True,
        )
        _advance_project(
            project_id,
            role="QA Agent",
            action="Self-healing completed",
            message="✅ Self-healing completed",
            status="success",
            progress=100,
        )
        _advance_project(
            project_id,
            role="Project Manager",
            action="更新周报",
            message="Project Manager 更新周报，并总结本轮交付结果。",
            status="success",
            execution_state="completed",
            progress=100,
        )
    finally:
        with _LOCK:
            _SIMULATION_THREADS.discard(project_id)


def _advance_project(
    project_id: str,
    role: str,
    action: str,
    message: str,
    status: str = "done",
    execution_state: ExecutionState | None = None,
    progress: int | None = None,
    task_roles: list[str] | None = None,
    task_status: TaskStatus | None = None,
    task_updates: dict[str, TaskStatus] | None = None,
    all_tasks: bool = False,
) -> None:
    with _LOCK:
        record = _PROJECTS.get(project_id)
        if record is None:
            return

        tasks = record.final_plan.task_breakdown
        if all_tasks and task_status is not None:
            tasks = [
                task.model_copy(update={"status": task_status})
                for task in tasks
            ]
        elif task_updates is not None:
            tasks = [
                task.model_copy(update={"status": task_updates[task.role]})
                if task.role in task_updates
                else task
                for task in tasks
            ]
        elif task_status is not None:
            tasks = [
                task.model_copy(update={"status": task_status})
                if task_roles is not None and task.role in task_roles
                else task
                for task in tasks
            ]

        timeline = [
            *record.execution_timeline,
            ExecutionLogEntry(
                role=role,
                action=action,
                message=message,
                status=status,  # type: ignore[arg-type]
            ),
        ]
        updated_record = record.model_copy(
            update={
                "final_plan": _refresh_plan(record.final_plan, tasks),
                "execution_state": execution_state or record.execution_state,
                "execution_progress": progress if progress is not None else record.execution_progress,
                "execution_timeline": timeline,
                "updated_at": utc_now(),
            }
        )
        _PROJECTS[project_id] = updated_record
        _save_projects_locked()


def _prototype_filename(project_id: str) -> str:
    with _LOCK:
        record = _PROJECTS.get(project_id)
    if record is None:
        return "agent.py"
    return generate_agent_deliverable(record).prototype_filename


def _simulation_auto_start_enabled() -> bool:
    value = os.getenv("RD_AGENT_SIMULATION_AUTO_START", "true")
    return value.strip().lower() in {"1", "true", "yes", "y", "on"}


def _sleep_simulation_interval() -> None:
    configured = os.getenv("RD_AGENT_SIMULATION_INTERVAL_SECONDS")
    if configured:
        try:
            time.sleep(max(0.0, float(configured)))
            return
        except ValueError:
            pass
    time.sleep(random.uniform(2, 4))


def _refresh_plan(
    plan: RequirementAnalysisResponse,
    tasks: list[TaskItem],
) -> RequirementAnalysisResponse:
    return plan.model_copy(
        update={
            "task_breakdown": tasks,
            "gantt_items": generate_gantt_items(tasks),
            "daily_followup_messages": generate_daily_followup_messages(tasks),
            "weekly_report": generate_weekly_report(tasks, plan.clarification_questions),
        }
    )


def _is_workspace_related_task(task: TaskItem) -> bool:
    if task.role == "backend":
        return True
    text = f"{task.title} {task.description}"
    return any(keyword in text for keyword in ["原型", "代码", "API", "接口", "测试", "交付物"])


def _project_response(record: ProjectDetailResponse) -> ProjectResponse:
    return ProjectResponse(
        project_id=record.project_id,
        team_conversation=record.team_conversation,
        conversation_history=record.conversation_history,
        final_plan=record.final_plan,
        execution_state=record.execution_state,
        execution_progress=record.execution_progress,
        execution_timeline=record.execution_timeline,
    )


def _save_projects_locked() -> None:
    project_repository.save_projects(_PROJECTS.values())


def _derive_project_name(plan: RequirementAnalysisResponse, message: str) -> str:
    summary = " ".join(plan.requirement_summary.split())
    if summary:
        return summary[:40]
    return " ".join(message.split())[:40] or "未命名项目"


def _project_summary(record: ProjectDetailResponse) -> ProjectSummary:
    tasks = record.final_plan.task_breakdown
    return ProjectSummary(
        project_id=record.project_id,
        project_name=record.project_name or _derive_project_name(
            record.final_plan,
            record.message,
        ),
        created_at=record.created_at,
        updated_at=record.updated_at,
        task_count=len(tasks),
        done_count=sum(1 for task in tasks if task.status == "done"),
        blocked_count=sum(1 for task in tasks if task.status == "blocked"),
    )


def _initial_conversation_history(
    message: str,
    conversation_logs: list,
) -> list[ProjectConversationEntry]:
    history = [
        ProjectConversationEntry(
            turn=1,
            speaker="user",
            role_name="用户",
            content=message,
        )
    ]
    for index, log in enumerate(conversation_logs, start=2):
        history.append(
            ProjectConversationEntry(
                turn=index,
                speaker=log.role,
                role_name=log.role_name,
                content=log.content,
            )
        )
    return history


def _next_turn(history: list[ProjectConversationEntry]) -> int:
    if not history:
        return 1
    return max(item.turn for item in history) + 1


def _generate_followup_team_response(
    message: str,
    final_plan: RequirementAnalysisResponse,
    start_turn: int,
) -> list[ProjectConversationEntry]:
    active_tasks = [
        task.title
        for task in final_plan.task_breakdown
        if task.status in {"todo", "in_progress", "blocked"}
    ][:3]
    task_hint = "、".join(active_tasks) if active_tasks else "当前任务清单"
    message_hint = message[:80]

    response_specs = [
        (
            "project_manager",
            "项目经理",
            f"收到补充信息：{message_hint}。我会把它纳入项目跟进，并优先检查范围、排期和验收标准是否需要调整。",
        ),
        (
            "data_analyst",
            "数据分析",
            f"从数据角度看，需要确认这条补充信息是否影响数据口径、目标客群或指标计算，尤其要同步到 {task_hint}。",
        ),
        (
            "backend",
            "后端",
            "从实现角度看，需要确认是否新增字段、接口参数或状态流转逻辑；如果只是补充说明，可以先记录到项目建议中。",
        ),
        (
            "frontend",
            "前端",
            "从展示角度看，这条消息应在项目对话历史中可见，并提示团队关注对应任务状态和后续跟进内容。",
        ),
    ]
    return [
        ProjectConversationEntry(
            turn=start_turn + index,
            speaker=speaker,
            role_name=role_name,
            content=content,
        )
        for index, (speaker, role_name, content) in enumerate(response_specs)
    ]


def _append_plan_suggestion(
    final_plan: RequirementAnalysisResponse,
    message: str,
) -> RequirementAnalysisResponse:
    suggestion = f"追加建议：根据用户补充信息“{message[:80]}”，项目经理需要确认是否影响任务范围、数据口径或验收标准。"
    if suggestion in final_plan.clarification_questions:
        return final_plan

    updated_questions = [*final_plan.clarification_questions, suggestion]
    refreshed_report = generate_weekly_report(
        final_plan.task_breakdown,
        updated_questions,
    )
    return final_plan.model_copy(
        update={
            "clarification_questions": updated_questions,
            "weekly_report": refreshed_report,
        }
    )


load_projects_from_repository()
