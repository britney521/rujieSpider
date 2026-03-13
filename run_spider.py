from __future__ import annotations

from typing import Any, Callable, Dict, Iterable, List

from core.downloader import Downloader
from core.engine import Engine
from core.log_i18n import set_log_language, tr
from core.logging_config import get_logger, setup_logging
from core.scheduler import Scheduler
from middlewares.logging_middleware import LoggingMiddleware
from middlewares.random_identity_middleware import RandomIdentityMiddleware
from middlewares.rate_limit_middleware import RateLimitMiddleware
from middlewares.retry_middleware import RetryMiddleware
from pipelines.console_pipeline import ConsolePipeline
from pipelines.csv_pipeline import CSVPipeline
from pipelines.jsonl_pipeline import JSONLPipeline
from pipelines.mysql_pipeline import MySQLPipeline
from spiders.registry import create_spider
import settings as settings

logger = get_logger("APP")


MiddlewareBuilder = Callable[[Dict[str, Any]], Any]
PipelineBuilder = Callable[[Dict[str, Any], Dict[str, Any]], Any]


def _mask_sensitive(config: Dict[str, Any]) -> Dict[str, Any]:
    hidden_keywords = ("password", "token", "secret", "cookie", "proxy")
    masked = {}
    for key, value in config.items():
        if any(word in key.lower() for word in hidden_keywords):
            masked[key] = "***"
        else:
            masked[key] = value
    return masked


def _build_middlewares(enabled: Iterable[str], configs: Dict[str, Dict[str, Any]]) -> List[Any]:
    builders: Dict[str, MiddlewareBuilder] = {
        "logging": lambda cfg: LoggingMiddleware(**cfg),
        "random_identity": lambda cfg: RandomIdentityMiddleware(**cfg),
        "rate_limit": lambda cfg: RateLimitMiddleware(**cfg),
        "retry": lambda cfg: RetryMiddleware(**cfg),
    }
    components: List[Any] = []

    for name in enabled:
        key = str(name).strip()
        if key not in builders:
            raise ValueError(
                f"Unknown middleware '{key}'. Supported: {sorted(builders.keys())}"
            )
        cfg = dict(configs.get(key, {}) or {})
        component = builders[key](cfg)
        components.append(component)
        logger.info(
            tr(
                "flow=build middleware={} config={}",
                "流程=构建 中间件={} 配置={}",
            ),
            key,
            _mask_sensitive(cfg),
        )
    return components


def _build_mysql_pipeline(cfg: Dict[str, Any], context: Dict[str, Any]) -> MySQLPipeline:
    table = cfg.get("table") or context["mysql_table"]
    if not table:
        raise ValueError(
            f"Spider '{context['spider_name']}' has no mysql table, "
            "set spider.mysql_table or PIPELINE_CONFIG['mysql']['table']."
        )
    return MySQLPipeline(
        host=cfg.get("host", "127.0.0.1"),
        port=int(cfg.get("port", 3306)),
        user=cfg.get("user", "root"),
        password=cfg.get("password", ""),
        database=cfg.get("database", "myspider"),
        table=table,
        charset=cfg.get("charset", "utf8mb4"),
        connect_timeout=int(cfg.get("connect_timeout", 10)),
        field_specs=context["field_specs"],
        auto_create_table=bool(cfg.get("auto_create_table", True)),
    )


