from __future__ import annotations

from dataclasses import dataclass
from typing import Literal

from app.schemas.agent import AgentDeliverableResponse, ProjectDetailResponse

DeliverableScenario = Literal[
    "marketing",
    "risk_control",
    "customer_ops",
    "bank_general",
    "ecommerce",
    "generic",
]
BankBusinessScene = Literal["marketing", "risk_control", "customer_ops", "bank_general"]


@dataclass(frozen=True)
class DeliverableSceneSpec:
    scene: DeliverableScenario
    filename: str
    agent_name: str
    goal_prefix: str
    capabilities: list[str]
    input_schema: dict[str, object]
    output_schema: dict[str, object]
    workflow_steps: list[str]
    sample_prompt_template: str
    sample_response: dict[str, object]
    implementation_plan: list[str]
    prototype_code: str


BankSceneSpec = DeliverableSceneSpec


def generate_agent_deliverable(project: ProjectDetailResponse) -> AgentDeliverableResponse:
    project_name = project.project_name or "RD Agent Team generated project"
    summary = project.final_plan.requirement_summary or project.message
    scene = detect_deliverable_scene(project)
    spec = _deliverable_scene_specs()[scene]

    prototype_code = _enhance_prototype_code(
        spec.prototype_code,
        spec.agent_name,
        spec.scene,
    )

    return AgentDeliverableResponse(
        scenario=spec.scene,
        bank_business_scene=spec.scene,
        prototype_filename=spec.filename,
        agent_name=spec.agent_name,
        agent_goal=f"{spec.goal_prefix} Current project context: {summary[:120]}",
        agent_capabilities=spec.capabilities,
        input_schema=spec.input_schema,
        output_schema=spec.output_schema,
        workflow_steps=spec.workflow_steps,
        sample_prompt=spec.sample_prompt_template.format(project_name=project_name),
        sample_response=spec.sample_response,
        implementation_plan=spec.implementation_plan,
        prototype_code=prototype_code,
    )


def _enhance_prototype_code(code: str, agent_name: str, scenario: str) -> str:
    if "def _run_demo(sample_data):" in code:
        return code

    enhanced = code.replace(
        '\n\nif __name__ == "__main__":',
        f"\n\n{_demo_helper_code(agent_name, scenario)}\n\nif __name__ == \"__main__\":",
        1,
    )
    return enhanced.replace(
        "print(json.dumps(generate_report(sample_data), ensure_ascii=False, indent=2))",
        "_run_demo(sample_data)",
    )


def _demo_helper_code(agent_name: str, scenario: str) -> str:
    return f'''try:
    from rich.console import Console
    from rich.panel import Panel
    from rich.table import Table
except Exception:
    Console = None
    Panel = None
    Table = None

_DEMO_TITLE = {agent_name!r}
_DEMO_SCENARIO = {scenario!r}


def _format_cell(value):
    if isinstance(value, float):
        return f"{{value:.4f}}"
    if isinstance(value, (list, dict)):
        return json.dumps(value, ensure_ascii=False)
    return str(value)


def _first_metric_rows(report):
    for key in (
        "channel_metrics",
        "risk_cases",
        "customer_segments",
        "item_metrics",
        "product_metrics",
        "record_metrics",
    ):
        rows = report.get(key)
        if isinstance(rows, list) and rows:
            return key, rows
    return "", []


def _attention_count(report):
    total = 0
    for key in (
        "low_efficiency_channels",
        "high_risk_cases",
        "churn_risk_customers",
        "priority_items",
        "recommendation_opportunities",
    ):
        values = report.get(key)
        if isinstance(values, list):
            total += len(values)
    return total


def _print_rich_demo(report):
    console = Console(force_terminal=True, color_system="auto")
    console.print(
        Panel.fit(
            f"{{_DEMO_TITLE}}\\nScenario: {{_DEMO_SCENARIO}}",
            title="RD Agent Team Demo",
            style="bold cyan",
        )
    )
    console.print(f"[bold]Summary:[/bold] {{report.get('summary', 'No summary')}}")
    metric_name, rows = _first_metric_rows(report)
    if rows:
        table = Table(title=f"Key Metrics: {{metric_name}}")
        sample = rows[0] if isinstance(rows[0], dict) else {{}}
        columns = [key for key in sample.keys() if key != "raw"][:6]
        for column in columns:
            table.add_column(str(column), overflow="fold")
        for row in rows[:8]:
            if isinstance(row, dict):
                table.add_row(*[_format_cell(row.get(column, "")) for column in columns])
        console.print(table)
    attention = _attention_count(report)
    if attention:
        console.print(f"[bold red]Risk highlight:[/bold red] {{attention}} attention item(s) need review.")
    else:
        console.print("[bold green]Risk highlight:[/bold green] no immediate risk items.")


def _print_plain_demo(report):
    print(f"=== {{_DEMO_TITLE}} ===")
    print(f"Scenario: {{_DEMO_SCENARIO}}")
    print(f"Summary: {{report.get('summary', 'No summary')}}")
    metric_name, rows = _first_metric_rows(report)
    if rows:
        print(f"Key Metrics: {{metric_name}} ({{len(rows)}} row(s))")
    attention = _attention_count(report)
    if attention:
        print(f"Risk highlight: {{attention}} attention item(s) need review.")
    else:
        print("Risk highlight: no immediate risk items.")


def _run_demo(sample_data):
    report = generate_report(sample_data)
    if Console is not None:
        _print_rich_demo(report)
    else:
        _print_plain_demo(report)
    print("JSON_RESULT_START")
    print(json.dumps(report, ensure_ascii=False, indent=2))
    print("JSON_RESULT_END")
'''


