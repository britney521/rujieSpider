# MySpider: 轻量可配置爬虫框架

一个面向学习和中小规模生产任务的 Python 爬虫框架，设计目标是:

- 保留 Scrapy 风格的核心抽象（`Spider` / `Request` / `Response` / `Item`）。
- 降低理解和改造成本（代码结构直观，入口单一，配置集中）。
- 支持真实可用的工程能力（中间件、管道、重试、限速、UA/代理轮换、字段映射、落盘/入库、可观测日志）。

## 框架不同之处

和常见“大而全”爬虫框架相比，这个框架的侧重点是“可读、可改、可控”。

1. 运行时更轻量
- 使用 `asyncio` 引擎调度 worker。
- 下载层基于 `urllib`，通过 `asyncio.to_thread` 接入异步流程。
- 不依赖 Twisted、消息队列或外部调度系统，单机即可跑通。

2. 配置更集中
- 主要策略都在 `settings.py` 管理，包括:
- 爬虫选择、并发、重试、限速、日志语言、数据预览开关、输出目标。

3. 观测信息更偏“业务可读”
- 除了请求/响应日志，还内置运行汇总:
- 获取数据条数、耗时、总错误数、分类错误数（下载/响应/回调/pipeline 等）。
- 支持 item 预览日志与长字段自动截断，便于现场排障。

4. 日志支持中英文切换
- `LOG_LANGUAGE` 支持 `zh` / `en` / `auto`。
- `auto` 会按系统 locale/env 自动选择中文或英文。

5. 字段映射是“一等能力”
- Spider 层定义 `output_field_specs`，统一驱动 JSONL/CSV/MySQL 输出列。
- 支持字段选择、重命名、默认值，减少输出端重复改造。

## 核心优点

1. 上手快
- 代码总量适中，核心链路集中在少量文件，适合快速理解和二次开发。

2. 可控性强
- 中间件和管道按配置顺序装配，策略改动有明确落点，行为可预期。

3. 可观测性好
- 启动日志、构建日志、请求/响应日志、数据预览日志、汇总日志完整闭环。

4. 扩展成本低
- 新增 Spider、Middleware、Pipeline 都是标准插件模式。
- 提供 `tools/generate_spider.py` 脚手架快速生成模板。

5. 工程化友好
- 支持文件日志轮转、保留策略、输出到 JSONL/CSV/MySQL。
- 重试、限速、UA/代理轮换等基础稳定性能力开箱可用。

## 框架架构

```text
Spider.start_requests
    -> Engine
        -> Scheduler(push/dedup)
        -> Worker 并发处理
            -> Request Middlewares
            -> Downloader
            -> Response Middlewares
            -> Spider.parse(callback)
                -> Item -> Pipelines(JSONL/CSV/MySQL/Console)
                -> Request -> 回到 Scheduler
```

## 目录结构

```text
core/           核心引擎、调度、下载、模型、日志与i18n
middlewares/    中间件（logging / random_identity / retry / rate_limit）
pipelines/      输出管道（console / jsonl / csv / mysql）
spiders/        站点爬虫与字段定义
tools/          开发工具（生成 spider 脚手架）
data/           输出数据目录
logs/           日志目录
run_spider.py   启动入口
settings.py     全局配置
```

## 快速开始

### 1) 环境准备

