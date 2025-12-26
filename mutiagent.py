from langchain_core.messages import HumanMessage

from da_agents.graph.global_graph import build_sql_graph


def sql_generate(user_query) -> (str, bool):

	# user_query = "查询所有处于预警状态（is_alert=TRUE）的投资组合的客户名称、组合代码以及最新的最大回撤值。"

	graph = build_sql_graph()
	initial_state = {
		"messages": [HumanMessage(content=user_query)],
		"user_query": user_query,
		"generated_sql": None,
		"sql_result": None,
		"human_answer": None,
		"sql_result_error": None,
		"human_answer_error": None,
		"query_intent": None,
		"schema_link": None,
	}

	final_state = graph.invoke(initial_state)
	generated_sql = final_state.get("generated_sql")
	if generated_sql:
		print(f"生成的 SQL: {generated_sql}")
		return generated_sql, True
	else:
		print("未生成 SQL，请检查日志或错误信息。")
		error_msg = final_state.get("sql_result_error") or final_state.get("human_answer_error")
		if error_msg:
			print(f"错误信息: {error_msg}")
		return error_msg, False


# if __name__ == "__main__":
# 	sql_generate()

