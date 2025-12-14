from langgraph.constants import START, END
from langgraph.graph import StateGraph

from da_agents.state.state import AgentState
from da_agents.agents.master_agent import MasterAgent
from da_agents.agents.weather import WeatherAgent


def test_ai_solution():
    """测试 AI 解决方案"""
    graph = StateGraph(AgentState)
    master_agent = MasterAgent()
    weather_agent = WeatherAgent()
    graph.add_node("master_agent", master_agent)
    graph.add_node("weather_agent", weather_agent)
    graph.add_edge(START, "master_agent")
    graph.add_conditional_edges("master_agent", condition)
    graph.add_conditional_edges("weather_agent", sub_condition)

    s = graph.compile()
    return s


def condition(state: AgentState) -> str:
    """根据状态判断下一步,如果为空的话"""
    sub_agent_info = state.sub_agent_info
    if sub_agent_info.sub_agent_name == "":
        return END
    return sub_agent_info.sub_agent_name


def sub_condition(state: AgentState) -> str:
    """根据子智能体状态判断下一步"""
    sub_agent_info = state.sub_agent_info
    if sub_agent_info.sub_agent_name == "":
        return sub_agent_info.master_agent_name
    return sub_agent_info.sub_agent_name


if __name__ == '__main__':
    s = test_ai_solution()
    resp=s.invoke(
        input={
            "messages": [
                {"role": "user", "content": "北京天气"}
            ]
        }
    )

    print(resp)
    print(resp["messages"][-1].content)


