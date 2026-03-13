from typing import Optional, Union

from core.models import Request, Response


class BaseMiddleware:
    def process_request(self, request: Request) -> Optional[Request]:
        return request

    def process_response(self, response: Response) -> Union[Response, Request, None]:
        return response
