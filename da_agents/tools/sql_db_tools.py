"""LangChain tool wrappers for database exploration.

This module reuses the existing DB config but exposes tool functions from a
package-friendly path so they can be imported by LangGraph agents.
"""
from importlib.machinery import SourceFileLoader
from pathlib import Path
from typing import Any

import pandas as pd
from langchain_core.tools import tool

# Load the existing db_config.py despite the unconventional folder name
_DB_CONFIG_PATH = Path(__file__).resolve().parent / "db_tools" / "db_config.py"
_db_config = SourceFileLoader("da_agents_db_config", str(_DB_CONFIG_PATH)).load_module()
get_engine_for_db = _db_config.get_engine_for_db


@tool
def get_all_databases_and_tables() -> str:
    """List user databases and tables with comments."""
    try:
        engine = get_engine_for_db("information_schema")
        sql = """
        SELECT TABLE_SCHEMA as 'Database', TABLE_NAME as 'Table', TABLE_COMMENT as 'Comment'
        FROM TABLES
        WHERE TABLE_SCHEMA NOT IN ('information_schema', 'mysql', 'performance_schema', 'sys')
        ORDER BY TABLE_SCHEMA, TABLE_NAME;
        """
        df = pd.read_sql(sql, engine)
        if df.empty:
            return "未发现用户创建的数据库。"
        result_str = "发现以下数据库及表结构：\n"
        for db_name, group in df.groupby('Database'):
            result_str += f"\n 数据库: {db_name}\n"
            for _, row in group.iterrows():
                comment = row['Comment']
                comment_str = f" ({comment})" if comment else ""
                result_str += f"   └── {row['Table']}{comment_str}\n"
        return result_str
    except Exception as exc:  # pragma: no cover - tooling helper
        return f"获取列表失败: {exc}"


@tool
def get_table_schema_info(database: str, table_name: str) -> str:
    """Fetch schema (with comments) and sample rows for a given table."""
    try:
        engine = get_engine_for_db(database)
        schema_df = pd.read_sql(f"SHOW FULL COLUMNS FROM `{table_name}`", engine)
        display_df = schema_df[['Field', 'Type', 'Comment']] if 'Comment' in schema_df.columns else schema_df[['Field', 'Type']]
        schema_str = display_df.to_markdown(index=False)
        sample_df = pd.read_sql(f"SELECT * FROM `{table_name}` LIMIT 3", engine)
        sample_str = sample_df.to_markdown(index=False)
        return f"数据库 '{database}' 中表 '{table_name}' 的结构:\n{schema_str}\n\n样本数据:\n{sample_str}"
    except Exception as exc:  # pragma: no cover
        return f"获取表结构失败: {exc}"


@tool
def execute_sql_query(database: str, sql_query: str) -> str:
    """Execute a SELECT query in the specified database."""
    try:
        engine = get_engine_for_db(database)
        df = pd.read_sql(sql_query, engine)
        if df.empty:
            return "查询成功，结果为空。"
        return df.to_markdown(index=False)
    except Exception as exc:  # pragma: no cover
        return f"SQL 执行出错: {exc}"
