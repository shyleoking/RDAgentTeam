# RD Agent Team 演示脚本

## 演示目标

向客户或团队展示 RD Agent Team 如何把一段群聊式需求，快速转化为项目执行材料。

本次演示重点：

- 输入银行营销活动分析需求。
- 自动生成开发团队对话。
- 自动生成任务列表和角色分工。
- 更新任务状态并查看催办话术。
- 查看周报和 debug compare 评分。
- 说明规则引擎、mock LLM 和 fallback 的稳定性设计。
- 展示 v0.8 模型配置：rule、mock、openai、dashscope provider 切换和测试连接。
- 展示 v0.9 Agent Builder：按银行营销、电商推荐或通用分析场景生成可演示 Agent 交付物。
- 展示 v1.1 Live Execution Simulation：任务状态、完成率、周报和 Execution Timeline 实时推进。
- 展示 v1.2 QA Retry & Self-Healing Simulation：测试失败后自动修复、重试并完成交付。
- 展示 v1.3 AI Team Console：深色终端风格日志、状态颜色、自动滚动和最新日志高亮。
- 展示 v1.4 Global Project Status Banner：顶部大状态条自动跟随 analyzing、planning、developing、testing、retrying、completed、blocked。
- 展示 v1.5 Agent Persona System：Sophia、Alex、Emma、Daniel、Olivia 以真实团队身份出现在 Timeline、团队对话和催办话术中。
- 展示 v1.6 Runnable Prototype Demo：下载 ZIP 后安装依赖并运行 `python marketing_agent.py`，可看到 Rich 控制台摘要、指标表、风险高亮和 JSON 示例结果。

## 演示准备

启动服务：

```bash
uvicorn app.main:app --reload
```

打开前端工作台：

```text
http://127.0.0.1:8000/
```

建议使用 `demo_input.txt` 中的银行营销活动分析示例需求。

如果要演示真实 provider，可在左侧“模型配置”中填写本地 API Key；也可以继续使用环境变量 `OPENAI_API_KEY` 或 `DASHSCOPE_API_KEY`。本地保存会写入 `data/settings.json`，仅适合开发和演示，不建议生产环境明文保存 key。

## 演示流程

### 1. 展示输入需求

在工作台输入框中粘贴银行营销活动分析需求。

推荐讲解话术：

> 这里模拟客户在群聊中提出的需求。它不是标准 PRD，而是一段自然语言描述。RD Agent Team 的目标就是把这段文本转成可执行的项目材料。

预期结果：

- 页面显示需求文本。
- “创建项目”按钮可点击。

### 2. 创建项目

点击“创建项目”。

推荐讲解话术：

> 系统会先模拟一个开发团队的讨论过程，再生成项目计划。这里的角色包括项目经理、数据分析、后端、前端等。

预期结果：

- 页面顶部显示项目已创建。
- 团队对话区域出现 5 条角色发言。
- 任务列表出现多条任务。
- 项目进入 `running`，完成率从 0% 开始，并在后续几秒内自动推进。
- 催办话术、周报和 debug compare 评分被自动加载。

补充观察点：

- 每隔 2~4 秒，任务会从 `todo` 推进到 `in_progress`，再推进到 `done`。
- 完成率会按 `0% -> 20% -> 40% -> 60% -> 100%` 增长。
- 数据分析、后端、前端等角色会先进入 `in_progress`，QA 测试通过后再统一收尾为 `done`。
- Execution Timeline 会出现 “Backend Agent 正在生成 marketing_agent.py”、“QA Agent 正在运行测试”、“✅ QA Agent 测试通过” 和 “Project Manager 更新周报”。
- 测试通过后，“系统开发”相关任务会自动完成，催办话术和周报随之刷新。
- v1.2 起 QA 首次测试会先模拟失败，项目状态短暂进入 `retrying`；Timeline 继续显示“QA Agent：发现测试失败”“Backend Agent：正在修复问题”“QA Agent：重新运行测试”，最后出现“✅ Self-healing completed”。
- v1.3 起 Timeline 会以 “AI Team Console” 展示，例如 `[10:21:03] Backend Agent generating marketing_agent.py`；running、success、failed、retrying 会分别用蓝、绿、红、黄区分。
- v1.4 起页面顶部 Banner 会从现有 execution timeline 推导 AI Team 状态；completed 会播放成功动画并高亮 100%，blocked 会高亮风险区域。
- v1.5 起角色不再只显示后端 role，而是显示 persona，例如 `Sophia · PM Lead`、`Alex · Backend Engineer`，并带有头像圆点颜色。

### 3. 查看团队对话

展示团队对话区域。

推荐讲解话术：

> 这部分模拟团队在接到需求后的第一轮协作：项目经理先澄清范围，数据分析提出数据需求，后端确认接口边界，前端确认展示方式，最后项目经理汇总。

