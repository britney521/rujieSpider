import asyncio
from datetime import datetime, timezone
import inspect
from time import perf_counter
from collections.abc import Iterable as IterableABC
from typing import Any, Iterable, List, Optional

from core.downloader import Downloader
from core.log_i18n import tr
from core.logging_config import get_logger
from core.models import Item, Request, Response
from core.scheduler import Scheduler
from core.scraper import Spider

logger = get_logger("ENGINE")


class Engine:
    def __init__(
        self,
        spider: Spider,
        scheduler: Scheduler,
        downloader: Downloader,
        middlewares: Iterable[Any] = (),
        pipelines: Iterable[Any] = (),
        concurrent_requests: int = 5,
        progress_log_every: int = 20,
        item_preview_enabled: bool = True,
        item_preview_max_value_length: int = 120,
    ) -> None:
        self.spider = spider
        self.scheduler = scheduler
        self.downloader = downloader
        self.middlewares: List[Any] = list(middlewares)
        self.pipelines: List[Any] = list(pipelines)
        self.concurrent_requests = max(1, int(concurrent_requests))
        self.progress_log_every = max(0, int(progress_log_every))
        self.item_preview_enabled = bool(item_preview_enabled)
        self.item_preview_max_value_length = max(0, int(item_preview_max_value_length))
        self._request_queue: Optional[asyncio.Queue] = None
        self._stats = self._new_stats()
        self._started_perf: Optional[float] = None

    def run(self) -> None:
        asyncio.run(self._run_async())

    async def _run_async(self) -> None:
        self._request_queue = asyncio.Queue()
        self._stats = self._new_stats()
        self._started_perf = perf_counter()
        try:
            logger.info(
                tr(
                    "flow=engine step=seed_start_requests",
                    "流程=引擎 step=注入起始请求",
                )
            )
            await self._seed_start_requests()
            logger.info(
                tr(
                    "spider={} started concurrency={}",
                    "爬虫={} 已启动 并发={}",
                ),
                self.spider.name,
                self.concurrent_requests,
            )
            logger.info(
                tr(
                    "flow=engine step=queue_seeded size={}",
                    "流程=引擎 step=队列已注入 size={}",
                ),
                self._request_queue.qsize(),
            )

            workers = [
                asyncio.create_task(self._worker(worker_id=i + 1))
                for i in range(self.concurrent_requests)
            ]
            logger.info(
                tr(
                    "flow=engine step=workers_started count={}",
                    "流程=引擎 step=工作协程已启动 count={}",
                ),
                len(workers),
            )
            await self._request_queue.join()
            logger.info(
                tr(
                    "flow=engine step=queue_drained",
                    "流程=引擎 step=队列已清空",
                )
            )
            for _ in workers:
                self._request_queue.put_nowait(None)
            await asyncio.gather(*workers, return_exceptions=True)
        finally:
            await self._close_pipelines()
            logger.info(
                tr(
                    "flow=engine step=summary spider={} data_count={} data_seen={} "
                    "elapsed_s={:.3f} error_count={} error_download={} error_response={} "
                    "error_callback={} error_pipeline={} error_worker={} "
                    "error_pipeline_close={} request_count={} response_count={}",
                    "流程=引擎 step=汇总 spider={} 获取条数={} 产出条数={} "
                    "耗时秒={:.3f} 错误总数={} 下载错误={} 响应错误={} "
                    "回调错误={} 管道错误={} worker错误={} "
                    "关闭管道错误={} 请求数={} 响应数={}",
                ),
                self.spider.name,
                self._stats["items_success"],
                self._stats["items_seen"],
                self._elapsed_seconds(),
                self._stats["errors"],
                self._stats["errors_downloader"],
                self._stats["errors_response"],
                self._stats["errors_callback"],
                self._stats["errors_pipeline"],
                self._stats["errors_worker"],
                self._stats["errors_pipeline_close"],
                self._stats["requests"],
                self._stats["responses"],
            )
            logger.info(
                tr("spider={} finished", "爬虫={} 已结束"),
                self.spider.name,
            )

    async def _worker(self, worker_id: int) -> None:
        while True:
            if self._request_queue is None:  # pragma: no cover
                return
            request = await self._request_queue.get()
            try:
                if request is None:
                    return
                self._stats["requests"] += 1
                await self._process_request(request)
            except Exception as exc:  # pragma: no cover
                self._inc_error("errors_worker")
                logger.exception(
                    tr("worker={} failed err={}", "worker={} 执行失败 err={}"),
                    worker_id,
                    exc,
                )
            finally:
                self._request_queue.task_done()

    async def _process_request(self, request: Request) -> None:
        request = await self._process_request_middlewares(request)
        if request is None:
            return

        try:
            response = await self._maybe_await(self.downloader.fetch(request))
        except Exception as exc:  # pragma: no cover
            self._inc_error("errors_downloader")
            logger.exception(
                tr("downloader failed url={} err={}", "下载失败 url={} err={}"),
                request.url,
                exc,
            )
            return

        self._stats["responses"] += 1
        handled = await self._process_response_middlewares(response)
        if handled is None:
            return
        if isinstance(handled, Request):
            self._enqueue_request(handled, force=True)
            return
        if not isinstance(handled, Response):
            return
        if self._is_error_response(handled):
            self._inc_error("errors_response")

        callback = getattr(self.spider, request.callback, self.spider.parse)
        try:
            async for result in self._iterate_callback_results(callback, handled):
                await self._handle_result(result)
        except Exception as exc:  # pragma: no cover
            self._inc_error("errors_callback")
            logger.exception(
                tr("callback failed url={} err={}", "回调失败 url={} err={}"),
                handled.url,
                exc,
            )

    async def _seed_start_requests(self) -> None:
        start_requests = self.spider.start_requests()
        if inspect.isawaitable(start_requests):
            start_requests = await start_requests

        seeded = 0
        if inspect.isasyncgen(start_requests):
            async for request in start_requests:
                self._enqueue_request(request)
                seeded += 1
            logger.info(
                tr(
                    "flow=engine step=start_requests_seeded count={}",
                    "流程=引擎 step=起始请求已注入 count={}",
                ),
                seeded,
            )
            return

        for request in start_requests:
            self._enqueue_request(request)
            seeded += 1
        logger.info(
            tr(
                "flow=engine step=start_requests_seeded count={}",
                "流程=引擎 step=起始请求已注入 count={}",
            ),
            seeded,
        )

    def _enqueue_request(self, request: Request, force: bool = False) -> None:
        pushed = self.scheduler.push(request, force=force, with_queue=False)
        if not pushed:
            return
        if self._request_queue is None:  # pragma: no cover
            return
        self._request_queue.put_nowait(request)

    async def _handle_result(self, result: Any) -> None:
        if isinstance(result, Request):
            self._enqueue_request(result)
            return
        if isinstance(result, Item):
            self._stats["items_seen"] += 1
            processed = await self._process_item(result)
            if processed:
                self._stats["items_success"] += 1
                self._log_item_preview(result)
                self._log_progress_if_needed()

    async def _process_request_middlewares(self, request: Request) -> Optional[Request]:
        current_request = request
        for middleware in self.middlewares:
            process = getattr(middleware, "process_request", None)
            if process:
                current_request = await self._maybe_await(process(current_request))
                if current_request is None:
                    break
        return current_request

    async def _process_response_middlewares(self, response: Response) -> Any:
        current_response = response
        for middleware in self.middlewares:
            process = getattr(middleware, "process_response", None)
            if process:
                current_response = await self._maybe_await(process(current_response))
                if current_response is None or isinstance(current_response, Request):
                    break
        return current_response

    async def _process_item(self, item: Item) -> bool:
        if "crawl_time" not in item.data:
            item.data["crawl_time"] = datetime.now(timezone.utc).isoformat()
        if "spider" not in item.data:
            item.data["spider"] = self.spider.name

        current_item = item
        for pipeline in self.pipelines:
            process = getattr(pipeline, "process_item", None)
            if process:
                try:
                    current_item = await self._maybe_await(process(current_item))
                except Exception as exc:  # pragma: no cover
                    self._inc_error("errors_pipeline")
                    logger.exception(
                        tr(
                            "pipeline failed pipeline={} source_url={} err={}",
                            "管道执行失败 pipeline={} source_url={} err={}",
                        ),
                        pipeline.__class__.__name__,
                        current_item.source_url if current_item else "-",
                        exc,
                    )
                    return False
                if current_item is None:
                    return False
        return True

    async def _iterate_callback_results(self, callback: Any, response: Response):
        results = callback(response)
        if inspect.isawaitable(results):
            results = await results

        if inspect.isasyncgen(results):
            async for result in results:
                yield result
            return

        if results is None:
            return
        if isinstance(results, (Request, Item)):
            yield results
            return
        if isinstance(results, IterableABC) and not isinstance(results, (str, bytes, dict)):
            for result in results:
                yield result
            return
        yield results

    async def _maybe_await(self, value: Any) -> Any:
        if inspect.isawaitable(value):
            return await value
        return value

    async def _close_pipelines(self) -> None:
        for pipeline in self.pipelines:
            close_fn = getattr(pipeline, "close", None)
            if callable(close_fn):
                try:
                    logger.info(
                        tr(
                            "flow=engine step=close_pipeline pipeline={}",
                            "流程=引擎 step=关闭管道 pipeline={}",
                        ),
                        pipeline.__class__.__name__,
                    )
                    await self._maybe_await(close_fn())
                except Exception as exc:  # pragma: no cover
                    self._inc_error("errors_pipeline_close")
                    logger.warning(
                        tr("close pipeline failed err={}", "关闭管道失败 err={}"),
                        exc,
                    )

    def _is_error_response(self, response: Response) -> bool:
        return bool(response.meta.get("error")) or response.status_code >= 400

    def _elapsed_seconds(self) -> float:
        if self._started_perf is None:
            return 0.0
        return max(0.0, perf_counter() - self._started_perf)

    def _log_progress_if_needed(self) -> None:
        if self.progress_log_every <= 0:
            return
        if self._stats["items_success"] % self.progress_log_every != 0:
            return
        logger.info(
            tr(
                "flow=engine step=progress data_count={} elapsed_s={:.3f} error_count={}",
                "流程=引擎 step=进度 获取条数={} 耗时秒={:.3f} 错误数={}",
            ),
            self._stats["items_success"],
            self._elapsed_seconds(),
            self._stats["errors"],
        )

    def _log_item_preview(self, item: Item) -> None:
        if not self.item_preview_enabled:
            return
        preview = {
            key: self._truncate_value(value)
            for key, value in (item.data or {}).items()
        }
        logger.info(
            tr(
                "flow=engine step=item_preview data={}",
                "流程=引擎 step=数据预览 data={}",
            ),
            preview,
        )

    def _truncate_value(self, value: Any) -> Any:
        if value is None or isinstance(value, (int, float, bool)):
            return value
        text = str(value)
        limit = self.item_preview_max_value_length
        if limit <= 0 or len(text) <= limit:
            return text
        suffix = tr("...(truncated,total={})", "...(已截断,原长={})").format(len(text))
        keep = max(0, limit - len(suffix))
        return f"{text[:keep]}{suffix}"

    def _new_stats(self) -> dict:
        return {
            "requests": 0,
            "responses": 0,
            "items_seen": 0,
            "items_success": 0,
            "errors": 0,
            "errors_downloader": 0,
            "errors_response": 0,
            "errors_callback": 0,
            "errors_pipeline": 0,
            "errors_worker": 0,
            "errors_pipeline_close": 0,
        }

    def _inc_error(self, key: str) -> None:
        self._stats["errors"] += 1
        self._stats[key] += 1
