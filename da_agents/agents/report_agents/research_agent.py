import json
from langchain_core.messages import SystemMessage
from langchain_community.tools.tavily_search import TavilySearchResults

from ..base_agent import BaseAgent
from ...state.report_state import ReportState, ResearchItem, SearchSource
from ...prompts.gen_report.search_prompt import SEARCHER_PROMPT # 假设这是你的 prompt 变量名


class ResearcherAgent(BaseAgent):
    """
    [智能研究员]: 基于 Tool Calling，自主决定搜索内容
    (适配 ResearchItem 结构化数据版)
    """
    def __init__(self, model):
        # 1. 初始化工具
        self.search_tool = TavilySearchResults(max_results=3)
        
        # 2. 绑定工具
        self.model_with_tools = model.bind_tools([self.search_tool])
        
        super().__init__(model=model, name="researcher_agent", saver=None, system_prompt="")

    def _get_tools(self):
        return [self.search_tool]

    def __call__(self, state: ReportState) -> dict:
        # 1. 准备上下文
        outline = state.outline or "无大纲"
        
        # [修改点 1] 适配 ResearchItem 对象读取
        findings_str = "无"
        if state.research_findings:
            findings_list = []
            for k, item in state.research_findings.items():
                # item 是 ResearchItem 对象，取 summary 字段
                snippet = item.summary[:100].replace("\n", " ")
                status = "失败" if item.is_error else "成功"
                findings_list.append(f"- [{k}] ({status}): {snippet}...")
            findings_str = "\n".join(findings_list)

        # 2. 构造 Prompt
        formatted_prompt = SEARCHER_PROMPT.format(
            outline=outline,
            current_findings=findings_str
        )
        
        messages = [SystemMessage(content=formatted_prompt)]

        # 3. 调用 LLM
        print(f"\n[Researcher] Thinking about what to search (Step {state.search_steps})...")
        
        try:
            # LLM 决策过程抛出异常
            response = self.model_with_tools.invoke(messages)
        except Exception as e:
            error_msg = f"LLM Decision (Model Invoke) Failed: {str(e)}"
            print(f"{error_msg}")
            # 直接返回错误状态
            # 注意：建议 search_steps + 1
            return {
                "search_steps": state.search_steps + 1,
                "is_research_done": False, # 标记未完成，交给 Router 决定是否继续或根据 error 终止
                "report_error": error_msg  # 将错误暴露给 State
            }
        
        # 4. 检查工具调用
        tool_calls = response.tool_calls
        
        # 情况 A: LLM 决定停止
        if not tool_calls:
            print("  > LLM decided to STOP searching.")
            return {
                "search_steps": state.search_steps + 1,
                "is_research_done": True 
            }

        # 情况 B: 执行搜索
        tool_call = tool_calls[0]
        function_args = tool_call["args"]
        query = function_args.get("query") 

        print(f"  > LLM Decided to Search: {query}")

        # 5. 执行工具 (Tool Execution) & 封装对象
        research_item = None
        error_info = None

        try:
            # 尝试调用 Tavily
            # 注意：Tavily 有时候出错会直接返回一个由错误信息组成的 string，而不是 list
            raw_results = self.search_tool.invoke(function_args)
            
            if isinstance(raw_results, str):
                # 如果返回的是字符串，通常代表 Tavily 内部报错了
                raise ValueError(raw_results)
            
            source_objs = []
            summary_parts = []
            
            for res in raw_results:
                # 安全获取字段
                s = SearchSource(
                    url=res.get("url", ""),
                    content=res.get("content", ""),
                    title=res.get("title", ""),
                    score=res.get("score", 0.0)
                )
                source_objs.append(s)
                # 拼装摘要供 LLM 下一轮理解
                summary_parts.append(f"Source: {s.title}\n{s.content}")

            # 构建成功的 Item
            research_item = ResearchItem(
                query=query,
                summary="\n---\n".join(summary_parts),
                sources=source_objs,
                is_error=False
            )

        except Exception as e:
            
            error_msg = f"Tavily Search Failed: {str(e)}"
            print(f"{error_msg}")
            
            error_info = error_msg
            
            # 构建包含错误信息的 Item，防止死循环
            research_item = ResearchItem(
                query=query,
                summary=f"[搜索失败] 无法获取该关键词的数据。原因: {str(e)}",
                sources=[],
                is_error=True,
                error_msg=error_msg
            )

        # 6. 更新 State
        new_findings = state.research_findings.copy()
        # [修改点 4] 存入 ResearchItem 对象
        new_findings[query] = research_item

        return {
            "research_findings": new_findings,
            "search_steps": state.search_steps + 1,
            "is_research_done": False,
            "report_error": error_info # 将最新的错误信息同步到外层
        }