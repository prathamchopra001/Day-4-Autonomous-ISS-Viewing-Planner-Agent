"""
ISS Viewing Planner - Streamlit Interface
==========================================
A beautiful web interface for the autonomous ISS viewing planner agent.
"""

import streamlit as st
from datetime import datetime
import os

# Load environment variables from .env file
from dotenv import load_dotenv
load_dotenv()

# Page configuration - MUST be first Streamlit command
st.set_page_config(
    page_title="ISS Viewing Planner",
    page_icon="🛸",
    layout="centered",
    initial_sidebar_state="collapsed"
)


# =============================================================================
# Custom CSS
# =============================================================================

st.markdown("""
<style>
    /* Dark space theme */
    .stApp {
        background: linear-gradient(180deg, #0a0a1a 0%, #1a1a3e 50%, #0a0a1a 100%);
    }
    
    /* Hide sidebar */
    [data-testid="stSidebar"] {
        display: none;
    }
    
    /* Header styling */
    .main-header {
        text-align: center;
        padding: 2rem 0;
        background: linear-gradient(90deg, #1a1a3e 0%, #2d2d6d 50%, #1a1a3e 100%);
        border-radius: 15px;
        margin-bottom: 2rem;
        border: 1px solid #4a4a8a;
    }
    
    .main-header h1 {
        color: #ffffff;
        font-size: 2.5rem;
        margin-bottom: 0.5rem;
    }
    
    .main-header p {
        color: #a0a0d0;
        font-size: 1.1rem;
    }
    
    /* Status indicator */
    .status-bar {
        display: flex;
        justify-content: center;
        gap: 2rem;
        padding: 0.5rem;
        margin-bottom: 1rem;
    }
    
    .status-item {
        display: flex;
        align-items: center;
        gap: 0.5rem;
        color: #a0a0d0;
        font-size: 0.9rem;
    }
    
    .status-dot {
        width: 10px;
        height: 10px;
        border-radius: 50%;
    }
    
    .status-ok { background-color: #00ff88; }
    .status-error { background-color: #ff4444; }
    
    /* Input card */
    .input-card {
        background: rgba(30, 30, 60, 0.8);
        padding: 2rem;
        border-radius: 15px;
        border: 1px solid #4a4a8a;
        margin-bottom: 2rem;
    }
    
    /* Result card */
    .result-card {
        background: linear-gradient(135deg, #1a3a1a 0%, #2a4a2a 100%);
        padding: 1.5rem;
        border-radius: 15px;
        border: 1px solid #4a8a4a;
        color: #ffffff;
        margin-top: 1rem;
    }
    
    /* Thought bubbles */
    .thought-bubble {
        background: rgba(40, 40, 80, 0.6);
        padding: 0.8rem 1rem;
        border-radius: 10px;
        margin: 0.5rem 0;
        border-left: 3px solid #6a6aaa;
        font-size: 0.9rem;
    }
    
    .thought-type {
        font-weight: bold;
        margin-right: 0.5rem;
    }
    
    .thought-action { color: #ffaa00; }
    .thought-observation { color: #00aaff; }
    .thought-thought { color: #aa88ff; }
    
    /* Footer styling */
    .footer-section {
        background: rgba(20, 20, 40, 0.6);
        padding: 1rem;
        border-radius: 10px;
        margin-top: 1rem;
    }
    
    .footer-section h4 {
        color: #a0a0d0;
        margin-bottom: 0.5rem;
    }
    
    .footer-section p, .footer-section li {
        color: #8080a0;
        font-size: 0.85rem;
    }
</style>
""", unsafe_allow_html=True)


# =============================================================================
# Session State
# =============================================================================

if "agent_executor" not in st.session_state:
    st.session_state.agent_executor = None
if "thought_handler" not in st.session_state:
    st.session_state.thought_handler = None
if "agent_created" not in st.session_state:
    st.session_state.agent_created = False
if "result" not in st.session_state:
    st.session_state.result = None
