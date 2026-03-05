"""
Fabric Data Agent Flask Web App

A chat-style web interface for interacting with a Microsoft Fabric Data Agent.
Authenticates via Azure AD interactive browser flow on startup, then serves
a conversational UI for natural-language data queries.
"""

import os
import uuid

from dotenv import load_dotenv
from flask import Flask, jsonify, render_template, request, session

load_dotenv()

app = Flask(__name__)
app.secret_key = os.getenv("FLASK_SECRET_KEY", os.urandom(32).hex())

# ---------------------------------------------------------------------------
# Fabric Data Agent client (initialised lazily on first request)
# ---------------------------------------------------------------------------
_agent_client = None


def _get_client():
    """Return a shared FabricDataAgentClient, creating it on first call."""
    global _agent_client
    if _agent_client is None:
        from fabric_data_agent_client import FabricDataAgentClient

        tenant_id = os.getenv("TENANT_ID", "")
        data_agent_url = os.getenv("DATA_AGENT_URL", "")

        if not tenant_id or not data_agent_url:
            raise RuntimeError(
                "TENANT_ID and DATA_AGENT_URL must be set as environment variables "
                "or in a .env file before using the agent."
            )

        _agent_client = FabricDataAgentClient(
            tenant_id=tenant_id, data_agent_url=data_agent_url
        )
    return _agent_client


# ---------------------------------------------------------------------------
# Routes
# ---------------------------------------------------------------------------


@app.route("/")
def index():
    """Serve the chat UI."""
    if "thread_name" not in session:
        session["thread_name"] = f"flask-session-{uuid.uuid4()}"
    return render_template("index.html")


@app.route("/api/ask", methods=["POST"])
def ask():
    """Forward a user question to the Fabric Data Agent and return the response."""
    body = request.get_json(silent=True) or {}
    question = (body.get("question") or "").strip()

    if not question:
        return jsonify({"error": "Question is required."}), 400

    thread_name = session.get("thread_name")

    try:
        client = _get_client()
        result = client.ask(question, thread_name=thread_name)
        return jsonify(result)
    except RuntimeError as exc:
        return jsonify({"error": str(exc)}), 500
    except Exception as exc:
        return jsonify({"error": f"Agent request failed: {exc}"}), 502


@app.route("/api/reset", methods=["POST"])
def reset():
    """Start a new conversation thread."""
    session["thread_name"] = f"flask-session-{uuid.uuid4()}"
    return jsonify({"ok": True, "thread_name": session["thread_name"]})


@app.route("/health")
def health():
    """Simple health-check endpoint."""
    return jsonify({"status": "ok"})


# ---------------------------------------------------------------------------
# Entry point
# ---------------------------------------------------------------------------
if __name__ == "__main__":
    port = int(os.getenv("PORT", 5000))
    debug = os.getenv("FLASK_DEBUG", "0") == "1"
    app.run(host="0.0.0.0", port=port, debug=debug)
