# Downloader
REQUEST_TIMEOUT = 10

# Spider selection
SPIDER_NAME = "douban_hot_movie"

# Engine
ENGINE_CONCURRENT_REQUESTS = 5
# Progress log interval by successful item count. Set 0 to disable progress logs.
ENGINE_PROGRESS_LOG_EVERY = 50
# Log each scraped item's field preview.
ENGINE_ITEM_PREVIEW_ENABLED = True
# Max characters for each field value in item preview logs. Set 0 to disable truncation.
ENGINE_ITEM_PREVIEW_MAX_VALUE_LENGTH = 120

# Logging
LOG_LEVEL = "INFO"
# Log language: "en", "zh", or "auto" (detect from system locale/env)
LOG_LANGUAGE = "zh"
LOG_TYPE_COLORS = {
    "APP": "white",
    "ENGINE": "blue",
    "MIDDLEWARE": "magenta",
    "PIPELINE": "green",
    "DOWNLOADER": "yellow",
    "SPIDER": "cyan",
    "TOOL": "light-blue",
}
LOG_TO_FILE = True
LOG_FILE_PATH = "logs/myspider.log"
LOG_FILE_ROTATION = "10 MB"
LOG_FILE_RETENTION = "7 days"
LOG_FILE_LEVEL = "INFO"

# Enabled components (Scrapy-style by ordered list)
ENABLED_MIDDLEWARES = [
    "logging",
    "rate_limit",
    "retry",
]

MIDDLEWARE_CONFIG = {
    "logging": {},
    "rate_limit": {
        "interval_seconds": 0.15,
    },
    "retry": {
        "max_retries": 2,
        "base_delay": 0.1,
        "retry_statuses": (0, 429, 500, 502, 503, 504),
    },
}

ENABLED_PIPELINES = [
    # "console",
    "jsonl",
    "csv",
    # "mysql",
]

PIPELINE_CONFIG = {
    "console": {},
    "jsonl": {
        "output_file": "data/items.jsonl",
        "overwrite": True,
    },
    "csv": {
        "output_file": "data/items.csv",
        "overwrite": True,
    },
    "mysql": {
        "host": "127.0.0.1",
        "port": 3306,
        "user": "root",
        "password": "",
        "database": "myspider",
        # Empty means using spider-provided table name.
        "table": "",
        "charset": "utf8mb4",
        "connect_timeout": 10,
        "auto_create_table": True,
    },
}
