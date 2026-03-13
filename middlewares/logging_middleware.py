from core.log_i18n import tr
from core.logging_config import get_logger
from core.models import Request, Response
from middlewares.base import BaseMiddleware

logger = get_logger("MIDDLEWARE")


class LoggingMiddleware(BaseMiddleware):
    def process_request(self, request: Request) -> Request:
        logger.info(
            tr("request method={} url={}", "请求 method={} url={}"),
            request.method,
            request.url,
        )
        return request

    def process_response(self, response: Response) -> Response:
        err = response.meta.get("error")
        if err:
            logger.warning(
                tr("response status={} url={} error={}", "响应 status={} url={} 错误={}"),
                response.status_code,
                response.url,
                err,
            )
        else:
            logger.info(
                tr("response status={} url={} size={}", "响应 status={} url={} 大小={}"),
                response.status_code,
                response.url,
                len(response.text),
            )
        return response
