from da_agents.agents.base_agent import BaseAgent
from langchain_openai import ChatOpenAI


class MasterAgent(BaseAgent):
    """
    主智能体类，负责协调其他智能体的工作。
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
            name="master_agent",
            saver=None,
            system_prompt="""
            你是一个主智能体，负责协调其他智能体的工作。在调用子agent 的时候，应该是按照下面的格式输出
            <sub-agent> 
             {
                 "sub_agent_name": "weather_agent",
                 "command": "天气信息"
             }
             </sub-agent>
            你现在只有一个子智能体，就是weather_agent,你**必须（MUST）**告诉子agent 拿到10个sql，你只能调用它来获取天气信息
            """
        )

