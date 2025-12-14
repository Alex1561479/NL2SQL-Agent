from langchain.agents import create_agent
from langchain_openai import ChatOpenAI

api_key = "sk-fc4ee383e7144809abb6fd09a12b24a7"

from langchain_openai import ChatOpenAI
from langchain.agents import create_agent
from langchain.tools import tool

model = ChatOpenAI(
    api_key=api_key,
    model="deepseek-chat",
    base_url="https://api.deepseek.com",
    temperature=0.7,
)


@tool
def get_weather(location: str) -> str:
    """获取指定位置的天气信息"""
    return f"{location} 当前天气：25 度，晴朗"


agent = create_agent(
    model=model,
    tools=[get_weather]
)

resp = agent.invoke({"messages": [("user", "北京的天气怎么样？")]})
print(resp)