if "is_running" not in st.session_state:
    st.session_state.is_running = False


# =============================================================================
# Helper Functions
# =============================================================================

def check_backend():
    """Check which LLM backend is available."""
    import requests
    
    groq_key = os.getenv("GROQ_API_KEY")
    
    if groq_key:
        return "groq", True, "Groq Cloud"
    
    # Check Ollama
    try:
        response = requests.get("http://localhost:11434/api/tags", timeout=5)
        if response.status_code == 200:
            return "ollama", True, "Ollama Local"
    except:
        pass
    
    return None, False, "No LLM Available"


def initialize_agent():
    """Initialize the ReAct agent."""
    try:
        from agent import create_iss_agent
        agent, thought_tracker = create_iss_agent()
        st.session_state.agent_executor = agent
        st.session_state.thought_handler = thought_tracker
        st.session_state.agent_created = True
        return True
    except Exception as e:
        st.error(f"Failed to create agent: {str(e)}")
        import traceback
        st.error(traceback.format_exc())
        return False


def run_agent_query(query: str):
    """Run the agent with a query."""
    from agent import run_agent
    return run_agent(
        query,
        st.session_state.agent_executor,
        st.session_state.thought_handler
    )


def display_thought(thought: dict):
    """Display a single agent thought."""
    thought_type = thought.get("type", "unknown")
    content = thought.get("content", "")
    
    if thought_type == "thought":
        emoji = "💭"
        color_class = "thought-thought"
        label = "Thinking"
    elif thought_type == "action":
        emoji = "🔧"
        color_class = "thought-action"
        label = "Action"
    elif thought_type == "observation":
        emoji = "👁️"
        color_class = "thought-observation"
        label = "Observed"
        if len(content) > 200:
            content = content[:200] + "..."
    else:
        emoji = "❓"
        color_class = ""
        label = "Unknown"
        content = str(thought)
    
    st.markdown(f"""
    <div class="thought-bubble">
        <span class="thought-type {color_class}">{emoji} {label}:</span>
        {content}
    </div>
    """, unsafe_allow_html=True)


# =============================================================================
# Main Content
# =============================================================================

# Check status
backend_type, backend_ready, backend_name = check_backend()
api_key_set = bool(os.getenv("N2YO_API_KEY"))

# Header
st.markdown("""
<div class="main-header">
    <h1>🛸 ISS Viewing Planner</h1>
    <p>Autonomous AI agent that finds the best times to see the International Space Station</p>
</div>
""", unsafe_allow_html=True)

# Status bar
backend_status = "status-ok" if backend_ready else "status-error"
api_status = "status-ok" if api_key_set else "status-error"

st.markdown(f"""
<div class="status-bar">
    <div class="status-item">
        <div class="status-dot {backend_status}"></div>
        {backend_name if backend_ready else 'No LLM Backend'}
    </div>
    <div class="status-item">
        <div class="status-dot {api_status}"></div>
        N2YO API {'Ready' if api_key_set else 'Not Set'}
    </div>
</div>
""", unsafe_allow_html=True)

# Show error if no backend available
if not backend_ready:
    st.error("""
    ❌ **No LLM backend available!** 
    
    **Option 1 - Local (Ollama):**
    ```bash
    ollama serve
    ollama pull llama3.1:8b
    ```
    
    **Option 2 - Cloud (Groq):**
    Add `GROQ_API_KEY=your-key` to your `.env` file.
    Get a free key at [console.groq.com](https://console.groq.com)
    """)
    st.stop()

# Show warning if no API key
if not api_key_set:
    st.warning("""
    ⚠️ **N2YO API key not found in .env file**
    
    Create a `.env` file with: `N2YO_API_KEY=your-key-here`
    
    Get a free key at [n2yo.com](https://www.n2yo.com/login/register/)
    """)

# Initialize agent if needed
if backend_ready and not st.session_state.agent_created:
    with st.spinner(f"🤖 Initializing agent ({backend_name})..."):
        if initialize_agent():
            st.success(f"✅ Agent ready! Using {backend_name}")
        else:
            st.error("Failed to initialize agent")
            st.stop()

