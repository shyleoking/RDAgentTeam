# RD Agent Team

RD Agent Team 是一个“开发团队智能体”MVP 项目。用户输入一段群聊式需求，系统自动理解需求、拆解任务、按角色分配工作，并生成项目执行所需的计划、催办话术、周报和客户场景分析方案。

## 文档索引

- [演示脚本](docs/demo_script.md)
- [产品概览](docs/product_overview.md)
- [架构说明](docs/architecture.md)

## 项目目标

构建一个面向项目经理和交付团队的智能协作系统，让自然语言需求可以快速转化为可执行的团队工作流。

核心目标：

- 从群聊需求中提取业务目标、约束、交付物和风险点。
- 将需求拆解为可执行任务。
- 按团队角色分配任务：前端、后端、设计、数据分析、项目经理。
- 输出甘特图数据，便于项目排期展示。
- 生成每日进度催办话术，帮助项目经理推进执行。
- 自动生成项目周报。
- 针对客户需求“银行营销活动分析 + 执行”，输出分析方案和执行任务。

## MVP 功能范围

MVP 阶段先实现后端 API 和结构化输出，不做复杂权限、前端页面和多智能体运行时。

计划包含以下能力：

1. 需求解析
   - 输入：群聊需求文本。
   - 输出：项目背景、目标、关键需求、约束、风险和待确认问题。

2. 任务拆解
   - 将需求拆解为多个任务。
   - 每个任务包含标题、描述、角色、优先级、预估工期、依赖关系和验收标准。

3. 角色分配
   - 支持角色：`frontend`、`backend`、`designer`、`data_analyst`、`project_manager`。
   - 根据任务类型自动建议负责人角色。

4. 甘特图数据生成
   - 输出可被前端甘特图组件消费的数据结构。
   - 包含任务开始日期、结束日期、依赖和进度。

5. 每日进度催办话术
   - 根据任务状态生成给团队成员的催办消息。
   - 区分正常提醒、延期提醒、风险提醒。

6. 周报生成
   - 汇总本周完成事项、进行中事项、风险问题、下周计划。

7. 银行营销活动分析 + 执行方案
   - 针对银行客户营销活动，输出数据分析方案、营销策略、执行任务和评估指标。

## 技术栈

- 语言：Python 3.11+
- Web 框架：FastAPI
- ASGI 服务：Uvicorn
- 数据校验：Pydantic
- 测试：Pytest
- 包管理：pip + requirements.txt

后续可扩展：

- LLM 接入：OpenAI API 或兼容接口
- 数据库：PostgreSQL
- 缓存/队列：Redis
- 前端：React + Gantt 图组件
- 部署：Docker + Nginx

## 项目结构

```text
RD Agent Team/
├── app/
│   ├── api/
│   │   └── v1/
│   │       └── __init__.py
│   ├── core/
│   │   └── __init__.py
│   ├── models/
│   │   └── __init__.py
│   ├── schemas/
│   │   └── __init__.py
│   ├── services/
│   │   └── __init__.py
│   ├── __init__.py
│   └── main.py
├── tests/
│   └── __init__.py
├── .gitignore
├── README.md
└── requirements.txt
```

目录说明：

- `app/main.py`：FastAPI 应用入口。
- `app/api/v1/`：API 路由，后续按模块拆分。
- `app/schemas/`：Pydantic 请求和响应结构。
- `app/services/`：需求解析、任务拆解、周报生成等业务服务。
- `app/models/`：数据库模型，MVP 初期可暂不启用。
- `app/core/`：配置、日志、LLM 客户端等基础能力。
- `tests/`：测试用例。

## API 设计

### 1. 健康检查

```http
GET /health
```

响应示例：

```json
{
  "status": "ok",
  "service": "rd-agent-team"
}
```

### 2. 解析群聊需求

```http
POST /api/v1/requirements/parse
```

请求示例：

```json
{
  "conversation": "客户想做一个银行信用卡营销活动分析，要看哪些客户适合推权益包，并给出执行计划。",
  "project_name": "银行营销活动分析与执行"
}
```

响应示例：

