from __future__ import annotations

import json
import urllib.error
import urllib.request
from typing import Any, Protocol, TypeVar

from pydantic import BaseModel, ValidationError

from app.core.config import Settings, get_effective_api_key, get_settings
from app.schemas.agent import ParsedRequirement, SimulateTeamResponse
from app.services import rule_engine

TModel = TypeVar("TModel", bound=BaseModel)


class LLMProvider(Protocol):
    def generate_json(self, system_prompt: str, user_prompt: str) -> str:
        pass


class _ChatCompletionsProvider:
    api_url = ""

    def __init__(self, settings: Settings) -> None:
        self.settings = settings

    @property
    def api_key(self) -> str | None:
        return get_effective_api_key(self.settings)

    def generate_json(self, system_prompt: str, user_prompt: str) -> str:
        if not self.api_key:
            raise LLMUnavailableError(f"{self.settings.llm_provider} API key is not configured.")

        payload = {
            "model": self.settings.model,
            "messages": [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt},
            ],
            "temperature": 0.2,
            "response_format": {"type": "json_object"},
        }
        request = urllib.request.Request(
            self.api_url,
            data=json.dumps(payload, ensure_ascii=False).encode("utf-8"),
            headers={
                "Authorization": f"Bearer {self.api_key}",
                "Content-Type": "application/json",
            },
            method="POST",
        )
        with urllib.request.urlopen(request, timeout=45) as response:
            response_payload = json.loads(response.read().decode("utf-8"))

        return response_payload["choices"][0]["message"]["content"]


class OpenAIProvider(_ChatCompletionsProvider):
    api_url = "https://api.openai.com/v1/chat/completions"


class DashScopeProvider(_ChatCompletionsProvider):
    api_url = "https://dashscope.aliyuncs.com/compatible-mode/v1/chat/completions"


class MockProvider:
    def generate_json(self, system_prompt: str, user_prompt: str) -> str:
        if "Simulate this role sequence" in user_prompt:
            return _mock_simulate_team_json()
        return _mock_requirement_parse_json()


def parse_requirement(
    conversation: str,
    project_name: str | None = None,
) -> ParsedRequirement:
    settings = get_settings()
    if not _should_use_llm(settings):
        return _rule_parse_requirement(conversation, project_name, _inactive_source(settings))

    system_prompt = (
        "You are RD Agent Team's requirement parser. Return only valid JSON. "
        "Do not include Markdown fences or explanatory text."
    )
    user_prompt = (
        "Parse the user conversation into this JSON schema. "
        "All fields are required and must be Chinese strings or arrays of Chinese strings.\n"
        f"Schema:\n{_schema_json(ParsedRequirement)}\n"
        f"Project name: {project_name or ''}\n"
        f"Conversation:\n{conversation}"
    )

    try:
        provider = _get_provider(settings)
        content = provider.generate_json(system_prompt, user_prompt)
        parsed = _validate_json(content, ParsedRequirement)
        return parsed.model_copy(update={"source": _llm_success_source(settings)})
    except (
        LLMUnavailableError,
        ValidationError,
        KeyError,
        json.JSONDecodeError,
        urllib.error.URLError,
        TimeoutError,
        OSError,
    ):
        return _rule_parse_requirement(conversation, project_name, "rule_fallback")


def simulate_team_conversation(message: str) -> SimulateTeamResponse:
    settings = get_settings()
    if not _should_use_llm(settings):
        return _rule_simulate_team_conversation(message, _inactive_source(settings))

    system_prompt = (
        "You are RD Agent Team, a simulated software delivery team. "
        "Return only valid JSON. Do not include Markdown fences or explanatory text."
    )
    user_prompt = (
        "Simulate this role sequence exactly: project_manager, data_analyst, backend, "
        "frontend, project_manager. The final project_manager message must summarize the plan. "
        "Also produce a complete final_plan matching the schema.\n"
        f"Schema:\n{_schema_json(SimulateTeamResponse)}\n"
        f"User requirement:\n{message}"
    )

    try:
        provider = _get_provider(settings)
        content = provider.generate_json(system_prompt, user_prompt)
        simulation = _validate_json(content, SimulateTeamResponse)
        return simulation.model_copy(update={"source": _llm_success_source(settings)})
    except (
        LLMUnavailableError,
        ValidationError,
        KeyError,
        json.JSONDecodeError,
        urllib.error.URLError,
        TimeoutError,
        OSError,
    ):
        return _rule_simulate_team_conversation(message, "rule_fallback")


class LLMUnavailableError(RuntimeError):
    pass


def test_connection(settings: Settings) -> None:
    provider = _get_provider(settings)
    content = provider.generate_json(
        "Return only valid JSON. Do not include Markdown fences or explanatory text.",
        'Return exactly this JSON object: {"ok": true}.',
    )
    payload = json.loads(_strip_json_markdown(content))
    if not isinstance(payload, dict):
        raise LLMUnavailableError("LLM did not return a JSON object.")


def _should_use_llm(settings: Settings) -> bool:
    if settings.llm_provider == "rule":
        return False
    if not settings.use_llm:
        return False
    if settings.llm_provider == "mock" or settings.model == "mock":
        return True
    if settings.llm_provider == "openai":
        return bool(settings.openai_api_key)
    if settings.llm_provider == "dashscope":
        return bool(settings.dashscope_api_key)
    return False


