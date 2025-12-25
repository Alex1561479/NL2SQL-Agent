"""
文件名称: judger.py
文件作用:
    该文件是项目的核心执行脚本，实现了基于 LLM 的 "生成-评判" (Generate-Judge) 工作流。
    它构建了一个 LangGraph 图，包含两个主要节点：
    1. Generator: 调用多个 LLM (不同温度的 DeepSeek-Chat) 生成候选答案。
    2. Judge: 调用推理能力更强的 LLM (DeepSeek-Reasoner/R1) 从候选中选出最佳答案。
    
    最终输出一个 JSON 格式的字段列表，供后续 SQL 生成使用。
"""
# TODO： 用lv ao的新传的接口


import os
import sys
import json
import re
from langchain_openai import ChatOpenAI
from langchain_core.messages import HumanMessage
from ...db_config import *

# 动态添加项目根目录到 sys.path，确保可以导入 mschema 和 test 模块
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from .schelinkPrompts import generate_prompt
from ...tools.mschema import get_mschema
from ...state.sql_schemalink_state import SchemalinkState

# API 配置
API_KEY = "sk-14090e8029614d0bbfe8c3c9a39f2cac"
BASE_URL = "https://api.deepseek.com"



# --- 初始化模型 ---
# Generators: 使用 deepseek-chat (V3)
# 通过设置不同的 temperature (0.7, 1.0, 1.3) 来增加生成结果的多样性
model_gen_1 = ChatOpenAI(api_key=API_KEY, base_url=BASE_URL, model="deepseek-chat", temperature=0.7)
model_gen_2 = ChatOpenAI(api_key=API_KEY, base_url=BASE_URL, model="deepseek-chat", temperature=1.0)
model_gen_3 = ChatOpenAI(api_key=API_KEY, base_url=BASE_URL, model="deepseek-chat", temperature=1.3)

# Judge: 使用 deepseek-reasoner (R1)
# 作为一个强推理模型，用于从候选中评估出最佳答案
model_judge = ChatOpenAI(api_key=API_KEY, base_url=BASE_URL, model="deepseek-reasoner", temperature=0.0)


def generate_candidates(state: SchemalinkState) -> SchemalinkState:
    """
    节点函数: generate_candidates
    作用:
        利用intent_info和schema_info生成Prompt，
        调用多个生成模型产生候选答案列表。
    输入: state["intent_info"]
    输出: 更新 state["candidates"]和 state["prompt"]
    """
    intent_info = state["intent_info"]
    user_query = state["user_query"]
    schema_info = get_mschema(db_user_name=DB_USER, db_pwd=DB_PWD, db_host=DB_HOST, db_name=DB_NAME, port=DB_PORT)
    prompt = generate_prompt(schema_info, intent_info, user_query)
    print(f"\n[Node: Generate] Generating candidates with prompt length: {len(prompt)}...")
    
    responses = []
    
    # 辅助函数：安全调用模型并捕获异常
    def call_model(model, name):
        try:
            print(f"  -> Calling {name}...")
            msg = model.invoke([HumanMessage(content=prompt)])
            return msg.content
        except Exception as e:
            print(f"  -> Error in {name}: {e}")
            return f"Error: {str(e)}"

    # 依次调用三个模型 (实际生产中可改为 asyncio 并发)
    responses.append(call_model(model_gen_1, "Model 1 (Temp 0.7)"))
    responses.append(call_model(model_gen_2, "Model 2 (Temp 1.0)"))
    responses.append(call_model(model_gen_3, "Model 3 (Temp 1.3)"))
        
    print(f"[Node: Generate] Completed. Generated {len(responses)} candidates.")
    return {"prompt": prompt, "candidates": responses}