```json
{
  "summary": "为银行信用卡客户制定营销活动分析和执行方案。",
  "goals": ["识别目标客户", "设计营销策略", "形成执行计划"],
  "constraints": ["数据口径需要客户确认"],
  "risks": ["客户数据质量不足可能影响分析准确性"],
  "questions": ["是否已有客户分层标签？"]
}
```

### 3. 拆解并分配任务

```http
POST /api/v1/tasks/breakdown
```

请求示例：

```json
{
  "requirement_summary": "银行营销活动分析与执行",
  "roles": ["frontend", "backend", "designer", "data_analyst", "project_manager"]
}
```

响应示例：

```json
{
  "tasks": [
    {
      "id": "T001",
      "title": "梳理营销活动业务目标",
      "role": "project_manager",
      "priority": "high",
      "estimated_days": 1,
      "dependencies": [],
      "acceptance_criteria": ["确认活动目标、目标客群和关键指标"]
    }
  ]
}
```

### 4. 生成甘特图数据

```http
POST /api/v1/plans/gantt
```

响应示例：

```json
{
  "items": [
    {
      "id": "T001",
      "name": "梳理营销活动业务目标",
      "owner_role": "project_manager",
      "start_date": "2026-05-01",
      "end_date": "2026-05-01",
      "progress": 0,
      "dependencies": []
    }
  ]
}
```

### 5. 生成每日进度催办话术

```http
POST /api/v1/messages/daily-followup
```

响应示例：

```json
{
  "messages": [
    {
      "task_id": "T001",
      "role": "project_manager",
      "tone": "normal",
      "content": "今天请同步一下营销活动目标梳理进展，重点确认目标客群、活动指标和客户待确认事项。"
    }
  ]
}
```

### 6. 生成周报

```http
POST /api/v1/reports/weekly
```

响应示例：

```json
{
  "week": "2026-W18",
  "completed": ["完成营销目标梳理"],
  "in_progress": ["进行客户数据字段盘点"],
  "risks": ["客户数据交付时间未确认"],
  "next_week_plan": ["完成客户分层分析", "输出营销执行任务清单"]
}
```

### 7. 生成银行营销活动分析与执行方案

```http
POST /api/v1/scenarios/bank-marketing
```

响应示例：

```json
{
  "analysis_plan": {
    "data_scope": ["客户基础信息", "交易行为", "信用卡消费", "活动触达记录"],
    "methods": ["客户分层", "响应率分析", "权益偏好分析", "转化漏斗分析"],
    "metrics": ["触达率", "点击率", "转化率", "客单价", "ROI"]
  },
  "execution_tasks": [
    {
      "title": "确认活动目标和目标客群",
      "role": "project_manager",
      "estimated_days": 1
    },
    {
      "title": "完成客户分层和营销机会分析",
      "role": "data_analyst",
      "estimated_days": 3
    }
  ]
}
```

## 数据结构

### RequirementParseRequest

```json
{
  "conversation": "string",
  "project_name": "string | null"
}
```

### ParsedRequirement

```json
{
  "summary": "string",
  "goals": ["string"],
  "constraints": ["string"],
  "risks": ["string"],
  "questions": ["string"]
}
```

### Task

```json
{
  "id": "string",
  "title": "string",
  "description": "string",
  "role": "frontend | backend | designer | data_analyst | project_manager",
  "priority": "low | medium | high",
  "estimated_days": 1,
  "dependencies": ["string"],
  "acceptance_criteria": ["string"],
  "status": "todo | in_progress | blocked | done"
}
```

### GanttItem

```json
{
  "id": "string",
  "name": "string",
  "owner_role": "string",
  "start_date": "YYYY-MM-DD",
  "end_date": "YYYY-MM-DD",
  "progress": 0,
  "dependencies": ["string"]
}
```

### FollowupMessage

```json
{
  "task_id": "string",
  "role": "string",
  "tone": "normal | delayed | risk",
  "content": "string"
}
```

### WeeklyReport

```json
{
  "week": "string",
  "completed": ["string"],
  "in_progress": ["string"],
  "risks": ["string"],
  "next_week_plan": ["string"]
}
```

### ProjectConversationEntry

