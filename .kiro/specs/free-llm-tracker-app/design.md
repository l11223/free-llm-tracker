# 设计文档：Free LLM Tracker App

## 概述

将现有的单体脚本 `pull_available_models.py` 重构为基于 FastAPI 的 Web 应用。核心设计思路：

1. 将每个提供商的获取逻辑抽取为独立的 Provider Plugin
2. 引入基于 JSON 文件的缓存层，解耦数据获取与数据展示
3. 使用 FastAPI 提供 RESTful API，Jinja2 模板渲染前端页面
4. 保留 README.md 生成能力作为 CLI 命令

技术栈选择：
- **后端框架**: FastAPI — 自带 OpenAPI 文档、异步支持、类型校验
- **模板引擎**: Jinja2 — FastAPI 原生支持，用于前端 SSR 和 README 生成
- **数据缓存**: JSON 文件 — 简单可靠，无需额外数据库依赖
- **定时任务**: APScheduler — 轻量级 Python 调度库
- **测试框架**: pytest + hypothesis（属性测试）

## 架构

```mermaid
graph TB
    subgraph "Web 应用"
        API[FastAPI API Backend]
        FE[Jinja2 Frontend]
        SCH[APScheduler]
    end

    subgraph "核心层"
        PR[Provider Registry]
        NR[Name Resolver]
        DC[Data Cache - JSON Files]
    end

    subgraph "Provider Plugins"
        P1[OpenRouter Plugin]
        P2[Groq Plugin]
        P3[Google AI Studio Plugin]
        P4[Cloudflare Plugin]
        P5[GitHub Models Plugin]
        PN[... 更多插件]
    end

    API --> DC
    API --> PR
    FE --> API
    SCH --> PR
    PR --> P1
    PR --> P2
    PR --> P3
    PR --> P4
    PR --> P5
    PR --> PN
    P1 --> NR
    P2 --> NR
    P3 --> NR
    PR --> DC
```

数据流：
1. APScheduler 定时触发 → Provider Registry 并发调用所有 Plugin → 各 Plugin 返回 Model_Record 列表 → Data Cache 更新 JSON 文件
2. 用户请求 → FastAPI → 从 Data Cache 读取 → 返回 JSON 或渲染 HTML

## 组件与接口

### Provider Plugin 接口

```python
from abc import ABC, abstractmethod
from dataclasses import dataclass

@dataclass
class ProviderMeta:
    name: str           # 如 "OpenRouter"
    url: str            # 如 "https://openrouter.ai"
    description: str    # 简短描述
    category: str       # "free" 或 "trial"
    required_env_vars: list[str]  # 所需环境变量名

class BaseProvider(ABC):
    @abstractmethod
    def get_meta(self) -> ProviderMeta:
        """返回提供商元数据"""
        ...

    @abstractmethod
    def fetch_models(self) -> list[dict]:
        """获取模型列表，返回 Model_Record 字典列表"""
        ...
```

每个现有的 `fetch_*` 函数将被重构为一个 `BaseProvider` 子类。例如 `fetch_openrouter_models` → `OpenRouterProvider`。

### Provider Registry

```python
class ProviderRegistry:
    def __init__(self):
        self._providers: dict[str, BaseProvider] = {}

    def register(self, provider: BaseProvider) -> None:
        """注册一个 Provider Plugin"""
        ...

    def auto_discover(self, package: str) -> None:
        """自动发现并注册指定包下的所有 Provider"""
        ...

    def get_all(self) -> list[BaseProvider]:
        """返回所有已注册且配置完整的 Provider"""
        ...

    def get_by_name(self, name: str) -> BaseProvider | None:
        """按名称查找 Provider"""
        ...

    async def refresh_all(self, cache: DataCache) -> dict[str, RefreshResult]:
        """并发刷新所有 Provider 数据并更新缓存"""
        ...
```

### Data Cache

```python
@dataclass
class ProviderCacheEntry:
    provider_name: str
    models: list[ModelRecord]
    last_refresh: datetime
    status: str  # "success" 或 "error"
    error_message: str | None

class DataCache:
    def __init__(self, cache_dir: str = "data/cache"):
        ...

    def get_all_models(self) -> list[ModelRecord]:
        """返回所有缓存的模型"""
        ...

    def get_models_by_provider(self, provider: str) -> list[ModelRecord]:
        ...

    def update_provider(self, entry: ProviderCacheEntry) -> None:
        """更新单个提供商的缓存数据并持久化到磁盘"""
        ...

    def get_provider_status(self) -> list[dict]:
        """返回每个提供商的刷新状态"""
        ...

    def load_from_disk(self) -> None:
        """从磁盘加载缓存"""
        ...
```

### Name Resolver

