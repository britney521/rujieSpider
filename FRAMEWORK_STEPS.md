# 爬虫框架搭建过程（第 1 阶段）

目标：先完成一个可以跑通的最小内核，观察“调度 -> 下载 -> 解析 -> 管道输出”的完整链路。

## 第 1 步：定义通用数据模型

- 文件：`core/models.py`
- 内容：`Request`、`Response`、`Item`
- 作用：统一模块间的数据协议，后续中间件、管道、调度器都围绕这些对象工作。

## 第 2 步：实现调度器

- 文件：`core/scheduler.py`
- 内容：内存队列 + URL 去重
- 作用：管理抓取任务，不重复抓取相同 URL。

## 第 3 步：实现下载器

- 文件：`core/downloader.py`
- 内容：`urllib` 发起请求，封装状态码、响应文本、错误信息
- 作用：把网络细节隔离在下载器层，便于后续换成异步或浏览器下载器。

## 第 4 步：定义爬虫基类

- 文件：`core/scraper.py`
- 内容：`Spider` 的 `start_requests` 和 `parse`
- 作用：不同站点只需要继承 `Spider` 并编写解析逻辑。

## 第 5 步：实现引擎

- 文件：`core/engine.py`
- 内容：主循环、结果分发、调用中间件与管道
- 作用：作为框架总控，串联各组件。

## 第 6 步：接入最小中间件与管道

- 中间件：`middlewares/base.py`、`middlewares/logging_middleware.py`
- 管道：`pipelines/base.py`、`pipelines/console_pipeline.py`
- 作用：展示可扩展机制，后续可插拔鉴权、代理、重试、入库等逻辑。

## 第 7 步：编写示例爬虫与启动脚本

- 示例爬虫：`spiders/example_spider.py`
- 启动入口：`run_spider.py`
- 作用：验证内核是否跑通。

## 运行方式

```bash
python3 run_spider.py
```

你将看到：

1. 请求进入引擎
2. 中间件打印请求日志
3. 下载器发起抓取
4. 中间件打印响应日志
5. 解析产出 `Item`
6. 管道打印结果

## 下一阶段（第 2 阶段建议）

1. 加入 `RetryMiddleware`（失败重试 + 指数退避）
2. 加入 `RateLimitMiddleware`（每站限速）
3. 增加 `JSON/CSV/DB Pipeline`
4. 把配置外置到 `settings.py`

---

# 爬虫框架搭建过程（第 2 阶段）

目标：让框架具备最基础的容错能力，观察失败请求的重试过程。

## 第 1 步：让调度器支持“重试入队”

- 文件：`core/scheduler.py`
- 改动：`push(request, force=False)`，并按 `method + url` 去重。
- 作用：普通请求仍去重，重试请求可以通过 `force=True` 再次入队。

## 第 2 步：让引擎支持“中间件返回 Request”

- 文件：`core/engine.py`
- 改动：`process_response` 可返回 `Request/Response/None`
- 作用：当中间件决定重试时，直接返回新 `Request`，引擎将其重新加入调度队列。

## 第 3 步：实现 RetryMiddleware

- 文件：`middlewares/retry_middleware.py`
- 逻辑：
  - 失败条件：网络异常或状态码在重试集合中。
  - 重试次数：`max_retries`
  - 退避策略：`base_delay * 2^retry_times`
  - 超过重试上限：记录日志并放行原响应给解析层。

## 第 4 步：示例爬虫加入“失败 + 成功”两个 URL

- 文件：`spiders/example_spider.py`
- 改动：先请求不存在的本地文件，再请求存在文件。
- 作用：你能在一次运行里同时看到“失败重试”和“成功抓取”。

## 第 5 步：接入重试中间件

- 文件：`run_spider.py`
- 改动：中间件顺序为 `LoggingMiddleware` -> `RetryMiddleware`
- 作用：先打印响应日志，再触发重试逻辑，便于观察。

---

# 爬虫框架搭建过程（第 3 阶段）

目标：让请求频率可控，并把关键参数配置化。

