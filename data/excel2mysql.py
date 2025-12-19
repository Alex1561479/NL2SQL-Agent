import pandas as pd
from sqlalchemy import create_engine

db_connection_str = 'mysql+pymysql://root:123456@localhost/Healthcare_Analytics'
db_connection = create_engine(db_connection_str)

file_path = r'D:\wutong_cup\data\Healthcare_Analytics_Competition.xlsx'

print("正在打开 Excel 文件对象 (不读取数据)...")
# 1. 使用 ExcelFile 创建对象，此时只读取元数据，不读取内容
xls = pd.ExcelFile(file_path, engine='calamine') # 如果装了calamine，这里也可以用 engine='calamine'

print(f"共发现 {len(xls.sheet_names)} 个 Sheet。开始逐个处理...")

# 2. 遍历 sheet 名称
for sheet_name in xls.sheet_names:
    print(f"正在读取并导入表: {sheet_name} ...")
    try:
        # 3. 按需读取当前这一个 Sheet
        df = pd.read_excel(xls, sheet_name=sheet_name)
        
        # 4. 写入数据库
        df.to_sql(name=sheet_name, con=db_connection, if_exists='replace', index=False)
        
        print(f"--> 表 {sheet_name} 完成！")
        
        # 5. 手动删除 df 释放内存 (虽然 Python 会自动回收，但在大循环中显式删除更好)
        del df
        
    except Exception as e:
        print(f"--> 表 {sheet_name} 失败: {e}")

print("所有任务完成！")