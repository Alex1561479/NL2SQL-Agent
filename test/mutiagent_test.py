from langgraph.constants import START
from langgraph.graph import StateGraph
import json

from da_agents.State.state import AgentState
from da_agents.agents.question_intent_agent import IntentAgent


class SelectorNode:
    """A graph node that runs two agents on the same input and selects the best reply.

    Selection heuristic:
    1. Prefer outputs that are valid JSON.
    2. If both (or none) are valid JSON, prefer the longer text.
    """

    def __call__(self, state: AgentState):
        # Instantiate two agents (could reuse existing instances or be injected)
        agent1 = IntentAgent()
        agent2 = IntentAgent()

        # Call both agents with the incoming state
        resp1 = agent1(state)
        resp2 = agent2(state)

        # Extract texts safely
        text1 = ""
        text2 = ""
        if resp1 and "messages" in resp1 and len(resp1["messages"]) > 0:
            text1 = resp1["messages"][-1].content
        if resp2 and "messages" in resp2 and len(resp2["messages"]) > 0:
            text2 = resp2["messages"][-1].content

        def is_json(s: str) -> bool:
            try:
                json.loads(s)
                return True
            except Exception:
                return False

        chosen_resp = resp1
        reason = ""
        if is_json(text1) and not is_json(text2):
            chosen_resp = resp1
            reason = "agent1 produced valid JSON; agent2 did not"
        elif is_json(text2) and not is_json(text1):
            chosen_resp = resp2
            reason = "agent2 produced valid JSON; agent1 did not"
        else:
            # fallback: choose the longer reply
            if len(text1) >= len(text2):
                chosen_resp = resp1
                reason = "agent1 longer or equal length"
            else:
                chosen_resp = resp2
                reason = "agent2 longer"

        # For debugging, attach a short note in the returned state via sub_agent_info.command
        # If chosen_resp already contains sub_agent_info, preserve it; otherwise construct minimal one.
        sub_agent_info = None
        if chosen_resp and "sub_agent_info" in chosen_resp:
            sub_agent_info = chosen_resp["sub_agent_info"]
        else:
            # minimal fallback to keep schema
            try:
                from da_agents.State.state import SubAgentInfo

                sub_agent_info = SubAgentInfo(sub_agent_name="", command=reason, master_agent_name="selector")
            except Exception:
                sub_agent_info = {"sub_agent_name": "", "command": reason, "master_agent_name": "selector"}

        # Ensure the returned structure matches what other agents return: a dict containing messages list
        if chosen_resp and "messages" in chosen_resp:
            return {"messages": chosen_resp["messages"], "sub_agent_info": sub_agent_info}

        # If everything failed, return an empty reply
        from langchain.schema import HumanMessage

        return {"messages": [HumanMessage(content="[no reply]")], "sub_agent_info": sub_agent_info}


def mutiagent_graph():
    graph = StateGraph(AgentState)

    selector = SelectorNode()

    graph.add_node("selector", selector)

    # Start -> selector
    graph.add_edge(START, "selector")

    compiled = graph.compile()
    return compiled


if __name__ == '__main__':
    s = mutiagent_graph()

    # Example input: a single user message (same shape used elsewhere in repo)
    resp = s.invoke(
        input={
            "messages": [
                {
                    "role": "user",
                    "content": "查询每个客户的总资产（来自clients表）与其所有投资组合的当前总市值（来自portfolios表）之间的差额，并找出差额绝对值最大的前5个客户。"
                }
            ]
        }
    )

    # Print the final selected message content
    try:
        print("--- final selected reply ---")
        print(resp["messages"][-1].content)
    except Exception:
        print("No reply returned by graph:", resp)

