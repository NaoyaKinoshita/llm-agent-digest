"""届いた A2A の依頼を DEBUG ログに出す。全エージェント共通。"""

import structlog
from a2a.server.agent_execution import RequestContext

from .view import view_a2a_parts

logger = structlog.get_logger(__name__)


async def log_request(request: RequestContext) -> RequestContext:
    """届いた依頼をログに出すだけで、中身は変えない（ExecuteInterceptor の before_agent）。"""
    logger.debug(
        "a2a_request_received",
        task_id=request.task_id,
        context_id=request.context_id,
        parts=view_a2a_parts(request.message.parts),
    )
    return request
