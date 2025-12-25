from langgraph.graph import StateGraph, START, END

from ....agents.intent_picker_agent import IntentPickerAgent
from ....agents.question_intent_agent import IntentAgent
from ....state.state import SqlGlobalState
from ....state.sql_intent_state import IntentAgentState

def build_intent_subgraph():
    graph = StateGraph(IntentAgentState)

    agent1 = IntentAgent("1")
    agent2 = IntentAgent("2")
    agent3 = IntentAgent("3")
    picker_agent = IntentPickerAgent()

    graph.add_node("agent1", agent1)
    graph.add_node("agent2", agent2)
    graph.add_node("agent3", agent3)
    graph.add_node("picker_agent", picker_agent)

    graph.add_edge(START, "agent1")
    graph.add_edge(START, "agent2")
    graph.add_edge(START, "agent3")
    graph.add_edge("agent1", "picker_agent")
    graph.add_edge("agent2", "picker_agent")
    graph.add_edge("agent3", "picker_agent")
    graph.add_edge("picker_agent", END)
    return graph.compile()


intent_subgraph = build_intent_subgraph()


def get_intent_analysis(state: SqlGlobalState) -> SqlGlobalState:
    """
    函数名称: get_intent_analysis
    函数作用:
        使用意图分析子图来处理用户查询，提取意图信息。

    参数:
        SqlGlobalState: sql模块全局状态，包含用户查询 state["user_query"]。
    返回:
        str: 提取的意图信息，通常为 JSON 格式的字符串。
    """

    # 1. 准备子图输入状态
    initial_state: IntentAgentState = {
        "user_query": state.user_query,
        "query_intents": [],
        "best_intent": None
    }

    # 2. 执行子图
    result_state: IntentAgentState = intent_subgraph.invoke(input=initial_state)

    # 3. 处理新的全局状态
    new_state: SqlGlobalState = {
        "query_intent": result_state["best_intent"]
    }

    return new_state
