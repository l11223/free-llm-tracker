# 需求文档

## 简介

将现有的免费 LLM 模型追踪脚本（`src/pull_available_models.py`）重构为一个可维护的 Web 应用。当前脚本从多个 API 提供商获取免费 LLM 模型信息并生成静态 README.md 文件。新系统将提供 Web 界面用于浏览、搜索和筛选模型，采用插件化架构简化新提供商的接入，并引入缓存和错误处理机制提升可靠性。

## 术语表

- **Tracker_App**: 免费 LLM 模型追踪 Web 应用系统
- **Provider_Plugin**: 负责从单个 API 提供商获取模型数据的独立模块
- **Provider_Registry**: 管理所有 Provider_Plugin 注册和发现的中心组件
- **Model_Record**: 标准化的模型数据结构，包含模型 ID、名称、提供商、速率限制等字段
- **Data_Cache**: 缓存层，存储从提供商获取的模型数据以减少 API 调用
- **Name_Resolver**: 将提供商返回的原始模型 ID 映射为人类可读名称的组件
- **Refresh_Scheduler**: 负责定时或按需触发数据刷新的调度器
- **API_Backend**: 基于 FastAPI 的后端服务，提供 RESTful API
- **Web_Frontend**: 基于浏览器的前端界面，用于展示和交互模型数据

## 需求

### 需求 1：提供商插件架构

**用户故事：** 作为开发者，我希望通过插件化架构添加新的 API 提供商，以便无需修改核心代码即可扩展支持的提供商列表。

#### 验收标准

1. THE Provider_Registry SHALL 提供一个标准的 Provider_Plugin 接口，包含 `fetch_models()` 方法和提供商元数据（名称、URL、描述）
2. WHEN 一个新的 Provider_Plugin 被注册到 Provider_Registry 时，THE Provider_Registry SHALL 自动将该插件纳入数据获取流程
3. WHEN Provider_Plugin 的 `fetch_models()` 方法被调用时，THE Provider_Plugin SHALL 返回一个 Model_Record 列表
4. THE Provider_Plugin 接口 SHALL 支持声明所需的环境变量（API 密钥等），以便系统在启动时验证配置完整性
5. IF 一个 Provider_Plugin 缺少所需的环境变量，THEN THE Provider_Registry SHALL 跳过该插件并记录警告日志

### 需求 2：模型数据标准化

**用户故事：** 作为用户，我希望所有提供商的模型数据以统一格式展示，以便我能方便地比较不同提供商的模型。

#### 验收标准

1. THE Model_Record SHALL 包含以下字段：模型 ID、显示名称、提供商名称、提供商 URL、速率限制信息、模型类别（免费/试用）
2. WHEN Provider_Plugin 返回原始模型数据时，THE Tracker_App SHALL 将其转换为标准 Model_Record 格式
3. THE Name_Resolver SHALL 使用映射表将提供商返回的原始模型 ID 转换为人类可读的显示名称
4. WHEN Name_Resolver 遇到未知的模型 ID 时，THE Name_Resolver SHALL 使用原始 ID 作为显示名称并记录该未知 ID
5. THE Model_Record SHALL 以 JSON 格式序列化和反序列化

### 需求 3：数据获取与缓存

**用户故事：** 作为用户，我希望应用能快速加载模型数据，即使某个提供商的 API 暂时不可用也不影响其他数据的展示。

#### 验收标准

1. WHEN Refresh_Scheduler 触发数据刷新时，THE Tracker_App SHALL 并发地从所有已注册的 Provider_Plugin 获取数据
2. WHEN 一个 Provider_Plugin 获取数据成功时，THE Data_Cache SHALL 更新该提供商的缓存数据并记录刷新时间戳
3. IF 一个 Provider_Plugin 获取数据失败，THEN THE Tracker_App SHALL 保留该提供商的上一次缓存数据并记录错误日志
4. WHEN API_Backend 收到模型数据请求时，THE API_Backend SHALL 从 Data_Cache 返回数据，而非直接调用提供商 API
5. THE Data_Cache SHALL 将缓存数据持久化到磁盘（JSON 文件），以便应用重启后无需立即刷新即可提供数据
6. THE Refresh_Scheduler SHALL 支持可配置的定时刷新间隔（默认每 6 小时）和手动触发刷新的 API 端点