def detect_deliverable_scene(project: ProjectDetailResponse) -> DeliverableScenario:
    text = " ".join(
        [
            project.message or "",
            project.project_name or "",
            project.final_plan.requirement_summary or "",
        ]
    ).lower()

    if _is_bank_related(text):
        return detect_bank_business_scene(project)
    if _contains_any(
        text,
        [
            "商品",
            "订单",
            "推荐",
            "电商",
            "商城",
            "product",
            "order",
            "recommend",
            "ecommerce",
            "commerce",
            "鍟嗗搧",
            "璁㈠崟",
            "鎺ㄨ崘",
        ],
    ):
        return "ecommerce"
    return "generic"


def detect_bank_business_scene(project: ProjectDetailResponse) -> BankBusinessScene:
    original_text = (project.message or "").lower()
    if _contains_any(original_text, ["营销", "活动", "权益包", "投放", "campaign", "marketing"]):
        return "marketing"
    if _contains_any(original_text, ["客户运营", "流失", "运营", "挽留", "留存", "churn", "retention", "operations"]):
        return "customer_ops"
    if _contains_any(original_text, ["风控", "欺诈", "反欺诈", "信用风险", "交易风险", "risk", "fraud"]):
        return "risk_control"
    if _contains_any(original_text, ["客户", "客群", "customer"]):
        return "customer_ops"

    text = " ".join(
        [
            project.message or "",
            project.project_name or "",
            project.final_plan.requirement_summary or "",
        ]
    ).lower()

    if _contains_any(text, ["营销", "活动", "campaign", "marketing", "钀ラ攢", "娲诲姩"]):
        return "marketing"
    if _contains_any(text, ["风控", "欺诈", "信用", "risk", "fraud", "credit", "椋庢帶", "娆鸿瘓", "淇＄敤"]):
        return "risk_control"
    if _contains_any(text, ["客户", "流失", "运营", "customer", "churn", "operations", "瀹㈡埛", "娴佸け", "杩愯惀"]):
        return "customer_ops"
    return "bank_general"


def _contains_any(text: str, keywords: list[str]) -> bool:
    return any(keyword.lower() in text for keyword in keywords)


def _is_bank_related(text: str) -> bool:
    return _contains_any(
        text,
        [
            "银行",
            "信用卡",
            "贷款",
            "银行卡",
            "金融",
            "营销",
            "活动",
            "风控",
            "欺诈",
            "信用",
            "客户",
            "流失",
            "运营",
            "bank",
            "credit card",
            "loan",
            "finance",
            "marketing",
            "campaign",
            "risk",
            "fraud",
            "credit",
            "customer",
            "churn",
            "operations",
            "閾惰",
            "淇＄敤鍗",
            "璐锋",
            "钀ラ攢",
            "娲诲姩",
            "椋庢帶",
            "娆鸿瘓",
            "淇＄敤",
            "瀹㈡埛",
            "娴佸け",
            "杩愯惀",
        ],
    )


def _deliverable_scene_specs() -> dict[DeliverableScenario, DeliverableSceneSpec]:
    return {
        "marketing": _marketing_spec(),
        "risk_control": _risk_control_spec(),
        "customer_ops": _customer_ops_spec(),
        "bank_general": _bank_general_spec(),
        "ecommerce": _ecommerce_spec(),
        "generic": _generic_spec(),
    }


def _bank_scene_specs() -> dict[BankBusinessScene, DeliverableSceneSpec]:
    return {
        "marketing": _marketing_spec(),
        "risk_control": _risk_control_spec(),
        "customer_ops": _customer_ops_spec(),
        "bank_general": _bank_general_spec(),
    }


