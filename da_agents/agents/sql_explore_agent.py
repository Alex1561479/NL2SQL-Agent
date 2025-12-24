# da_agents/agents/sql_explore_agent.py
import json
from typing import List
from langchain_openai import ChatOpenAI
from langchain_core.messages import SystemMessage, HumanMessage

from .base_agent import BaseAgent
from ..state.sql_gen_state import SqlGenState, ExplorationLog
from ..prompts.sql_explore_prompt import SQL_EXPLORE_SYSTEM_PROMPT
from da_agents.tools.sql_tools import execute_sql_tool, get_table_schema_info

class SqlExploreAgent(BaseAgent):
    def __init__(self, model: ChatOpenAI):
        self.tools = [get_table_schema_info, execute_sql_tool]
        self.model_with_tools = model.bind_tools(self.tools)
        self.model_without_tools = model
        super().__init__(model=model, name="sql_explorer", saver=None, system_prompt="")

    def _format_history_for_prompt(self, history: List[ExplorationLog]) -> str:
        """将结构化日志转换为 Prompt 易读的文本"""
        if not history:
            return "(暂无探索记录)"
        
        lines = []
        for i, log in enumerate(history, 1):
            # 注意：如果 history 里是字典，请使用 ['key']；如果是 Pydantic 对象，请使用 .key
            # 这里为了兼容之前的 tool_node (返回的是 dict)，使用字典访问方式
            # 同时也处理可能的 Pydantic 对象
            def get_val(obj, key):
                return getattr(obj, key) if hasattr(obj, key) else obj.get(key)

            display_result = str(get_val(log, 'result'))
            sql_val = str(get_val(log, 'sql'))
            db_val = str(get_val(log, 'database'))

            # 对 result 进行长度限制，防止 Prompt 爆炸
            if len(display_result) > 5000:
                display_result = display_result[:5000] + "...(truncated)"
                
            lines.append(f"Step {i}:")
            lines.append(f"  - SQL: {sql_val}")
            lines.append(f"  - DB:  {db_val}")
            lines.append(f"  - Result: {display_result}")
            lines.append("-" * 20)
            
        return "\n".join(lines)

    def __call__(self, state: SqlGenState) -> dict:
        # 1. 解析并更新结构化历史
        current_history = state.exploration_history or [] 
        history_str = self._format_history_for_prompt(current_history)

        # 2. 上下文提取
        current_step = state.explore_steps
        MAX_STEPS = 3

        if state.generated_sql:
            last_sql, last_db = state.generated_sql[-1]
        else:
            last_sql, last_db = "N/A", "unknown"
        
        last_error = state.error
        schema_hint = "\n".join(state.schema_links) if state.schema_links else ""

        
        formatted_system_prompt = SQL_EXPLORE_SYSTEM_PROMPT.format(
            schema_links=schema_hint,
            user_intent=state.user_intent,
            database=last_db,
            generated_sql=last_sql,
            error_message=last_error,
            history=history_str 
        )

        # --- 分支 A: 超过最大步数，强制总结 ---
        if current_step >= MAX_STEPS:
            force_msg = HumanMessage(content="已达到最大探索步数。请根据 History 中的信息总结并给出修正建议。")
            
            prompt_msgs = [
                SystemMessage(content=formatted_system_prompt),
                force_msg
            ]
            
            # [DEBUG LOG START]
            print("\n" + "="*40 + " [Explorer SUMMARY PROMPT] " + "="*40)
            print(f"System:\n{formatted_system_prompt}\n")
            print(f"Human: {force_msg.content}")
            print("="*105 + "\n")
            # [DEBUG LOG END]

            resp = self.model_without_tools.invoke(prompt_msgs)
            
            # [DEBUG LOG START]
            print("\n" + "="*40 + " [Explorer SUMMARY RESPONSE] " + "="*40)
            print(resp.content)
            print("="*107 + "\n")
            # [DEBUG LOG END]

            return {
                "messages": [resp],
                "exploration_report": resp.content.strip(), # 强制更新报告
                "explore_steps": current_step + 1,
                "exploration_history": current_history
            }

        # --- 分支 B: 正常探索模式 ---
        else:
            prompt_msgs = [
                SystemMessage(content=formatted_system_prompt),
                *state.messages, 
                HumanMessage(content="请诊断错误。参考 History 防止重复操作。")
            ]
            
            # [DEBUG LOG START]
            print("\n" + "="*40 + " [Explorer TOOLS PROMPT] " + "="*40)
            print(f"System (Context):\n{formatted_system_prompt}\n")
            print(f"History Messages Count: {len(state.messages)}")
            print(f"Last Instruction: 请诊断错误。参考 History 防止重复操作。")
            print("="*103 + "\n")
            # [DEBUG LOG END]
            
            resp = self.model_with_tools.invoke(prompt_msgs)
            
            # [DEBUG LOG START]
            print("\n" + "="*40 + " [Explorer TOOLS RESPONSE] " + "="*40)
            print(f"Content: {resp.content}")
            if resp.tool_calls:
                print(f"Tool Calls: {json.dumps(resp.tool_calls, indent=2, ensure_ascii=False)}")
            print("="*105 + "\n")
            # [DEBUG LOG END]
            
            # --- 关键修改点：处理提前结束的情况 ---
            
            # 情况 1: 模型决定调用工具 -> 继续探索
            if resp.tool_calls:
                return {
                    "messages": [resp],
                    "explore_steps": current_step + 1,
                    "exploration_history": current_history
                    # report 保持不变
                }
            
            # 情况 2: 模型没有调用工具 -> 说明它认为不需要工具了，直接给出了结论
            else:
                print(f"\n[Explorer] Early Stop at step {current_step}. Report generated automatically.")
                return {
                    "messages": [resp],
                    "explore_steps": current_step + 1,
                    "exploration_history": current_history,
                    # 将模型的自然语言回复直接作为探索报告
                    "exploration_report": resp.content.strip() 
                }