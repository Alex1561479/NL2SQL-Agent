import pandas as pd
from langchain_core.tools import tool
from db_config import get_engine_for_db

# --- 工具 1: 查看所有库和表  ---
@tool
def get_all_databases_and_tables() -> str:
    """
    获取服务器上所有的数据库及其包含的表，以及表的注释说明。
    """
    try:
        engine = get_engine_for_db("information_schema")
        
        sql = """
        SELECT TABLE_SCHEMA as 'Database', TABLE_NAME as 'Table', TABLE_COMMENT as 'Comment'
        FROM TABLES
        WHERE TABLE_SCHEMA NOT IN ('information_schema', 'mysql', 'performance_schema', 'sys')
        ORDER BY TABLE_SCHEMA, TABLE_NAME;
        """
        df = pd.read_sql(sql, engine)
        
        if df.empty: return "未发现用户创建的数据库。"
        
        result_str = "发现以下数据库及表结构：\n"
        for db_name, group in df.groupby('Database'):
            result_str += f"\n 数据库: {db_name}\n"
            
            for _, row in group.iterrows():
                table_name = row['Table']
                comment = row['Comment']
                # 如果有注释就显示，没有就留空
                comment_str = f" ({comment})" if comment else ""
                result_str += f"   └── {table_name}{comment_str}\n"
                
        return result_str
    except Exception as e:
        return f"获取列表失败: {e}"

# --- 工具 2: 查看特定库的表结构 ---
@tool
def get_table_schema_info(database: str, table_name: str) -> str:
    """
    获取指定数据库中，指定表的字段结构（含注释）和样本数据。
    """
    try:
        engine = get_engine_for_db(database)
        
        # 使用 SHOW FULL COLUMNS 获取 Comment 列
        schema_df = pd.read_sql(f"SHOW FULL COLUMNS FROM `{table_name}`", engine)
        
        # 保留对 LLM 有用的列：字段名、类型、注释
        if 'Comment' in schema_df.columns:
            display_df = schema_df[['Field', 'Type', 'Comment']]
        else:
            display_df = schema_df[['Field', 'Type']]
            
        schema_str = display_df.to_markdown(index=False)
        
        sample_df = pd.read_sql(f"SELECT * FROM `{table_name}` LIMIT 3", engine)
        sample_str = sample_df.to_markdown(index=False)
        
        return f"数据库 '{database}' 中表 '{table_name}' 的结构:\n{schema_str}\n\n样本数据:\n{sample_str}"
    except Exception as e:
        return f"获取表结构失败: {e}"

# --- 工具 3: 在特定库执行 SQL ---
@tool
def execute_sql_query(database: str, sql_query: str) -> str:
    """
    在指定的数据库中执行 SQL SELECT 查询。
    
    Args:
        database: 目标数据库名称
        sql_query: 完整的 SQL 语句
    """
    try:
        engine = get_engine_for_db(database)
        
        df = pd.read_sql(sql_query, engine)
        if df.empty: return "查询成功，结果为空。"
        
        
        return df.to_markdown(index=False)
    except Exception as e:
        return f"SQL 执行出错: {e}"