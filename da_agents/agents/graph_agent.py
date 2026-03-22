import os
import re
from datetime import datetime
from typing import override

from langchain_openai import ChatOpenAI
from da_agents.state.sql_graph_state import GraphState
from da_agents.agents.base_agent import BaseAgent
from ..save_config import GRAPH_SAVE_DIR
IMG_SAVE_DIR = GRAPH_SAVE_DIR


class PlanAgent(BaseAgent):
    def __init__(self, temperature):
        deepseek_api_key = "sk-14090e8029614d0bbfe8c3c9a39f2cac"
        model = ChatOpenAI(
                api_key=deepseek_api_key,
                model="deepseek-chat",
                base_url="https://api.deepseek.com",
                temperature=temperature
            )
        super().__init__(
            model=model,
            name="intent_picker_agent",
            saver=None,
            system_prompt="你是一名数据可视化专家。"
        )

    @override
    def __call__(self, state):
        """【规划者】生成可视化计划"""
        print("--- [1] 正在规划可视化方案 ---")

        # 生成本次运行的run id


        query = state["user_query"]
        # 直接将所有字符串作为样例供 LLM 参考
        data_sample = state['sql_result']

        input_prompt = f"""
               用户问题: {query}
               数据内容样例(数据样例为纯字符串截断后的结果，所以可能不完整): 
               {data_sample}

               请制定一个 Python 可视化计划。
               1. 分析数据格式(CSV? JSON? 还是其他?)
               2. 确定要绘制的图表类型、XY轴数据等。
               3. 确定图表要表达的主题内容
               4. 你不需要用到给出的全部数据指标

               仅输出计划文本

               """

        res = self.agent.invoke(
            input={"messages": [{"role": "user", "content": input_prompt}]}
        )

        return {"visualization_plan": res["messages"][-1].content}


class CoderAgent(BaseAgent):
    def __init__(self, temperature):
        deepseek_api_key = "sk-14090e8029614d0bbfe8c3c9a39f2cac"
        model = ChatOpenAI(
                api_key=deepseek_api_key,
                model="deepseek-chat",
                base_url="https://api.deepseek.com",
                temperature=temperature
            )
        super().__init__(
            model=model,
            name="intent_picker_agent",
            saver=None,
            system_prompt="你是一名 Python 数据可视化工程师。请编写一个**完整、可执行的脚本进行数据可视化**"
        )

    @override
    def __call__(self, state: GraphState):
        """【编码者】编写 Python 脚本"""
        print("--- [2] 正在编写初始代码 ---")

        run_id = state["run_id"]
        file_name = f"chart_{run_id}.png"
        target_path = os.path.join(IMG_SAVE_DIR, file_name)
        target_path = os.path.abspath(target_path)

        # 直接将所有字符串作为样例
        data_sample = state['sql_result']

        input_prompt = f"""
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
            8. 图片中Must必须只包含一个图表，不能出现几个图表在一张图片中的情况，且只画一个图片。
            """

        res = self.agent.invoke(
            input={"messages": [{"role": "user", "content": input_prompt}]}
        )

        code = extract_code(res["messages"][-1].content)
        # 删除生成代码中的 plt.show() 调用
        code = code.replace("plt.show()", "")
        return {"python_code": code, "image_path": target_path}


class DebuggerAgent(BaseAgent):
    def __init__(self, temperature):
        deepseek_api_key = "sk-14090e8029614d0bbfe8c3c9a39f2cac"
        model = ChatOpenAI(
                api_key=deepseek_api_key,
                model="deepseek-chat",
                base_url="https://api.deepseek.com",
                temperature=temperature
            )
        super().__init__(
            model=model,
            name="debugger_agent",
            saver=None,
            system_prompt="你是一名 Python 数据可视化工程师。请编写一个**完整、可执行的脚本进行数据可视化**"
        )

    def __call__(self, state: GraphState):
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

        res = self.agent.invoke(
            input={"messages": [{"role": "user", "content": prompt}]}
        )
        fixed_code = extract_code(res["messages"][-1].content)

        return {
            "python_code": fixed_code,
            "retry_count": state['retry_count'] + 1
        }


def extract_code(text):
    match = re.search(r"```python(.*?)```", text, re.DOTALL)
    return match.group(1).strip() if match else text


