"""
ISS Viewing Planner - Simple ReAct Agent
=========================================
A simplified ReAct agent that works with Ollama (local) or Groq (cloud).
Uses a manual loop for reliable execution.
"""

import os
import re
from typing import List, Dict, Any

from langchain_core.messages import HumanMessage, AIMessage, SystemMessage

# Import our tool functions
from tools import get_iss_passes, check_weather, send_notification


# =============================================================================
# LLM Backend Selection
# =============================================================================

def get_llm(temperature: float = 0):
    """Get the appropriate LLM based on available API keys."""
    
    groq_key = os.getenv("GROQ_API_KEY")
    
    if groq_key:
        # Use Groq (cloud) - works on Streamlit Cloud, HuggingFace, etc.
        from langchain_groq import ChatGroq
        return ChatGroq(
            model="llama-3.1-8b-instant",
            api_key=groq_key,
            temperature=temperature,
        ), "groq"
    else:
        # Use Ollama (local)
        from langchain_ollama import ChatOllama
        return ChatOllama(
            model="llama3.1:8b",
            base_url="http://localhost:11434",
            temperature=temperature,
        ), "ollama"


# =============================================================================
# Tool Registry
# =============================================================================

TOOLS = {
    "iss_passes_tool": {
        "function": get_iss_passes,
        "description": "Get upcoming visible ISS passes for a location."
    },
    "weather_tool": {
        "function": lambda x: check_weather(*x.split("|", 1)) if "|" in x else "Error: use format 'location|datetime'",
        "description": "Check weather for ISS viewing. Format: 'location|datetime'"
    },
    "notification_tool": {
        "function": send_notification,
        "description": "Send final recommendation to user."
    }
}


# =============================================================================
# Agent Thought Tracker
# =============================================================================

class AgentThoughtTracker:
    """Track agent's thought process for display."""
    
    def __init__(self):
        self.thoughts: List[Dict[str, str]] = []
    
    def add_thought(self, thought_type: str, content: str):
        self.thoughts.append({
            "type": thought_type,
            "content": content[:500]
        })
    
    def get_thoughts(self) -> List[Dict[str, str]]:
        return self.thoughts
    
    def clear(self):
        self.thoughts = []


# =============================================================================
# Simple ReAct Agent
# =============================================================================

SYSTEM_PROMPT = """You are an ISS Viewing Planner Agent. Help users find the best times to see the International Space Station.

You have these tools:
1. iss_passes_tool - Get ISS passes for a location (input: city name like "London")
2. weather_tool - Check weather (input: "location|datetime" like "London|Saturday 8pm")  
3. notification_tool - Send final recommendation (input: your recommendation message)

RESPOND IN THIS EXACT FORMAT:

Thought: [your reasoning about what to do next]
Action: [tool_name]
Action Input: [input for the tool]

OR when you have a final answer:

Thought: [your final reasoning]
Final Answer: [your complete response to the user]

RULES:
- ALWAYS start with iss_passes_tool to get available passes
- Check weather for 1-2 good passes
- Give Final Answer after checking weather (don't keep looping!)
- Keep responses concise
"""


def parse_agent_response(response: str) -> Dict[str, Any]:
    """Parse the agent's response to extract action or final answer."""
    
    response = response.strip()
    
    # Check for Final Answer
    if "Final Answer:" in response:
        parts = response.split("Final Answer:", 1)
        return {
            "type": "final",
            "answer": parts[1].strip()
        }
    
    # Try to extract Action and Action Input
    action_match = re.search(r'Action:\s*(\w+)', response)
    input_match = re.search(r'Action Input:\s*(.+?)(?=\n|$)', response, re.DOTALL)
    
    if action_match:
        action = action_match.group(1).strip()
        action_input = input_match.group(1).strip() if input_match else ""
        action_input = action_input.strip('"\'')
        
        return {
            "type": "action",
            "action": action,
            "input": action_input
        }
    
    # If no clear format, treat as final answer
    return {"type": "final", "answer": response}


def execute_tool(tool_name: str, tool_input: str) -> str:
    """Execute a tool and return the result."""
    
    if tool_name not in TOOLS:
        return f"Error: Unknown tool '{tool_name}'. Available: {list(TOOLS.keys())}"
    
    try:
        result = TOOLS[tool_name]["function"](tool_input)
        return str(result)
    except Exception as e:
        return f"Error executing {tool_name}: {str(e)}"