```json
{
  "turn": 1,
  "speaker": "user | frontend | backend | designer | data_analyst | project_manager",
  "role_name": "string",
  "content": "string"
}
```

### ProjectSummary

```json
{
  "project_id": "string",
  "project_name": "string",
  "created_at": "ISO datetime",
  "updated_at": "ISO datetime",
  "task_count": 6,
  "done_count": 1,
  "blocked_count": 0
}
```

## 迭代路线

### v0.1 项目骨架

- 创建 FastAPI 项目结构。
- 编写 README、API 设计和数据结构。
- 提供健康检查接口。

### v0.2 规则版 MVP

- 用规则和模板实现需求解析。
- 用静态角色映射完成任务拆解。
- 生成甘特图 JSON、催办话术和周报。

### v0.3 LLM 增强

- 接入 LLM，增强需求理解和任务拆解质量。
- 增加输出格式校验和失败重试。
- 支持银行营销活动场景的更丰富分析模板。

### v0.4 数据持久化

- 使用本地 JSON 文件保存项目数据。
- 创建项目和更新任务状态后自动同步到 `data/projects.json`。
- 服务启动时自动加载已有项目。
- 后续再升级到数据库保存项目、任务、周报和生成记录。

### v0.5 前端可视化

- 提供基于 FastAPI 静态文件的最小项目工作台。
- 支持输入需求、创建项目、查看团队对话、任务列表、催办话术、周报和 debug compare 评分。
- 支持在页面上修改任务状态，并通过现有 API 同步更新。

### v0.5.1 产品验收和稳定化

- 检查前端按钮和 API 调用路径，统一由静态页面调用现有 API。
- 增加 API 请求失败、项目创建失败和任务状态更新失败的页面提示。
- 增加 loading 状态，创建项目、刷新跟进和更新任务时禁用按钮与任务状态下拉，避免重复点击。
- 增加 `demo_input.txt`，保存银行营销活动分析示例需求。

### v0.7 第一阶段：多轮团队对话

- 为项目增加 `conversation_history` 字段，记录用户消息和团队回应。
- 新增 `POST /api/v1/projects/{project_id}/messages`，支持在已有项目中追加用户消息。
- 每轮追加消息后，规则引擎生成项目经理、数据分析、后端、前端四个角色的新回应。
- 追加消息后会更新 `final_plan` 的补充建议，并同步保存到 `data/projects.json`。
- 旧的 `POST /api/v1/simulate-team` 接口保持不变。

### v0.7 第二阶段：多项目管理

- 新增 `GET /api/v1/projects`，返回项目摘要列表。
- 项目摘要包含项目名、创建时间、更新时间、任务总数、完成数和阻塞数。
- 新增 `DELETE /api/v1/projects/{project_id}`，支持删除项目。
- 删除项目后会同步更新本地 `data/projects.json`。

### v0.7 第三阶段：UI 优化

- 前端工作台增加左侧项目列表，支持点击项目切换详情。
- 创建新项目后自动刷新项目列表，并打开新项目详情。
- 支持在项目列表中删除项目，删除后同步刷新页面和本地 JSON。
- 项目详情展示团队对话历史、任务进度统计和 blocked 风险提示。
- 增加多轮消息输入框，调用 `POST /api/v1/projects/{project_id}/messages` 继续补充需求。
- 继续使用 `static/index.html`、`static/app.js`、`static/style.css`，不引入前端构建工具。

### v0.8 模型配置界面

- 前端新增“模型配置”区域，支持启用 LLM、选择 provider、填写模型名和本地 API Key。
- 新增 `GET /api/v1/settings/llm`、`POST /api/v1/settings/llm` 和 `POST /api/v1/settings/llm/test`。
- 本地配置保存到 `data/settings.json`，GET 只返回 masked key，例如 `sk-****abcd`。
- 支持 `rule`、`mock`、`openai`、`dashscope` 四种 provider。
- 测试连接失败只返回失败结果，不会破坏业务接口的规则 fallback。

### v0.9 Agent Builder 交付物生成