def _bank_marketing_spec() -> DeliverableSceneSpec:
    return DeliverableSceneSpec(
        scene="marketing",
        filename="marketing_agent.py",
        agent_name="Bank Marketing Campaign Agent",
        goal_prefix=(
            "Analyze bank marketing campaign channel efficiency, identify low-efficiency channels, "
            "and recommend execution actions."
        ),
        capabilities=[
            "Calculate channel impressions, clicks, conversions, cost, revenue, CTR, CVR, CPA, and ROI.",
            "Identify channels with low conversion, high CPA, or ROI below target.",
            "Recommend budget, benefit-package, touch-frequency, and audience adjustments.",
            "Generate a concise campaign review report for business stakeholders.",
        ],
        input_schema={
            "type": "object",
            "required": ["campaign_name", "channels"],
            "properties": {
                "campaign_name": {"type": "string", "description": "Campaign name"},
                "thresholds": {
                    "type": "object",
                    "properties": {
                        "min_cvr": {"type": "number"},
                        "max_cpa": {"type": "number"},
                        "min_roi": {"type": "number"},
                    },
                },
                "channels": {
                    "type": "array",
                    "items": {
                        "type": "object",
                        "required": ["name", "impressions", "clicks", "conversions", "cost", "revenue"],
                        "properties": {
                            "name": {"type": "string"},
                            "impressions": {"type": "number"},
                            "clicks": {"type": "number"},
                            "conversions": {"type": "number"},
                            "cost": {"type": "number"},
                            "revenue": {"type": "number"},
                        },
                    },
                },
            },
        },
        output_schema={
            "type": "object",
            "required": ["summary", "channel_metrics", "low_efficiency_channels", "recommended_actions"],
            "properties": {
                "summary": {"type": "string"},
                "channel_metrics": {"type": "array"},
                "low_efficiency_channels": {"type": "array"},
                "recommended_actions": {"type": "array"},
            },
        },
        workflow_steps=[
            "Load campaign and channel-level performance data.",
            "Calculate CTR, CVR, CPA, and ROI for each channel.",
            "Compare channel metrics with target thresholds.",
            "Generate budget, audience, benefit-package, and touch-frequency recommendations.",
            "Return a structured campaign analysis report.",
        ],
        sample_prompt_template=(
            "Analyze the bank marketing campaign for {project_name}, identify low-efficiency channels, "
            "and recommend next-round execution actions."
        ),
        sample_response={
            "summary": "Mobile App performs well while SMS has high CPA and ROI below target.",
            "low_efficiency_channels": [{"name": "SMS", "reasons": ["CPA above target", "ROI below target"]}],
            "recommended_actions": ["Reduce SMS budget", "Expand App benefit placement", "Segment by customer activity"],
        },
        implementation_plan=[
            "Validate channel metric calculation with a Python prototype.",
            "Connect real campaign, customer, and channel data.",
            "Externalize thresholds and recommendation templates.",
            "Add LLM-generated narrative reports after the rule prototype is stable.",
        ],
        prototype_code=_bank_marketing_code(),
    )


def _marketing_spec() -> DeliverableSceneSpec:
    return _bank_marketing_spec()


def _risk_control_spec() -> DeliverableSceneSpec:
    return DeliverableSceneSpec(
        scene="risk_control",
        filename="risk_control_agent.py",
        agent_name="Bank Risk Control Agent",
        goal_prefix=(
            "Analyze credit, loan, transaction, and device-risk signals to identify high-risk cases "
            "and recommend control actions."
        ),
        capabilities=[
            "Score cases using credit score, overdue days, transaction amount, and device risk.",
            "Identify high-risk customers, suspicious transactions, and fraud-like cases.",
            "Recommend manual review, temporary limit changes, transaction blocking, and step-up authentication.",
            "Generate a structured risk-control review report.",
        ],
        input_schema={
            "type": "object",
            "required": ["portfolio_name", "cases"],
            "properties": {
                "portfolio_name": {"type": "string", "description": "Risk portfolio or business line"},
                "risk_threshold": {"type": "number"},
                "cases": {
                    "type": "array",
                    "items": {
                        "type": "object",
                        "required": ["customer_id", "credit_score", "overdue_days", "transaction_amount", "device_risk"],
                        "properties": {
                            "customer_id": {"type": "string"},
                            "credit_score": {"type": "number"},
                            "overdue_days": {"type": "number"},
                            "transaction_amount": {"type": "number"},
                            "device_risk": {"type": "number"},
                        },
                    },
                },
            },
        },
        output_schema={
            "type": "object",
            "required": ["summary", "risk_cases", "high_risk_cases", "recommended_actions"],
            "properties": {
                "summary": {"type": "string"},
                "risk_cases": {"type": "array"},
                "high_risk_cases": {"type": "array"},
                "recommended_actions": {"type": "array"},
            },
        },
        workflow_steps=[
            "Load credit, overdue, transaction, and device-risk data.",
            "Calculate a composite risk score for each case.",
            "Identify cases above the configured risk threshold.",
            "Generate review, blocking, limit, and authentication actions.",
            "Return a structured risk-control report.",
        ],
        sample_prompt_template=(
            "Analyze risk cases for {project_name}, identify high-risk customers, and recommend control actions."
        ),
        sample_response={
            "summary": "Found one high-risk case caused by low credit score, overdue days, and high device risk.",
            "high_risk_cases": [{"customer_id": "C002", "risk_score": 0.82}],
            "recommended_actions": ["Manual review", "Temporary limit reduction", "Step-up authentication"],
        },
        implementation_plan=[
            "Validate risk scoring and threshold detection with a Python prototype.",
            "Connect real credit, transaction, and device-risk features.",
            "Externalize thresholds and action templates by risk type.",
            "Integrate with review or risk-control workflow after prototype validation.",
        ],
        prototype_code=_risk_control_code(),
    )


