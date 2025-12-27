from typing import Optional, Dict, List
from pydantic import BaseModel, Field

# 1. 单个搜索结果来源 (对应 Tavily 返回列表中的每一项)
class SearchSource(BaseModel):
    url: str
    content: str
    score: float = 0.0
    title: Optional[str] = None

# 2. 单次查询的完整结果 (作为 research_findings 的 Value)
class ResearchItem(BaseModel):
    query: str
    # 汇总后的文本内容 (供 Writer 阅读)
    summary: str 
    # 原始来源列表 (供 Writer 生成引用链接)
    sources: List[SearchSource] = Field(default_factory=list)
    # 错误标记
    is_error: bool = False
    error_msg: Optional[str] = None


class ReportState(BaseModel):
    """
    报告生成子图的状态管理
    """

    # --- Input (从父图传进来) ---
    # 使用 Optional 允许初始化时为空，或者设置默认值
    topic: str|None = Field(default=None, description="报告主题，对应父图的 user_query")
    sql : str|None = Field(default=None, description="生成的SQL语句，对应父图的 generated_sql")
    sql_data: str|None = Field(default=None, description="SQL执行结果字符串，对应父图的 sql_result")
    user_intent: str|None = Field(default=None, description="用户意图")
    human_answer: str|None = Field(default=None, description="自然语言回答，对应父图的 human_answer")
    
    # --- Internal (子图内部循环用) ---
    outline: str|None = Field(default=None, description="生成的报告大纲")
    
    research_findings: Dict[str, ResearchItem] = Field(
        default_factory=dict, 
        description="Key=搜索关键词, Value=结构化的搜索结果对象"
    )
    
    search_steps: int = Field(default=0, description="当前搜索进行的轮次")

    report_error: str|None = Field(default=None, description="报告生成过程中出现的错误信息")

    # --- Output (传回父图) ---
    final_markdown: str|None = Field(default=None, description="最终生成的 Markdown 报告")
    pdf_path: str|None = Field(default=None, description="生成的 PDF 文件路径")
