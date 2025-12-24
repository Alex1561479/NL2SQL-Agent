"""Entry point that stitches user-intent selection with SQL generation subgraph."""

from langchain_core.messages import HumanMessage
from langgraph.graph import StateGraph
from langgraph.constants import START, END

from da_agents.agents.question_intent_agent import IntentAgent
from da_agents.agents.intent_picker_agent import IntentPickerAgent
from da_agents.state.state import AgentState
from da_agents.state.sql_gen_state import SqlGenState
from da_agents.solution.sql_gen import build_sql_gen_subgraph


def build_intent_subgraph() -> StateGraph:
	"""Assemble the voting-based intent picker subgraph."""
	graph = StateGraph(AgentState)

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


def run_agent(user_query: str, schema_links: list[str] | None = None):
	"""Run intent selection first, then drive the SQL generation subgraph."""
	schema_links = schema_links or []

	# 1) 用户意图子图
	intent_graph = build_intent_subgraph()
	intent_state = intent_graph.invoke({
		"messages": [HumanMessage(content=user_query)]
	})
	user_intent = intent_state["query_intents"][-1]

	# 2) SQL 生成与自修复子图
	sql_graph = build_sql_gen_subgraph()
	sql_initial_state = {
		"messages": [HumanMessage(content=user_query)],
		"schema_links": schema_links,
		"generated_sql": None,
		"sql_result": None,
		"exploration_report": "",
		"exploration_history": [],
		"retry_count": 0,
		"explore_steps": 0,
		"error": None,
		"user_intent": user_intent,
		"user_query": user_query
	}

	sql_state = sql_graph.invoke(sql_initial_state)
	return user_intent, sql_state


if __name__ == "__main__":
	demo_query = "按部门统计客户经理数量"
	intent, sql_state = run_agent(demo_query)

	print("最终意图:\n", intent)
	print("生成的 SQL 与库: ", sql_state.get("generated_sql"))
	last_message = sql_state.get("messages")[-1].content if sql_state.get("messages") else ""
	print("执行反馈:\n", last_message)