class SimpleReActAgent:
    """A simple ReAct agent that works with Ollama or Groq."""
    
    def __init__(self, temperature: float = 0, max_steps: int = 6):
        self.llm, self.backend = get_llm(temperature)
        self.max_steps = max_steps
        self.thought_tracker = AgentThoughtTracker()
    
    def run(self, query: str) -> Dict[str, Any]:
        """Run the agent on a query."""
        
        self.thought_tracker.clear()
        
        messages = [
            SystemMessage(content=SYSTEM_PROMPT),
            HumanMessage(content=query)
        ]
        
        for step in range(self.max_steps):
            try:
                response = self.llm.invoke(messages)
                response_text = response.content
            except Exception as e:
                return {
                    "success": False,
                    "output": f"LLM error: {str(e)}",
                    "thoughts": self.thought_tracker.get_thoughts()
                }
            
            parsed = parse_agent_response(response_text)
            
            if parsed["type"] == "final":
                return {
                    "success": True,
                    "output": parsed["answer"],
                    "thoughts": self.thought_tracker.get_thoughts()
                }
            
            action = parsed.get("action", "")
            action_input = parsed.get("input", "")
            
            self.thought_tracker.add_thought("action", f"{action}({action_input})")
            
            observation = execute_tool(action, action_input)
            self.thought_tracker.add_thought("observation", observation)
            
            messages.append(AIMessage(content=response_text))
            messages.append(HumanMessage(content=f"Observation: {observation}"))
        
        # Max steps reached
        messages.append(HumanMessage(content="Please provide your Final Answer now."))
        
        try:
            final_response = self.llm.invoke(messages)
            return {
                "success": True,
                "output": final_response.content,
                "thoughts": self.thought_tracker.get_thoughts()
            }
        except Exception as e:
            return {
                "success": False,
                "output": f"Error: {str(e)}",
                "thoughts": self.thought_tracker.get_thoughts()
            }


# =============================================================================
# Factory Functions
# =============================================================================

def create_iss_agent(temperature: float = 0) -> tuple:
    """Create the ISS Viewing Planner agent."""
    agent = SimpleReActAgent(temperature=temperature, max_steps=6)
    return agent, agent.thought_tracker


def run_agent(query: str, agent: SimpleReActAgent, thought_tracker: AgentThoughtTracker) -> Dict[str, Any]:
    """Run the agent with a query."""
    return agent.run(query)


# =============================================================================
# Standalone Test
# =============================================================================

if __name__ == "__main__":
    print("=" * 60)
    print("ISS Viewing Planner Agent - Test Mode")
    print("=" * 60)
    
    # Check which backend
    groq_key = os.getenv("GROQ_API_KEY")
    if groq_key:
        print("\n☁️  Using Groq (cloud) backend")
    else:
        print("\n💻 Using Ollama (local) backend")
        import requests
        try:
            response = requests.get("http://localhost:11434/api/tags", timeout=5)
            models = response.json().get("models", [])
            print(f"✅ Ollama running. Models: {[m['name'] for m in models]}")
        except:
            print("❌ Ollama not running. Start with: ollama serve")
            exit(1)
    
    # Check N2YO API key
    if os.getenv("N2YO_API_KEY"):
        print("✅ N2YO API key is set")
    else:
        print("⚠️  N2YO_API_KEY not set - using demo mode")
    
    # Create and test agent
    print("\n🔧 Creating agent...")
    agent, tracker = create_iss_agent()
    print(f"✅ Agent ready! (Backend: {agent.backend})")
    
    test_query = "When can I see the ISS from London this week?"
    print(f"\n📝 Query: {test_query}")
    print("-" * 60)
    
    result = run_agent(test_query, agent, tracker)
    
    print("\n" + "=" * 60)
    if result["success"]:
        print(f"✅ Answer:\n{result['output']}")
    else:
        print(f"❌ Error:\n{result['output']}")
    
    print("\n📊 Thought Process:")
    for t in result["thoughts"]:
        prefix = "🔧" if t["type"] == "action" else "👁️"
        print(f"  {prefix} {t['content'][:100]}...")