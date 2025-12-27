import os
import json
from typing import Callable, List, Tuple

from langchain_core.messages import AIMessage
from langchain_openai import ChatOpenAI
from langgraph.constants import START, END
from langgraph.graph import StateGraph
from langgraph.prebuilt import ToolNode
from langchain_core.messages import ToolMessage

from .build_report_graph import build_report_subgraph

from ...state.state import SqlGlobalState

llm = ChatOpenAI(
    api_key=os.getenv("OPENAI_API_KEY","sk-2c48554513514de2bedea30922dfca58"), # 或者是 DEEPSEEK_API_KEY，视配置而定
    model=os.getenv("DEEPSEEK_MODEL", "deepseek-chat"),
    base_url=os.getenv("DEEPSEEK_BASE_URL", "https://api.deepseek.com"),
    temperature=0.3, # 报告生成建议温度稍低，保证格式稳定
)

# 编译子图 (单例模式，避免每次调用都重新编译)
# 注意：你需要确保 build_report_subgraph 函数在作用域内可用
try:
    report_gen_subgraph = build_report_subgraph(llm)
except NameError:
    print("⚠️ 警告: build_report_subgraph 未定义，请确保引入了该函数。")
    report_gen_subgraph = None

# =============================================================================
# 3. 定义供外部调用的适配器节点
# =============================================================================

def report_gen_node(state: SqlGlobalState) -> dict:
    """
    报告生成适配器节点。
    功能：
    1. 将 SqlGlobalState (主图状态) 转换为 ReportState (子图状态)。
    2. 调用 report_gen_subgraph。
    3. 将子图结果映射回主图需要的格式。
    """
    # 如果不需要生成报告，直接跳过
    if not getattr(state, "need_report", None):
        print("\nℹ️ [Adapter] need_report 为 False，跳过报告生成子图")
        return {
        "final_report_md": None,      
        "report_pdf_path": None,      
        "report_error": None,            
    }

    print("\n🚀 [Adapter] 正在准备进入报告生成子图...")

    # 1. 转换输入：SqlGlobalState -> ReportState (Dict)
    # 处理 SQL 可能是 tuple (sql, db) 的情况
    sql_text = state.generated_sql
    if isinstance(state.generated_sql, (list, tuple)) and len(state.generated_sql) > 0:
        sql_text = state.generated_sql[0]

    report_initial_state = {
        # Input fields
        "topic": state.user_query,
        "sql": str(sql_text) if sql_text else None,
        "sql_data": str(state.sql_result) if state.sql_result else None,
        "user_intent": state.query_intent,
        "human_answer": state.human_answer,
        
        # Internal fields (初始化)
        "outline": None,
        "research_findings": {}, # 必须初始化为空字典
        "search_steps": 0,
        "report_error": None,
        
        # Output fields (初始化)
        "final_markdown": None,
        "pdf_path": None
    }

    # 2. 调用预编译好的子图
    if report_gen_subgraph is None:
        return {"error": "SubGraph未编译"}

    print("🔄 [Adapter] 调用子图 invoke()...")
    sub_output = report_gen_subgraph.invoke(report_initial_state)
    
    # 3. 提取结果并返回
    # 这里返回的字典将由 LangGraph 自动 merge 到主图的 State 中
    # 请确保 Key 名称与主图 State 定义一致
    
    final_md = sub_output.get("final_markdown")
    pdf_path = sub_output.get("pdf_path")
    error = sub_output.get("report_error")

    print(f"✅ [Adapter] 子图执行完毕。PDF路径: {pdf_path}")

    return {
        "final_report_md": final_md,      # 假设主图 State 里叫这个名字
        "report_pdf_path": pdf_path,      # 假设主图 State 里叫这个名字
        "report_error": error,            # 错误信息
    }