def _customer_ops_spec() -> DeliverableSceneSpec:
    return DeliverableSceneSpec(
        scene="customer_ops",
        filename="customer_ops_agent.py",
        agent_name="Bank Customer Operations Agent",
        goal_prefix=(
            "Analyze customer activity, value, churn risk, and operation signals to recommend retention "
            "and customer follow-up actions."
        ),
        capabilities=[
            "Analyze customer balance, activity, product count, complaints, and last engagement signals.",
            "Identify high-value customers, dormant customers, and churn-risk customers.",
            "Recommend relationship-manager follow-up, benefit touch, retention messages, and product education.",
            "Generate a structured customer-operations priority report.",
        ],
        input_schema={
            "type": "object",
            "required": ["segment_name", "customers"],
            "properties": {
                "segment_name": {"type": "string", "description": "Customer segment or operation topic"},
                "customers": {
                    "type": "array",
                    "items": {
                        "type": "object",
                        "required": ["customer_id", "balance", "active_days", "product_count", "complaints"],
                        "properties": {
                            "customer_id": {"type": "string"},
                            "balance": {"type": "number"},
                            "active_days": {"type": "number"},
                            "product_count": {"type": "number"},
                            "complaints": {"type": "number"},
                        },
                    },
                },
            },
        },
        output_schema={
            "type": "object",
            "required": ["summary", "customer_segments", "churn_risk_customers", "recommended_actions"],
            "properties": {
                "summary": {"type": "string"},
                "customer_segments": {"type": "array"},
                "churn_risk_customers": {"type": "array"},
                "recommended_actions": {"type": "array"},
            },
        },
        workflow_steps=[
            "Load customer activity, balance, product, and complaint data.",
            "Calculate customer value level and churn-risk score.",
            "Identify high-value or high-risk customers for priority follow-up.",
            "Generate retention, benefit-touch, and customer-manager actions.",
            "Return a structured customer operations report.",
        ],
        sample_prompt_template=(
            "Analyze customer operations data for {project_name}, identify churn-risk customers, and recommend actions."
        ),
        sample_response={
            "summary": "Found one high-value churn-risk customer who needs priority relationship-manager follow-up.",
            "churn_risk_customers": [{"customer_id": "U002", "risk_level": "high"}],
            "recommended_actions": ["Relationship manager follow-up", "Exclusive benefit package", "Complaint review"],
        },
        implementation_plan=[
            "Validate customer segmentation and churn-risk rules with a Python prototype.",
            "Connect customer profile, activity, product, and complaint data.",
            "Externalize segment thresholds and operation action templates.",
            "Integrate with CRM or message platform for closed-loop follow-up.",
        ],
        prototype_code=_customer_ops_code(),
    )


def _bank_general_spec() -> DeliverableSceneSpec:
    return DeliverableSceneSpec(
        scene="bank_general",
        filename="bank_general_agent.py",
        agent_name="Bank General Analysis Agent",
        goal_prefix=(
            "Analyze general banking business indicators, identify lagging or risky items, "
            "and recommend follow-up actions."
        ),
        capabilities=[
            "Analyze business records, values, targets, owners, and risk levels.",
            "Calculate completion rate and target gap for each item.",
            "Identify priority items below target or with elevated risk.",
            "Generate a structured general banking business report.",
        ],
        input_schema={
            "type": "object",
            "required": ["analysis_name", "items"],
            "properties": {
                "analysis_name": {"type": "string", "description": "Bank analysis name"},
                "items": {
                    "type": "array",
                    "items": {
                        "type": "object",
                        "required": ["name", "value", "target"],
                        "properties": {
                            "name": {"type": "string"},
                            "value": {"type": "number"},
                            "target": {"type": "number"},
                            "owner": {"type": "string"},
                            "risk_level": {"type": "string"},
                        },
                    },
                },
            },
        },
        output_schema={
            "type": "object",
            "required": ["summary", "item_metrics", "priority_items", "recommended_actions"],
            "properties": {
                "summary": {"type": "string"},
                "item_metrics": {"type": "array"},
                "priority_items": {"type": "array"},
                "recommended_actions": {"type": "array"},
            },
        },
        workflow_steps=[
            "Load banking business indicators, targets, owners, and risk labels.",
            "Calculate completion rate and gap for each item.",
            "Identify lagging or high-risk priority items.",
            "Generate owner follow-up and rhythm-adjustment actions.",
            "Return a structured general banking analysis report.",
        ],
        sample_prompt_template=(
            "Analyze banking indicators for {project_name}, identify priority follow-up items, and recommend actions."
        ),
        sample_response={
            "summary": "One branch indicator is below target and needs owner follow-up.",
            "priority_items": [{"name": "Branch A", "completion_rate": 0.78}],
            "recommended_actions": ["Review target gap", "Confirm owner plan", "Add weekly follow-up"],
        },
        implementation_plan=[
            "Validate banking indicator analysis with a Python prototype.",
            "Connect real KPI, branch, product, or operations data.",
            "Externalize indicator thresholds and priority rules.",
            "Package the prototype as an API or management report automation.",
        ],
        prototype_code=_bank_general_code(),
    )