## 第 1 步：实现 RateLimitMiddleware

- 文件：`middlewares/rate_limit_middleware.py`
- 逻辑：
  - 按域名维护最近请求时间。
  - 如果间隔不足，执行 `sleep`。
  - 对 `file://` 统一按 `local-file` 域名处理。

## 第 2 步：新增统一配置文件

- 文件：`settings.py`
- 内容：
  - 重试开关、次数、退避基准、重试状态码
  - 限速开关、限速间隔
  - 请求超时
- 作用：把策略参数从代码中抽离，便于调参与环境区分。

## 第 3 步：按配置装配中间件

- 文件：`run_spider.py`
- 改动：
  - 先加载 `LoggingMiddleware`
  - 按配置决定是否加载 `RateLimitMiddleware` 和 `RetryMiddleware`
- 作用：框架具备“可插拔 + 可配置”能力。

## 第 4 步：示例爬虫读取请求超时配置

- 文件：`spiders/example_spider.py`
- 改动：`start_requests` 使用 `REQUEST_TIMEOUT`
- 作用：示例爬虫也遵循统一配置来源。

---

# 爬虫框架搭建过程（第 4 阶段）

目标：把 `Item` 持久化到文件，形成可追溯的数据产物。

## 第 1 步：实现 JSONL 存储管道

- 文件：`pipelines/jsonl_pipeline.py`
- 逻辑：
  - 初始化时自动创建目录。
  - 支持启动时清空或追加写入。
  - 每个 `Item` 以“一行 JSON”写入，便于流式处理和大文件追加。

## 第 2 步：新增管道配置项

- 文件：`settings.py`
- 新增：
  - `CONSOLE_PIPELINE_ENABLED`
  - `JSONL_PIPELINE_ENABLED`
  - `JSONL_OUTPUT_FILE`
  - `JSONL_OVERWRITE_ON_START`
- 作用：不改代码即可切换输出方式和文件路径。

## 第 3 步：入口按配置装配管道

- 文件：`run_spider.py`
- 改动：
  - 控制台输出和 JSONL 落盘都通过配置开关决定。
  - JSONL 文件路径与覆写策略来自配置。
- 作用：框架从“仅打印”升级为“可持久化存储”。

---

# 爬虫框架搭建过程（第 5 阶段）

目标：让文件存储更实用，支持 JSONL 与 CSV 双格式输出。

## 第 1 步：统一补充 Item 元信息

- 文件：`core/engine.py`
- 改动：
  - 在进入管道前自动补 `crawl_time`（UTC ISO 格式）
  - 自动补 `spider` 名称
- 作用：所有存储格式字段对齐，后续分析更稳定。

## 第 2 步：新增 CSV 存储管道

- 文件：`pipelines/csv_pipeline.py`
- 功能：
  - 自动创建目录
  - 支持启动时覆盖或追加
  - 首次写入自动写表头
- 作用：数据可直接用 Excel / pandas 打开分析。

## 第 3 步：新增 CSV 配置项并装配

- 文件：`settings.py`、`run_spider.py`
- 新增配置：
  - `CSV_PIPELINE_ENABLED`
  - `CSV_OUTPUT_FILE`
  - `CSV_OVERWRITE_ON_START`
  - `ITEM_OUTPUT_FIELDS`（后续已迁移到 spider 专属 items 模块）
- 作用：不改代码即可控制 CSV 开关、路径和列结构。

---

# 爬虫框架搭建过程（第 6 阶段）

目标：支持自定义字段映射，新增 MySQL 存储，并切换到豆瓣电影接口抓取。

## 第 1 步：统一字段映射能力

- 文件：`items.py`、`spiders/douban_hot_movie_items.py`、`pipelines/field_mapper.py`
- 能力：
  - 支持字段选择（只输出指定字段）
  - 支持字段重命名（source -> target）
  - 支持默认值
- 作用：JSONL/CSV/MySQL 三种存储都复用同一字段规则。

## 第 2 步：存储层接入字段映射

