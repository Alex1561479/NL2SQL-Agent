import os
import time
from typing import Literal

# 假设这些是你项目中的路径，根据实际情况调整引用
from langgraph.graph import StateGraph, END
from langchain_openai import ChatOpenAI

# 引入你提供的组件
from ...state.report_state import ReportState
from ...agents.report_agents.palnning_agent import PlannerAgent
from ...agents.report_agents.research_agent import ResearcherAgent
from ...agents.report_agents.writer_agent import WriterAgent
from .pdf_explore_node import pdf_exporter_node


# --- 2. 定义路由逻辑 ---

def check_planner_status(state: ReportState) -> Literal["research", "end_fail"]:
    """
    检查大纲生成是否成功。
    如果 Planner 报错 (如 topic 为空)，直接结束；否则进入搜索。
    """
    if state.report_error:
        print(f"--- [Router] Planner 报错，终止流程: {state.report_error} ---")
        return "end_fail"
    return "research"

def router_research_loop(state: ReportState) -> Literal["research", "write"]:
    """
    决定继续搜索还是开始写作。
    基于搜索次数限制 (MAX_STEPS)。
    """
    # 硬性限制：防止死循环
    MAX_STEPS = 2
    
    # 检查是否发生严重错误 (你的 ResearcherAgent 目前是把错误记入 state 并继续，这里可以根据需求调整)
    # 如果希望遇到严重错误就停止，可以在这里 check state.report_error
    
    # 检查步数
    if state.search_steps >= MAX_STEPS:
        print(f"--- [Router] 达到最大搜索步数 ({MAX_STEPS}) -> 进入写作 ---")
        return "write"

    # 注意：你的 ResearcherAgent 代码中，如果 LLM 决定停止，
    # 会返回 {"is_research_done": True}。
    # 但由于 ReportState 定义中可能没有这个字段 (Pydantic 默认会忽略多余字段)，
    # 我们主要依赖 search_steps 循环，或者依靠 Agent 内部逻辑不再产生新 tool_calls。
    # 为了简化，这里我们假设每次都给它机会，直到 MAX_STEPS。
    
    print(f"--- [Router] 继续搜索 (Step {state.search_steps}) ---")
    return "research"


# --- 3. 构建报告生成子图 ---

def build_report_subgraph(llm: ChatOpenAI):
    """
    构建报告生成专用子图。
    流程: Start -> Plan -> Research (Loop) -> Write -> Export -> End
    """
    
    # 1. 初始化 Agents
    planner = PlannerAgent(llm)
    researcher = ResearcherAgent(llm)
    writer = WriterAgent(llm)

    # 2. 初始化图
    workflow = StateGraph(ReportState)

    # 3. 添加节点
    workflow.add_node("plan", planner)
    workflow.add_node("research", researcher)
    workflow.add_node("write", writer)
    workflow.add_node("export", pdf_exporter_node)

    # 4. 设置入口
    workflow.set_entry_point("plan")

    # 5. 设置边与条件边
    
    # Plan -> Research (如果成功) / End (如果失败)
    workflow.add_conditional_edges(
        "plan",
        check_planner_status,
        {
            "research": "research",
            "end_fail": END  # 对应 Planner 中 topic 为空的情况
        }
    )

    # Research -> Research (循环) / Write (完成)
    workflow.add_conditional_edges(
        "research",
        router_research_loop,
        {
            "research": "research", # 继续循环
            "write": "write"        # 进入写作
        }
    )

    # Write -> Export
    # 即使 Writer 报错 (report_error 不为空)，也流转到 Export，
    # 由 Export 节点内部判断是否跳过。这样逻辑更线性。
    workflow.add_edge("write", "export")

    # Export -> End
    workflow.add_edge("export", END)

    # 6. 编译图
    return workflow.compile()