- 新增 `POST /api/v1/projects/{project_id}/deliverables/generate`。
- 根据当前项目需求自动识别交付物场景并生成可演示 Agent 原型。
- 场景识别规则：银行类需求会继续识别银行业务子场景；包含“营销/活动/权益包”生成 `marketing`，包含“风控/欺诈/信用风险/交易风险”生成 `risk_control`，包含“客户/流失/运营/挽留”生成 `customer_ops`，其他银行需求生成 `bank_general`；包含“商品/订单/推荐”生成 `ecommerce`；其他生成 `generic`。
- 输出 Agent 目标、能力、输入输出 schema、工作流、示例 prompt/response、实施计划和原型代码。
- `prototype_code` 会随场景返回不同单文件原型：`marketing_agent.py`、`risk_control_agent.py`、`customer_ops_agent.py`、`bank_general_agent.py`、`ecommerce_recommendation_agent.py` 或 `general_analysis_agent.py`。
- 前端项目详情区新增“生成交付物”按钮和 Agent Builder 交付物展示区，并显示当前识别的银行业务场景。
- 新增 `POST /api/v1/projects/{project_id}/workspace/generate`，可将交付物生成真实代码工作区。
- 代码工作区保存到 `generated_projects/{project_id}/`，包含 Python 原型、`requirements.txt`、`README.md` 和测试文件。
- 新增 `GET /api/v1/projects/{project_id}/workspace/download`，前端提供 ZIP 下载按钮。
- 生成工作区时可选运行测试，并在接口和页面返回测试结果。
- v1.0 起生成工作区会返回 `execution_logs`，前端以 Execution Timeline 展示项目经理、后端、技术写作和 QA 的执行步骤。
- 运行测试通过时，相关开发任务会自动更新为 `done`；测试失败时不会崩溃，会展示失败输出并将相关开发任务标记为 `blocked`。
- 生成的原型代码包含 `if __name__ == "__main__"` 示例入口，直接运行对应 Python 文件会使用内置 `sample_data` 执行分析，打印 Rich 控制台摘要和 JSON 示例结果。

### v1.0 可交付版本

- 强化 Agent Builder 执行体验，让“生成代码工作区”表现为虚拟研发团队执行交付任务。
- 展示执行日志、测试结果和任务状态联动。
- 继续保持轻量本地原型，不引入新框架。

### v1.1 Live Execution Simulation

- 项目详情新增 `execution_state`，支持 `pending`、`running`、`retrying`、`completed` 和 `blocked`。
- 创建项目后会启动轻量后台 simulation loop，不再只展示一次性静态结果。
- 模拟 Project Manager、Backend Agent、Frontend Agent、QA Agent 和 Data Analyst 按阶段推进任务。
- 默认每隔 2~4 秒推进一次，任务会按 `todo -> in_progress -> done` 自动流转，完成率按 `0% -> 20% -> 40% -> 60% -> 100%` 增长。
- 前端每 3 秒刷新当前项目的任务状态、完成率、Blocked 风险、催办话术、周报和 Execution Timeline。
- Timeline 会实时显示类似“Backend Agent 正在生成 marketing_agent.py”“QA Agent 正在运行测试”“Project Manager 更新周报”的执行消息。
- QA 模拟测试通过后，会自动完成“系统开发”相关任务，并显示“✅ QA Agent 测试通过”。
- 本地测试或演示时可用 `RD_AGENT_SIMULATION_AUTO_START=false` 关闭自动启动，或用 `RD_AGENT_SIMULATION_INTERVAL_SECONDS` 覆盖推进间隔。
- 仍然使用 FastAPI、静态前端和本地 JSON，不引入新框架，也不破坏现有 API。

### v1.2 QA Retry & Self-Healing Simulation

- QA 首次模拟测试失败时，Timeline 不停止，项目进入 `retrying`。
- Timeline 会继续追加“QA Agent：发现测试失败”“Backend Agent：正在修复问题”“QA Agent：重新运行测试”。
- 后端修复步骤会生成修复日志；第二次 QA 测试模拟成功。
- 前端 Timeline 对 `failed` 使用红色、`retrying` 使用黄色、`success` 使用绿色。
- 重试成功后会自动把相关任务从 `blocked` / `in_progress` 收尾为 `done`，完成率继续增长，并显示“✅ Self-healing completed”。
- 这是轻量 simulation，不需要真实 AI 修改代码，也不会破坏现有 API。

