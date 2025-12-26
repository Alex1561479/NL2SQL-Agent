import os
import re
import subprocess
import sys

from langgraph.graph import StateGraph, END, START

from ....agents.graph_agent import PlanAgent, CoderAgent, DebuggerAgent
from ....state.sql_graph_state import GraphState


# ================= 配置与初始化 =================
# os.environ["OPENAI_API_KEY"] = "sk-..."
IMG_SAVE_DIR = "./vis_outputs"
TEMP_DIR = "./temp_run_files"

for directory in [IMG_SAVE_DIR, TEMP_DIR]:
    if not os.path.exists(directory):
        os.makedirs(directory)

plan_agent = PlanAgent(temperature=1.0)
coder_agent = CoderAgent(temperature=0)
debug_agent = DebuggerAgent(temperature=0)


def executor_agent(state: GraphState):
    """【执行者】写文件 -> Subprocess执行"""
    print("--- [3] 正在执行代码 ---")

    run_id = state["run_id"]

    # 1. 数据落盘 (Data Staging)
    # 直接将字符串写入文件，不依赖 pandas，也不关心格式，交给 Coder 去解析
    data_filename = f"data_{run_id}.txt"
    data_path = os.path.abspath(os.path.join(TEMP_DIR, data_filename))

    try:
        with open(data_path, "w", encoding="utf-8") as f:
            f.write(state['sql_result'])
    except Exception as e:
        return {"execution_status": "Failed", "error": f"写入数据文件失败: {str(e)}"}

    # 2. 代码落盘 (Code Staging)
    script_filename = f"script_{run_id}.py"
    script_path = os.path.abspath(os.path.join(TEMP_DIR, script_filename))

    with open(script_path, "w", encoding="utf-8") as f:
        f.write(state['python_code'])

    # 3. 执行: python script.py data_file
    cmd = [sys.executable, script_path, data_path]

    try:
        result = subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            timeout=30
        )

        if result.returncode != 0:
            err = result.stderr if result.stderr else result.stdout
            return {"execution_status": "Failed", "error": err}

        if os.path.exists(state['image_path']):
            # cleanup_files([data_path, script_path]) # 生产环境建议开启
            return {"execution_status": "Success", "error": None}
        else:
            return {"execution_status": "Failed", "error": "执行成功但未生成图片"}

    except subprocess.TimeoutExpired:
        return {"execution_status": "Failed", "error": "执行超时"}
    except Exception as e:
        return {"execution_status": "Failed", "error": str(e)}


# 工具函数
def extract_code(text):
    match = re.search(r"```python(.*?)```", text, re.DOTALL)
    return match.group(1).strip() if match else text


def router(state: GraphState):
    if state['execution_status'] == "Success": return "end"
    if state['retry_count'] < 3: return "debug"
    return "abort"


def guard_router(state: GraphState):
    """
    检查sql生成是否出错
    """
    if state['sql_result_error'] == None:
        return "correct"
    else:
        return "error"


def build_visualization_graph():
    workflow = StateGraph(GraphState)

    workflow.add_node("planner", plan_agent)
    workflow.add_node("coder", coder_agent)
    workflow.add_node("executor", executor_agent)
    workflow.add_node("debugger", debug_agent)

    workflow.add_conditional_edges(START, guard_router, {"correct": "planner", "error": END})
    workflow.add_edge("planner", "coder")
    workflow.add_edge("coder", "executor")
    workflow.add_edge("debugger", "executor")
    workflow.add_conditional_edges("executor", router, {"end": END, "debug": "debugger", "abort": END})

    vis_app = workflow.compile()

    return vis_app
