from sqlalchemy import create_engine
from urllib.parse import quote_plus

# --- 基础配置 ---
DB_USER = 'root'
DB_PASSWORD = '123456'
DB_HOST = 'localhost'
DB_PORT = '3306'

encoded_password = quote_plus(DB_PASSWORD)

def get_engine_for_db(db_name: str = None):
    """
    根据传入的数据库名称，动态创建并返回 engine。
    如果不传 db_name，则连接时不指定数据库（用于连接服务器根目录）。
    """
    if db_name:
        connection_str = f"mysql+pymysql://{DB_USER}:{encoded_password}@{DB_HOST}:{DB_PORT}/{db_name}?charset=utf8mb4"
    else:
        # 不指定数据库，通常用于查询 information_schema 或创建新库
        connection_str = f"mysql+pymysql://{DB_USER}:{encoded_password}@{DB_HOST}:{DB_PORT}/?charset=utf8mb4"
    
    return create_engine(connection_str, echo=False, pool_recycle=3600)