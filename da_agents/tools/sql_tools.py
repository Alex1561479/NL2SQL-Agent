from langchain_core.tools import tool
import pymysql
import os
import pandas as pd
from typing import Any, Dict, List, Optional, cast

# --- Database Connection ---

def _create_connection() -> Optional[pymysql.connections.Connection]:
    try:
        return pymysql.connect(
            host=os.getenv("DB_HOST", "localhost"),
            port=int(os.getenv("DB_PORT", "3306")),
            user=os.getenv("DB_USER", "root"),
            password=os.getenv("DB_PASSWORD", "123456"),
            charset=os.getenv("DB_CHARSET", "utf8mb4"),
            cursorclass=pymysql.cursors.DictCursor,
        )
    except Exception:
        return None

CONNECTION = _create_connection()

# --- Shared Logic ---

def raw_execute_sql(sql: str, database: Optional[str] = None) -> Dict[str, Any]:
    """
    Execute SQL internally and return structured dict.
    STRICT READ-ONLY MODE: 
    1. Checks allowed keywords.
    2. Errors out if execution returns no result set (implies modification).
    """
    result: Dict[str, Any] = {
        "sql": sql,
        "result": None,
        "error": None,
    }

    if CONNECTION is None:
        result["error"] = "connect_error: connection not initialized"
        return result

    # -----------------------------------------------------------
    # [Layer 1] 关键词白名单检查
    # -----------------------------------------------------------
    trimmed_sql = sql.strip()
    if not trimmed_sql:
        result["error"] = "input_error: empty sql"
        return result

    first_word = trimmed_sql.split()[0].upper()
    
    # 允许的只读命令白名单
    ALLOWED_COMMANDS = {"SELECT", "SHOW", "DESCRIBE", "EXPLAIN", "WITH"}

    if first_word not in ALLOWED_COMMANDS:
        result["error"] = f"security_error: Only READ-ONLY queries are allowed. Forbidden command: '{first_word}'"
        return result

    try:
        with CONNECTION.cursor() as cursor:
            # Handle database switching safely
            if database and database.strip():
                safe_db = database.replace("`", "")
                cursor.execute(f"USE `{safe_db}`")
            
            cursor.execute(sql)
            
            # -----------------------------------------------------------
            # [Layer 2] 执行结果检查
            # -----------------------------------------------------------
            # cursor.description 存在意味着这是一个返回数据的查询 (SELECT/SHOW)
            if cursor.description:
                rows = cast(List[Dict[str, Any]], cursor.fetchall())
                result["result"] = rows
            else:
                # cursor.description 为 None，意味着没有返回结果集
                # 这通常代表执行了 UPDATE, INSERT, DELETE, SET 等非查询语句
                # 不允许修改表内容
                
                error_msg = (
                    "security_error: The executed SQL did not return a result set. "
                    "This implies a modification or non-query statement, which is strictly FORBIDDEN in read-only mode."
                )
                result["error"] = error_msg
                result["result"] = None 
                
    except Exception as exc:
        result["error"] = f"execute_error: {exc}"
        
    return result
# --- Tools Definition ---

@tool(description="执行SQL语句,并返回执行结果，可指定数据库")
def execute_sql_tool(sql: str, database: str = "") -> Dict[str, Any]:
    """
    连接数据库并执行指定的 SQL 语句。

    Args:
        sql: 完整的 SQL 查询字符串。注意：仅限查询操作。
        database: 需要切换到的数据库名称。必须是字符串格式。如果未指定或使用默认库，请传入空字符串 "" (严禁传入 None)。

    Returns:
        Dict: {"sql": str, "result": Any, "error": str|None}
    """
    # Defensive check: ensure database is a string
    db_name = database if database is not None else ""
    return raw_execute_sql(sql, db_name)


@tool
def get_table_schema_info(database: str, table_name: str) -> Dict[str, Any]:
    """
    获取指定数据库中，指定表的字段结构（含注释）和前3条样本数据。

    Args:
        database (str): 目标数据库名称。
        table_name (str): 需要查询的目标表名。

    Returns:
        Dict: {"sql": str, "result": str, "error": str|None}
        其中 result 字段包含格式化好的 Markdown 字符串。
    """
    # Equivalent SQL representation for logging purposes
    pseudo_sql = f"SHOW FULL COLUMNS FROM `{table_name}`; SELECT * FROM `{table_name}` LIMIT 3;"
    
    result: Dict[str, Any] = {
        "sql": pseudo_sql,
        "result": None,
        "error": None
    }

    if not CONNECTION:
        result["error"] = "Error: Database connection is not initialized."
        return result

    try:
        with CONNECTION.cursor() as cursor:
            # 1. Switch Database
            if database and database.strip():
                safe_db = database.replace("`", "") 
                cursor.execute(f"USE `{safe_db}`")

            # 2. Get Schema
            cursor.execute(f"SHOW FULL COLUMNS FROM `{table_name}`")
            columns_data = cursor.fetchall()
            
            if cursor.description:
                col_headers = [desc[0] for desc in cursor.description]
                schema_df = pd.DataFrame(columns_data, columns=col_headers)
            else:
                result["error"] = "Error: Could not retrieve column descriptions."
                return result

            # 3. Get Sample Data
            cursor.execute(f"SELECT * FROM `{table_name}` LIMIT 3")
            sample_data = cursor.fetchall()
            
            if cursor.description:
                sample_headers = [desc[0] for desc in cursor.description]
                sample_df = pd.DataFrame(sample_data, columns=sample_headers)
            else:
                sample_df = pd.DataFrame()

        # 4. Process and Format Data
        valid_cols = []
        for target in ['Field', 'Type', 'Comment']:
            match = next((c for c in schema_df.columns if c.lower() == target.lower()), None)
            if match:
                valid_cols.append(match)
        
        display_df = schema_df[valid_cols] if valid_cols else schema_df
            
        schema_str = display_df.to_markdown(index=False)
        sample_str = sample_df.to_markdown(index=False)
        
        # Populate the result field
        result["result"] = f"数据库 '{database}' 中表 '{table_name}' 的结构:\n{schema_str}\n\n样本数据:\n{sample_str}"
        return result

    except Exception as e:
        result["error"] = f"获取表结构失败: {str(e)}"
        return result