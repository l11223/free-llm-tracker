# Implementation Plan: Free LLM Tracker App

## Overview

将现有脚本重构为基于 FastAPI 的 Web 应用，采用自底向上的方式：先建立数据模型和核心组件，再构建 Provider 插件，最后组装 API 和前端。

## Tasks

- [x] 1. 搭建项目结构和核心数据模型
  - [x] 1.1 创建项目目录结构和依赖文件
    - 创建 `app/` 目录及子目录 `app/api/`、`app/providers/`、`app/templates/`、`data/cache/`、`tests/`
    - 创建 `requirements.txt`，包含 fastapi、uvicorn、jinja2、httpx、apscheduler、hypothesis、pytest、python-dotenv、requests
    - 创建 `app/__init__.py`、`app/api/__init__.py`、`app/providers/__init__.py`、`tests/__init__.py`
    - _Requirements: 全局_

  - [x] 1.2 实现 ModelRecord 数据模型和 NameResolver
    - 在 `app/models.py` 中实现 `ModelRecord` dataclass，包含 id、name、provider_name、provider_url、category、limits、extra 字段
    - 实现 `to_dict()` 和 `from_dict()` 方法
    - 在 `app/name_resolver.py` 中实现 `NameResolver` 类，包含 `resolve()` 和 `get_unknown_ids()` 方法
    - 将 `src/data.py` 中的 `MODEL_TO_NAME_MAPPING` 迁移为 `data/name_mapping.json`
    - _Requirements: 2.1, 2.2, 2.3, 2.4, 2.5_

  - [ ]* 1.3 编写 ModelRecord 和 NameResolver 的属性测试
    - **Property 2: ModelRecord 序列化往返一致性**
    - **Validates: Requirements 2.5**
    - **Property 3: 名称解析正确性**
    - **Validates: Requirements 2.3, 2.4**
    - **Property 1: ModelRecord 结构完整性**
    - **Validates: Requirements 1.3, 2.1, 2.2**

- [x] 2. 实现缓存层
  - [x] 2.1 实现 DataCache 类
    - 在 `app/cache.py` 中实现 `ProviderCacheEntry` dataclass 和 `DataCache` 类
    - 实现 `get_all_models()`、`get_models_by_provider()`、`update_provider()`、`get_provider_status()`
    - 实现 `load_from_disk()` 和磁盘持久化逻辑（每个 Provider 一个 JSON 文件）
    - _Requirements: 3.2, 3.4, 3.5_

  - [ ]* 2.2 编写 DataCache 的属性测试
    - **Property 6: 缓存成功更新**
    - **Validates: Requirements 3.2**
    - **Property 7: 缓存失败保留旧数据**
    - **Validates: Requirements 3.3**
    - **Property 8: 缓存持久化往返一致性**
    - **Validates: Requirements 3.5**

- [x] 3. Checkpoint - 确保核心组件测试通过
  - Ensure all tests pass, ask the user if questions arise.

- [x] 4. 实现 Provider 插件架构
  - [x] 4.1 实现 BaseProvider 抽象类和 ProviderRegistry
    - 在 `app/providers/base.py` 中实现 `ProviderMeta` dataclass 和 `BaseProvider` 抽象类
    - 在 `app/registry.py` 中实现 `ProviderRegistry`，包含 `register()`、`auto_discover()`、`get_all()`、`refresh_all()` 方法
    - `get_all()` 需检查环境变量完整性，跳过配置不完整的 Provider
    - `refresh_all()` 使用 `concurrent.futures.ThreadPoolExecutor` 并发获取
    - _Requirements: 1.1, 1.2, 1.4, 1.5, 3.1, 6.1_

  - [ ]* 4.2 编写 ProviderRegistry 的属性测试
    - **Property 4: Provider 注册包含性**
    - **Validates: Requirements 1.2**
    - **Property 5: 缺失环境变量跳过**
    - **Validates: Requirements 1.5**
    - **Property 10: Provider 故障隔离**
    - **Validates: Requirements 6.1**

  - [x] 4.3 迁移现有 Provider 为插件
    - 将 `fetch_openrouter_models` → `app/providers/openrouter.py` (OpenRouterProvider)
    - 将 `fetch_groq_models` → `app/providers/groq.py` (GroqProvider)
    - 将 `fetch_gemini_limits` → `app/providers/google_ai.py` (GoogleAIProvider)
    - 将 `fetch_cloudflare_models` → `app/providers/cloudflare.py` (CloudflareProvider)
    - 将 `fetch_github_models` → `app/providers/github_models.py` (GitHubModelsProvider)
    - 将 `fetch_hyperbolic_models` → `app/providers/hyperbolic.py` (HyperbolicProvider)
    - 将 `fetch_samba_models` → `app/providers/sambanova.py` (SambaNovaProvider)
    - 将 `fetch_scaleway_models` → `app/providers/scaleway.py` (ScalewayProvider)
    - 将 `fetch_cohere_models` → `app/providers/cohere.py` (CohereProvider)
    - 将 `fetch_kluster_models` → `app/providers/kluster.py` (KlusterProvider)
    - 将 `fetch_ovh_models` → `app/providers/ovh.py` (OVHProvider)
    - 将 `fetch_chutes_models` → `app/providers/chutes.py` (ChutesProvider)
    - 将 `fetch_lambda_models` → `app/providers/lambda_labs.py` (LambdaLabsProvider)
    - 每个 Provider 实现 `get_meta()` 和 `fetch_models()`，返回 ModelRecord 列表
    - 在 `app/providers/__init__.py` 中注册所有 Provider
    - _Requirements: 1.1, 1.2, 1.3, 2.2_

  - [ ]* 4.4 编写 Provider 数据解析的单元测试
    - 为每个 Provider 编写单元测试，使用 mock API 响应验证数据解析逻辑
    - _Requirements: 1.3, 2.2_

