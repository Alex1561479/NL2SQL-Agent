from typing import override

from langchain_openai import ChatOpenAI
from da_agents.State.state import AgentState
from da_agents.agents.base_agent import BaseAgent
class IntentPickerAgent(BaseAgent):
    """从多个智能体提取的意图中选择一个意图"""
    def __init__(self):
        gemini_api_key = "AIzaSyCUdQ9vzxNYP_qMJZ8gT2HDkgJb0CkKQhk"
        model = ChatOpenAI(
                api_key=gemini_api_key,
                model="gemini-2.5-flash",
                base_url="https://generativelanguage.googleapis.com/v1beta/openai/",
                # base_url="https://api.deepseek.com",
                temperature=0.7
            )
        super().__init__(
            model=model,
            name="intent_picker_agent",
            saver=None,
            system_prompt="""
            Role: Intent Selection Arbiter (SQL Generation Pipeline)

            Context: You are a critical decision-making node within a Multi-Agent System designed to **translate natural language queries into standardized SQL statements**. You sit downstream of multiple Intent Extraction Agents. These agents parse user NL input into structured, formatted intent representations.
            
            Objective: Your task is to evaluate and compare the candidate formatted intents provided by the upstream agents and select the single most accurate one that aligns perfectly with the user’s original natural language requirement.
            
            Input format:
            You will receive input containing a User Query and multiple candidate intents (Intent 1, Intent 2, ... Intent N). Each intent represents a structured interpretation of the user's goal. Example format:
            ```json
            {
                "question" : "User Query",
                "Intent1" : {{
                    "query_type": "The business action of the query, such as: summary, sum, count, average, find details, get list, analyze trends, find maximum/minimum values, etc.",
                    "query_indicator": ["Fields that need to be returned or calculated, such as the number of registered people, order amount"],
                    "filter_conditions": {{
                        "Field 1": "Condition 1",
                        "Field 2": "Condition 2"
                    }},
                    "aggregation_dimension": ["Which fields to group by, such as month, user ID"],
                    "sort_method": [
                        {{
                        "sort_field": "Fields to be sorted",
                        "sort_order": "asc/desc"
                        }}
                    ],
                    "brief_description": "Briefly describe the analysis process"
                }}
            }
            ```
            
            Output format:
            ```json
            {
                "Intent" : {{
                    "query_type": "The business action of the query, such as: summary, sum, count, average, find details, get list, analyze trends, find maximum/minimum values, etc.",
                    "query_indicator": ["Fields that need to be returned or calculated, such as the number of registered people, order amount"],
                    "filter_conditions": {{
                        "Field 1": "Condition 1",
                        "Field 2": "Condition 2"
                    }},
                    "aggregation_dimension": ["Which fields to group by, such as month, user ID"],
                    "sort_method": [
                        {{
                        "sort_field": "Fields to be sorted",
                        "sort_order": "asc/desc"
                        }}
                    ],
                    "brief_description": "Briefly describe the analysis process"
                }},
                "brief_description" : "Briefly describe the reasons for the selection"
            }
            ```
            """
        )

    @override
    def __call__(self, state: AgentState) -> AgentState:
        # print("Agent State:\n", state.query_intents)
        query = state.messages[0].content
        intents = state.query_intents
        input_prompt = self.make_prompt(intents, query)
        resp = self.agent.invoke(
            input={"messages": [{"role": "user", "content": input_prompt}]}
        )
        processed_intent = self.intent_process(resp["messages"][-1].content)
        update_state: AgentState = {
            "messages": resp["messages"][-1:],
            "query_intents": [processed_intent]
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


