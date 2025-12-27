import re
from langchain_core.messages import SystemMessage

from ..base_agent import BaseAgent
from ...state.report_state import ReportState
from ...prompts.gen_report.palnning_prompt import PLANNING_PROMPT

class PlannerAgent(BaseAgent):
    """
    [规划者]: 生成带有 <local> 和 <search> 标签的大纲
    """
    def __init__(self, model):
        super().__init__(model=model, name="planner_agent", saver=None, system_prompt="")

    def _get_tools(self):
        return []

    def __call__(self, state: ReportState) -> dict:
        # 严格检查 Topic
        if not state.topic:
            error_msg = "报告生成失败: 未指定报告主题 (Topic is None)"
            print(f"\n[Planner Error] {error_msg}")
            
            # 直接返回错误信息，LangGraph 会将其更新到 State 中
            return {
                "report_error": error_msg,
                "outline": None, # 明确置空
                "search_steps": 0
            }

        # 2. 提取其他数据 (处理 None)
        intent = state.user_intent or "通用调研"
        human_answer = state.human_answer or "无"
        sql_data = state.sql_data or "无"
        sql = state.sql or "无"
        # 3. 填充 Prompt
        formatted_prompt = PLANNING_PROMPT.format(
            query=state.topic, # 此时确定不为 None
            intent=intent,
            human_answer=human_answer,
            sql_result=sql_data,
            sql = sql
        )

        # 4. 调用模型
        # --- [DEBUG] ---
        print(f"\n[Planner] Generating outline for: {state.topic}")
        resp = self.model.invoke([SystemMessage(content=formatted_prompt)])
        outline = resp.content.strip()

        # 5. 返回正常结果
        return {
            "outline": outline,
            "search_steps": 0,
            "report_error": None
        }