```python
class NameResolver:
    def __init__(self, mapping: dict[str, str]):
        self._mapping = {k.lower(): v for k, v in mapping.items()}
        self._unknown_ids: set[str] = set()

    def resolve(self, model_id: str) -> str:
        """将模型 ID 映射为显示名称"""
        ...

    def get_unknown_ids(self) -> set[str]:
        """返回所有未映射的模型 ID"""
        ...
```

### API 端点

```
GET  /api/models?provider=xxx&search=xxx&category=free|trial
GET  /api/providers
POST /api/refresh
GET  /api/status
GET  /                    → 首页 HTML（Jinja2 SSR）
```

### README 生成器

```python
class ReadmeGenerator:
    def __init__(self, template_path: str, cache: DataCache):
        ...

    def generate(self) -> str:
        """基于缓存数据和 Jinja2 模板生成 README.md 内容"""
        ...
```

## 数据模型

### ModelRecord

```python
@dataclass
class ModelRecord:
    id: str                          # 提供商原始模型 ID
    name: str                        # 人类可读显示名称
    provider_name: str               # 提供商名称
    provider_url: str                # 提供商 URL
    category: str                    # "free" 或 "trial"
    limits: dict[str, int] | None    # 速率限制，如 {"requests/minute": 20}
    extra: dict | None               # 提供商特有的额外信息

    def to_dict(self) -> dict:
        ...

    @classmethod
    def from_dict(cls, data: dict) -> "ModelRecord":
        ...
```

### ProviderCacheEntry（JSON 持久化格式）

每个提供商的缓存存储为 `data/cache/{provider_name}.json`：

```json
{
  "provider_name": "OpenRouter",
  "last_refresh": "2024-01-15T10:30:00Z",
  "status": "success",
  "error_message": null,
  "models": [
    {
      "id": "meta-llama/llama-3.1-8b-instruct:free",
      "name": "Llama 3.1 8B Instruct",
      "provider_name": "OpenRouter",
      "provider_url": "https://openrouter.ai",
      "category": "free",
      "limits": {"requests/minute": 20, "requests/day": 50},
      "extra": null
    }
  ]
}
```

### 项目目录结构

```
├── app/
│   ├── __init__.py
│   ├── main.py              # FastAPI 应用入口
│   ├── config.py             # 配置管理
│   ├── models.py             # 数据模型（ModelRecord 等）
│   ├── cache.py              # DataCache 实现
│   ├── name_resolver.py      # NameResolver
│   ├── registry.py           # ProviderRegistry
│   ├── scheduler.py          # APScheduler 配置
│   ├── readme_generator.py   # README 生成器
│   ├── api/
│   │   ├── __init__.py
│   │   └── routes.py         # API 路由
│   ├── providers/
│   │   ├── __init__.py
│   │   ├── base.py           # BaseProvider 抽象类
│   │   ├── openrouter.py
│   │   ├── groq.py
│   │   ├── google_ai.py
│   │   ├── cloudflare.py
│   │   ├── github_models.py
│   │   ├── hyperbolic.py
│   │   ├── sambanova.py
│   │   ├── scaleway.py
│   │   ├── cohere.py
│   │   ├── kluster.py
│   │   ├── ovh.py
│   │   ├── chutes.py
│   │   └── lambda_labs.py
│   └── templates/
│       ├── index.html         # 首页模板
│       └── readme.md.j2       # README Jinja2 模板
├── data/
│   ├── cache/                 # 缓存 JSON 文件
│   └── name_mapping.json      # 从 data.py 迁移的名称映射
├── tests/
│   ├── __init__.py
│   ├── test_models.py
│   ├── test_cache.py
│   ├── test_name_resolver.py
│   ├── test_registry.py
│   └── test_api.py
├── requirements.txt
└── cli.py                     # CLI 入口（README 生成等）
```


## 正确性属性

*属性（Property）是一种在系统所有有效执行中都应成立的特征或行为——本质上是关于系统应该做什么的形式化陈述。属性是人类可读规范与机器可验证正确性保证之间的桥梁。*

### Property 1: ModelRecord 结构完整性

*For any* 原始模型数据（包含 id 字段的字典），将其转换为 ModelRecord 后，结果对象应包含所有必需字段（id、name、provider_name、provider_url、category），且所有字符串字段非空。

**Validates: Requirements 1.3, 2.1, 2.2**

### Property 2: ModelRecord 序列化往返一致性

*For any* 有效的 ModelRecord 对象，将其序列化为 JSON 字典再反序列化回 ModelRecord，应产生与原始对象等价的结果。

**Validates: Requirements 2.5**

### Property 3: 名称解析正确性

*For any* 模型 ID，如果该 ID 存在于映射表中，Name_Resolver 应返回映射的显示名称；如果不存在，应返回原始 ID 本身，并将该 ID 记录为未知。

**Validates: Requirements 2.3, 2.4**

### Property 4: Provider 注册包含性

*For any* 一组 Provider_Plugin 实例，将它们全部注册到 Provider_Registry 后，调用 `get_all()` 应返回所有已注册且配置完整的 Provider，且不遗漏任何一个。