def _ecommerce_spec() -> DeliverableSceneSpec:
    return DeliverableSceneSpec(
        scene="ecommerce",
        filename="ecommerce_recommendation_agent.py",
        agent_name="Ecommerce Recommendation Analysis Agent",
        goal_prefix=(
            "Analyze product, order, and recommendation signals to find conversion opportunities "
            "and recommend merchandising actions."
        ),
        capabilities=[
            "Calculate product views, orders, revenue, conversion rate, and average order value.",
            "Identify products or categories with high traffic but weak conversion.",
            "Recommend product bundles, ranking changes, coupons, and replenishment actions.",
            "Generate a structured ecommerce recommendation report.",
        ],
        input_schema={
            "type": "object",
            "required": ["analysis_name", "products"],
            "properties": {
                "analysis_name": {"type": "string", "description": "Recommendation analysis name"},
                "products": {
                    "type": "array",
                    "items": {
                        "type": "object",
                        "required": ["product_id", "name", "category", "views", "orders", "revenue"],
                        "properties": {
                            "product_id": {"type": "string"},
                            "name": {"type": "string"},
                            "category": {"type": "string"},
                            "views": {"type": "number"},
                            "orders": {"type": "number"},
                            "revenue": {"type": "number"},
                            "stock": {"type": "number"},
                        },
                    },
                },
            },
        },
        output_schema={
            "type": "object",
            "required": ["summary", "product_metrics", "recommendation_opportunities", "recommended_actions"],
            "properties": {
                "summary": {"type": "string"},
                "product_metrics": {"type": "array"},
                "recommendation_opportunities": {"type": "array"},
                "recommended_actions": {"type": "array"},
            },
        },
        workflow_steps=[
            "Load product exposure, order, revenue, and inventory data.",
            "Calculate conversion rate and average order value by product.",
            "Identify high-traffic low-conversion products and strong candidates for promotion.",
            "Generate ranking, bundle, coupon, and inventory recommendations.",
            "Return a structured ecommerce recommendation report.",
        ],
        sample_prompt_template=(
            "Analyze product and order data for {project_name}, identify recommendation opportunities, "
            "and suggest execution actions."
        ),
        sample_response={
            "summary": "Headphones have strong traffic but low conversion; coffee beans show high conversion.",
            "recommendation_opportunities": [{"product_id": "P001", "reason": "high views with low conversion"}],
            "recommended_actions": ["Add coupon for P001", "Bundle P001 with high-conversion accessories"],
        },
        implementation_plan=[
            "Validate product metrics and opportunity detection with a local Python prototype.",
            "Connect product catalog, order, behavior, and inventory data.",
            "Add configurable recommendation thresholds by category.",
            "Expose the prototype as an API or scheduled merchandising report.",
        ],
        prototype_code=_ecommerce_code(),
    )


def _generic_spec() -> DeliverableSceneSpec:
    return DeliverableSceneSpec(
        scene="generic",
        filename="general_analysis_agent.py",
        agent_name="General Analysis Agent",
        goal_prefix=(
            "Analyze structured records, identify priority items, and recommend next actions "
            "for a general business workflow."
        ),
        capabilities=[
            "Summarize records with values, targets, owners, and risk levels.",
            "Identify records that miss targets or require priority follow-up.",
            "Recommend owner follow-up, rhythm adjustment, and resource actions.",
            "Generate a structured general analysis report.",
        ],
        input_schema={
            "type": "object",
            "required": ["analysis_name", "records"],
            "properties": {
                "analysis_name": {"type": "string", "description": "Analysis name"},
                "records": {
                    "type": "array",
                    "items": {
                        "type": "object",
                        "required": ["name", "value", "target"],
                        "properties": {
                            "name": {"type": "string"},
                            "value": {"type": "number"},
                            "target": {"type": "number"},
                            "owner": {"type": "string"},
                            "risk_level": {"type": "string"},
                        },
                    },
                },
            },
        },
        output_schema={
            "type": "object",
            "required": ["summary", "record_metrics", "priority_items", "recommended_actions"],
            "properties": {
                "summary": {"type": "string"},
                "record_metrics": {"type": "array"},
                "priority_items": {"type": "array"},
                "recommended_actions": {"type": "array"},
            },
        },
        workflow_steps=[
            "Load records, owners, targets, and risk labels.",
            "Calculate completion rate and gap for each record.",
            "Identify records below target or with elevated risk.",
            "Generate follow-up and resource recommendations.",
            "Return a structured general analysis report.",
        ],
        sample_prompt_template=(
            "Analyze the records for {project_name}, identify priority items, and recommend next actions."
        ),
        sample_response={
            "summary": "Two records need priority follow-up because they are below target or high risk.",
            "priority_items": [{"name": "Process A", "completion_rate": 0.78}],
            "recommended_actions": ["Confirm owner plan", "Add daily follow-up", "Review resource blockers"],
        },
        implementation_plan=[
            "Validate generic record analysis with a local Python prototype.",
            "Connect real operational data and owner metadata.",
            "Tune thresholds and risk labels for the customer's workflow.",
            "Package the prototype into an API or report automation job.",
        ],
        prototype_code=_generic_code(),
    )