### 需求 4：后端 API 服务

**用户故事：** 作为前端开发者，我希望后端提供清晰的 RESTful API，以便前端能获取和筛选模型数据。

#### 验收标准

1. THE API_Backend SHALL 提供 `GET /api/models` 端点，返回所有缓存的模型数据列表
2. WHEN `GET /api/models` 请求包含 `provider` 查询参数时，THE API_Backend SHALL 仅返回指定提供商的模型
3. WHEN `GET /api/models` 请求包含 `search` 查询参数时，THE API_Backend SHALL 返回模型名称或 ID 中包含搜索关键词的模型（不区分大小写）
4. WHEN `GET /api/models` 请求包含 `category` 查询参数（值为 `free` 或 `trial`）时，THE API_Backend SHALL 仅返回对应类别的模型
5. THE API_Backend SHALL 提供 `GET /api/providers` 端点，返回所有已注册提供商的元数据列表
6. THE API_Backend SHALL 提供 `POST /api/refresh` 端点，触发手动数据刷新
7. THE API_Backend SHALL 提供 `GET /api/status` 端点，返回每个提供商的最近刷新时间和状态

### 需求 5：Web 前端界面

**用户故事：** 作为用户，我希望通过 Web 界面浏览和搜索免费 LLM 模型，以便快速找到适合我需求的模型和提供商。

#### 验收标准

1. WHEN 用户访问首页时，THE Web_Frontend SHALL 展示所有免费和试用模型的列表，按提供商分组
2. WHEN 用户在搜索框中输入关键词时，THE Web_Frontend SHALL 实时过滤模型列表，仅显示匹配的模型
3. WHEN 用户选择提供商筛选器时，THE Web_Frontend SHALL 仅显示所选提供商的模型
4. WHEN 用户选择类别筛选器（免费/试用）时，THE Web_Frontend SHALL 仅显示对应类别的模型
5. THE Web_Frontend SHALL 为每个模型展示：显示名称、提供商名称（带链接）、速率限制信息
6. THE Web_Frontend SHALL 展示每个提供商的最近数据刷新时间
7. THE Web_Frontend SHALL 使用 Jinja2 模板引擎进行服务端渲染

### 需求 6：错误处理与可观测性

**用户故事：** 作为运维人员，我希望系统具备完善的错误处理和日志记录，以便我能快速定位和解决问题。

#### 验收标准

1. WHEN 一个 Provider_Plugin 在获取数据时抛出异常，THEN THE Tracker_App SHALL 捕获该异常、记录包含提供商名称和错误详情的日志，并继续处理其他提供商
2. WHEN API_Backend 收到请求时，THE API_Backend SHALL 记录请求方法、路径和响应状态码
3. IF Data_Cache 中没有任何缓存数据，THEN THE API_Backend SHALL 返回 HTTP 503 状态码并附带提示信息
4. WHEN 应用启动时，THE Tracker_App SHALL 验证所有必需的环境变量并记录缺失项的警告

### 需求 7：README 生成兼容

**用户故事：** 作为项目维护者，我希望保留生成静态 README.md 的能力，以便 GitHub 仓库页面继续展示模型列表。

#### 验收标准

1. THE Tracker_App SHALL 提供一个 CLI 命令或 API 端点，基于当前缓存数据生成 README.md 文件
2. WHEN 生成 README.md 时，THE Tracker_App SHALL 使用模板引擎（Jinja2）替代硬编码的 Markdown 拼接
3. WHEN 生成 README.md 时，THE Tracker_App SHALL 自动生成目录（Table of Contents）