预期结果：

- 对话顺序为 `project_manager -> data_analyst -> backend -> frontend -> project_manager`。
- 每个角色都有对应职责视角。

### 4. 查看任务列表

展示任务列表。

推荐讲解话术：

> 系统会把需求拆成可执行任务，并分配到不同角色。任务包含优先级、预估工期和当前状态。

预期结果：

- 任务表显示任务名称、角色、优先级、工期和状态。
- 状态下拉支持 `待办`、`进行中`、`阻塞`、`完成`。

### 5. 更新任务状态

把一个任务改成“阻塞”，再把另一个任务改成“完成”。

推荐讲解话术：

> 项目经理可以直接维护任务状态。状态变化后，系统会重新生成催办话术和周报。

预期结果：

- 阻塞任务的催办话术变为风险或延期提醒。
- 完成任务会进入周报的已完成部分。

### 6. 查看催办话术

展示催办话术区域。

推荐讲解话术：

> 这些话术面向项目经理的日常跟进场景，可以直接复制到群里，也可以后续接入企业微信、飞书或钉钉。

预期结果：

- 每个任务都有对应催办内容。
- 阻塞任务有更强的提醒语气。

### 7. 查看周报

展示周报区域。

推荐讲解话术：

> 周报会根据当前任务状态生成，包括已完成、进行中、风险和下周计划。

预期结果：

- 已完成任务出现在 `已完成`。
- 阻塞任务出现在 `风险`。
- 下周计划根据任务列表生成。

### 8. 查看 Debug Compare

展示 debug compare 评分区域。

推荐讲解话术：

> 这个区域用于研发调试和产品验收。它会比较规则引擎和增强输出的差异，并给出一个规则评分，帮助我们判断输出质量是否提升。

预期结果：

- 显示 `quality_score`。
- 显示评分原因 `reasons`。
- 显示规则输出和增强输出的来源。

### 9. 演示模型配置

在左侧“模型配置”区域切换 provider。

推荐讲解话术：

> v0.8 以后，模型配置可以直接在页面上完成。rule 会关闭 LLM，mock 不需要 API Key，openai 和 dashscope 会优先使用环境变量里的 key，也可以使用本地保存的 key。GET settings 只会返回 masked key，避免明文回传给前端。

演示动作：
- 选择 `rule`，保存配置，刷新或创建项目后 `source` 显示为 `rule`。
- 选择 `mock` 和 `mock` 模型，保存配置，创建项目后 `source` 显示为 `mock_llm`。
- 选择 `openai` 或 `dashscope` 但不填 key，点击“测试连接”，预期返回失败提示；再创建项目，业务接口会显示 `rule_fallback`，不会中断演示流程。

### 10. 生成 Agent Builder 交付物

点击项目详情顶部的“生成交付物”按钮。

推荐讲解话术：

> v0.9 以后，RD Agent Team 不只生成项目管理材料，还能把客户需求进一步沉淀成一个可演示的 Agent 原型。系统会先识别交付物场景：包含“银行/信用卡/贷款”进入 bank_marketing，包含“商品/订单/推荐”进入 ecommerce，其他需求进入 generic，然后生成对应的设计说明、schema、工作流、示例和 Python 单文件原型代码。

预期结果：

- 页面出现“Agent Builder 交付物”区域。
- 页面显示当前识别场景，例如 `marketing`、`risk_control` 或 `customer_ops`。
- 可以看到 Agent 设计说明、工作流和 schema。
- 示例 prompt / response 随场景变化。
- `prototype_code` 代码块展示对应文件名：`marketing_agent.py`、`risk_control_agent.py`、`customer_ops_agent.py`、`ecommerce_recommendation_agent.py` 或 `general_analysis_agent.py`。
- 银行营销场景的原型代码包含 `analyze_channels(data)`、`identify_low_efficiency_channels(data)`、`recommend_actions(data)` 和 `generate_report(data)`。

### 11. 生成代码工作区并下载

在“Agent Builder 交付物”区域点击“生成代码工作区”。如需演示自动验证，勾选“运行测试”。

推荐讲解话术：

> v1.0 以后，这一步会更像一个虚拟研发团队在执行交付任务。项目经理先确认目标，后端生成原型和 requirements，技术写作生成 README，QA 生成并运行测试，最后项目经理总结交付结果。

预期结果：

