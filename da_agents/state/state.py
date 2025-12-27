import operator
from typing import  Annotated, Optional
from langchain_core.messages import BaseMessage
from langgraph.graph.message import add_messages
from pydantic import BaseModel


class SubAgentInfo(BaseModel):
    sub_agent_name: str
    command: str
    master_agent_name: str = None

class AgentState(BaseModel):
    messages: Annotated[list[BaseMessage], add_messages]
    query_intents: Annotated[list[str], operator.add]
    sub_agent_info: Optional[SubAgentInfo] = None

class SqlGlobalState(BaseModel):
    messages: Annotated[list[BaseMessage], add_messages]
    user_query: str | None
    generated_sql: str | None
    sql_result: str | None
    human_answer: str | None
    sql_result_error: str | None
    human_answer_error: str | None
    query_intent: str | None
    schema_link: str | None
    visualization_path: str | None = None
    need_visualization: bool | None
    need_report: bool | None
    final_report_md: str | None = None
    report_pdf_path: str | None = None
    report_error: str | None = None
