# Fabric Data Agent – Flask Web App

A chat-style web interface for interacting with a **Microsoft Fabric Data Agent**. Ask natural-language questions about your data and get answers powered by the Fabric AI agent, all through a clean conversational UI.

## Prerequisites

- Python 3.10+
- A published [Fabric Data Agent](https://learn.microsoft.com/en-us/fabric/data-science/consume-data-agent-python) with its URL
- An Azure AD tenant ID with access to the agent
- Fabric capacity (F2+) or Power BI Premium (P1+)

## Quick Start

```bash
# 1. Clone & enter the repo
git clone https://github.com/tedescomicchidev/FabricAgentClaude.git
cd FabricAgentClaude

# 2. Create a virtual environment
python -m venv .venv
source .venv/bin/activate   # Windows: .venv\Scripts\activate

# 3. Install dependencies
pip install -r requirements.txt

# 4. Configure your environment
cp .env.example .env
# Edit .env and set TENANT_ID and DATA_AGENT_URL

# 5. Run the app
python app.py
```

Open **http://localhost:5000** in your browser. On first request the app will open a browser window for Azure AD sign-in.

## Project Structure

```
├── app.py                        # Flask application
├── fabric_data_agent_client.py   # Fabric Data Agent SDK client
├── templates/
│   └── index.html                # Chat UI template
├── static/
│   ├── style.css                 # Styles
│   └── app.js                    # Front-end logic
├── requirements.txt              # Python dependencies
├── .env.example                  # Environment variable template
└── .gitignore
```

## Configuration

| Variable | Description |
|---|---|
| `TENANT_ID` | Your Azure AD tenant ID |
| `DATA_AGENT_URL` | Published URL of your Fabric Data Agent |
| `FLASK_SECRET_KEY` | (Optional) Flask session secret |
| `FLASK_DEBUG` | (Optional) Set to `1` for debug mode |
| `PORT` | (Optional) Server port, default `5000` |

## API Endpoints

| Method | Path | Description |
|---|---|---|
| `GET` | `/` | Serve the chat UI |
| `POST` | `/api/ask` | Send a question (`{"question": "..."}`) |
| `POST` | `/api/reset` | Start a new conversation thread |
| `GET` | `/health` | Health check |

## How It Works

1. On the first `/api/ask` request the server initializes a `FabricDataAgentClient` and triggers interactive Azure AD browser authentication.
2. The client acquires a bearer token and communicates with the Fabric Data Agent via the OpenAI Assistants API.
3. Conversation threads are maintained per browser session so follow-up questions retain context.
4. Tokens are automatically refreshed before expiry.
