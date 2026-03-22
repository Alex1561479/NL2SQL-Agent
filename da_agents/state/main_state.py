import operator
from typing import Annotated, List, Union, Any, Optional
from pydantic import BaseModel, Field

from langchain_core.messages import BaseMessage, HumanMessage, AIMessage, ToolMessage
from langgraph.graph.message import add_messages

class MasterState(BaseModel):
    # --- 核心记忆 ---
    
    messages: Annotated[list[BaseMessage], add_messages]
    
    # --- 当前轮次的输入 ---
    user_query: str
    
    # --- 路由器决策结果 ---
    # 决定下一步去哪：'sql_flow', 'visualization_flow', 'report_flow', 'direct_answer'
    next_step: str | None = None
    
    # --- 临时数据字段 (用于节点间传参) ---
    # 这些字段在每一轮开始时可能为空，或者由 MasterAgent 从历史中恢复
    generated_sql: str | None = None
    sql_result: str | None = None        # 原始数据(JSON string)
    human_answer: str | None = None
    
    # --- 标志位 ---
    sql_result_error: str | None = None
    visualization_path: str | None = None
    report_pdf_path: str | None = None