# Main input section
st.markdown('<div class="input-card">', unsafe_allow_html=True)

location = st.text_input(
    "📍 Enter your location",
    placeholder="e.g., Boston, London, Tokyo, New York",
    help="Enter a city name to find ISS viewing times"
)

time_pref = st.radio(
    "⏰ Preferred viewing time",
    ["Evening (6 PM - 11 PM)", "Morning (4 AM - 7 AM)", "Any time"],
    horizontal=True
)

st.markdown('</div>', unsafe_allow_html=True)

# Run button
if st.button("🔍 Find Best ISS Viewing Time", type="primary", use_container_width=True):
    if location:
        st.session_state.is_running = True
        st.session_state.result = None
        
        # Build query
        time_context = {
            "Evening (6 PM - 11 PM)": "I prefer evening viewing times between 6 PM and 11 PM.",
            "Morning (4 AM - 7 AM)": "I prefer early morning viewing times between 4 AM and 7 AM.",
            "Any time": ""
        }
        
        query = f"When can I see the ISS from {location} this week? {time_context[time_pref]}"
        
        # Show thinking status
        with st.status("🤖 Agent is analyzing...", expanded=True) as status:
            st.write("🛰️ Fetching ISS pass times...")
            st.write("🌤️ Checking weather conditions...")
            st.write("📊 Ranking viewing opportunities...")
            
            # Run the agent
            agent_result = run_agent_query(query)
            st.session_state.result = agent_result
            st.session_state.is_running = False
            
            status.update(label="✅ Analysis complete!", state="complete")
        
        # Display result
        if agent_result.get("success", False):
            # Show recommendation FIRST
            st.markdown("### ✨ Recommendation")
            output_text = agent_result.get('output', 'No output available')
            st.markdown(f"""
            <div class="result-card">
                {output_text.replace(chr(10), '<br>')}
            </div>
            """, unsafe_allow_html=True)
            
            # Show reasoning process below
            st.markdown("### 🧠 Agent Reasoning Process")
            
            with st.expander("View Agent's Thought Process", expanded=False):
                for thought in agent_result.get("thoughts", []):
                    display_thought(thought)
        else:
            st.error(f"❌ Agent Error: {agent_result.get('output', 'Unknown error')}")
    else:
        st.error("Please enter a location first.")


# =============================================================================
# Footer
# =============================================================================

st.markdown("---")

col1, col2, col3 = st.columns(3)

with col1:
    st.markdown('<div class="footer-section">', unsafe_allow_html=True)
    st.markdown("#### 💡 Tips for Best Viewing")
    st.markdown("""
    - Higher elevation = easier to spot
    - Look for passes 40°+ above horizon
    - ISS appears as a bright moving star
    - No twinkling (unlike stars)
    """)
    st.markdown('</div>', unsafe_allow_html=True)

with col2:
    st.markdown('<div class="footer-section">', unsafe_allow_html=True)
    st.markdown("#### 🛰️ About the ISS")
    st.markdown("""
    - Orbits at ~400 km altitude
    - Travels at 28,000 km/h
    - Completes orbit every 90 min
    - 3rd brightest object in sky
    """)
    st.markdown('</div>', unsafe_allow_html=True)

with col3:
    st.markdown('<div class="footer-section">', unsafe_allow_html=True)
    st.markdown("#### 🔗 Resources")
    st.markdown("""
    - [NASA Spot The Station](https://spotthestation.nasa.gov/)
    - [N2YO Satellite Tracker](https://n2yo.com/)
    - [Heavens Above](https://heavens-above.com/)
    """)
    st.markdown('</div>', unsafe_allow_html=True)

st.markdown("---")
st.markdown(
    "<p style='text-align: center; color: #666;'>"
    "Built with 🤖 LangChain + Ollama | Day 4 of 15-Day ML Challenge"
    "</p>",
    unsafe_allow_html=True
)