- 文件：`pipelines/jsonl_pipeline.py`、`pipelines/csv_pipeline.py`
- 改动：
  - 管道初始化支持 `field_specs`
  - 写入时按映射后的字段落盘
- 作用：只改配置即可控制文件输出列。

## 第 3 步：新增 MySQLPipeline

- 文件：`pipelines/mysql_pipeline.py`
- 能力：
  - 连接 MySQL 并写入数据
  - 可选自动建表（按映射字段建列）
  - 任务结束自动关闭连接（由引擎触发）

## 第 4 步：新增豆瓣电影 Spider

- 文件：`spiders/douban_hot_movie_spider.py`
- 数据源：`/rexxar/api/v2/subject/recent_hot/movie`
- 产出字段：电影 ID、标题、评分、评分人数、封面、简介等。

## 第 5 步：统一配置入口

- 文件：`settings.py`、`run_spider.py`
- 改动：
  - 入口按字段映射统一装配 JSONL/CSV/MySQL
  - 字段映射配置迁移到 spider 专属 items 模块（Scrapy 风格）
  - 新增 MySQL 配置项和开关
- 作用：爬取参数、输出字段、存储后端都可配置化。

---

# 爬虫框架搭建过程（第 7 阶段）

目标：去除框架层对单站点的耦合，让 settings/items 保持通用。

## 第 1 步：settings 去业务化

- 文件：`settings.py`
- 改动：
  - 删除豆瓣专属接口配置
  - 增加 `SPIDER_NAME` 作为运行时入口选择
  - `MYSQL_TABLE` 允许为空，空值时采用 spider 自定义表名

## 第 2 步：items 去业务化

- 文件：`items.py`
- 改动：
  - 保留通用 `TypedItem` 与 `make_item`
  - 不再放豆瓣字段与业务构建函数
- 作用：`items.py` 成为框架公共层，不绑定任何站点。

## 第 3 步：业务 Item 下沉到 Spider 目录

- 文件：`spiders/douban_hot_movie_items.py`
- 改动：
  - 放置豆瓣字段映射（`OUTPUT_FIELD_SPECS`）
- 作用：每个 spider 自带字段契约，开发者主要维护“需要输出哪些字段”。

## 第 4 步：Spider 增加输出契约

- 文件：`core/scraper.py`、`spiders/douban_hot_movie_spider.py`
- 改动：
  - `Spider.get_output_field_specs()`
  - `Spider.get_mysql_table()`
  - 豆瓣 spider 声明自身 `output_field_specs`、`mysql_table`
- 作用：存储层从 spider 获取字段定义，不依赖全局硬编码。

## 第 5 步：引入 Spider 注册表

- 文件：`spiders/registry.py`、`run_spider.py`
- 改动：
  - 通过 `SPIDER_NAME` 动态创建 spider
  - 管道字段映射统一读取当前 spider 的输出契约
- 作用：框架可扩展为多 spider 共存，运行入口保持一致。

---

# 爬虫框架搭建过程（第 8 阶段）

目标：让“新增一个站点爬虫”变成标准化动作，而不是手工复制粘贴。

## 第 1 步：增加脚手架生成器

- 文件：`tools/generate_spider.py`
- 功能：
  - 生成 `spiders/<name>_items.py`
  - 生成 `spiders/<name>_spider.py`
  - 自动更新 `spiders/registry.py`
  - 支持 `--dry-run` 预览、`--force` 覆盖
  - 生成的 `items` 文件仅包含字段配置，降低样板代码量

## 第 2 步：为注册表增加自动插入锚点

- 文件：`spiders/registry.py`
- 改动：
  - `# >>> AUTO_IMPORTS / # <<< AUTO_IMPORTS`
  - `# >>> AUTO_REGISTRY / # <<< AUTO_REGISTRY`
- 作用：脚手架可稳定插入 import 与注册映射，避免破坏手工代码。

## 使用方式

```bash
# 预览（不落文件）
python3 tools/generate_spider.py news_site --dry-run

# 真实生成
python3 tools/generate_spider.py news_site
```

生成后：

