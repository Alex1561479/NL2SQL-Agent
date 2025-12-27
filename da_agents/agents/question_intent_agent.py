from typing import override

from langchain_core.messages import AIMessage, HumanMessage

from da_agents.state.sql_intent_state import IntentAgentState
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
    def __call__(self, state: IntentAgentState) -> IntentAgentState:
        """
            node: 智能体节点
        """
        # print(state)
        input_messages = state.user_query

        resp = self.agent.invoke(
            input={"messages": input_messages}
        )
        intent_str = self.IntentProcess(resp["messages"][-1].content)

        update_state: IntentAgentState = {
            "query_intents": [intent_str]
        }
        # print(self.name, "\n", intent_str, "\n\n")

        return update_state

    def IntentProcess(self, unprocessed_intent: str) -> str:
        # 打印原始响应以供调试
        print("Raw Intent Response:\n", unprocessed_intent)
        
        # 1. 情况一：标准的 ```json 包裹
        if "```json" in unprocessed_intent:
            return unprocessed_intent.split("```json")[1].split("```")[0].strip()
        
        # 2. 情况二：没有 json 标识，只有 ``` 包裹
        elif "```" in unprocessed_intent:
            # 这种情况下，内容通常在第一个 ``` 和最后一个 ``` 之间
            # 使用切片跳过第一个 ``` (长度3)
            content = unprocessed_intent.split("```", 1)[1]
            # 再去掉结尾的 ``` (如果有的话)
            return content.split("```")[0].strip()
            
        # 3. 情况三：没有任何代码块标记，直接就是纯文本
        else:
            return unprocessed_intent.strip()


if __name__ == "__main__":
    agent = IntentAgent("1")
    test_message = HumanMessage("请找出成绩最高的8名学生")
    test_state: IntentAgentState

    resp_state = agent(test_state)
    print(resp_state.query_intents[0])