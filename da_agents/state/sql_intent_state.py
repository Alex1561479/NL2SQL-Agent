import operator
from typing import Annotated
from langgraph.graph.message import add_messages
from pydantic import BaseModel


class IntentAgentState(BaseModel):
    user_query: str
    query_intents: Annotated[list[str], operator.add]
    best_intent: str | None