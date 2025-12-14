from abc import ABC, abstractmethod
from typing import List
import re
from langchain_core.tools import BaseTool
from langchain.agents import create_agent
from langchain_core.messages import BaseMessage
from langchain_openai.chat_models.base import BaseChatOpenAI
from langgraph.checkpoint.base import BaseCheckpointSaver
from langgraph.graph import StateGraph
from langgraph.graph.state import CompiledStateGraph
from langgraph.prebuilt import create_react_agent
from da_agents.translator.sub_agent_translator import SubAgentTranslator

from da_agents.State.state import AgentState, SubAgentInfo


class BaseAgent(ABC):
    """
    所有智能体类的抽象基类 (Abstract Base Class)。
    定义了智能体必须具备的通用结构和方法。
    """

    def __init__(self, model: BaseChatOpenAI, name: str, saver: BaseCheckpointSaver, system_prompt: str):
        self.model = model
        self.name = name
        self.saver = saver
        self.system_prompt = system_prompt
        self.agent: CompiledStateGraph = None
        self.tools = None
        self.state = None
        self.init()

    def init(self):
        """ 初始化智能体"""
        self.tools = self._get_tools()
        self.agent = create_agent(
            model=self.model,
            tools=self.tools,
            system_prompt=self.system_prompt,
            checkpointer=self.saver
        )

    def _get_tools(self):
        return []

    def __call__(self, state: AgentState) -> AgentState:
        """
            node: 智能体节点
        """
        input_messages = list(state.messages)

        resp = self.agent.invoke(
            input={"messages": input_messages}
        )
        subAgentInfo: SubAgentInfo = SubAgentTranslator().translate(resp["messages"][-1].content)
        if subAgentInfo is None:
            subAgentInfo = SubAgentInfo(
                sub_agent_name="",
                command="",
                master_agent_name=self.name
            )
        subAgentInfo.master_agent_name = self.name
        update_state: AgentState = {
            "messages": resp["messages"][-1:],
            "sub_agent_info": subAgentInfo
        }

        return update_state