### v1.3 AI Team Console

- Execution Timeline 前端展示升级为深色 Terminal / AI Agent Console 风格，不修改后端 API。
- Console 标题为 “AI Team Console”，每条日志以 `[HH:MM:SS] Agent message status` 的形式展示。
- 使用等宽字体、左侧时间戳、Agent 名称高亮和状态颜色区分。
- `running` 为蓝色、`success` 为绿色、`failed` 为红色、`retrying` 为黄色。
- Console 固定高度，超出后滚动；新日志淡入，最新日志会高亮并自动滚动到底部。
- 移动端会改成更紧凑的双列排布，避免日志撑破页面。

### v1.4 Global Project Status Banner

- 项目详情顶部新增大型状态 Banner，让用户一眼看到 AI Team 当前状态。
- Banner 不新增 API，直接从现有 `execution_state`、任务状态和 `execution_timeline` 推导状态。
- 支持 `analyzing`、`planning`、`developing`、`testing`、`retrying`、`completed` 和 `blocked`。
- 每种状态都有图标、标题、描述和颜色。
- `completed` 时播放成功动画，并高亮完成率 `100%`。
- `blocked` 时继续高亮风险区域，方便定位阻塞任务。

### v1.5 Agent Persona System

- 前端新增 Agent persona 映射，不改变后端 `role` 字段。
- 默认 persona：Sophia / PM Lead、Alex / Backend Engineer、Emma / Frontend Engineer、Daniel / Data Analyst、Olivia / QA Engineer。
- Timeline、团队对话和催办话术统一展示 persona，例如 `Sophia · PM Lead`。
- 每个 persona 配有头像圆点颜色，让 AI Team 更像真实研发团队。

### v1.6 Runnable Prototype Demo

- 生成的所有 prototype 都包含 `if __name__ == "__main__"` 入口和内置 `sample_data`。
- 解压 ZIP 后安装依赖：`python -m pip install -r requirements.txt`。
- 运行 `python marketing_agent.py`、`python risk_control_agent.py` 或其他场景原型时，会自动执行分析、用 Rich 打印标题/指标表/风险高亮，并输出 `JSON_RESULT_START` 到 `JSON_RESULT_END` 之间的 JSON 结果。
- 生成的 `requirements.txt` 默认包含 `rich`，并包含可选表格数据依赖 `pandas`。
- 生成的 `README.md` 会自动写入安装方式、运行方式、测试方式和示例输出，便于解压后直接演示。

## 如何运行

### 1. 创建虚拟环境

```bash
python -m venv .venv
```

Windows PowerShell：

```powershell
.\.venv\Scripts\Activate.ps1
```

macOS / Linux：

```bash
source .venv/bin/activate
```

### 2. 安装依赖

```bash
pip install -r requirements.txt
```

### 3. 启动服务

```bash
uvicorn app.main:app --reload
```

默认地址：

```text
http://127.0.0.1:8000
```

健康检查：

```text
http://127.0.0.1:8000/health
```

接口文档：

```text
http://127.0.0.1:8000/docs
```

前端工作台：

```text
http://127.0.0.1:8000/
```

演示输入：

```text
demo_input.txt
```

可以把 `demo_input.txt` 中的银行营销活动分析示例需求粘贴到前端工作台，点击“创建项目”查看团队对话、任务列表、催办话术、周报和 debug compare 评分。
v0.7 起工作台左侧会显示项目列表，右侧显示当前项目详情；可以切换项目、删除项目，并在详情页继续补充需求生成新一轮团队回应。
v0.8 起左侧新增“模型配置”，可以在页面选择 `rule`、`mock`、`openai` 或 `dashscope`，填写本地 API Key，保存后后续接口会使用新的运行配置。
v0.9 起项目详情区新增“生成交付物”，可以按当前客户需求识别 `marketing`、`risk_control`、`customer_ops`、`bank_general`、`ecommerce` 或 `generic` 场景，并生成可演示 Agent 原型。
v1.1 起创建项目后会进入 Live Execution Simulation，页面会实时刷新执行状态、任务进度、Blocked 风险、催办话术、周报和 Execution Timeline。v1.2 起 QA 首次失败会进入自动修复重试流程，最终显示 Self-healing completed。

