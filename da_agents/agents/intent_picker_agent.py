from typing import override

from langchain_openai import ChatOpenAI
from da_agents.state.sql_intent_state import IntentAgentState
from da_agents.agents.base_agent import BaseAgent
from ..prompts.intent_picker_prompt import INTENT_PICKER_PROMPT
class IntentPickerAgent(BaseAgent):
    """从多个智能体提取的意图中选择一个意图"""
    def __init__(self):
        deepseek_api_key = "sk-14090e8029614d0bbfe8c3c9a39f2cac"
        model = ChatOpenAI(
                api_key=deepseek_api_key,
                model="deepseek-chat",
                base_url="https://api.deepseek.com",
                temperature=0.7
            )
        super().__init__(
            model=model,
            name="intent_picker_agent",
            saver=None,
            system_prompt=INTENT_PICKER_PROMPT
        )

    @override
    def __call__(self, state: IntentAgentState) -> IntentAgentState:
        # print("Agent State:\n", state.query_intents)
        query = state.user_query
        intents = state.query_intents
        input_prompt = self.make_prompt(intents, query)
        resp = self.agent.invoke(
            input={"messages": [{"role": "user", "content": input_prompt}]}
        )
        processed_intent = self.intent_process(resp["messages"][-1].content)
        update_state: IntentAgentState = {
            "best_intent": processed_intent
        }
        return update_state

    def make_prompt(self, intents: list[str], query) -> str:
        prompt = f"User Query: {query}\n"
        for idx, intent in enumerate(intents):
            prompt += f"Intent {idx + 1}:\n{intent}\n\n"
        return prompt

    def intent_process(self, unprocessed_intent: str) -> str:
        # 提取从大括号之间的内容，包括大括号
        return unprocessed_intent.split("```json")[1].split("```")[0].strip()


if __name__ == "__main__":
    agent = IntentPickerAgent()
    test_query = "查询每个客户的总资产（来自clients表）与其所有投资组合的当前总市值（来自portfolios表）之间的差额，并找出差额绝对值最大的前5个客户。"
    test_intent = [
            """{
                "query_type": "summary",
                "query_indicator": ["total assets", "current market value"],
                "filter_conditions": {
                    "top_n": "5"
                },
                "aggregation_dimension": [],
                "sort_method": [
                    {
                        "sort_field": "absolute difference",
                        "sort_order": "desc"
                    }
                ],
                "brief_description": "Calculate the absolute difference between total assets and current market value for each client, then select the top 5 clients with the largest differences."
            }""",
            """{
                "query_type": "find maximum values",
                "query_indicator": ["absolute difference between total assets and current market value"],
                "filter_conditions": {
                    "limit": "5"
                },
                "aggregation_dimension": [],
                "sort_method": [
                    {
                        "sort_field": "absolute difference",
                        "sort_order": "descending"
                    }
                ],
                "brief_description": "Identify the top 5 clients with the highest absolute difference between their total assets and the current market value of their portfolios."
            }"""
        ]

    print(agent.make_prompt(test_intent, test_query))


