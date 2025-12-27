from typing import Any, Optional

from langchain_openai import ChatOpenAI
from langchain_core.messages import HumanMessage

from ..prompts.answer_prompt import ANSWER_PROMPT
from ..state.sql_gen_state import SqlGenState


class AnswerAgent:
    def __init__(
        self,
        model: ChatOpenAI
    ) -> None:
        self.llm = model

    def answer(self, state: SqlGenState) -> str:
        user_query = state.user_query
        user_intent = state.user_intent
        sql_text = state.generated_sql
        sql_result = state.sql_result

        # 3. 填充 Prompt
        formatted_prompt = ANSWER_PROMPT.format(
            user_intent=user_intent,
            user_query=user_query,
            sql=sql_text,
            sql_result=sql_result
        )

        # 4. 调用 LLM
        resp = self.llm.invoke([HumanMessage(content=formatted_prompt)])

        print(f"--- [AnswerAgent] LLM Response: {resp.content.strip()} ---")
        
        return resp.content.strip()

