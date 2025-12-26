import json
import os
import re
import sys
import subprocess
from datetime import datetime
from typing import TypedDict, List, Dict, Optional
from langgraph.graph import StateGraph, END
from langchain_openai import ChatOpenAI
from langchain_core.prompts import ChatPromptTemplate

# ================= 配置与初始化 =================
# os.environ["OPENAI_API_KEY"] = "sk-..."
IMG_SAVE_DIR = "./vis_outputs"
TEMP_DIR = "./temp_run_files"

for directory in [IMG_SAVE_DIR, TEMP_DIR]:
    if not os.path.exists(directory):
        os.makedirs(directory)

llm = ChatOpenAI(
                api_key="sk-14090e8029614d0bbfe8c3c9a39f2cac",
                model="deepseek-chat",
                base_url="https://api.deepseek.com",
                temperature=0.7
            )


# ================= 状态定义 =================
class GraphState(TypedDict):
    user_query: str
    sql_result: str  # <--- 修改：这里现在是纯字符串
    nl_answer: str
    visualization_plan: str
    python_code: str
    error: Optional[str]
    retry_count: int
    image_path: str
    execution_status: str
    run_id: int


# ================= 节点函数 =================

def planner_agent(state: GraphState):
    """【规划者】生成可视化计划"""
    print("--- [1] 正在规划可视化方案 ---")

    # 生成本次运行的run id
    run_id = datetime.now().strftime("%Y%m%d%H%M%S")

    # 直接将所有字符串作为样例供 LLM 参考
    data_sample = state['sql_result']

    prompt = ChatPromptTemplate.from_messages([
        ("system", "你是一名数据可视化专家。"),
        ("human", """
        用户问题: {query}
        数据内容样例(数据样例为纯字符串截断后的结果，所以可能不完整): 
        {data_sample}

        请制定一个 Python 可视化计划。
        1. 分析数据格式(CSV? JSON? 还是其他?)
        2. 确定要绘制的图表类型、XY轴数据等。
        3. 确定图表要表达的主题内容
        4. 你不需要用到给出的全部数据指标
        5. 不能编造和假设任何额外的数据，只能使用提供的数据
        
        仅输出计划文本
        
        """)
    ])

    chain = prompt | llm
    res = chain.invoke({
        "query": state['user_query'],
        "data_sample": data_sample
    })


    return {"visualization_plan": res.content, "retry_count": 0, "run_id": run_id}


def coder_agent(state: GraphState):
    """【编码者】编写 Python 脚本"""
    print("--- [2] 正在编写初始代码 ---")

    run_id = state["run_id"]
    file_name = f"chart_{run_id}.png"
    target_path = os.path.join(IMG_SAVE_DIR, file_name)
    target_path = os.path.abspath(target_path)

    # 直接将所有字符串作为样例
    data_sample = state['sql_result']

    prompt = f"""
    你是一名 Python 数据可视化工程师。请编写一个**完整、可执行的脚本进行数据可视化**。
    【可视化需求】
     {state["visualization_plan"]}
     
    【输入数据说明】
    1. 脚本通过命令行运行: `python script.py data_file.txt`
    2. 数据文件路径通过 `sys.argv[1]` 获取。
    3. 数据文件的**内容格式**如下(样例), 注意数据样例为纯字符串截断后的结果，所以可能不完整:
    ---
    {data_sample}
    ...
    ---

    【代码要求】
    1. 根据上面的数据样例，编写代码读取 `sys.argv[1]` 中的文件。
       - 如果是CSV格式，使用 `pd.read_csv(sys.argv[1])`
       - 如果是JSON格式，使用 `pd.read_json` 或 `json.load`
       - 如果是其他格式，请编写解析代码。
    2. 使用 matplotlib/seaborn 绘图。
    3. 必须避免生成的可视化中出现中文乱码。
    4. 你只能使用给定的数据绘图，不要编造和假设任何额外数据
    5. **保存图片**: `plt.savefig(r'{target_path}')`。
    6. 不要 `plt.show()`。
    7. 只返回 Python 代码块。
    
    【注意】
    再次强调，不要编造和假设任何额外数据，只能使用给定的数据
    """

    res = llm.invoke(prompt)
    code = extract_code(res.content)

    return {"python_code": code, "image_path": target_path}


