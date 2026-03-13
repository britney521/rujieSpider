# Downloader
REQUEST_TIMEOUT = 10
# True: ignore system proxy env unless per-request proxy is provided.
DOWNLOADER_DISABLE_ENV_PROXY = True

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
    "random_identity",
    "rate_limit",
    "retry",
]

MIDDLEWARE_CONFIG = {
    "logging": {},
    "random_identity": {
        "enabled": True,
        "rotate_user_agent": True,
        # If spider already sets user-agent headers, keep False to preserve them.
        # Set True when you want global random UA override.
        "force_replace_user_agent": False,
        "user_agents": [
            "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
            "(KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36",
            "Mozilla/5.0 (Macintosh; Intel Mac OS X 13_6) AppleWebKit/537.36 "
            "(KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36",
            "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 "
            "(KHTML, like Gecko) Chrome/123.0.0.0 Safari/537.36",
            "Mozilla/5.0 (Macintosh; Intel Mac OS X 14_3) AppleWebKit/605.1.15 "
            "(KHTML, like Gecko) Version/17.3 Safari/605.1.15",
            "Mozilla/5.0 (Windows NT 10.0; Win64; x64; rv:124.0) Gecko/20100101 Firefox/124.0",
        ],
        "rotate_proxy": False,
        # Configure proxy pool then set rotate_proxy=True.
        # Examples:
        # "http://127.0.0.1:7890"
        # "http://username:password@127.0.0.1:7890"
        "proxies": [],
        # True: keep request.meta["proxy"] if already set by spider/retry flow.
        # False: assign a new random proxy every request.
        "preserve_existing_proxy": True,
    },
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
