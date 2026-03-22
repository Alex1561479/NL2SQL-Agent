import os
import json
from typing import Callable, List, Tuple
import datetime
from decimal import Decimal
from langchain_core.messages import AIMessage
from langchain_openai import ChatOpenAI
from langgraph.constants import START, END
from langgraph.graph import StateGraph
from langgraph.prebuilt import ToolNode
from langchain_core.messages import ToolMessage

# 引入之前的组件
from ....state.sql_gen_state import SqlGenState, ExplorationLog
from ....agents.sql_explore_agent import SqlExploreAgent
from ....agents.sql_generator_agent import SqlGeneratorAgent
from ....agents.answer_agent import AnswerAgent
from ....tools.sql_tools import raw_execute_sql, execute_sql_tool, get_table_schema_info

# --- 1. 构建探索子图 (ReAct Explorer Subgraph) ---
def build_exploration_subgraph(llm):
    """构建包含工具循环的主动探索子图 (集成自动日志记录)"""
    
    explorer_agent = SqlExploreAgent(llm)
    
    # 1. 准备基础工具节点
    tools = [execute_sql_tool, get_table_schema_info]
    base_tool_node = ToolNode(tools)

    # 2. 定义自定义工具节点 (Wrapper)
    # 功能：执行工具 -> 拦截结果 -> 写入结构化历史 -> 返回状态更新字典
    def tool_node_with_logging(state: SqlGenState) -> dict:
        # A. 执行工具 (复用 LangGraph 原生 ToolNode 的能力)
        tool_output = base_tool_node.invoke(state) 
        new_messages = tool_output["messages"]
        
        # B. 准备更新历史
        current_history = list(state.exploration_history) if state.exploration_history else []
        
        # 获取触发这次工具调用的 AI 消息
        last_ai_msg = state.messages[-1]
        
        # C. 遍历新生成的 ToolMessage，构建日志
        for tool_msg in new_messages:
            if not isinstance(tool_msg, ToolMessage):
                continue
                
            # 找到对应的 tool_call 参数 (通过 id 匹配)
            origin_call = next(
                (tc for tc in last_ai_msg.tool_calls if tc["id"] == tool_msg.tool_call_id), 
                None
            )
            
            if origin_call:
                tool_name = origin_call["name"]
                tool_args = origin_call["args"]
                
                # --- 关键修改：解析工具返回的 JSON 字符串 ---
                # 默认值
                executed_sql = "N/A"
                display_result = ""
                
                try:
                    # 尝试将 ToolMessage 的 content (JSON string) 解析为字典
                    tool_output_dict = json.loads(tool_msg.content)
                    
                    # 1. 优先从工具返回结果中获取精准的 SQL
                    if tool_output_dict.get("sql"):
                        executed_sql = str(tool_output_dict["sql"])
                    
                    # 2. 处理结果与错误
                    # 如果有错误，result 字段记录错误信息
                    if tool_output_dict.get("error"):
                        display_result = f"Error: {tool_output_dict['error']}"
                    else:
                        # 如果成功，记录结果 (可能是 list 或 str，强转 str)
                        # 这里的 result 可能是查询结果集(list) 或者 markdown(str)
                        raw_res = tool_output_dict.get("result")
                        display_result = str(raw_res) if raw_res is not None else "No Content"

                except (json.JSONDecodeError, TypeError):
                    executed_sql = "Unknown (JSON Parse Error)"
                    # 结果字段明确告知系统解析失败，并附带原始内容以便调试
                    display_result = f"System Error: Failed to parse tool output as JSON. Raw content: {str(tool_msg.content)}"

                # --- 统一格式化 Database ---
                raw_db = tool_args.get("database")
                target_db = str(raw_db) if raw_db else ""

                # --- 构建日志条目 (确保所有 Value 都是字符串) ---
                log_entry: ExplorationLog = {
                    "sql": str(executed_sql),          # 确保 str
                    "database": str(target_db),        # 确保 str
                    "result": str(display_result),     # 确保 str (含错误信息)
                    "tool_name": str(tool_name),       # 确保 str
                }
                
                # 去重
                if not current_history or current_history[-1] != log_entry:
                    current_history.append(log_entry)

        # D. 返回状态更新
        return {
            "messages": new_messages,             
            "exploration_history": current_history 
        }

    # 3. 路由逻辑
    def should_continue(state: SqlGenState):
        messages = state.messages
        last_message = messages[-1]
        
        if last_message.tool_calls:
            return "tools"
        return END

    # 4. 构建图
    workflow = StateGraph(SqlGenState)
    workflow.add_node("sql_explorer", explorer_agent)
    
    # 使用自定义的 wrapper 节点
    workflow.add_node("tools", tool_node_with_logging)

    workflow.set_entry_point("sql_explorer")

    workflow.add_conditional_edges(
        "sql_explorer",
        should_continue,
        {
            "tools": "tools",
            END: END
        }
    )
    
    workflow.add_edge("tools", "sql_explorer")

    return workflow.compile()