def _bank_marketing_code() -> str:
    return '''"""Bank marketing Agent prototype."""

from __future__ import annotations

import json


def _safe_divide(numerator, denominator):
    return numerator / denominator if denominator else 0


def analyze_channels(data):
    metrics = []
    for channel in data.get("channels", []):
        impressions = channel.get("impressions", 0)
        clicks = channel.get("clicks", 0)
        conversions = channel.get("conversions", 0)
        cost = channel.get("cost", 0)
        revenue = channel.get("revenue", 0)
        metrics.append({
            "name": channel.get("name", "unknown"),
            "ctr": round(_safe_divide(clicks, impressions), 4),
            "cvr": round(_safe_divide(conversions, clicks), 4),
            "cpa": round(_safe_divide(cost, conversions), 2),
            "roi": round(_safe_divide(revenue - cost, cost), 4),
        })
    return metrics


def identify_low_efficiency_channels(data):
    thresholds = data.get("thresholds", {"min_cvr": 0.03, "max_cpa": 120, "min_roi": 0.2})
    low_efficiency = []
    for metric in analyze_channels(data):
        reasons = []
        if metric["cvr"] < thresholds["min_cvr"]:
            reasons.append("conversion rate below target")
        if metric["cpa"] > thresholds["max_cpa"]:
            reasons.append("CPA above target")
        if metric["roi"] < thresholds["min_roi"]:
            reasons.append("ROI below target")
        if reasons:
            low_efficiency.append({"name": metric["name"], "reasons": reasons, "metrics": metric})
    return low_efficiency


def recommend_actions(data):
    weak_names = {item["name"] for item in identify_low_efficiency_channels(data)}
    return [
        {
            "channel": channel.get("name", "unknown"),
            "action": (
                "Reduce budget, refine audience, and lower touch frequency."
                if channel.get("name", "unknown") in weak_names
                else "Keep budget stable and expand high-value customer coverage."
            ),
        }
        for channel in data.get("channels", [])
    ]


def generate_report(data):
    return {
        "campaign_name": data.get("campaign_name", "Bank campaign"),
        "summary": f"Analyzed {len(data.get('channels', []))} marketing channel(s).",
        "channel_metrics": analyze_channels(data),
        "low_efficiency_channels": identify_low_efficiency_channels(data),
        "recommended_actions": recommend_actions(data),
    }


if __name__ == "__main__":
    sample_data = {
        "campaign_name": "Credit card benefits campaign",
        "thresholds": {"min_cvr": 0.03, "max_cpa": 120, "min_roi": 0.2},
        "channels": [
            {
                "name": "Mobile App",
                "impressions": 50000,
                "clicks": 4200,
                "conversions": 260,
                "cost": 18000,
                "revenue": 42000,
            },
            {
                "name": "SMS",
                "impressions": 80000,
                "clicks": 900,
                "conversions": 35,
                "cost": 9000,
                "revenue": 8500,
            },
            {
                "name": "WeCom",
                "impressions": 24000,
                "clicks": 1600,
                "conversions": 90,
                "cost": 6000,
                "revenue": 14000,
            },
        ],
    }
    print(json.dumps(generate_report(sample_data), ensure_ascii=False, indent=2))
'''


def _marketing_code() -> str:
    return _bank_marketing_code()


def _risk_control_code() -> str:
    return '''"""Bank risk-control Agent prototype."""

from __future__ import annotations

import json


def _clamp(value, lower=0, upper=1):
    return max(lower, min(upper, value))


def score_risk_cases(data):
    scored = []
    for case in data.get("cases", []):
        credit_score = case.get("credit_score", 700)
        overdue_days = case.get("overdue_days", 0)
        amount = case.get("transaction_amount", 0)
        device_risk = case.get("device_risk", 0)
        score = (
            (1 - _clamp(credit_score / 850)) * 0.35
            + _clamp(overdue_days / 90) * 0.3
            + _clamp(amount / 100000) * 0.15
            + _clamp(device_risk) * 0.2
        )
        scored.append({"customer_id": case.get("customer_id", "unknown"), "risk_score": round(score, 4), "raw": case})
    return sorted(scored, key=lambda item: item["risk_score"], reverse=True)


def identify_high_risk_cases(data):
    threshold = data.get("risk_threshold", 0.55)
    return [case for case in score_risk_cases(data) if case["risk_score"] >= threshold]


def recommend_actions(data):
    actions = []
    for case in identify_high_risk_cases(data):
        actions.append({
            "customer_id": case["customer_id"],
            "action": "Manual review, temporary limit reduction, and step-up authentication.",
        })
    if not actions:
        actions.append({"customer_id": "all", "action": "Keep monitoring with the current risk threshold."})
    return actions


def generate_report(data):
    high_risk = identify_high_risk_cases(data)
    return {
        "portfolio_name": data.get("portfolio_name", "Risk portfolio"),
        "summary": f"Found {len(high_risk)} high-risk case(s).",
        "risk_cases": score_risk_cases(data),
        "high_risk_cases": high_risk,
        "recommended_actions": recommend_actions(data),
    }


if __name__ == "__main__":
    sample_data = {
        "portfolio_name": "Loan risk review",
        "risk_threshold": 0.55,
        "cases": [
            {
                "customer_id": "C001",
                "credit_score": 760,
                "overdue_days": 0,
                "transaction_amount": 12000,
                "device_risk": 0.1,
            },
            {
                "customer_id": "C002",
                "credit_score": 520,
                "overdue_days": 45,
                "transaction_amount": 88000,
                "device_risk": 0.8,
            },
        ],
    }
    print(json.dumps(generate_report(sample_data), ensure_ascii=False, indent=2))
'''


