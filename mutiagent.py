from langchain_core.messages import HumanMessage

import os
os.environ["TAVILY_API_KEY"] = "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"

from da_agents.graph.global_graph import build_sql_graph


def sql_generate(user_query) :

	# user_query = "查询所有处于预警状态（is_alert=TRUE）的投资组合的客户名称、组合代码以及最新的最大回撤值。"

	graph = build_sql_graph()
	graph.get_graph().draw_mermaid_png(output_file_path=r"D:\wutong_cup\graph.png")
	return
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
		"need_visualization": True,
		"need_report": False,
	}

	final_state = graph.invoke(initial_state)

	generated_sql = final_state.get("generated_sql")
	if generated_sql:
		print(f"生成的 SQL: {generated_sql}")
	else:
		print("未生成 SQL，请检查日志或错误信息。")
		error_msg = final_state.get("sql_result_error") or final_state.get("human_answer_error")
		if error_msg:
			print(f"错误信息: {error_msg}")

	report_path = final_state.get("report_pdf_path")
	if report_path:
		print(f"生成的报告路径: {report_path}")	
	else:
		print("未生成报告，请检查日志或错误信息。")
		report_error = final_state.get("report_error")
		if report_error:
			print(f"报告错误信息: {report_error}")

	visualization_path = final_state.get("visualization_path")

	if visualization_path:
		print(f"生成的可视化图片路径: {visualization_path}")
	else:
		print("未生成可视化图片，请检查日志或错误信息。")


if __name__ == "__main__":
 	sql_generate("按部门统计客户经理数量")

