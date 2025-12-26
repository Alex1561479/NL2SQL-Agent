
from typing import TypedDict, Optional


class GraphState(TypedDict):
    user_query: str
    sql_result: str  # <--- 修改：这里现在是纯字符串
    nl_answer: str
    visualization_plan: str | None
    python_code: str | None
    error: Optional[str]
    retry_count: int
    image_path: str | None
    execution_status: str | None
    run_id: int
    sql_result_error: str | None