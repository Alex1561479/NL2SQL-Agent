import operator
from typing import TypedDict, Annotated, Optional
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
