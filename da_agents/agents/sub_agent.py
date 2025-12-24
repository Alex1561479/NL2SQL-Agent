from langchain_core.messages import HumanMessage

from da_agents.state.state_1 import AgentState, SubAgentInfo
from da_agents.agents.base_agent import BaseAgent
from da_agents.translator.sub_agent_translator import SubAgentTranslator


class SubAgent(BaseAgent):
    """
    子 Agent：
    - 接收 command + 私有 state
    - 输出最新结果给主 Agent
    """

    def __call__(self, state: AgentState) -> AgentState:
        """
        调用子智能体，更新状态
        """
        sub_agent_info = state.sub_agent_info
        if not sub_agent_info:
            return state
        parent_agent_name = sub_agent_info.master_agent_name
        command = sub_agent_info.command
        # 调用模型
        resp = self.agent.invoke({"messages": [HumanMessage(content=command)]})
        # 更新子 Agent 私有 state，只保留最后一次输出
        subAgentInfo = SubAgentTranslator().translate(resp["messages"][-1].content)
        if subAgentInfo is None:
            subAgentInfo = SubAgentInfo(
                sub_agent_name="",
                command="",
                master_agent_name=parent_agent_name
            )
        else:
            subAgentInfo.master_agent_name = self.name
        new_state = AgentState(
            messages=resp["messages"][-1:],
            sub_agent_info=subAgentInfo
        )
        return new_state