def sql_result_serializer(obj):
    if isinstance(obj, (datetime.date, datetime.datetime)):
        return obj.isoformat()  # 转为 "YYYY-MM-DD..." 字符串
    if isinstance(obj, Decimal):
        return float(obj)       # 或者 return str(obj) 如果需要保持绝对精度
    raise TypeError(f"Type {type(obj)} is not JSON serializable")

# --- 2. 主 SQL 生成流程 ---
def build_sql_gen_subgraph(
    llm: ChatOpenAI,
):
    """
    Create the NL2SQL self-repair subgraph.
    Flow: generate_sql -> execute -> (error?) -> exploration_subgraph -> retry generate
    """

    # 初始化 Agent
    sql_generator = SqlGeneratorAgent(llm)
    answer_agent = AnswerAgent(llm)
    
    # 初始化探索子图
    exploration_subgraph = build_exploration_subgraph(llm)

    # --- 节点定义 ---

    def generate_sql(state: SqlGenState) -> dict:
        return sql_generator(state)

    def execute_and_validate(state: SqlGenState) -> dict:
        """执行 SQL 并验证结果，适配新的 [(sql, db)] 格式"""
        
        # 0. 初始检查：是否有 SQL 可执行
        if not state.generated_sql or len(state.generated_sql) == 0:
            return {
                "messages": [AIMessage(content="未生成 SQL，无法执行")],
                "sql_error": "未生成 SQL",  # str
                "sql_result": None,     # None
            }

        sql_text, db_name = state.generated_sql

        try:
            # --- [DEBUG LOG START] ---
            print("\n" + "="*40 + " [EXECUTE SQL] " + "="*40)
            print(f"Target DB : {db_name}")
            print(f"SQL Script: {sql_text}")
            print("-" * 95)
            # --- [DEBUG LOG END] ---

            exec_result = raw_execute_sql(sql=sql_text, database=db_name)
            
            # --- [DEBUG LOG START] ---
            print(f"Raw Result (Status): {'Success' if not exec_result.get('error') else 'Failed'}")
            print("="*95 + "\n")
            # --- [DEBUG LOG END] ---

            # ===========================================================
            # 1. 优先检查错误 
            # ===========================================================
            if exec_result.get("error"):
                # 如果底层执行报错，直接返回错误信息
                return {
                    "messages": [AIMessage(content=f"SQL 执行错误: {exec_result['error']}")],
                    "sql_error": str(exec_result["error"]), # str
                    "sql_result": None,                 # None (无有效结果)
                }
            
            # ===========================================================
            # 2. 处理结果数据
            # ===========================================================
            rows = exec_result.get("result")
            
            # 检查空结果
            if not rows or rows == []:
                error_msg = (
                    "Execution successful but returned NO data. Possible reasons: "
                    "incorrect filter values, case sensitivity, or empty table."
                )
                return {
                    "messages": [AIMessage(content=f"SQL 执行成功但无数据: {sql_text}")],
                    "sql_error": error_msg,  # str (视为逻辑错误/提示)
                    "sql_result": None,  # None (无数据)
                }

            # 3. 截断逻辑 (LIMIT 80)
            final_rows = rows
            suffix = ""
            LIMIT = 80

            if isinstance(rows, list) and len(rows) > LIMIT:
                final_rows = rows[:LIMIT]  # 真正截断数据
                suffix = " (已截断)"       # 后缀提示

            # 4. 成功返回
            # 结果转为字符串 (req: sql_result为str)
            try:
                result_as_str = json.dumps(
                    final_rows, 
                    default=sql_result_serializer, 
                    ensure_ascii=False
                )
            except Exception as json_err:
                # 防止序列化失败导致整个流程崩溃
                return {
                    "messages": [AIMessage(content=f"SQL结果序列化失败: {json_err}")],
                    "sql_error": f"JSON Serialization Error: {json_err}",
                    "sql_result": None
                }
            
            return {
                "messages": [AIMessage(content=f"SQL 执行成功且获取到结果:\n{result_as_str}{suffix}")],
                "sql_result": result_as_str,     # 这是一个合法的 JSON 字符串
                "sql_error": None, 
            }
            
            return {
                "messages": [AIMessage(content=f"SQL 执行成功且获取到结果:\n{result_as_str}{suffix}")],
                "sql_result": result_as_str, # str (有结果)
                "sql_error": None,               # None (无错误)
            }

        except Exception as exc:
            print(f"Execution Failed: {str(exc)}\n")
            return {
                "messages": [AIMessage(content=f"SQL 执行异常: {exc}")],
                "sql_error": str(exc),   # str
                "sql_result": None,  # None (异常无结果)
            }

    def run_exploration_subgraph(state: SqlGenState) -> dict:
        """
        调用探索修正子图。
        关键：重置 explore_steps，保证新一轮探索有完整的 3 次机会。
        """
       
        subgraph_input = state.model_copy(update={"explore_steps": 0})
        
        # 2. 调用子图 输出是字典
        result_state: dict = exploration_subgraph.invoke(subgraph_input)
        
        # 3. 返回子图产生的 Exploration Report 和新的对话历史
        return {
            "exploration_report": result_state["exploration_report"],
            "messages": result_state["messages"], # 保留探索过程中的 ToolMessage 历史
            "retry_count": state.retry_count+1 
        }


    def route_after_execute(state: SqlGenState):
        # 如果有错误，且没超过最大重试次数 -> 去探索
        if state.sql_error:
            if state.retry_count <=3:
                return "explore_db"
        return "answer" # 执行成功，生成自然语言回答


    def generate_answer(state: SqlGenState) -> dict:
        """调用 AnswerAgent，将 SQL 执行结果转为自然语言。"""
        answer = None
        answer_error = None
        try:
            answer = answer_agent.answer(state)
        except Exception as exc:
            print(f"Answer Generation Failed: {str(exc)}\n")
            answer_error = f"回答生成失败: {exc}"
        print(f"--- [Final Answer] {answer} ---")
        return {
            "messages": [AIMessage(content=answer)],
            "human_answer_error": answer_error ,
            "human_answer": answer    
        }

    # --- 构建主图 ---
    
    graph = StateGraph(SqlGenState)
    
    graph.add_node("generate_sql", generate_sql)
    graph.add_node("execute_and_validate", execute_and_validate)
    graph.add_node("explore_db", run_exploration_subgraph) 
    graph.add_node("answer", generate_answer)

    graph.add_edge(START, "generate_sql")
    graph.add_edge("generate_sql", "execute_and_validate")
    
    graph.add_conditional_edges(
        "execute_and_validate",
        route_after_execute,
        {
            "explore_db": "explore_db",
            "answer": "answer",
        },
    )
    
    # 探索完后，携带 exploration_report 回到生成器重新尝试
    graph.add_edge("explore_db", "generate_sql")

    # 成功路径：生成自然语言答案后结束
    graph.add_edge("answer", END)

    return graph.compile()