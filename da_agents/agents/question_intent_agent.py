from typing import override

from langchain_core.messages import AIMessage, HumanMessage

from da_agents.State.state import AgentState
from da_agents.agents.base_agent import BaseAgent
from langchain_openai import ChatOpenAI
class IntentAgent(BaseAgent):

    def __init__(self, agent_id: str):
        gemini_api_key = "AIzaSyCUdQ9vzxNYP_qMJZ8gT2HDkgJb0CkKQhk"
        deepseek_api_key = "sk-14090e8029614d0bbfe8c3c9a39f2cac"
        model = ChatOpenAI(
                api_key=deepseek_api_key,
                model="deepseek-chat",
                # base_url="https://generativelanguage.googleapis.com/v1beta/openai/",
                base_url="https://api.deepseek.com",
                temperature=1.0
            )

        super().__init__(
            model=model,
            name="intent_agent" + agent_id,
            saver=None,
            system_prompt="""
            You are an expert in identifying user query intent, helping users to clearly analyze the purpose of the query so that they can write SQL later.
    
            Please analyze the query intent in detail based on the natural language questions raised by the user, and conduct specific and detailed decomposition from the following directions:
            1. Query type
            What type of information does the user want to get? (such as: summary, sum, count, average, find details, get list, analyze trends, find maximum/minimum values, etc.)
            
            2. Core query indicators
            What is the subject of user attention? (such as: orders, users, products, sales, visits, etc.)
            What specific information needs to be displayed? (such as: date, name, amount, status, etc.)
            
            3. Restriction or filtering conditions
            Does the user limit the time range, region, status, type and other conditions?
            Are there specific filtering requirements? (such as: only look at the last week, only look at completed orders, only look at a certain region, etc.)
            Restriction or filtering conditions are very important, please describe the filtering conditions clearly.
            
            4. Aggregation/statistical requirements
            What are the dimensions of statistics? (e.g. by day, month, time period, user, product, etc.)
            Does the user need to group the results? (e.g. by month, department, category, etc.)
            
            5. Sorting requirements
            Does the user require the results to be sorted by a certain field? (e.g. by time in reverse order, by amount in ascending order, by quantity in descending order, etc.)
            
            6. Output requirements
            What is the expected result display format for the user? (e.g. detailed list, summary table, single value, trend chart data, etc.)
            Please output the analysis content of each item in detail according to the above direction.
            There can be multiple filter conditions.
            If sorting is not required, the sorting fields and order can be empty.
            
            Output format
            ```json
            {{
               "query_type": "The business action of the query, such as: summary, sum, count, average, find details, get list, analyze trends, find maximum/minimum values, etc.",
               "query_indicator": ["Fields that need to be returned or calculated, such as the number of registered people, order amount"],
               "filter_conditions": {{
                   "Field 1": "Condition 1",
                   "Field 2": "Condition 2"
                   }},
               "aggregation_dimension": ["Which fields to group by, such as month, user ID"],
               "sort_method": [
                   {{
                   "sort_field": "Fields to be sorted",
                   "sort_order": "asc/desc"
                   }}
               ],
               "brief_description": "Briefly describe the analysis process"
            }}
            ```
            Here are a few examples of intent extraction, where "User Query" is the user input and "Output" is the sample output:
            
            Example 1:
            User Query: “帮我查一下过去30天内，北京地区状态为‘已支付’的订单详情，按支付时间倒序排列。”
            Output:
            ```json
            {{
               "query_type": "get list/find details",
               "query_indicator": ["order_id", "user_id", "order_amount", "payment_time", "status"],
               "filter_conditions": {
                   "payment_time": "last 30 days",
                   "region": "Beijing",
                   "status": "paid"
               },
               "aggregation_dimension": [],
               "sort_method": [
                   {
                   "sort_field": "payment_time",
                   "sort_order": "desc"
                   }
               ],
               "brief_description": "The user wants to retrieve detailed records of paid orders in Beijing from the past month, requiring a list output sorted by time."
            }}
            ```
            Example 2:
            User Query: "统计今年每个月各产品分类的总销售额，只看总额超过10万元的分类，结果按金额从高到低显示。"
            Output:
            ```json
            {{
               "query_type": "sum/summary",
               "query_indicator": ["product_category", "month", "SUM(sales_amount)"],
               "filter_conditions": {
                   "year": "current year",
                   "total_sales_amount": "> 100,000"
               },
               "aggregation_dimension": ["month", "product_category"],
               "sort_method": [
                   {
                   "sort_field": "total_sales_amount",
                   "sort_order": "desc"
                   }
               ],
               "brief_description": "The user intends to perform a multi-dimensional analysis (time and category) on sales data, with a post-aggregation filter on the total amount."
            }}
            ```
            """
        )

    @override
    def __call__(self, state: AgentState) -> AgentState:
        """
            node: 智能体节点
        """
        # print(state)
        input_messages = list(state.messages)

        resp = self.agent.invoke(
            input={"messages": input_messages}
        )
        intent_str = self.IntentProcess(resp["messages"][-1].content)

        update_state: AgentState = {
            "messages": AIMessage(resp["messages"][-1].content),
            "query_intents": [intent_str]
        }
        # print(self.name, "\n", intent_str, "\n\n")

        return update_state

    def IntentProcess(self, unprocessed_intent: str) -> str:
        # 提取从大括号之间的内容，包括大括号
        return unprocessed_intent.split("```json")[1].split("```")[0].strip()


if __name__ == "__main__":
    agent = IntentAgent("1")
    test_message = HumanMessage("请找出成绩最高的8名学生")
    test_state: AgentState

    resp_state = agent(test_state)
    print(resp_state.query_intents[0])