**Validates: Requirements 1.2**

### Property 5: 缺失环境变量跳过

*For any* Provider_Plugin，如果其声明的必需环境变量中有任何一个缺失，Provider_Registry 的 `get_all()` 结果中不应包含该 Provider。

**Validates: Requirements 1.5**

### Property 6: 缓存成功更新

*For any* 提供商名称和模型列表，当缓存更新操作成功完成后，从缓存中查询该提供商的模型应返回刚刚写入的模型列表，且刷新时间戳不早于更新操作开始时间。

**Validates: Requirements 3.2**

### Property 7: 缓存失败保留旧数据

*For any* 已有缓存数据的提供商，当该提供商的数据刷新失败时，缓存中该提供商的模型数据应与失败前完全一致。

**Validates: Requirements 3.3**

### Property 8: 缓存持久化往返一致性

*For any* 一组 ProviderCacheEntry 数据，将其写入磁盘后创建新的 DataCache 实例并从磁盘加载，加载后的数据应与写入前的数据等价。

**Validates: Requirements 3.5**

### Property 9: API 筛选正确性

*For any* 缓存的模型集合和筛选参数（provider、search、category），API 返回的所有模型都应满足筛选条件：provider 筛选时所有结果的 provider_name 匹配；search 筛选时所有结果的 name 或 id 包含搜索词（不区分大小写）；category 筛选时所有结果的 category 匹配。

**Validates: Requirements 4.2, 4.3, 4.4**

### Property 10: Provider 故障隔离

*For any* 一组 Provider_Plugin，当其中任意一个在 fetch_models 时抛出异常，其余 Provider 的数据获取应正常完成且缓存应正确更新。

**Validates: Requirements 6.1**

### Property 11: README 目录生成正确性

*For any* 生成的 README Markdown 内容，其目录（TOC）中的条目应与文档中的二级和三级标题一一对应。

**Validates: Requirements 7.3**

### Property 12: 前端模型渲染完整性

*For any* ModelRecord，渲染后的 HTML 片段应包含该模型的显示名称、提供商名称和提供商链接。

**Validates: Requirements 5.5**

## 错误处理

| 场景 | 处理方式 |
|------|---------|
| Provider API 请求超时 | 设置 10 秒超时，超时后记录错误，保留旧缓存 |
| Provider API 返回非 200 状态码 | 记录状态码和响应体，保留旧缓存 |
| Provider API 返回无效 JSON | 捕获 JSONDecodeError，记录错误，保留旧缓存 |
| 缺少必需环境变量 | 启动时警告，跳过对应 Provider |
| 缓存文件损坏 | 捕获解析错误，该 Provider 视为无缓存 |
| 所有 Provider 均失败 | API 返回 503，前端显示"数据暂时不可用" |
| 磁盘写入失败 | 记录错误，内存缓存仍可用 |

## 测试策略

### 单元测试（pytest）

- ModelRecord 的创建、字段验证
- NameResolver 的已知 ID 和未知 ID 处理
- DataCache 的 CRUD 操作
- API 路由的基本响应（使用 FastAPI TestClient）
- README 生成器的模板渲染
- 各 Provider Plugin 的数据解析（使用 mock 响应）

### 属性测试（hypothesis）

使用 `hypothesis` 库进行属性测试，每个属性测试至少运行 100 次迭代。

每个测试需标注对应的设计属性：
- 标注格式：**Feature: free-llm-tracker-app, Property {number}: {property_text}**

属性测试覆盖：
- Property 1: 生成随机原始模型数据 → 验证转换后的 ModelRecord 结构完整
- Property 2: 生成随机 ModelRecord → 序列化 → 反序列化 → 验证等价
- Property 3: 生成随机模型 ID 和映射表 → 验证解析结果正确
- Property 4: 生成随机 Provider 集合 → 注册 → 验证全部包含
- Property 5: 生成随机 Provider（含缺失 env var）→ 验证被跳过
- Property 6: 生成随机模型数据 → 更新缓存 → 验证缓存内容和时间戳
- Property 7: 预设缓存 → 模拟失败 → 验证旧数据不变
- Property 8: 生成随机缓存数据 → 写入磁盘 → 重新加载 → 验证等价
- Property 9: 生成随机模型集合和筛选参数 → 验证返回结果满足条件
- Property 10: 生成 N 个 Provider（1 个抛异常）→ 验证其余正常完成
- Property 11: 生成随机模型数据 → 生成 README → 验证 TOC 与标题对应
- Property 12: 生成随机 ModelRecord → 渲染 HTML → 验证包含必需信息

### 测试工具

- **pytest**: 单元测试框架
- **hypothesis**: 属性测试库
- **httpx / FastAPI TestClient**: API 端点测试
- **unittest.mock**: 模拟外部 API 调用
