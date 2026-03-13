from typing import Any, Sequence

from core.log_i18n import tr
from core.logging_config import get_logger
from core.models import Item
from pipelines.base import BasePipeline
from pipelines.field_mapper import FieldSpec, field_spec_targets, item_to_record

logger = get_logger("PIPELINE")


class MySQLPipeline(BasePipeline):
    def __init__(
        self,
        host: str,
        port: int,
        user: str,
        password: str,
        database: str,
        table: str,
        charset: str = "utf8mb4",
        connect_timeout: int = 10,
        field_specs: Sequence[FieldSpec] = (),
        auto_create_table: bool = True,
    ) -> None:
        try:
            import pymysql
        except ImportError as exc:
            raise RuntimeError(
                "MySQLPipeline requires pymysql. Install it with: pip install pymysql"
            ) from exc

        self._pymysql = pymysql
        self.table = table
        self.field_specs = list(field_specs)
        self.columns = field_spec_targets(self.field_specs)
        if not self.columns:
            raise ValueError("MySQLPipeline requires non-empty field_specs")

        self.connection = self._pymysql.connect(
            host=host,
            port=port,
            user=user,
            password=password,
            database=database,
            charset=charset,
            connect_timeout=connect_timeout,
            autocommit=True,
        )

        if auto_create_table:
            self._ensure_table()
        logger.info(
            tr("mysql connected table={} columns={}", "mysql 已连接 table={} 列数={}"),
            self.table,
            len(self.columns),
        )

    def _quote_ident(self, ident: str) -> str:
        return f"`{ident.replace('`', '``')}`"

    def _ensure_table(self) -> None:
        col_defs = [f"{self._quote_ident(col)} TEXT NULL" for col in self.columns]
        ddl = (
            f"CREATE TABLE IF NOT EXISTS {self._quote_ident(self.table)} "
            f"(id BIGINT PRIMARY KEY AUTO_INCREMENT, {', '.join(col_defs)}) "
            "ENGINE=InnoDB DEFAULT CHARSET=utf8mb4"
        )
        with self.connection.cursor() as cursor:
            cursor.execute(ddl)

    def process_item(self, item: Item) -> Item:
        self.connection.ping(reconnect=True)

        record = item_to_record(item, self.field_specs)
        values = [record.get(col) for col in self.columns]
        placeholders = ", ".join(["%s"] * len(self.columns))
        column_sql = ", ".join(self._quote_ident(col) for col in self.columns)
        sql = (
            f"INSERT INTO {self._quote_ident(self.table)} "
            f"({column_sql}) VALUES ({placeholders})"
        )

        normalized_values = [self._normalize_value(v) for v in values]
        with self.connection.cursor() as cursor:
            cursor.execute(sql, normalized_values)
        return item

    def _normalize_value(self, value: Any) -> Any:
        if value is None:
            return None
        if isinstance(value, (str, int, float, bool)):
            return value
        return str(value)

    def close(self) -> None:
        if self.connection:
            self.connection.close()
            logger.info(
                tr("mysql connection closed table={}", "mysql 连接已关闭 table={}"),
                self.table,
            )