def judge_best(state: SchemalinkState) -> SchemalinkState:
    """
    节点函数: judge_best
    作用:
        接收生成的候选列表，构造评判 Prompt，调用 Judge 模型选出最佳答案。
    输入: state["candidates"], state["prompt"]
    输出: 更新 state["best_result"]
    """
    candidates = state["candidates"]
    prompt = state["prompt"]
    
    print("\n[Node: Judge] Evaluating candidates...")
    
    # 构造评判 Prompt
    judge_prompt = f"""
    You are an expert judge. You have been given a task and 3 generated responses.
    Your goal is to select the BEST response based on accuracy, completeness, and formatting.
    
    Original Task Prompt:
    {prompt}
    
    Candidate 1:
    {candidates[0]}
    
    Candidate 2:
    {candidates[1]}
    
    Candidate 3:
    {candidates[2]}
    
    Please evaluate these candidates and select the best one.
    Output your decision in the following JSON format ONLY:
    {{
        "best_candidate_index": 1, // 1, 2, or 3
        "reason": "Explanation here..."
    }}
    """
    
    try:
        # 调用 Judge 模型
        response = model_judge.invoke([HumanMessage(content=judge_prompt)])
        content = response.content
        
        # DeepSeek Reasoner (R1) 可能会输出 <think> 标签，需要清洗
        # 移除 <think>...</think> 部分
        content = re.sub(r"<think>.*?</think>", "", content, flags=re.DOTALL)
        
        # 提取 JSON 部分
        json_match = re.search(r"\{.*\}", content, re.DOTALL)
        if json_match:
            json_str = json_match.group(0)
            try:
                result = json.loads(json_str)
                
                # 关键步骤：从原始 candidates 列表中提取内容，而不是使用模型复述的内容
                # 这样可以避免转义错误和幻觉
                idx = result.get("best_candidate_index", 1)
                
                # 确保索引合法 (1-based -> 0-based)
                if isinstance(idx, int) and 1 <= idx <= len(candidates):
                    print(f"[Node: Judge] Selected Candidate {idx}. Reason: {result.get('reason', 'N/A')[:50]}...")
                    result["final_content"] = candidates[idx - 1]
                else:
                    print(f"[Node: Judge] Index {idx} out of bounds, falling back to Candidate 1.")
                    result["final_content"] = candidates[0] # Fallback
            except json.JSONDecodeError:
                print("[Node: Judge] JSON parse failed on Judge output.")
                result = {"error": "JSON parse failed", "raw_output": content}
        else:
            print("[Node: Judge] No JSON found in Judge output.")
            result = {"error": "No JSON found", "raw_output": content}
    except Exception as e:
        print(f"[Node: Judge] Critical Error: {e}")
        result = {"error": f"Judge failed: {str(e)}"}
        
    return {"best_result": result["final_content"]}


# --- 构建 Graph ---
# workflow = StateGraph(GraphState)
# workflow.add_node("generate", generate_candidates)
# workflow.add_node("judge", judge_best)
#
# workflow.set_entry_point("generate")
# workflow.add_edge("generate", "judge")
# workflow.add_edge("judge", END)
#
# app = workflow.compile()


# def run_deepseek_judge_flow(user_query="请找出成绩最高的8名学生"):
#     """
#     主流程函数:
#     1. 生成 M-Schema
#     2. 分析用户意图
#     3. 生成 Prompt
#     4. 运行 LangGraph (生成 -> 评判)
#     5. 解析并返回最终 JSON 结果
#     """
#     # 1. 获取 Schema
#     print(f"\n{'='*10} Step 1: Generating M-Schema {'='*10}")
#     schema_info = get_mschema()
#
#     # 2. 获取意图
#     print(f"\n{'='*10} Step 2: Analyzing Intent for query: '{user_query}' {'='*10}")
#     # intent_info = get_intent_analysis(user_query)
#
#     # 3. 生成 Prompt
#     print(f"\n{'='*10} Step 3: Generating Final Prompt {'='*10}")
#     final_prompt = generate_prompt(schema_info, intent_info)
#
#     # 4. 运行图
#     print(f"\n{'='*10} Step 4: Running Generation & Judge Graph {'='*10}")
#     # result = app.invoke({"prompt": final_prompt})
#
#     best_result = result["best_result"]
#     final_content_str = best_result.get("final_content", "[]")
#
#     # 尝试解析最终内容为 JSON 对象
#     try:
#         # 清理可能存在的 Markdown 代码块标记 (```json ... ```)
#         if isinstance(final_content_str, str):
#             clean_str = final_content_str.strip()
#             if clean_str.startswith("```json"):
#                 clean_str = clean_str[7:]
#             elif clean_str.startswith("```"):
#                 clean_str = clean_str[3:]
#             if clean_str.endswith("```"):
#                 clean_str = clean_str[:-3]
#
#             parsed_content = json.loads(clean_str.strip())
#             return parsed_content
#         else:
#             return final_content_str
#     except Exception as e:
#         print(f"Warning: Failed to parse content as JSON: {e}")
#         return final_content_str

# if __name__ == "__main__":
#     # 运行主流程
#     res = run_deepseek_judge_flow()
#
#     # 打印最终结果
#     print("\n" + "="*50 + "\nFINAL JSON OUTPUT:\n" + "="*50 + "\n")
#     print(json.dumps(res, indent=2, ensure_ascii=False))
#
#     # 暂停，防止窗口直接关闭
#     import os
#     os.system("pause")