## v0.2 新增：模拟团队对话流程

```http
POST /api/v1/simulate-team
```

请求示例：

```json
{
  "message": "客户想做一个银行信用卡营销活动分析，要看哪些客户适合推权益包，并生成活动执行计划。"
}
```

响应包含：

- `conversation_logs`：项目经理、数据分析、后端、前端、项目经理汇总的模拟对话。
- `final_plan`：复用现有需求分析 JSON 结构，包含任务拆解、角色分配、甘特图、催办话术、周报和银行营销方案。

## v0.2 新增：项目状态跟进

MVP 阶段使用内存字典作为运行时缓存；v0.4 起会同步保存到本地 `data/projects.json`，暂不接数据库。
如果 `data/projects.json` 不存在，服务启动或首次保存时会自动创建。

创建项目：

```http
POST /api/v1/projects
```

```json
{
  "message": "客户想做一个银行信用卡营销活动分析，并生成执行计划。"
}
```

创建项目响应会包含 `conversation_history`，用于记录从原始用户需求到团队回应的完整项目内对话历史。
项目名会先根据生成计划的 `requirement_summary` 自动派生。

列出所有项目：

```http
GET /api/v1/projects
```

```json
{
  "projects": [
    {
      "project_id": "proj_xxx",
      "project_name": "银行信用卡营销活动分析与执行",
      "created_at": "2026-04-30T10:00:00Z",
      "updated_at": "2026-04-30T10:10:00Z",
      "task_count": 6,
      "done_count": 1,
      "blocked_count": 0
    }
  ]
}
```

查询项目详情：

```http
GET /api/v1/projects/{project_id}
```

项目详情响应会额外包含实时执行字段：

- `execution_state`：`pending`、`running`、`retrying`、`completed` 或 `blocked`。
- `execution_progress`：模拟执行进度，按 0、20、40、60、80、100 增长。
- `execution_timeline`：实时执行时间线，每条包含 `role`、`action`、`message`、`status` 和 `timestamp`；`status` 可能是 `running`、`failed`、`retrying`、`success`、`done` 等。

追加项目消息并生成新一轮团队回应：

```http
POST /api/v1/projects/{project_id}/messages
```

```json
{
  "message": "客户补充：需要增加手机银行 App 触达渠道，并关注合规审批。"
}
```

响应包含：
- `user_message`：本轮追加的用户消息。
- `team_response`：项目经理、数据分析、后端、前端生成的新一轮回应。
- `conversation_history`：追加后的完整项目对话历史。
- `final_plan`：追加补充建议后的当前计划。

删除项目：

```http
DELETE /api/v1/projects/{project_id}
```

删除成功后会从内存字典和 `data/projects.json` 中移除该项目。

更新任务状态：

```http
PATCH /api/v1/projects/{project_id}/tasks/{task_id}
```

```json
{
  "status": "in_progress"
}
```

`status` 支持：`todo`、`in_progress`、`blocked`、`done`。

根据当前任务状态生成催办话术：

```http
GET /api/v1/projects/{project_id}/followups
```

根据当前任务状态生成周报：

```http
GET /api/v1/projects/{project_id}/weekly-report
```

生成 Agent Builder 交付物：

```http
POST /api/v1/projects/{project_id}/deliverables/generate
```

响应包含：

- `scenario` / `bank_business_scene`：识别出的交付物场景，可能是 `marketing`、`risk_control`、`customer_ops`、`bank_general`、`ecommerce` 或 `generic`。
- `prototype_filename`：原型文件名。
- `agent_name`：Agent 名称，例如“银行营销活动分析 Agent”。
- `agent_goal`：Agent 要解决的客户目标。
- `agent_capabilities`：Agent 能力列表。
- `input_schema` / `output_schema`：可用于后续 API 或表单的输入输出结构。
- `workflow_steps`：Agent 执行工作流。
- `sample_prompt` / `sample_response`：演示用样例。
- `implementation_plan`：从原型到可交付版本的实施计划。
- `prototype_code`：随场景变化的单文件 Python 原型代码。
银行营销场景的 `prototype_code` 文件名为 `marketing_agent.py`，包含 `analyze_channels(data)`、`identify_low_efficiency_channels(data)`、`recommend_actions(data)` 和 `generate_report(data)` 四个核心函数。所有场景都包含 `sample_data`、`_run_demo(sample_data)` 和 `JSON_RESULT_START` / `JSON_RESULT_END` 结果标记。