1. 在 `settings.py` 里把 `SPIDER_NAME` 改为 `news_site`
2. 在 `spiders/news_site_spider.py` 填充抓取与解析逻辑
3. 在 `spiders/news_site_items.py` 定义输出字段映射和 item 结构

---

# 爬虫框架搭建过程（第 9 阶段）

目标：在 `Response` 上提供内建解析能力，降低 spider 编写成本。

## 第 1 步：在 Response 增加 XPath/CSS 接口

- 文件：`core/models.py`
- 改动：
  - 新增 `Response.xpath(query)` 和 `Response.css(query)`
  - 新增 `SelectorList`，支持 `get()/getall()/extract()/extract_first()`
  - 内部缓存 HTML 解析树，避免重复解析

## 第 2 步：示例 spider 切换到 XPath 解析

- 文件：`spiders/example_spider.py`
- 改动：标题解析从正则改为 `response.css("title::text").get()`
- 作用：演示 spider 对新接口的实际用法。

---

# 爬虫框架搭建过程（第 10 阶段）

目标：补齐正则提取接口，提升解析表达力。

## 第 1 步：Selector 增加正则方法

- 文件：`core/models.py`
- 改动：
  - `Selector.re(pattern, flags=0)`
  - `Selector.re_first(pattern, default=None, flags=0)`
- 作用：支持对单个选择结果做正则提取。

## 第 2 步：SelectorList 增加正则方法

- 文件：`core/models.py`
- 改动：
  - `SelectorList.re(pattern, flags=0)`
  - `SelectorList.re_first(pattern, default=None, flags=0)`
- 作用：可直接在链式结果上做批量正则提取。

## 第 3 步：示例 spider 使用 re_first

- 文件：`spiders/example_spider.py`
- 改动：通过 `response.css("h1::text").re_first(...)` 提取 stage 编号
- 作用：演示 `css/xpath + re` 的组合写法。

---

# 爬虫框架搭建过程（第 11 阶段）

目标：为引擎提供异步与并发抓取机制。

## 第 1 步：Engine 切换为 asyncio 并发模型

- 文件：`core/engine.py`
- 改动：
  - `run()` 内部改为 `asyncio.run(...)`
  - 新增异步 worker + `asyncio.Queue`
  - 支持并发消费请求并动态入队新请求
  - 中间件/回调/管道支持同步或异步实现

## 第 2 步：Downloader 增加异步 fetch

- 文件：`core/downloader.py`
- 改动：
  - 新增 `async fetch(...)`
  - 保留 `fetch_sync(...)`，通过 `asyncio.to_thread` 调用
- 作用：在不强依赖第三方异步 HTTP 库的前提下，实现并发下载能力。

## 第 3 步：并发参数配置化

- 文件：`settings.py`、`run_spider.py`
- 新增：
  - `ENGINE_CONCURRENT_REQUESTS`
- 作用：通过配置调节并发抓取数量，无需改引擎代码。

---

# 爬虫框架搭建过程（第 12 阶段）

目标：统一日志体系，移除 `print`，提升可观测性和生产可维护性。

## 第 1 步：新增统一日志初始化

- 文件：`core/logging_config.py`
- 功能：基于 `loguru` 统一配置日志级别、输出格式，并支持按日志类型着色。

## 第 2 步：入口接入日志配置

- 文件：`run_spider.py`、`settings.py`
- 改动：
  - 新增 `LOG_LEVEL`、`LOG_TYPE_COLORS`
  - 启动时调用 `setup_logging(...)`

## 第 3 步：全框架替换 print 为 loguru logger

- 文件：`core/engine.py`、`middlewares/*`、`pipelines/*`、`tools/generate_spider.py`
- 改动：
  - `print(...)` 全部替换为 `get_logger("<TYPE>")` 返回的 logger
  - 通过 `log_type`（如 `ENGINE`、`MIDDLEWARE`、`PIPELINE`）显示不同颜色标签
- 作用：日志可按级别过滤，也可快速按模块类型识别来源，便于排查问题。
