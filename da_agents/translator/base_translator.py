from abc import ABC

from da_agents.state.state import SubAgentInfo


class BaseTranslator(ABC):
    """
    基础翻译器类，负责将输出翻译
    """

    def translate(self, output: str):
        """
        翻译输出
        """