- 页面显示生成目录 `generated_projects/{project_id}/`。
- 文件列表包含场景原型文件、`requirements.txt`、`README.md` 和对应测试文件。
- 页面显示“执行日志 / Execution Timeline”，按顺序列出 Project Manager、Backend Agent、Tech Writer 和 QA Agent 的动作。
- 如果勾选“运行测试”，页面显示测试通过或失败、命令和输出；测试通过会高亮 QA 步骤。
- 测试通过后，相关开发任务自动更新为 `done`，任务统计、催办话术和周报刷新。
- 测试失败时页面不崩溃，会展示失败输出，并把相关开发任务标记为 `blocked`。
- “下载 ZIP”按钮出现，可以下载生成的代码工作区。
- 进入下载后的工作区，先运行 `python -m pip install -r requirements.txt`，再运行 `python marketing_agent.py`、`python risk_control_agent.py`、`python customer_ops_agent.py`、`python ecommerce_recommendation_agent.py` 或 `python general_analysis_agent.py`，可以看到 Rich 标题、关键指标表、风险高亮和 `JSON_RESULT_START` / `JSON_RESULT_END` 之间的 JSON 示例结果。

### 12. 复盘 Live Execution Simulation

等待当前项目状态变为 `completed`，展示任务列表、完成率、催办话术、周报和 Execution Timeline。

推荐讲解话术：

> v1.1 以后，项目不是一次性静态生成，而是由后台 simulation loop 模拟研发团队推进。v1.2 进一步模拟 QA 失败后的自愈能力：QA 发现失败后不停止，后端生成修复日志，QA 重新运行测试，最后完成交付。

预期结果：

- 项目状态显示为 `completed`。
- 完成率显示为 100%。
- 所有相关任务显示为 `done`。
- Timeline 保留完整执行过程，并突出 failed、retrying、success 三种状态。
- Timeline 显示“✅ Self-healing completed”。
- Console 区域固定高度，日志超出后滚动，最新日志会短暂高亮。
- 顶部 Global Project Status Banner 最终显示 “Project delivered successfully.”。
- Timeline、团队对话、催办话术中的角色显示统一使用 persona。
- 周报中的已完成内容同步更新。

## 备用演示：Mock LLM

如果需要演示 LLM 增强链路，但不想调用真实 OpenAI，可以使用 mock 模式：

```powershell
$env:RD_AGENT_USE_LLM="true"
$env:RD_AGENT_MODEL="mock"
uvicorn app.main:app --reload
```

推荐讲解话术：

> Mock LLM 不会访问外部服务，但会走和真实 LLM 相同的结构化校验流程。这样可以演示 LLM 输出、Pydantic 校验和 fallback 机制。

预期结果：

- `source` 显示为 `mock_llm`。
- debug compare 中 enhanced 输出与 rule 输出不同。

也可以直接在页面的“模型配置”中选择 `mock` provider 并保存，无需重启服务。

## 常见问题

### 如果接口失败怎么办？

页面会显示错误提示。可检查：

- FastAPI 服务是否启动。
- 访问地址是否为 `http://127.0.0.1:8000/`。
- 控制台是否有后端异常。

### 数据会保存吗？

会。项目数据保存到：

```text
data/projects.json
```

模型配置保存到：

```text
data/settings.json
```

这些都是本地 JSON 持久化，适合 MVP 演示。`data/settings.json` 可能包含本地 API Key，已加入 `.gitignore`；生产环境应使用环境变量或密钥管理服务。

## v0.7 UI 优化演示补充

### 多项目列表

演示动作：
- 连续创建两个不同项目。
- 观察左侧项目列表自动刷新。
- 点击不同项目，右侧详情随之切换。

推荐讲解话术：
> v0.7 以后，工作台不再只服务单个项目。左侧列表承担项目导航，右侧保持项目详情，适合演示多个客户需求并行管理的场景。

预期看到的结果：
- 左侧项目列表显示项目名、完成数、任务总数和阻塞数。
- 点击项目后，右侧团队对话、任务列表、催办话术、周报和评分切换到对应项目。

### 继续补充需求

演示动作：
- 在当前项目详情里的“继续补充需求”输入框填写一条新需求，例如“客户补充：需要增加手机银行 App 触达渠道，并关注合规审批。”
- 点击“发送给团队”。

推荐讲解话术：
> 真实项目往往不是一次性说清楚的。这里模拟客户继续补充需求，系统会把用户消息追加到项目对话历史，并让项目经理、数据分析、后端和前端生成新一轮回应。

预期看到的结果：
- 团队对话历史追加用户消息和四个角色的新回应。
- 任务、催办话术和周报刷新。
- 项目列表中的更新时间随之变化。

### 阻塞风险与删除项目

演示动作：
- 将一个任务状态改为 `blocked`。
- 查看任务进度统计和 blocked 风险提示。
- 在左侧列表删除一个不再需要的项目。

推荐讲解话术：
> 项目经理可以直接维护任务状态。阻塞任务会在详情页被单独提示，方便演示风险跟进；删除项目会同步更新本地 JSON 文件。

预期看到的结果：
- 任务统计中的阻塞数量增加。
- Blocked 风险提示区域显示阻塞任务。
- 删除项目后，左侧列表和右侧详情同步刷新。
