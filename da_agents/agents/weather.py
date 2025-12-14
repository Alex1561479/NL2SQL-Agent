from langchain_openai import ChatOpenAI

from da_agents.agents.sub_agent import SubAgent
from da_agents.tools.weather_tool import get_weather


class WeatherAgent(SubAgent):
    """
    天气智能体类，负责获取天气信息。
    """
    def __init__(self):
        api_key = "sk-fc4ee383e7144809abb6fd09a12b24a7"

        model = ChatOpenAI(
            api_key=api_key,
            model="deepseek-chat",
            base_url="https://api.deepseek.com",
            temperature=0.7,
        )

        super().__init__(
            model=model,
            name="weather_agent",
            saver=None,
            system_prompt="""
            你是一个天气智能体，负责获取天气信息。
            """
        )

    def _get_tools(self):
        return [get_weather]


