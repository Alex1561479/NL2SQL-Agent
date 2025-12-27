import uvicorn
import json

from fastapi import FastAPI, HTTPException, Request
from pydantic import BaseModel, Field
from typing import Optional, Any, Dict
from sse_starlette.sse import EventSourceResponse

from langchain_core.messages import HumanMessage
from langgraph.checkpoint.memory import MemorySaver
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles

import os
os.environ["TAVILY_API_KEY"] = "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"

from da_agents.graph.global_graph import get_sql_graph



# --- 1. 初始化 FastAPI 与 Graph ---
app = FastAPI(title="SQL Agent Service", version="1.0.0")

app.add_middleware(
    CORSMiddleware,
    # 允许的来源。开发环境推荐用 ["*"] 允许所有 IP 和端口
    # 生产环境建议指定具体域名，如 ["http://localhost:5173"]
    allow_origins=["*"],  
    allow_credentials=True,
    allow_methods=["*"],  # 允许所有方法 (GET, POST, OPTIONS 等)
    allow_headers=["*"],  # 允许所有 Header
)

# 初始化持久化存储 (生产环境建议替换为 AsyncSqliteSaver 或 PostgresSaver)
checkpointer = MemorySaver()

OUTPUT_DIR = "./outputs"  # 这里改成你实际存放图片/PDF的文件夹名
if not os.path.exists(OUTPUT_DIR):
    os.makedirs(OUTPUT_DIR)

# 2. 挂载目录
# 访问 http://ip:port/files/abc.png -> 映射到本地 outputs/abc.png
app.mount("/files", StaticFiles(directory=OUTPUT_DIR), name="files")


raw_graph = get_sql_graph(checkpointer=checkpointer) 


graph = raw_graph 

# --- 2. 定义请求/响应模型 ---
class QueryRequest(BaseModel):
    session_id: str = Field(..., description="会话ID，用于区分不同用户上下文")
    query: str = Field(..., description="用户的自然语言查询")

class QueryResponse(BaseModel):
    session_id: str
    generated_sql: Optional[str] = None
    sql_result: Optional[Any] = None
    human_answer: Optional[str] = None
    error: Optional[str] = None




@app.get("/chat/stream")
async def chat_stream(session_id: str, query: str,  generate_image: bool, generate_pdf: bool, request: Request):
    """
    SSE 接口：实时推送各个节点的产出结果
    """
    
    # 1. 准备输入
    config = {"configurable": {"thread_id": session_id}}
    input_state = {
		"messages": [HumanMessage(content=query)],
		"user_query": query,
		"generated_sql": None,
		"sql_result": None,
		"human_answer": None,
		"sql_result_error": None,
		"human_answer_error": None,
		"query_intent": None,
		"schema_link": None,
		"need_visualization": generate_image,
		"need_report": generate_pdf,
	}
    print(f"--- [SSE] New Stream Request: session_id={session_id}, query={query} ---")
    # 2. 定义生成器函数
    async def event_generator():
        # 使用 astream 监听图的更新
        # mode="values" 表示每次节点更新 state 后，推送最新的 state
        async for event in graph.astream(input_state, config=config, stream_mode="updates"):
            
            
            
            # event 的结构通常是: {'node_name': {'updated_field': 'value', ...}}
            
            # Case A: SQL 生成完成
            if "sql_generation" in event:
                data = event["sql_generation"]
                if data.get("generated_sql"):
                    print(f"✅ [SSE] Generated SQL: {data['generated_sql']}")
                    print(f"✅ [SSE] SQL Result: {data['sql_result']}")
                    print(f"✅ [SSE] Human Answer: {data['human_answer']}")
                    yield {
                        "event": "sql_result",
                        "data": json.dumps({
                            "sql": data["generated_sql"],
                            "result": data["sql_result"],
                            "answer": data["human_answer"]
                        }, ensure_ascii=False)
                    }

            # Case B: 可视化完成 (图片)
            if "sql_visualization" in event:
                data = event["sql_visualization"]
                # 假设 visualization_path 是图片生成的本地路径
                if data.get("visualization_path"):
                    visualization_filename = os.path.basename(data["visualization_path"])
                    print(f"✅ [SSE] Visualization ready: {data['visualization_path']}")
                    yield {
                        "event": "visualization_ready",
                        "data": json.dumps({
                            "image_url": f"/files/{visualization_filename}" 
                        })
                    }

            # Case C: 报告生成完成 (PDF)
            if "report_generation" in event:
                data = event["report_generation"]
                if data.get("report_pdf_path"):
                    pdf_filename = os.path.basename(data["report_pdf_path"])
                    yield {
                        "event": "report_ready",
                        "data": json.dumps({
                            "pdf_url": f"/files/{pdf_filename}"
                        })
                    }

        yield {
        "event": "end",  # 事件名
        "data": "DONE"   # 数据内容（可以是任意字符串）
    }
        

    # 3. 返回 SSE 响应
    return EventSourceResponse(event_generator())




# --- 3. 核心接口 ---
@app.post("/chat", response_model=QueryResponse)
async def chat_endpoint(request: QueryRequest):
    # 构造 LangGraph 配置，指定 thread_id
    config = {"configurable": {"thread_id": request.session_id}}

    # 构造增量状态 (只传入新消息和当前查询)
    # LangGraph 会自动从 checkpointer 加载历史并合并
    input_state = {
        "messages": [HumanMessage(content=request.query)],
        "user_query": request.query,
    }

    try:
        # 使用异步调用 ainvoke 以支持高并发
        final_state = await graph.ainvoke(input_state, config=config)
        
        # 提取结果
        return QueryResponse(
            session_id=request.session_id,
            generated_sql=final_state.get("generated_sql"),
            sql_result=final_state.get("sql_result"),
            human_answer=final_state.get("human_answer"),
            error=final_state.get("sql_result_error") or final_state.get("human_answer_error")
        )

    except Exception as e:
        # 生产环境应记录日志 logger.error(f"Error: {e}")
        raise HTTPException(status_code=500, detail=f"Graph execution failed: {str(e)}")

# --- 4. 启动入口 ---
if __name__ == "__main__":
    uvicorn.run(app, host="0.0.0.0", port=12345)