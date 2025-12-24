from typing import override

from langchain_core.messages import AIMessage, HumanMessage

from da_agents.state.state import AgentState
from da_agents.agents.base_agent import BaseAgent
from langchain_openai import ChatOpenAI
from ..prompts.question_intent_prompt import QUESTION_INTENT_PROMPT
class IntentAgent(BaseAgent):

    def __init__(self, agent_id: str):
        deepseek_api_key = "sk-14090e8029614d0bbfe8c3c9a39f2cac"
        model = ChatOpenAI(
                api_key=deepseek_api_key,
                model="deepseek-chat",
                base_url="https://api.deepseek.com",
                temperature=1.0
            )

        super().__init__(
            model=model,
            name="intent_agent" + agent_id,
            saver=None,
            system_prompt=QUESTION_INTENT_PROMPT    
        )

    @override
    def __call__(self, state: AgentState) -> AgentState:
        """
            node: 智能体节点
        """
        # print(state)
        input_messages = list(state.messages)

        resp = self.agent.invoke(
            input={"messages": input_messages}
        )
        intent_str = self.IntentProcess(resp["messages"][-1].content)

        update_state: AgentState = {
            "query_intents": [intent_str]
        }
        # print(self.name, "\n", intent_str, "\n\n")

        return update_state

    def IntentProcess(self, unprocessed_intent: str) -> str:
        # 提取从大括号之间的内容，包括大括号
        return unprocessed_intent.split("```json")[1].split("```")[0].strip()


if __name__ == "__main__":
    agent = IntentAgent("1")
    test_message = HumanMessage("请找出成绩最高的8名学生")
    test_state: AgentState

    resp_state = agent(test_state)
    print(resp_state.query_intents[0])