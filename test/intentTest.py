from langgraph.constants import START, END
from langgraph.graph import StateGraph
from langchain.messages import HumanMessage

from da_agents.agents.question_intent_agent import IntentAgent
from da_agents.agents.intent_picker_agent import IntentPickerAgent
from da_agents.State.state import AgentState

graph = StateGraph(AgentState)

agent1 = IntentAgent("1")
agent2 = IntentAgent("2")
agent3 = IntentAgent("3")
picker_agent = IntentPickerAgent()

graph.add_node("agent1", agent1)
graph.add_node("agent2", agent2)
graph.add_node("agent3", agent3)
graph.add_node("picker_agent", picker_agent)

graph.add_edge(START, "agent1")
graph.add_edge(START, "agent2")
graph.add_edge(START, "agent3")
graph.add_edge("agent1", "picker_agent")
graph.add_edge("agent2", "picker_agent")
graph.add_edge("agent3", "picker_agent")
graph.add_edge("picker_agent", END)
s = graph.compile()


resp = s.invoke(
    input={
        "messages": [
            {"role": "user", "content": "请找出成绩最高的8名学生"}
        ]
    }
)

print(resp["query_intents"][-1])
# for intent in resp["query_intents"]:
#     print(intent)

