from datetime import datetime

from ....state.state import SqlGlobalState
from ....state.sql_graph_state import GraphState
from .build_visualization_graph import build_visualization_graph


def get_visualization(state: SqlGlobalState) -> SqlGlobalState:
    """
    函数名称: get_visualization
    函数作用:
        根据用户查询，查询结果和查询回答生成可视化图片

    参数:
        SqlGlobalState: sql模块全局状态，包含用户查询 state["user_query"]。
    返回:
        SqlGlobalState 部分更新: 包含 visualization_path
    """
    print("\n--- [Visualization Generation] Starting Visualization Generation ---")
    # 如果不需要生成图片，直接跳过
    if not getattr(state, "need_visualization", None):
        print("\nℹ️ [Visualization] need_visualization 为 False，跳过可视化生成")
        return {"visualization_path": None}

    # 1. 准备子图输入状态 SqlGlobalState -> GraphState
    # 生成本次运行run id
    run_id = datetime.now().strftime("%Y%m%d%H%M%S")
    initial_state: GraphState = {
        "user_query": state.user_query,
        "sql_result": state.sql_result,
        "nl_answer": state.human_answer,
        "retry_count": 0,
        "run_id": run_id,
        "sql_result_error": state.sql_result_error,
        "visualization_plan": None,
        "python_code": None,
        "image_path": None,
        "execution_status": None
    }

    # 2. 构建执行子图
    visualization_subgraph = build_visualization_graph()
    result_state: GraphState = visualization_subgraph.invoke(input=initial_state)

    # 3. 返回
    if result_state['execution_status'] == "Success":
        new_state: SqlGlobalState = {
            "visualization_path": result_state["image_path"]
        }
    else:
        new_state: SqlGlobalState = {
            "visualization_path": None
        }

    return new_state

