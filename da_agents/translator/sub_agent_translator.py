import json
import re
from typing import Optional
from da_agents.state.state import SubAgentInfo
from da_agents.translator.base_translator import BaseTranslator


class SubAgentTranslator(BaseTranslator):
    """
    子智能体翻译器类，负责将子智能体的输出翻译为 SubAgentInfo
    """

    def translate(self, output: str) -> Optional[SubAgentInfo]:
        """
        翻译子智能体的输出，将 <sub-agent>...</sub-agent> 中的 JSON 字符串解析为 SubAgentInfo
        """
        match = re.search(r'<sub-agent>(.*?)</sub-agent>', output, re.DOTALL)
        if not match:
            return None

        json_str = match.group(1).strip()
        if not json_str:
            # 内容为空
            return None

        try:
            data = json.loads(json_str)
        except json.JSONDecodeError as e:
            raise ValueError(f"解析 sub-agent JSON 失败: {e}")

        # Pydantic v2 中解析 JSON 对象
        return SubAgentInfo.model_validate(data)


if __name__ == '__main__':
    translator = SubAgentTranslator()

    # 空内容测试
    output_empty = "<sub-agent>\n\n</sub-agent>"
    print(translator.translate(output_empty))  # 输出 None

    # 有内容测试
    output_data = """
    <sub-agent>
    {
        "sub_agent_name": "weather_agent",
        "command": "天气信息"
    }
    </sub-agent>
    """
    print(translator.translate(output_data))  # 输出 SubAgentInfo 对象