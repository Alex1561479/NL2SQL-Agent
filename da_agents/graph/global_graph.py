from langgraph.graph import StateGraph, END

from ..state.state import SqlGlobalState

from .sql_graph.sql_intent_graph.intent_subgraph import get_intent_analysis
from .sql_graph.sql_schema_graph.schemalink_subgraph import get_schemalink
from .sql_graph.sql_gen_graph.sql_gen import sql_gen
from .sql_graph.sql_visualization_graph.visualization_gen import get_visualization


def build_sql_graph():
    graph = StateGraph(SqlGlobalState)
    graph.add_node("intent_analysis", get_intent_analysis)
    graph.add_node("schemalink_generation", get_schemalink)
    graph.add_node("sql_generation", sql_gen)
    graph.add_node("sql_visualization", get_visualization)

    graph.set_entry_point("intent_analysis")
    graph.add_edge("intent_analysis", "schemalink_generation")
    graph.add_edge("schemalink_generation", "sql_generation")
    graph.add_edge("sql_generation", "sql_visualization")
    graph.add_edge("sql_visualization", END)

    return graph.compile()


def get_sql_graph(checkpointer=None):
    graph = StateGraph(SqlGlobalState)
    graph.add_node("intent_analysis", get_intent_analysis)
    graph.add_node("schemalink_generation", get_schemalink)
    graph.add_node("sql_generation", sql_gen)

    graph.set_entry_point("intent_analysis")
    graph.add_edge("intent_analysis", "schemalink_generation")
    graph.add_edge("schemalink_generation", "sql_generation")
    graph.add_edge("sql_generation", END)
    
    return graph.compile(checkpointer=checkpointer)