def _get_provider(settings: Settings) -> LLMProvider:
    if settings.llm_provider == "mock" or settings.model == "mock":
        return MockProvider()
    if settings.llm_provider == "openai":
        return OpenAIProvider(settings)
    if settings.llm_provider == "dashscope":
        return DashScopeProvider(settings)
    raise LLMUnavailableError(f"Unsupported LLM provider: {settings.llm_provider}")


def _inactive_source(settings: Settings) -> str:
    return "rule_fallback" if settings.use_llm else "rule"


def _llm_success_source(settings: Settings) -> str:
    if settings.llm_provider == "mock" or settings.model == "mock":
        return "mock_llm"
    if settings.llm_provider == "dashscope":
        return "dashscope_llm"
    return "openai_llm"


def _rule_parse_requirement(
    conversation: str,
    project_name: str | None,
    source: str,
) -> ParsedRequirement:
    parsed = rule_engine.parse_requirement(conversation, project_name)
    return parsed.model_copy(update={"source": source})


def _rule_simulate_team_conversation(
    message: str,
    source: str,
) -> SimulateTeamResponse:
    simulation = rule_engine.simulate_team_conversation(message)
    return simulation.model_copy(update={"source": source})


def _validate_json(content: str, model: type[TModel]) -> TModel:
    return model.model_validate_json(_strip_json_markdown(content))


def _strip_json_markdown(content: str) -> str:
    stripped = content.strip()
    if not stripped.startswith("```"):
        return stripped

    lines = stripped.splitlines()
    if lines and lines[0].startswith("```"):
        lines = lines[1:]
    if lines and lines[-1].startswith("```"):
        lines = lines[:-1]
    return "\n".join(lines).strip()


def _schema_json(model: type[BaseModel]) -> str:
    schema: dict[str, Any] = model.model_json_schema()
    return json.dumps(schema, ensure_ascii=False, indent=2)


def _mock_requirement_parse_json() -> str:
    payload = {
        "summary": (
            "Mock LLM 增强解析：客户需要围绕银行营销活动完成需求澄清、客户数据分析、"
            "活动策略设计、团队任务拆解、排期跟进和周报输出。"
        ),
        "goals": [
            "确认银行营销活动的业务目标和目标客群",
            "识别适合权益包触达的客户分层",
            "形成数据分析方案、执行任务和验收指标",
            "生成项目经理可跟进的甘特图、催办话术和周报",
            "为后续接入真实 LLM 保持稳定的结构化输出",
        ],
        "constraints": [
            "客户数据字段、脱敏规则和使用权限需要业务方确认",
            "营销话术、权益配置和触达渠道需要满足银行合规要求",
            "MVP 阶段输出结构优先，复杂推理和真实投放系统后续迭代",
        ],
        "risks": [
            "历史触达和转化数据不足会影响推荐客群的可信度",
            "权益包策略不清晰会导致分析结论难以落地执行",
            "跨角色任务依赖未及时确认会影响整体排期",
        ],
        "questions": [
            "本次营销活动最核心的 KPI 是转化率、活跃提升、ROI，还是客户召回？",
            "当前可用数据是否包含客户画像、交易行为、权益领取和历史触达结果？",
            "是否已经确认触达渠道、频次限制、权益成本和合规审批流程？",
            "项目希望以演示原型、分析报告、接口服务中的哪一类作为首要交付物？",
            "是否需要按客户价值、活跃度、风险等级或产品持有情况分层？",
        ],
    }
    return json.dumps(payload, ensure_ascii=False)


def _mock_simulate_team_json() -> str:
    simulation = rule_engine.simulate_team_conversation(
        "银行信用卡客户营销活动权益包转化 ROI 分析与执行"
    )
    payload = simulation.model_dump(mode="json")
    payload["conversation_logs"] = [
        {
            "step": 1,
            "role": "project_manager",
            "role_name": "项目经理",
            "content": (
                "Mock LLM 项目经理：我会先确认活动目标、目标客群、交付日期、验收标准，"
                "并把需求拆成可跟进的角色任务。"
            ),
        },
        {
            "step": 2,
            "role": "data_analyst",
            "role_name": "数据分析",
            "content": (
                "Mock LLM 数据分析：需要客户画像、交易行为、信用卡消费、历史触达、权益领取、"
                "转化结果和合规限制，用于客户分层与 ROI 评估。"
            ),
        },
        {
            "step": 3,
            "role": "backend",
            "role_name": "后端",
            "content": (
                "Mock LLM 后端：建议保持输入输出契约稳定，先实现需求解析、任务状态、"
                "催办和周报接口，再预留后续数据库与真实 LLM provider 扩展点。"
            ),
        },
        {
            "step": 4,
            "role": "frontend",
            "role_name": "前端",
            "content": (
                "Mock LLM 前端：页面需要把需求摘要、待确认问题、任务表、角色分配、甘特图、"
                "催办消息和周报放在一个可扫读的项目工作台里。"
            ),
        },
        {
            "step": 5,
            "role": "project_manager",
            "role_name": "项目经理",
            "content": (
                "Mock LLM 项目经理汇总：本轮先交付规则与 LLM 可切换的 MVP，重点跟进数据口径、"
                "活动目标、任务状态和周报节奏。"
            ),
        },
    ]
    payload["final_plan"]["requirement_summary"] = (
        "Mock LLM 增强计划：银行营销活动分析与执行项目，包含客户分层、权益策略、"
        "执行排期、团队协作、每日跟进和周报复盘。"
    )
    payload["final_plan"]["clarification_questions"].append(
        "Mock LLM 补充问题：是否需要按不同渠道分别计算触达成本和转化 ROI？"
    )
    return json.dumps(payload, ensure_ascii=False)
