from langchain.agents import create_agent
from langchain_core.tools import tool


@tool
def get_weather(location: str) -> str:
    """获取指定位置的天气信息"""
    return f"{location} 当前天气：25 度，晴朗"

