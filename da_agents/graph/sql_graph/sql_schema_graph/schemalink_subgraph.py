from langgraph.graph import StateGraph, END

from ....state.state import SqlGlobalState
from ....state.sql_schemalink_state import SchemalinkState
from ....agents.schelink import generate_candidates, judge_best


def build_schemalink_subgraph():
    workflow = StateGraph(SchemalinkState)
    workflow.add_node("generate", generate_candidates)
    workflow.add_node("judge", judge_best)

    workflow.set_entry_point("generate")
    workflow.add_edge("generate", "judge")
    workflow.add_edge("judge", END)

    subgraph = workflow.compile()

    return subgraph


schemalink_subgraph = build_schemalink_subgraph()


def get_schemalink(state: SqlGlobalState) -> SqlGlobalState:
    """
    函数名称: get_schemalink
    函数作用:
        使用 SchemaLink 子图来生成与数据库模式相关的链接信息。

    参数:
        state.query_intent, state.user_query
    返回:
        包含生成的 SchemaLink 信息的状态。state.schema_link
    """

    # 1. 准备子图输入状态
    initial_state = {
        "user_query": state.user_query,
        "intent_info": state.query_intent
    }

    # 2. 执行 SchemaLink 子图

    result_state = schemalink_subgraph.invoke(input=initial_state)

    # 3. 更新全局状态
    new_state = {
        "schema_link": result_state["best_result"]
    }

    return new_state