场景和文件名：

- `marketing`：`marketing_agent.py`
- `risk_control`：`risk_control_agent.py`
- `customer_ops`：`customer_ops_agent.py`
- `bank_general`：`bank_general_agent.py`
- `ecommerce`：`ecommerce_recommendation_agent.py`
- `generic`：`general_analysis_agent.py`

如果需要生成真实代码工作区：

```http
POST /api/v1/projects/{project_id}/workspace/generate
```

请求示例：

```json
{
  "run_tests": true
}
```

响应包含：

- `output_dir`：生成目录，例如 `generated_projects/proj_xxx`。
- `files`：生成文件列表，包含场景原型文件、`requirements.txt`、`README.md` 和对应测试文件。
- `download_url`：ZIP 下载地址。
- `test_result`：当 `run_tests=true` 时返回测试命令、退出码、stdout、stderr 和是否通过。
- `execution_logs`：虚拟研发团队执行日志，每条包含 `role`、`action`、`message`、`status` 和 `timestamp`。

执行日志会覆盖：

- Project Manager：确认交付目标。
- Backend Agent：生成原型代码文件。
- Backend Agent：生成 `requirements.txt`。
- Tech Writer：生成 `README.md`。
- QA Agent：生成测试文件。
- QA Agent：运行测试。
- Project Manager：总结交付结果。

当 `run_tests=true` 且测试通过时，后端会把相关开发任务自动更新为 `done`；如果测试失败，则返回失败输出并把相关开发任务标记为 `blocked`。前端会刷新任务进度统计、催办话术和周报。

下载代码工作区：

```http
GET /api/v1/projects/{project_id}/workspace/download
```

说明：`generated_projects/` 已加入 `.gitignore`，用于本地生成和演示，不作为源代码提交。

### 本地 JSON 持久化

项目数据保存位置：

```text
data/projects.json
```

模型运行配置保存位置：

```text
data/settings.json
```

生成代码工作区位置：

```text
generated_projects/{project_id}/
```

保存时机：

- `POST /api/v1/projects` 创建项目后自动保存。
- `POST /api/v1/projects/{project_id}/messages` 追加项目消息后自动保存。
- `PATCH /api/v1/projects/{project_id}/tasks/{task_id}` 更新任务状态后自动保存。
- `DELETE /api/v1/projects/{project_id}` 删除项目后自动保存。

加载时机：

- 服务启动时自动读取 `data/projects.json`，恢复到内存字典。

说明：

- 当前仍不接数据库。
- `data/projects.json` 是本地运行数据，适合 MVP 演示和本机调试。
- `data/settings.json` 可能包含本地保存的 API Key，已加入 `.gitignore`。这只适合本地开发和演示，不适合生产环境直接明文保存 key；生产部署应改用密钥管理服务或环境变量注入。

## LLM 增强与模型配置

系统支持可选 LLM 增强，并保留规则引擎作为 fallback。默认不启用 LLM；未配置 API key、关闭开关、Provider 不支持、远程调用失败或 LLM 输出未通过 Pydantic 校验时，系统会自动回退到当前规则引擎。

当前只增强两个能力：

- `POST /api/v1/requirements/parse`
- `POST /api/v1/simulate-team`

这两个接口会在响应顶层返回 `source` 字段，用于标记输出来源：

- `rule`：LLM 未启用，直接使用规则引擎。
- `mock_llm`：使用本地 mock LLM 输出并通过 Pydantic 校验。
- `openai_llm`：OpenAI 调用成功，且输出通过 Pydantic 校验。
- `dashscope_llm`：DashScope 调用成功，且输出通过 Pydantic 校验。
- `rule_fallback`：LLM 已启用但不可用、调用失败或输出校验失败，自动回退到规则引擎。

