import json
import re
from langchain_openai import ChatOpenAI
from langchain_core.messages import SystemMessage, HumanMessage

from .base_agent import BaseAgent
from ..state.sql_gen_state import SqlGenState
from ..prompts.sql_gen_prompt import SQL_GEN_SYSTEM_PROMPT

class SqlGeneratorAgent(BaseAgent):
    """
    根据 schema_links 和修正指南生成 SQL。
    负责将自然语言转换为结构化的 SQL 指令 (JSON格式)。
    """

    def __init__(self, model: ChatOpenAI):
        super().__init__(model=model, name="sql_generator", saver=None, system_prompt="")

    def _get_tools(self): 
        return []

    def __call__(self, state: SqlGenState) -> dict: # 注意这里返回值类型提示更正为 dict
        # 1. 准备 Prompt 变量
        
        schema_hint = "\n".join(state.schema_link) if state.schema_link else "(无 schema 提示)"
        
        # 2. 格式化 System Prompt
        formatted_system_prompt = SQL_GEN_SYSTEM_PROMPT.format(
            schema_link=schema_hint,
            user_intent=state.user_intent,
            subtasks="",
            last_sql=state.generated_sql,
            last_error=state.sql_error,
            opt_guidance=state.exploration_report
        )

        prompt_msgs = [
            SystemMessage(content=formatted_system_prompt),
        ]

        # --- [DEBUG LOG START] 打印发送给 LLM 的 Prompt ---
        print("\n" + "="*40 + " [SQL Generator PROMPT] " + "="*40)
        print(f"System Prompt:\n{formatted_system_prompt}\n")
        print("="*102 + "\n")

        # 4. 调用大模型
        resp = self.model.invoke(prompt_msgs)
        content = resp.content.strip()

        # --- [DEBUG LOG START] 打印 LLM 返回的原始结果 ---
        print("\n" + "="*40 + " [SQL Generator RESPONSE] " + "="*40)
        print(f"Raw Output:\n{content}")
        print("="*104 + "\n")
        # --- [DEBUG LOG END] ---

        # 5. 解析 JSON 输出
        generated_sql = ""
        target_db = ""
        
        try:
            # 清洗 markdown
            clean_json = re.sub(r"```json|```", "", content).strip()
            
            # 解析
            data = json.loads(clean_json)
            generated_sql = data.get("sql", "")
            target_db = data.get("database", "")
            
        except json.JSONDecodeError:
            print(f"❌ Warning: Model did not return valid JSON. Raw output: {content}")
            generated_sql = content 
            target_db = "" # 解析失败时，库名默认为空

        # 6. 返回更新后的 State (返回字典)
        return {
            "messages": [*state.messages, resp],
            # Pydantic 模式下如果这些字段不需要改变，其实可以不返回，LangGraph 会自动合并
            # 但为了明确性，显式返回也没问题
            # "schema_links": state.schema_links, 
            "generated_sql": (generated_sql, target_db), 
            # "retry_count": state.retry_count,
            # "exploration_report": state.exploration_report 
        }