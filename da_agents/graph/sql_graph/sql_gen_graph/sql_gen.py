from langchain_core.messages import HumanMessage
from langchain_openai import ChatOpenAI

import os

from ....state.state import SqlGlobalState
from ....state.sql_gen_state import SqlGenState
from .build_sql_gen_graph import build_sql_gen_subgraph


llm = ChatOpenAI(
        api_key="sk-2c48554513514de2bedea30922dfca58",
        model=os.getenv("DEEPSEEK_MODEL", "deepseek-chat"),
        base_url=os.getenv("DEEPSEEK_BASE_URL", "https://api.deepseek.com"),
        temperature=0.5,
    )

sql_gen_subgraph = build_sql_gen_subgraph(llm)

def sql_gen(state: SqlGlobalState):

    #转换输入：SqlGlobalState -> SqlGenState
    sql_gen_initial_state = {
		"messages": [HumanMessage(content=state.user_query)],
		"schema_link": state.schema_link,
		"generated_sql": None,
		"sql_result": None,
        "sql_error": None,
        "human_answer_error": None,
        "human_answer": None,
		"exploration_report": None,
		"exploration_history": [],
		"retry_count": 0,
		"explore_steps": 0,
		"error": None,
		"user_intent": state.query_intent,
		"user_query": state.user_query
	}


    #调用预编译好的子图 
    sub_output = sql_gen_subgraph.invoke(sql_gen_initial_state)
    
    return {
        "generated_sql": sub_output["generated_sql"][0] if sub_output["generated_sql"] else None,
        "sql_result": sub_output["sql_result"],
        "human_answer": sub_output["human_answer"],
        "sql_error": sub_output["sql_error"],
        "human_answer_error": sub_output["human_answer_error"]
            }