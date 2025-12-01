
# 🛸 ISS Viewing Planner Agent

> **Day 4 of 15-Day ML Challenge**
>
> An autonomous AI agent that finds the best times to see the International Space Station

![Python](https://img.shields.io/badge/Python-3.11+-blue.svg)
![LangChain](https://img.shields.io/badge/LangChain-0.3+-green.svg)
![Streamlit](https://img.shields.io/badge/Streamlit-1.28+-red.svg)

## 🎯 What This Does

Enter a location, and the agent autonomously:

1. **Fetches ISS passes** — Gets upcoming visible passes from N2YO API
2. **Checks weather** — Evaluates cloud cover for each pass using Open-Meteo
3. **Ranks opportunities** — Prioritizes by weather, time convenience, duration, elevation
4. **Recommends** — Sends you the best viewing opportunity with full details

## ✨ What Makes It Special

* **ReAct Agent Architecture** — Combines reasoning and acting in a transparent loop
* **Visible Thought Process** — Watch the agent think, decide, and learn
* **Multi-API Integration** — Combines satellite tracking + weather forecasting
* **Autonomous Planning** — Set intent once, agent handles complexity

## 🖥️ Demo

```
User: "Notify me when ISS is visible from Boston this week"

Agent thinks: I need to get ISS passes for Boston first...
Agent acts: get_iss_passes("Boston, MA")
Agent observes: Found 5 passes this week

Agent thinks: Let me check weather for the Tuesday evening pass...
Agent acts: check_weather("Boston|Tuesday 9pm")
Agent observes: 78% cloud cover - poor conditions

Agent thinks: Tuesday won't work. Checking Saturday...
Agent acts: check_weather("Boston|Saturday 8pm")
Agent observes: 12% cloud cover - excellent conditions!

Agent thinks: Saturday is the best option
Agent acts: send_notification(recommendation)

✨ Best Viewing: Saturday 8:23 PM
   Duration: 6 minutes | Elevation: 67°
   Weather: Clear skies expected
   Direction: Appears NW → Passes overhead → Sets SE
```

## 🚀 Quick Start

### Prerequisites

* Python 3.11 or 3.12
* [Ollama](https://ollama.ai/) installed and running
* N2YO API key (free at [n2yo.com](https://www.n2yo.com/login/register/))

### Installation

```bash
# Clone or create project directory
mkdir iss-viewing-agent
cd iss-viewing-agent

# Create virtual environment
python -m venv venv
source venv/bin/activate  # Windows: venv\Scripts\activate

# Install dependencies
pip install -r requirements.txt

# Pull the LLM model
ollama pull llama3.1:8b
```

### Configuration

```bash
# Copy the example environment file
cp .env.example .env

# Edit .env and add your N2YO API key
# Get free key at: https://www.n2yo.com/login/register/
```

Your `.env` file should contain:

```
N2YO_API_KEY=your-api-key-here
```

### Run the App

```bash
# Start Ollama (if not running)
ollama serve

# In another terminal, run Streamlit
streamlit run app.py
```

Open http://localhost:8501 in your browser.

## 📁 Project Structure

```
iss-viewing-agent/
├── tools.py          # Tool definitions (ISS, Weather, Notification)
├── agent.py          # Simple ReAct agent with Ollama
├── app.py            # Streamlit web interface
├── requirements.txt  # Python dependencies
├── .env.example      # Example environment variables
├── .env              # Your API keys (create from .env.example)
└── README.md         # This file
```

## 🛠️ Architecture

### ReAct Agent Pattern

The agent follows the **Reason + Act** pattern:

```
┌─────────────┐
│   THOUGHT   │  "I need to get ISS passes first..."
└──────┬──────┘
       │
       ▼
┌─────────────┐
│   ACTION    │  get_iss_passes("Boston")
└──────┬──────┘
       │
       ▼
┌─────────────┐
│ OBSERVATION │  "Found 5 passes..."
└──────┬──────┘
       │
       ▼
   [REPEAT until task complete]
       │
       ▼
┌─────────────┐
│FINAL ANSWER │  Best viewing recommendation
└─────────────┘
```

### Tools

| Tool                  | Purpose                  | API        |
| --------------------- | ------------------------ | ---------- |
| `get_iss_passes`    | Fetch visible ISS passes | N2YO       |
| `check_weather`     | Get weather conditions   | Open-Meteo |
| `send_notification` | Deliver recommendation   | Internal   |

## 🔧 Customization

### Use Different LLM

Edit `agent.py`:

```python
agent_executor, thought_handler = create_iss_agent(
    model_name="llama3.2:3b",  # Smaller, faster
    # model_name="llama3.1:70b",  # Larger, smarter
)
```

### Add Email Notifications

Modify `send_notification` in `tools.py`:

```python
import smtplib
from email.mime.text import MIMEText

def send_notification(message: str) -> str:
    # Add email sending logic
    msg = MIMEText(message)
    msg['Subject'] = '🛸 ISS Viewing Alert'
    # ... send email
```

### Adjust Agent Behavior

Modify the `REACT_PROMPT` in `agent.py` to change agent priorities:

```python
# Example: Prioritize early morning passes
REACT_PROMPT = """
...
IMPORTANT: Prioritize early morning passes (4-6 AM) as they 
often have clearer skies and less light pollution.
...
"""
```

## 📊 API Reference

### N2YO Visual Passes

```
GET https://api.n2yo.com/rest/v1/satellite/visualpasses/{id}/{lat}/{lng}/{alt}/{days}/{minvis}

Response:
{
  "passes": [
    {
      "startUTC": 1699574400,
      "duration": 360,
      "maxEl": 67,
      "startAz": 315,
      "endAz": 135,
      "mag": -3.2
    }
  ]
}
```

### Open-Meteo Weather

```
GET https://api.open-meteo.com/v1/forecast?latitude={lat}&longitude={lng}&hourly=cloud_cover

Response:
{
  "hourly": {
    "time": ["2024-11-12T00:00", ...],
    "cloud_cover": [15, 20, ...]
  }
}
```

## 🐛 Troubleshooting

### "No LLM Backend"

You need either Ollama (local) or Groq (cloud):

**Option 1 - Ollama (Local):**

```bash
ollama serve
ollama pull llama3.1:8b
```

**Option 2 - Groq (Cloud):**

1. Get free API key at [console.groq.com](https://console.groq.com/)
2. Add to `.env`: `GROQ_API_KEY=your-key-here`

### "N2YO API error"

1. Check your API key is valid at n2yo.com
2. Ensure you haven't exceeded rate limits (300 req/hour)
3. Try a different location

### "Agent timeout"

The agent has max 6 iterations. For complex queries, try:

* Simpler queries
* More specific locations

## 🚀 Deployment

### Option 1: Streamlit Cloud (Recommended)

1. Push code to GitHub
2. Go to [share.streamlit.io](https://share.streamlit.io/)
3. Connect your repo
4. Add secrets in Streamlit dashboard:
   ```
   N2YO_API_KEY = "your-n2yo-key"GROQ_API_KEY = "your-groq-key"
   ```

### Option 2: Hugging Face Spaces

1. Create new Space (Streamlit SDK)
2. Upload all files
3. Add secrets in Space settings:
   * `N2YO_API_KEY`
   * `GROQ_API_KEY`

### Option 3: Docker

```bash
# Build and run
docker build -t iss-planner .
docker run -p 8501:8501 --env-file .env iss-planner

# Or with docker-compose
docker-compose up
```

### Option 4: Local with Ollama

```bash
# Terminal 1: Start Ollama
ollama serve

# Terminal 2: Run app
streamlit run app.py
```

## 📚 Learning Resources

* [ReAct Paper](https://arxiv.org/abs/2210.03629) — Original research
* [LangChain Agents](https://python.langchain.com/docs/modules/agents/) — Framework docs
* [NASA Spot The Station](https://spotthestation.nasa.gov/) — Official ISS tracking

## 🤝 Contributing

This is a learning project, but suggestions welcome! Key areas:

* Additional notification channels (Telegram, SMS)
* Historical pass accuracy tracking
* Multi-satellite support (Starlink, Tiangong)

## 📄 License

MIT License — Use freely for learning and projects.

---

**Day 4 of 15** | Built with LangChain + Ollama + Streamlit
