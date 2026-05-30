# RD Agent Team 架构说明

## 当前架构图

```mermaid
flowchart TD
    User[用户 / 前端工作台] --> Static[FastAPI Static Files]
    Static --> API[FastAPI API Router]
    User --> API

    API --> RuleEngine[规则引擎 rule_engine]
    API --> LLMClient[LLM 增强层 llm_client]
    API --> ProjectStore[项目运行时缓存 project_store]
    API --> DebugCompare[调试对比 debug_compare]

    LLMClient --> RuleEngine
    LLMClient --> MockLLM[Mock LLM]
    LLMClient --> OpenAI[OpenAI API]

    ProjectStore --> RuleEngine
    ProjectStore --> Repository[project_repository]
    Repository --> JSON[(data/projects.json)]

    DebugCompare --> RuleEngine
    DebugCompare --> LLMClient
```

## 后端模块说明

### app/main.py

FastAPI 应用入口。

职责：

- 创建 FastAPI app。
- 挂载 `/api/v1` 路由。
- 挂载 `/static` 静态文件。
- 提供 `GET /` 前端工作台入口。
- 提供 `/health` 健康检查。

### app/api/v1/router.py

API 路由层。

职责：

- 接收请求。
- 调用服务层。
- 返回 Pydantic 响应模型。
- 将项目或任务不存在转换为 HTTP 404。

### app/schemas/agent.py

Pydantic 数据结构定义。

职责：

- 定义请求模型。
- 定义响应模型。
- 定义任务、角色、甘特图、周报、项目、debug compare 等结构。
- 定义输出来源 `source`。

### app/services/rule_engine.py

规则引擎。

职责：

- 需求解析。
- 任务拆解。
- 角色分配。
- 甘特图数据生成。
- 催办话术生成。
- 周报生成。
- 银行营销活动方案生成。
- 团队对话模拟。

规则引擎是系统 fallback 的基础能力。

### app/services/llm_client.py

LLM 增强层。

职责：

- 根据环境变量判断是否启用 LLM。
- 支持 OpenAI provider。
- 支持 mock LLM 模式。
- 要求 LLM 输出通过 Pydantic 校验。
- 失败时自动 fallback 到规则引擎。

当前增强能力：

- `POST /api/v1/requirements/parse`
- `POST /api/v1/simulate-team`

### app/services/project_store.py

项目运行时缓存。

职责：

- 使用内存字典保存当前项目。
- 创建项目。
- 查询项目。
- 更新任务状态。
- 根据当前任务状态生成催办话术和周报。
- 调用 repository 保存项目。

### app/services/project_repository.py

本地 JSON 持久化层。

职责：

- 确保 `data/projects.json` 存在。
- 加载项目数据。
- 保存项目数据。
- 测试时支持切换文件路径。

### app/services/debug_compare.py

调试对比服务。

职责：

- 同时生成规则引擎输出和增强输出。
- 比较 summary、questions、conversation_logs。
- 生成 `differences_summary`。
- 生成 `quality_score` 和 `reasons`。

### static/

最小前端工作台。

文件：

- `static/index.html`
- `static/app.js`
- `static/style.css`

职责：

- 输入需求。
- 创建项目。
- 展示团队对话。
- 展示任务列表。
- 更新任务状态。
- 展示催办话术、周报和 debug compare 评分。

## 规则引擎 / Mock LLM / Fallback 说明

### 规则引擎

默认能力，不依赖外部服务。

特点：

- 稳定。
- 可测试。
- 无网络依赖。
- 输出结构固定。

输出来源：

```text
source = rule
```

### Mock LLM

本地模拟 LLM 输出，不调用 OpenAI。

启用方式：

```powershell
$env:RD_AGENT_USE_LLM="true"
$env:RD_AGENT_MODEL="mock"
```

特点：

- 不需要 API key。
- 不访问网络。
- 仍走 Pydantic 校验。
- 适合演示 LLM 输出结构和 fallback 逻辑。

输出来源：

```text
source = mock_llm
```

### OpenAI LLM

真实 OpenAI provider。

启用方式：

```powershell
$env:OPENAI_API_KEY="你的 OpenAI API Key"
$env:RD_AGENT_USE_LLM="true"
$env:RD_AGENT_MODEL="gpt-4.1-mini"
$env:RD_AGENT_LLM_PROVIDER="openai"
```

输出来源：

```text
source = openai_llm
```

### Fallback

以下情况会 fallback：

- 未配置 API key。
- Provider 不支持。
- OpenAI 调用失败。
- 返回不是合法 JSON。
- 返回 JSON 未通过 Pydantic 校验。

输出来源：

```text
source = rule_fallback
```

## 数据持久化说明

当前使用本地 JSON 文件，不接数据库。

保存文件：

```text
data/projects.json
```

保存时机：

- 创建项目后保存。
- 更新任务状态后保存。

加载时机：

- 服务启动时加载已有项目。

数据结构：

```json
{
  "projects": [
    {
      "project_id": "proj_xxx",
      "message": "用户需求文本",
      "team_conversation": [],
      "final_plan": {}
    }
  ]
}
```

限制：

- 本地 JSON 适合 MVP 演示，不适合多人并发写入。
- 后续可升级到数据库。
