from __future__ import annotations

from app.schemas.agent import (
    DebugCompareResponse,
    ParsedRequirement,
    SimulateTeamResponse,
)
from app.services import llm_client, rule_engine


def compare_rule_and_enhanced_outputs(message: str) -> DebugCompareResponse:
    rule_parse = rule_engine.parse_requirement(message)
    enhanced_parse = llm_client.parse_requirement(message)
    rule_team_conversation = rule_engine.simulate_team_conversation(message)
    enhanced_team_conversation = llm_client.simulate_team_conversation(message)
    quality_score, reasons = _score_enhanced_output(
        rule_parse,
        enhanced_parse,
        rule_team_conversation,
        enhanced_team_conversation,
    )

    return DebugCompareResponse(
        rule_parse=rule_parse,
        enhanced_parse=enhanced_parse,
        rule_team_conversation=rule_team_conversation,
        enhanced_team_conversation=enhanced_team_conversation,
        differences_summary=_build_differences_summary(
            rule_parse,
            enhanced_parse,
            rule_team_conversation,
            enhanced_team_conversation,
        ),
        quality_score=quality_score,
        reasons=reasons,
    )


def _build_differences_summary(
    rule_parse: ParsedRequirement,
    enhanced_parse: ParsedRequirement,
    rule_team_conversation: SimulateTeamResponse,
    enhanced_team_conversation: SimulateTeamResponse,
) -> list[str]:
    summary_changed = rule_parse.summary != enhanced_parse.summary
    shared_questions = set(rule_parse.questions).intersection(enhanced_parse.questions)
    rule_roles = [log.role for log in rule_team_conversation.conversation_logs]
    enhanced_roles = [log.role for log in enhanced_team_conversation.conversation_logs]
    role_sequence_changed = rule_roles != enhanced_roles

    differences = [
        (
            "summary: enhanced output differs from rule output."
            if summary_changed
            else "summary: enhanced output matches rule output."
        ),
        (
            "questions: "
            f"rule={len(rule_parse.questions)}, "
            f"enhanced={len(enhanced_parse.questions)}, "
            f"shared={len(shared_questions)}."
        ),
        (
            "conversation_logs: "
            f"rule={len(rule_team_conversation.conversation_logs)}, "
            f"enhanced={len(enhanced_team_conversation.conversation_logs)}, "
            f"role_sequence={'changed' if role_sequence_changed else 'same'}."
        ),
        (
            "sources: "
            f"rule_parse={rule_parse.source}, "
            f"enhanced_parse={enhanced_parse.source}, "
            f"rule_team={rule_team_conversation.source}, "
            f"enhanced_team={enhanced_team_conversation.source}."
        ),
    ]

    if enhanced_parse.source == "rule_fallback" or enhanced_team_conversation.source == "rule_fallback":
        differences.append("fallback: enhanced path used rule fallback for at least one output.")

    return differences


def _score_enhanced_output(
    rule_parse: ParsedRequirement,
    enhanced_parse: ParsedRequirement,
    rule_team_conversation: SimulateTeamResponse,
    enhanced_team_conversation: SimulateTeamResponse,
) -> tuple[int, list[str]]:
    score = 0
    reasons: list[str] = []

    summary_score, summary_reason = _score_summary(rule_parse, enhanced_parse)
    questions_score, questions_reason = _score_questions(rule_parse, enhanced_parse)
    conversation_score, conversation_reason = _score_conversation(
        rule_team_conversation,
        enhanced_team_conversation,
    )
    tasks_score, tasks_reason = _score_tasks(
        rule_team_conversation,
        enhanced_team_conversation,
    )

    score += summary_score
    score += questions_score
    score += conversation_score
    score += tasks_score
    reasons.extend([summary_reason, questions_reason, conversation_reason, tasks_reason])

    return min(100, max(0, score)), reasons


def _score_summary(
    rule_parse: ParsedRequirement,
    enhanced_parse: ParsedRequirement,
) -> tuple[int, str]:
    enhanced_len = len(enhanced_parse.summary)
    rule_len = len(rule_parse.summary)
    if enhanced_parse.summary == rule_parse.summary:
        return 18, "summary清晰度：增强输出与规则输出一致，表达稳定但没有新增信息。"
    if 40 <= enhanced_len <= 180 and enhanced_len >= min(rule_len, 40):
        return 25, "summary清晰度：增强输出更完整，长度适中，能覆盖业务目标和交付方向。"
    if enhanced_len > 0:
        return 15, "summary清晰度：增强输出有摘要，但可能过短或过长。"
    return 0, "summary清晰度：增强输出缺少有效摘要。"


def _score_questions(
    rule_parse: ParsedRequirement,
    enhanced_parse: ParsedRequirement,
) -> tuple[int, str]:
    question_count = len(enhanced_parse.questions)
    shared_questions = set(rule_parse.questions).intersection(enhanced_parse.questions)
    if question_count >= 5 and len(shared_questions) < question_count:
        return 25, "questions合理性：增强输出提出了更多澄清问题，覆盖业务、数据和交付约束。"
    if question_count >= 3:
        return 18, "questions合理性：增强输出问题数量足够，能支持需求澄清。"
    if question_count > 0:
        return 10, "questions合理性：增强输出有问题列表，但覆盖面偏少。"
    return 0, "questions合理性：增强输出没有澄清问题。"


def _score_conversation(
    rule_team_conversation: SimulateTeamResponse,
    enhanced_team_conversation: SimulateTeamResponse,
) -> tuple[int, str]:
    expected_roles = [
        "project_manager",
        "data_analyst",
        "backend",
        "frontend",
        "project_manager",
    ]
    enhanced_logs = enhanced_team_conversation.conversation_logs
    enhanced_roles = [log.role for log in enhanced_logs]
    content_lengths = [len(log.content) for log in enhanced_logs]

    if enhanced_roles == expected_roles and all(length >= 25 for length in content_lengths):
        return 25, "对话真实性：增强输出保持了完整角色顺序，且每个角色都有较具体的发言。"
    if enhanced_roles == [log.role for log in rule_team_conversation.conversation_logs]:
        return 18, "对话真实性：增强输出保持了角色顺序，但发言细节仍可加强。"
    if enhanced_logs:
        return 10, "对话真实性：增强输出包含团队对话，但角色顺序或内容完整度不足。"
    return 0, "对话真实性：增强输出没有有效团队对话。"


def _score_tasks(
    rule_team_conversation: SimulateTeamResponse,
    enhanced_team_conversation: SimulateTeamResponse,
) -> tuple[int, str]:
    rule_tasks = rule_team_conversation.final_plan.task_breakdown
    enhanced_tasks = enhanced_team_conversation.final_plan.task_breakdown
    enhanced_roles = {task.role for task in enhanced_tasks}

    if len(enhanced_tasks) >= len(rule_tasks) and len(enhanced_roles) >= 4:
        return 25, "任务拆解完整度：增强输出任务数量充足，并覆盖多个团队角色。"
    if enhanced_tasks:
        return 18, "任务拆解完整度：增强输出包含任务拆解，但角色覆盖或数量仍可提升。"
    return 0, "任务拆解完整度：增强输出没有有效任务拆解。"
