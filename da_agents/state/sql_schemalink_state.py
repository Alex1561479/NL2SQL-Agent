from typing import List
from typing_extensions import TypedDict

class SchemalinkState(TypedDict):
    user_query: str  # 用户查询
    prompt: str  # 用于schemalink的prompt
    schema_info: str  # 提取的数据库schema信息
    intent_info: str  # 用户查询意图
    candidates: List[str]  # 候选schema信息
    best_result: str  # 裁判选出的schema信息