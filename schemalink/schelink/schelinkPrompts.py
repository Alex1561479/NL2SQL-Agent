"""
文件名称: schelinkPrompts.py
文件作用:
    该文件主要用于管理和生成发送给 LLM 的提示词模板 (Prompt Templates)。
    它定义了核心的 Prompt 结构，将 Schema 信息和用户意图信息动态插入到模板中，
    生成最终用于 Text-to-SQL 或字段提取任务的完整 Prompt。
"""

# 定义 Zero-Shot Prompt 模板
# {A} 占位符用于插入数据库 Schema 信息
# {B} 占位符用于插入用户意图分析结果
zeroshot_prompt = """# Role
你是一位资深的数据分析专家和 SQL 建模工程师，擅长从复杂的数据库元数据中精准提取查询所需的字段。
# Task
请根据提供的数据库层级架构（M-Schema）信息 A，识别并提取出完成查询意图 B 所必须的所有数据库列(Attributes)。C 是对查询结果的具体要求，请一并考虑。
# Inputs
- **数据库元数据 (Input A)**: 
{A}
- **用户查询意图 (Input B)**: 
{B}
- **用户查询要求 (Input C)**:
{C}
# Constraints & Rules
1. **精准性**：仅提取与意图直接相关的列，避免冗余。
2. **格式规范**：输出必须遵循 [层级路径] 格式，即：数据库名.表名.列名。
3. **覆盖完整**：确保包含所有用于过滤（WHERE）、分组（GROUP BY）、排序（ORDER BY）以及展示（SELECT）的列。
4. **唯一性**：如果存在同名列，请结合表与列的关系及用户语境选择最准确的一个。
# Output Format
请以 JSON 列表格式输出提取结果，如下所示：
[
  "db_name.table_name.column_name_1",
  "db_name.table_name.column_name_2"
]
直接输出结果，无需任何开场白或解释。
"""

def generate_prompt(schema_info, intent_info, user_query):
    """
    函数名称: generate_prompt
    函数作用:
        将数据库 Schema 信息和意图分析信息填充到预定义的 Prompt 模板中。
    
    参数:
        schema_info (str): 数据库的 M-Schema 描述字符串 (对应模板中的 {A})。
        intent_info (str): 用户查询意图的 JSON 描述字符串 (对应模板中的 {B})。
        
    返回:
        str: 填充完成后的最终 Prompt 字符串。
    
    调用关系:
        被judger.py 调用，用于准备 LLM 的输入。
    """
    # 调试打印：显示生成的 Schema 信息长度，避免控制台输出过多内容
    print(f"DEBUG: Generating prompt with Schema Info length: {len(schema_info)}")
    
    # 使用 format 方法将变量注入模板
    return zeroshot_prompt.format(A=schema_info, B=intent_info, C=user_query)