- [x] 5. Checkpoint - 确保 Provider 插件测试通过
  - Ensure all tests pass, ask the user if questions arise.

- [x] 6. 实现 API 后端和前端
  - [x] 6.1 实现 FastAPI 应用和 API 路由
    - 在 `app/main.py` 中创建 FastAPI 应用实例，配置启动事件（加载缓存、启动调度器）
    - 在 `app/config.py` 中实现配置管理（环境变量读取、刷新间隔等）
    - 在 `app/api/routes.py` 中实现 `GET /api/models`（支持 provider、search、category 筛选）、`GET /api/providers`、`POST /api/refresh`、`GET /api/status`
    - 在 `app/scheduler.py` 中配置 APScheduler 定时刷新
    - _Requirements: 4.1, 4.2, 4.3, 4.4, 4.5, 4.6, 4.7, 3.6, 6.2, 6.3_

  - [ ]* 6.2 编写 API 筛选的属性测试
    - **Property 9: API 筛选正确性**
    - **Validates: Requirements 4.2, 4.3, 4.4**

  - [ ]* 6.3 编写 API 端点的单元测试
    - 使用 FastAPI TestClient 测试各端点的基本响应
    - 测试空缓存时返回 503
    - _Requirements: 4.1, 4.5, 4.6, 4.7, 6.3_

  - [x] 6.4 实现前端页面
    - 创建 `app/templates/index.html`，使用 Jinja2 模板渲染模型列表
    - 实现按提供商分组展示、搜索框、提供商筛选器、类别筛选器（客户端 JavaScript）
    - 展示每个模型的名称、提供商（带链接）、速率限制
    - 展示每个提供商的最近刷新时间
    - 在 `app/main.py` 中添加 `GET /` 路由渲染首页
    - _Requirements: 5.1, 5.2, 5.3, 5.4, 5.5, 5.6, 5.7_

  - [ ]* 6.5 编写前端渲染的属性测试
    - **Property 12: 前端模型渲染完整性**
    - **Validates: Requirements 5.5**

- [x] 7. 实现 README 生成器
  - [x] 7.1 实现 ReadmeGenerator 和 CLI 入口
    - 在 `app/readme_generator.py` 中实现 `ReadmeGenerator`，使用 Jinja2 模板生成 README
    - 创建 `app/templates/readme.md.j2` 模板，替代现有的硬编码 Markdown 拼接
    - 实现 TOC 自动生成逻辑
    - 在 `cli.py` 中实现 CLI 入口，支持 `python cli.py generate-readme` 命令
    - 在 API 中添加 `POST /api/generate-readme` 端点
    - _Requirements: 7.1, 7.2, 7.3_

  - [ ]* 7.2 编写 README 生成的属性测试
    - **Property 11: README 目录生成正确性**
    - **Validates: Requirements 7.3**

- [x] 8. 集成与收尾
  - [x] 8.1 实现启动时环境变量验证和日志配置
    - 在应用启动时验证所有 Provider 的必需环境变量
    - 配置结构化日志（包含 Provider 名称、操作类型）
    - _Requirements: 6.1, 6.2, 6.4_

  - [ ]* 8.2 编写集成测试
    - 测试完整的数据刷新流程（使用 mock Provider）
    - 测试 API → Cache → Provider 的端到端数据流
    - _Requirements: 3.1, 3.2, 3.3, 6.1_

- [x] 9. Final checkpoint - 确保所有测试通过
  - Ensure all tests pass, ask the user if questions arise.

## Notes

- 标记 `*` 的任务为可选任务，可跳过以加速 MVP 开发
- 每个任务引用了具体的需求编号以确保可追溯性
- Checkpoint 任务用于增量验证
- 属性测试验证通用正确性属性，单元测试验证具体示例和边界情况
