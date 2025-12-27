import markdown
from langchain_core.messages import SystemMessage
from ..base_agent import BaseAgent
from ...state.report_state import ReportState
from ...prompts.gen_report.write_prompt import WRITER_PROMPT
class WriterAgent(BaseAgent):
    """
    [撰稿人]: 汇总 Outline, SQL Data, Research Findings 生成 Markdown
    """
    def __init__(self, model):
        super().__init__(model=model, name="writer_agent", saver=None, system_prompt="")

    def _get_tools(self):
        return []

    def __call__(self, state: ReportState) -> dict:
        # 1. 格式化 Research Findings (保持不变)
        findings_parts = []
        if state.research_findings:
            for query, item in state.research_findings.items():
                if item.is_error:
                    continue
                # 拼接来源
                sources_text = ""
                for idx, source in enumerate(item.sources):
                    content_snippet = source.content[:300].replace("\n", " ")
                    # 确保 URL 和 Title 存在
                    safe_url = source.url or "#"
                    safe_title = source.title or "未知来源"
                    sources_text += f"  - Source {idx+1}: [{safe_title}]({safe_url})\n    Content: {content_snippet}\n"
                
                findings_parts.append(f"### 关于 '{query}' 的资料:\n{sources_text}")
            research_data_str = "\n".join(findings_parts)
        else:
            research_data_str = "(无外部搜索数据)"

        # 2. [修改点] 填充 Prompt，加入 topic 和 user_intent
        formatted_prompt = WRITER_PROMPT.format(
            topic=state.topic or "未指定主题",            # 对应 {topic}
            user_intent=state.user_intent or "通用调研",  # 对应 {user_intent}
            outline=state.outline or "无大纲",
            sql_data=state.sql_data or "无",
            human_answer=state.human_answer or "无",
            research_data=research_data_str
        )
        error = None
        # 3. 调用 LLM (保持不变)
        print(f"\n[Writer] Synthesizing final report...")
        try:
            resp = self.model.invoke([SystemMessage(content=formatted_prompt)])
            final_md = resp.content.strip()
        except Exception as e:
            # 抛出异常触发重试
            error = f"Writer LLM Generation Failed: {e}"

        # 4. 返回结果
        return {
            "final_markdown": final_md,
            "report_error": error
        }