def _customer_ops_code() -> str:
    return '''"""Bank customer-operations Agent prototype."""

from __future__ import annotations

import json


def analyze_customer_segments(data):
    segments = []
    for customer in data.get("customers", []):
        balance = customer.get("balance", 0)
        active_days = customer.get("active_days", 0)
        product_count = customer.get("product_count", 0)
        complaints = customer.get("complaints", 0)
        churn_score = round(
            (1 - min(active_days / 30, 1)) * 0.45
            + min(complaints / 3, 1) * 0.35
            + (1 if product_count <= 1 else 0) * 0.2,
            4,
        )
        value_level = "high" if balance >= 100000 else "normal"
        segments.append({
            "customer_id": customer.get("customer_id", "unknown"),
            "value_level": value_level,
            "churn_score": churn_score,
            "raw": customer,
        })
    return sorted(segments, key=lambda item: item["churn_score"], reverse=True)


def identify_churn_risk_customers(data):
    return [customer for customer in analyze_customer_segments(data) if customer["churn_score"] >= data.get("churn_threshold", 0.5)]


def recommend_actions(data):
    actions = []
    for customer in identify_churn_risk_customers(data):
        action = "Relationship manager follow-up with exclusive benefit package."
        if customer["value_level"] != "high":
            action = "Automated retention message and product education."
        actions.append({"customer_id": customer["customer_id"], "action": action})
    if not actions:
        actions.append({"customer_id": "all", "action": "Maintain current customer operation rhythm."})
    return actions


def generate_report(data):
    churn_risk = identify_churn_risk_customers(data)
    return {
        "segment_name": data.get("segment_name", "Customer operations"),
        "summary": f"Found {len(churn_risk)} churn-risk customer(s).",
        "customer_segments": analyze_customer_segments(data),
        "churn_risk_customers": churn_risk,
        "recommended_actions": recommend_actions(data),
    }


if __name__ == "__main__":
    sample_data = {
        "segment_name": "VIP retention",
        "customers": [
            {
                "customer_id": "U001",
                "balance": 180000,
                "active_days": 26,
                "product_count": 4,
                "complaints": 0,
            },
            {
                "customer_id": "U002",
                "balance": 220000,
                "active_days": 3,
                "product_count": 1,
                "complaints": 2,
            },
        ],
    }
    print(json.dumps(generate_report(sample_data), ensure_ascii=False, indent=2))
'''


def _bank_general_code() -> str:
    return '''"""General bank analysis Agent prototype."""

from __future__ import annotations

import json


def analyze_bank_items(data):
    metrics = []
    for item in data.get("items", []):
        value = item.get("value", 0)
        target = item.get("target", value)
        completion_rate = value / target if target else 0
        metrics.append({
            "name": item.get("name", "unknown"),
            "owner": item.get("owner", ""),
            "value": value,
            "target": target,
            "completion_rate": round(completion_rate, 4),
            "gap": round(value - target, 4),
            "risk_level": item.get("risk_level", "normal"),
        })
    return metrics


def identify_priority_items(data):
    min_completion_rate = data.get("min_completion_rate", 0.9)
    return [
        item
        for item in analyze_bank_items(data)
        if item["completion_rate"] < min_completion_rate or item["risk_level"] in {"high", "blocked"}
    ]


def recommend_actions(data):
    actions = []
    for item in identify_priority_items(data):
        actions.append({
            "name": item["name"],
            "owner": item["owner"],
            "action": "Review blocker, confirm owner plan, and add short-cycle follow-up.",
        })
    if not actions:
        actions.append({"name": "all", "owner": "", "action": "Keep current operating rhythm and monitor weekly."})
    return actions


def generate_report(data):
    priority_items = identify_priority_items(data)
    return {
        "analysis_name": data.get("analysis_name", "Bank analysis"),
        "summary": f"Found {len(priority_items)} priority item(s).",
        "item_metrics": analyze_bank_items(data),
        "priority_items": priority_items,
        "recommended_actions": recommend_actions(data),
    }


if __name__ == "__main__":
    sample_data = {
        "analysis_name": "Branch performance review",
        "items": [
            {"name": "Branch A", "value": 72, "target": 90, "owner": "Alice", "risk_level": "high"},
            {"name": "Branch B", "value": 96, "target": 88, "owner": "Bob", "risk_level": "normal"},
        ],
    }
    print(json.dumps(generate_report(sample_data), ensure_ascii=False, indent=2))
'''