建议 Python 3.10+。

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install loguru lxml cssselect
```

MySQL 输出可选依赖:

```bash
pip install pymysql
```

### 2) 运行

```bash
python3 run_spider.py
```

默认会运行 `settings.py` 中指定的 Spider，并输出日志到控制台和 `logs/myspider.log`。

## 常用配置（settings.py）

以下是最常用的开关:

1. 爬虫与并发
- `SPIDER_NAME`
- `ENGINE_CONCURRENT_REQUESTS`

2. 进度与数据预览
- `ENGINE_PROGRESS_LOG_EVERY` 进度日志间隔（成功 item 条数）。
- `ENGINE_ITEM_PREVIEW_ENABLED` 是否打印数据预览。
- `ENGINE_ITEM_PREVIEW_MAX_VALUE_LENGTH` 预览字段最大长度，超长自动截断。

3. 日志
- `LOG_LEVEL`
- `LOG_LANGUAGE` (`en` / `zh` / `auto`)
- `LOG_TO_FILE` / `LOG_FILE_PATH` / `LOG_FILE_ROTATION` / `LOG_FILE_RETENTION`

4. 中间件
- `ENABLED_MIDDLEWARES`
- `MIDDLEWARE_CONFIG`
- `DOWNLOADER_DISABLE_ENV_PROXY`（是否默认禁用系统代理）

5. 管道
- `ENABLED_PIPELINES`
- `PIPELINE_CONFIG`

## 中间件与管道

### Middlewares

1. `logging`
- 打印请求与响应日志。

2. `random_identity`
- 支持随机切换 `User-Agent`。
- 支持从代理池随机选择代理并写入 `request.meta["proxy"]`。
- 可配置是否覆盖 Spider 已设置的 UA，及是否保留已有代理。

3. `rate_limit`
- 按域名固定间隔限速（异步 sleep，不阻塞事件循环）。

4. `retry`
- 失败重试与指数退避（异步 sleep，不阻塞事件循环）。

### UA / 代理轮换配置示例

```python
DOWNLOADER_DISABLE_ENV_PROXY = True

ENABLED_MIDDLEWARES = [
    "logging",
    "random_identity",
    "rate_limit",
    "retry",
]

MIDDLEWARE_CONFIG = {
    "random_identity": {
        "enabled": True,
        "rotate_user_agent": True,
        "force_replace_user_agent": False,
        "user_agents": [
            "Mozilla/5.0 ... Chrome/124.0.0.0 ...",
            "Mozilla/5.0 ... Firefox/124.0 ...",
        ],
        "rotate_proxy": True,
        "proxies": [
            "http://127.0.0.1:7890",
            "http://username:password@127.0.0.1:7891",
        ],
        "preserve_existing_proxy": False,
    }
}
```

### Pipelines

1. `console`
- 控制台打印 item。

2. `jsonl`
- 每条 item 输出一行 JSON，适合流式处理。

3. `csv`
- 结构化表格输出，便于 Excel/pandas 分析。

4. `mysql`
- 入库 MySQL，支持按字段映射自动建表。

## 新增 Spider

推荐使用脚手架:

```bash
python3 tools/generate_spider.py your_spider_name
```

然后:

1. 在 `spiders/<name>_spider.py` 里补充抓取与解析逻辑。
2. 在 `spiders/<name>_items.py` 里定义 `OUTPUT_FIELD_SPECS`。
3. 在 `settings.py` 设置 `SPIDER_NAME = "<name>"`。

## 日志与统计说明

运行结束时，Engine 会打印汇总日志，包含:

- 获取条数（成功通过 pipeline 的 item 数）
- 产出条数（Spider 产出的 item 数）
- 总耗时
- 总错误数
- 分类错误数（下载/响应/回调/pipeline/worker/关闭pipeline）
- 请求数/响应数

这对判断“数据质量、稳定性、性能瓶颈”很有帮助。

## 适用场景

适合:

- 学习爬虫框架设计与执行链路。
- 中小规模采集任务的快速开发。
- 需要可读代码、可控日志和可定制输出的项目。

不适合:

- 超大规模分布式抓取（当前调度器是内存实现）。
- 强 JS 渲染场景（当前下载器不是浏览器内核）。

## 后续可扩展方向

1. 分布式调度与持久化去重。
2. 更强下载器（aiohttp/playwright）。
3. 指标上报（Prometheus/OpenTelemetry）。
4. 更完整测试体系（中间件/引擎集成测试）。