### 配置接口

```http
GET /api/v1/settings/llm
POST /api/v1/settings/llm
POST /api/v1/settings/llm/test
```

`GET /api/v1/settings/llm` 只返回 masked key，不返回明文 API Key：

```json
{
  "use_llm": true,
  "provider": "openai",
  "model": "gpt-4.1-mini",
  "api_key": "sk-****abcd",
  "has_api_key": true,
  "api_key_source": "saved"
}
```

`provider=mock` 不需要 key；`provider=rule` 会关闭 LLM。`provider=openai` 优先使用 `OPENAI_API_KEY`，否则使用本地保存的 key；`provider=dashscope` 优先使用 `DASHSCOPE_API_KEY`，否则使用本地保存的 key。

### 环境变量

```text
OPENAI_API_KEY=你的 OpenAI API Key
DASHSCOPE_API_KEY=你的 DashScope API Key
RD_AGENT_USE_LLM=true
RD_AGENT_MODEL=gpt-4.1-mini
RD_AGENT_LLM_PROVIDER=openai
```

说明：

- `OPENAI_API_KEY`：OpenAI API key。没有配置时自动 fallback 到规则引擎。
- `DASHSCOPE_API_KEY`：DashScope API key。没有配置时自动 fallback 到规则引擎。
- `RD_AGENT_USE_LLM`：是否启用 LLM，支持 `true` / `false`，默认 `false`。
- `RD_AGENT_MODEL`：模型名称，默认 `gpt-4.1-mini`。
- `RD_AGENT_LLM_PROVIDER`：LLM provider，支持 `rule`、`mock`、`openai`、`dashscope`。
- `RD_AGENT_MODEL=mock` 或 `RD_AGENT_LLM_PROVIDER=mock`：启用本地 mock LLM 模式，不调用外部服务，也不需要 API key；仍会生成模拟 JSON 并经过 Pydantic 校验。

Windows PowerShell 示例：

```powershell
$env:OPENAI_API_KEY="你的 OpenAI API Key"
$env:RD_AGENT_USE_LLM="true"
$env:RD_AGENT_MODEL="gpt-4.1-mini"
$env:RD_AGENT_LLM_PROVIDER="openai"
uvicorn app.main:app --reload
```

macOS / Linux 示例：

```bash
export OPENAI_API_KEY="你的 OpenAI API Key"
export RD_AGENT_USE_LLM="true"
export RD_AGENT_MODEL="gpt-4.1-mini"
export RD_AGENT_LLM_PROVIDER="openai"
uvicorn app.main:app --reload
```

### Fallback 策略

以下情况会自动使用规则引擎：

- `RD_AGENT_USE_LLM=false`
- `openai` 未配置 `OPENAI_API_KEY` 或本地保存的 key
- `dashscope` 未配置 `DASHSCOPE_API_KEY` 或本地保存的 key
- `RD_AGENT_LLM_PROVIDER` 不是当前支持的 provider
- OpenAI 或 DashScope API 调用失败
- LLM 返回内容不是合法 JSON
- LLM 返回 JSON 未通过 Pydantic 结构校验

### 调试对比接口

用于同时查看规则引擎输出和增强输出，便于比较 LLM/mock/fallback 行为。

```http
POST /api/v1/debug/compare
```

请求示例：

```json
{
  "message": "客户想做一个银行信用卡营销活动分析，并生成执行计划。"
}
```

响应包含：

- `rule_parse`：规则引擎的需求解析结果。
- `enhanced_parse`：当前增强链路的需求解析结果，可能来源于 `rule`、`mock_llm`、`openai_llm`、`dashscope_llm` 或 `rule_fallback`。
- `rule_team_conversation`：规则引擎的团队对话模拟结果。
- `enhanced_team_conversation`：当前增强链路的团队对话模拟结果。
- `differences_summary`：规则生成的差异摘要，比较 summary、questions 和 conversation_logs 的主要差异。
- `quality_score`：规则评分，范围 0-100。
- `reasons`：评分原因，覆盖 summary 清晰度、questions 合理性、对话真实性和任务拆解完整度。