def _ecommerce_code() -> str:
    return '''"""Ecommerce recommendation Agent prototype."""

from __future__ import annotations

import json


def _safe_divide(numerator, denominator):
    return numerator / denominator if denominator else 0


def analyze_products(data):
    metrics = []
    for product in data.get("products", []):
        views = product.get("views", 0)
        orders = product.get("orders", 0)
        revenue = product.get("revenue", 0)
        metrics.append({
            "product_id": product.get("product_id", "unknown"),
            "name": product.get("name", "unknown"),
            "category": product.get("category", "unknown"),
            "conversion_rate": round(_safe_divide(orders, views), 4),
            "average_order_value": round(_safe_divide(revenue, orders), 2),
            "stock": product.get("stock", 0),
        })
    return metrics


def identify_recommendation_opportunities(data):
    min_conversion = data.get("min_conversion_rate", 0.04)
    opportunities = []
    for metric in analyze_products(data):
        reasons = []
        if metric["conversion_rate"] < min_conversion:
            reasons.append("high traffic with low conversion")
        if metric["stock"] <= data.get("low_stock_threshold", 20):
            reasons.append("stock needs attention")
        if reasons:
            opportunities.append({"product_id": metric["product_id"], "reasons": reasons, "metrics": metric})
    return opportunities


def recommend_products(data):
    opportunity_ids = {item["product_id"] for item in identify_recommendation_opportunities(data)}
    actions = []
    for product in data.get("products", []):
        product_id = product.get("product_id", "unknown")
        if product_id in opportunity_ids:
            action = "Improve ranking, add coupon, and pair with a high-conversion bundle."
        else:
            action = "Keep exposure stable and use as a recommendation anchor."
        actions.append({"product_id": product_id, "action": action})
    return actions


def generate_report(data):
    opportunities = identify_recommendation_opportunities(data)
    return {
        "analysis_name": data.get("analysis_name", "Ecommerce recommendation analysis"),
        "summary": f"Analyzed {len(data.get('products', []))} product(s) and found {len(opportunities)} opportunity item(s).",
        "product_metrics": analyze_products(data),
        "recommendation_opportunities": opportunities,
        "recommended_actions": recommend_products(data),
    }


if __name__ == "__main__":
    sample_data = {
        "analysis_name": "Spring recommendation review",
        "min_conversion_rate": 0.04,
        "low_stock_threshold": 20,
        "products": [
            {
                "product_id": "P001",
                "name": "Wireless Headphones",
                "category": "Electronics",
                "views": 12000,
                "orders": 240,
                "revenue": 48000,
                "stock": 180,
            },
            {
                "product_id": "P002",
                "name": "Coffee Beans",
                "category": "Grocery",
                "views": 5000,
                "orders": 420,
                "revenue": 21000,
                "stock": 16,
            },
        ],
    }
    print(json.dumps(generate_report(sample_data), ensure_ascii=False, indent=2))
'''


def _generic_code() -> str:
    return '''"""General analysis Agent prototype."""

from __future__ import annotations

import json


def _safe_divide(numerator, denominator):
    return numerator / denominator if denominator else 0


def summarize_records(data):
    metrics = []
    for record in data.get("records", []):
        value = record.get("value", 0)
        target = record.get("target", value)
        completion_rate = _safe_divide(value, target)
        metrics.append({
            "name": record.get("name", "unknown"),
            "owner": record.get("owner", ""),
            "value": value,
            "target": target,
            "completion_rate": round(completion_rate, 4),
            "gap": round(value - target, 4),
            "risk_level": record.get("risk_level", "normal"),
        })
    return metrics


def identify_priority_items(data):
    min_completion_rate = data.get("min_completion_rate", 0.9)
    priority_items = []
    for metric in summarize_records(data):
        if metric["completion_rate"] < min_completion_rate or metric["risk_level"] in {"high", "blocked"}:
            priority_items.append(metric)
    return priority_items


def recommend_actions(data):
    actions = []
    for item in identify_priority_items(data):
        actions.append({
            "name": item["name"],
            "owner": item["owner"],
            "action": "Confirm blocker, align owner plan, and add short-cycle follow-up.",
        })
    if not actions:
        actions.append({"name": "all", "owner": "", "action": "Keep current rhythm and monitor weekly."})
    return actions


def generate_report(data):
    priority_items = identify_priority_items(data)
    return {
        "analysis_name": data.get("analysis_name", "General analysis"),
        "summary": f"Found {len(priority_items)} priority item(s).",
        "record_metrics": summarize_records(data),
        "priority_items": priority_items,
        "recommended_actions": recommend_actions(data),
    }


if __name__ == "__main__":
    sample_data = {
        "analysis_name": "Operations review",
        "records": [
            {"name": "Process A", "value": 72, "target": 90, "owner": "Alice", "risk_level": "high"},
            {"name": "Process B", "value": 96, "target": 88, "owner": "Bob", "risk_level": "normal"},
        ],
    }
    print(json.dumps(generate_report(sample_data), ensure_ascii=False, indent=2))
'''