def _build_pipelines(
    enabled: Iterable[str],
    configs: Dict[str, Dict[str, Any]],
    *,
    field_specs: List[Any],
    mysql_table: str,
    spider_name: str,
) -> List[Any]:
    context = {
        "field_specs": field_specs,
        "mysql_table": mysql_table,
        "spider_name": spider_name,
    }

    builders: Dict[str, PipelineBuilder] = {
        "console": lambda cfg, _ctx: ConsolePipeline(**cfg),
        "jsonl": lambda cfg, ctx: JSONLPipeline(field_specs=ctx["field_specs"], **cfg),
        "csv": lambda cfg, ctx: CSVPipeline(field_specs=ctx["field_specs"], **cfg),
        "mysql": _build_mysql_pipeline,
    }
    components: List[Any] = []

    for name in enabled:
        key = str(name).strip()
        if key not in builders:
            raise ValueError(
                f"Unknown pipeline '{key}'. Supported: {sorted(builders.keys())}"
            )
        cfg = dict(configs.get(key, {}) or {})
        if key == "mysql" and not field_specs:
            raise ValueError(
                f"Spider '{spider_name}' does not define output_field_specs, "
                "cannot enable mysql pipeline."
            )
        component = builders[key](cfg, context)
        components.append(component)
        logger.info(
            tr(
                "flow=build pipeline={} config={}",
                "流程=构建 管道={} 配置={}",
            ),
            key,
            _mask_sensitive(cfg),
        )
    return components


def main() -> None:
    set_log_language(settings.LOG_LANGUAGE)
    setup_logging(
        level=settings.LOG_LEVEL,
        type_colors=settings.LOG_TYPE_COLORS,
        to_file=settings.LOG_TO_FILE,
        file_path=settings.LOG_FILE_PATH,
        file_rotation=settings.LOG_FILE_ROTATION,
        file_retention=settings.LOG_FILE_RETENTION,
        file_level=settings.LOG_FILE_LEVEL,
    )

    logger.info(
        tr(
            "flow=bootstrap step=start spider={}",
            "流程=启动 step=开始 spider={}",
        ),
        settings.SPIDER_NAME,
    )
    spider = create_spider(settings.SPIDER_NAME)
    field_specs = list(spider.get_output_field_specs())
    mysql_table = spider.get_mysql_table()
    logger.info(
        tr(
            "flow=bootstrap step=spider_loaded spider={} field_specs={} mysql_table={}",
            "流程=启动 step=爬虫已加载 spider={} 字段映射={} mysql表={}",
        ),
        spider.name,
        len(field_specs),
        mysql_table or "-",
    )

    scheduler = Scheduler()
    downloader = Downloader(disable_proxy=settings.DOWNLOADER_DISABLE_ENV_PROXY)
    logger.info(
        tr(
            "flow=bootstrap step=core_components_ready",
            "流程=启动 step=核心组件就绪",
        )
    )

    middlewares = _build_middlewares(settings.ENABLED_MIDDLEWARES, settings.MIDDLEWARE_CONFIG)
    pipelines = _build_pipelines(
        settings.ENABLED_PIPELINES,
        settings.PIPELINE_CONFIG,
        field_specs=field_specs,
        mysql_table=mysql_table,
        spider_name=spider.name,
    )

    logger.info(
        tr(
            "flow=bootstrap step=engine_ready middlewares={} pipelines={} concurrency={} progress_log_every={} item_preview_enabled={} item_preview_max_value_length={}",
            "流程=启动 step=引擎就绪 中间件数={} 管道数={} 并发={} 进度日志间隔={} 数据预览开关={} 数据预览最大长度={}",
        ),
        len(middlewares),
        len(pipelines),
        settings.ENGINE_CONCURRENT_REQUESTS,
        settings.ENGINE_PROGRESS_LOG_EVERY,
        settings.ENGINE_ITEM_PREVIEW_ENABLED,
        settings.ENGINE_ITEM_PREVIEW_MAX_VALUE_LENGTH,
    )
    engine = Engine(
        spider=spider,
        scheduler=scheduler,
        downloader=downloader,
        middlewares=middlewares,
        pipelines=pipelines,
        concurrent_requests=settings.ENGINE_CONCURRENT_REQUESTS,
        progress_log_every=settings.ENGINE_PROGRESS_LOG_EVERY,
        item_preview_enabled=settings.ENGINE_ITEM_PREVIEW_ENABLED,
        item_preview_max_value_length=settings.ENGINE_ITEM_PREVIEW_MAX_VALUE_LENGTH,
    )
    engine.run()


if __name__ == "__main__":
    main()