def debugger_agent(state: GraphState):
    """【修复者】修复代码"""
    print(f"--- [Debug] 正在修复代码 (重试次数: {state['retry_count'] + 1}) ---")

    prompt = f"""
    你是Python 脚本执行失败。请根据错误修复代码。

    【错误信息】
    {state['error']}

    【原代码】
    ```python
    {state['python_code']}
    ```

    【要求】
    1. 确保数据读取方式正确 (sys.argv[1])。
    2. 确保保存路径 "{state['image_path']}" 正确。
    3. 输出完整的修复后代码。
    """

    res = llm.invoke(prompt)
    fixed_code = extract_code(res.content)

    return {
        "python_code": fixed_code,
        "retry_count": state['retry_count'] + 1
    }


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


# ================= 图构建 =================

workflow = StateGraph(GraphState)
workflow.add_node("planner", planner_agent)
workflow.add_node("coder", coder_agent)
workflow.add_node("executor", executor_agent)
workflow.add_node("debugger", debugger_agent)

workflow.set_entry_point("planner")
workflow.add_edge("planner", "coder")
workflow.add_edge("coder", "executor")
workflow.add_edge("debugger", "executor")
workflow.add_conditional_edges("executor", router, {"end": END, "debug": "debugger", "abort": END})

vis_app = workflow.compile()

# ================= 测试 =================

if __name__ == "__main__":
    # 构造 SQL 查询结果的 List[Dict] 形式
    sql_data_obj = [
        {"month": "2023-01", "sales": 100, "profit": 20, "category": "Electronics"},
        {"month": "2023-02", "sales": 150, "profit": 35, "category": "Electronics"},
        {"month": "2023-03", "sales": 120, "profit": 25, "category": "Electronics"},
        {"month": "2023-01", "sales": 80, "profit": 15, "category": "Furniture"},
        {"month": "2023-02", "sales": 90, "profit": 20, "category": "Furniture"},
        {"month": "2023-03", "sales": 110, "profit": 30, "category": "Furniture"}
    ]

    # 转换为 JSON 字符串
    # json_string_data = json.dumps(sql_data_obj, ensure_ascii=False, indent=2)
    json_string_data = "[{'client_name': '北方集团传媒有限公司', 'portfolio_code': 'PORT00000319', 'max_drawdown': 0.2316}, {'client_name': '李秀珍', 'portfolio_code': 'PORT00000057', 'max_drawdown': 0.0763}, {'client_name': '裴桂兰', 'portfolio_code': 'PORT00000164', 'max_drawdown': 0.1394}, {'client_name': '南方投资信息有限公司', 'portfolio_code': 'PORT00000062', 'max_drawdown': 0.1851}, {'client_name': '杨家族信托', 'portfolio_code': 'PORT00000075', 'max_drawdown': 0.1336}, {'client_name': '王桂芝', 'portfolio_code': 'PORT00000325', 'max_drawdown': 0.0874}, {'client_name': '徐建平', 'portfolio_code': 'PORT00000268', 'max_drawdown': 0.0182}, {'client_name': '东方实业科技有限公司', 'portfolio_code': 'PORT00000112', 'max_drawdown': 0.2047}, {'client_name': '东方实业传媒有限公司', 'portfolio_code': 'PORT00000012', 'max_drawdown': 0.0331}, {'client_name': '招商银行信息有限公司', 'portfolio_code': 'PORT00000102', 'max_drawdown': 0.1158}, {'client_name': '高桂芝', 'portfolio_code': 'PORT00000284', 'max_drawdown': 0.07}, {'client_name': '王岩', 'portfolio_code': 'PORT00000228', 'max_drawdown': 0.0451}, {'client_name': '泰康资产科技有限公司', 'portfolio_code': 'PORT00000212', 'max_drawdown': 0.0298}, {'client_name': '连强', 'portfolio_code': 'PORT00000124', 'max_drawdown': 0.203}, {'client_name': '杨家族信托', 'portfolio_code': 'PORT00000081', 'max_drawdown': 0.17}]"

    mock_input = {
        "user_query": "查询所有处于预警状态（is_alert=TRUE）的投资组合的客户名称、组合代码以及最新的最大回撤值。",
        "sql_result": json_string_data,  # <--- 传入 JSON 字符串
        "nl_answer": "处于预警状态（is_alert=TRUE）的投资组合的客户共有15个"
    }

    print(f"--- 输入数据预览 (JSON) ---\n{json_string_data[:150]}...\n")
    print("--- 开始运行 (JSON Mode) ---")

    res = vis_app.invoke(mock_input)

    if res['execution_status'] == "Success":
        print(f"\n✅ 成功: 图片已保存至 {res['image_path']}")
    else:
        print(f"\n❌ 失败: {res['error']}")