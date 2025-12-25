"""生成sql部分子图的状态"""
from typing import List, Optional, Tuple, Any, Annotated
from langchain_core.messages import BaseMessage
from langgraph.graph.message import add_messages
from pydantic import BaseModel

class ExplorationLog(BaseModel):
    sql: str              # 执行的 SQL 语句 (或工具调用的等价描述)
    database: str         # 目标数据库
    result: str           # 工具返回的结果 (截断后的字符串，用于Prompt)
    tool_name: str        # 调用的工具名称

class SqlGenState(BaseModel):
    messages: Annotated[list[BaseMessage], add_messages]
    schema_link: str | None
    # 存储生成的SQL列表：[(sql, db_name)]
    generated_sql: Tuple[str, str]|None
    # 存储最后一次SQL执行结果的文本表示
    sql_result: str|None
    # 自然语言回答
    human_answer: str|None
    # 存储最终的修正指导
    exploration_report:  str|None
    # 探索历史
    exploration_history: List[ExplorationLog]
    # SQL 生成器的重试次数 (外部循环)
    retry_count: int
    # 探索/验证的步数 (内部子图循环)
    explore_steps: int 
    # 执行回答用户query的sql的错误信息
    sql_error: str|None
    # 执行回答用户query的自然语言回答的错误信息
    human_answer_error: str|None
    # 用户意图 
    user_intent: str|None
    # 用户原始查询
    user_query: str|None