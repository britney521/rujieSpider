from __future__ import annotations

from pathlib import Path
import sys
from typing import Dict, Optional

from loguru import logger


DEFAULT_TYPE_COLORS: Dict[str, str] = {
    "APP": "white",
    "ENGINE": "blue",
    "MIDDLEWARE": "magenta",
    "PIPELINE": "green",
    "DOWNLOADER": "yellow",
    "SPIDER": "cyan",
    "TOOL": "light-blue",
}

_TYPE_COLORS: Dict[str, str] = dict(DEFAULT_TYPE_COLORS)


def _format_console_record(record) -> str:
    log_type = record["extra"].get("log_type", "APP")
    color = _TYPE_COLORS.get(log_type, "white")
    return (
        "<green>{time:YYYY-MM-DD HH:mm:ss.SSS}</green> | "
        "<level>{level: <8}</level> | "
        f"<{color}>[{log_type}]</{color}> | "
        "<cyan>{name}</cyan>:<cyan>{function}</cyan>:<cyan>{line}</cyan> - "
        "<level>{message}</level>\n"
    )


def _format_file_record(record) -> str:
    log_type = record["extra"].get("log_type", "APP")
    return (
        "{time:YYYY-MM-DD HH:mm:ss.SSS} | "
        "{level: <8} | "
        f"[{log_type}] | "
        "{name}:{function}:{line} - "
        "{message}\n"
    )


def setup_logging(
    level: str = "INFO",
    type_colors: Optional[Dict[str, str]] = None,
    to_file: bool = False,
    file_path: str = "logs/myspider.log",
    file_rotation: str = "10 MB",
    file_retention: str = "7 days",
    file_level: Optional[str] = None,
) -> None:
    global _TYPE_COLORS

    _TYPE_COLORS = dict(DEFAULT_TYPE_COLORS)
    if type_colors:
        _TYPE_COLORS.update({str(k): str(v) for k, v in type_colors.items()})

    logger.remove()
    logger.add(
        sys.stderr,
        level=(level or "INFO").upper(),
        colorize=True,
        format=_format_console_record,
        backtrace=False,
        diagnose=False,
    )

    if to_file:
        log_path = Path(file_path)
        log_path.parent.mkdir(parents=True, exist_ok=True)
        logger.add(
            str(log_path),
            level=(file_level or level or "INFO").upper(),
            colorize=False,
            format=_format_file_record,
            rotation=file_rotation,
            retention=file_retention,
            backtrace=False,
            diagnose=False,
            encoding="utf-8",
        )


def get_logger(log_type: str = "APP"):
    return logger.bind(log_type=log_type)
