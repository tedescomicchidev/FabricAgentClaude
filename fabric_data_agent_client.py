"""
Fabric Data Agent Client - Adapted for Flask web app usage.

Based on the official Microsoft Fabric Data Agent External Client SDK:
https://github.com/microsoft/fabric_data_agent_client

Handles Azure AD authentication, token management, and conversation
threading with the Fabric Data Agent via the OpenAI Assistants API.
"""

import json
import re
import time
import uuid
import warnings
from typing import Optional

import requests
from azure.identity import InteractiveBrowserCredential
from openai import OpenAI

warnings.filterwarnings(
    "ignore",
    category=DeprecationWarning,
    message=r".*Assistants API is deprecated.*",
)


class FabricDataAgentClient:
    """Client for calling Microsoft Fabric Data Agents from external applications."""

    def __init__(self, tenant_id: str, data_agent_url: str):
        self.tenant_id = tenant_id
        self.data_agent_url = data_agent_url
        self.credential = None
        self.token = None

        if not tenant_id:
            raise ValueError("tenant_id is required")
        if not data_agent_url:
            raise ValueError("data_agent_url is required")

        self._authenticate()

    def _authenticate(self):
        self.credential = InteractiveBrowserCredential(tenant_id=self.tenant_id)
        self._refresh_token()

    def _refresh_token(self):
        if self.credential is None:
            raise ValueError("No credential available")
        self.token = self.credential.get_token(
            "https://api.fabric.microsoft.com/.default"
        )

    def _get_openai_client(self) -> OpenAI:
        if self.token and self.token.expires_on <= (time.time() + 300):
            self._refresh_token()
        if not self.token:
            raise ValueError("No valid authentication token available")

        return OpenAI(
            api_key="",
            base_url=self.data_agent_url,
            default_query={"api-version": "2024-05-01-preview"},
            default_headers={
                "Authorization": f"Bearer {self.token.token}",
                "Accept": "application/json",
                "Content-Type": "application/json",
                "ActivityId": str(uuid.uuid4()),
            },
        )

    def _get_existing_or_create_new_thread(
        self, data_agent_url: str, thread_name: Optional[str] = None
    ) -> dict:
        if thread_name is None:
            thread_name = f"external-client-thread-{uuid.uuid4()}"

        if "aiskills" in data_agent_url:
            base_url = (
                data_agent_url.replace("aiskills", "dataagents")
                .removesuffix("/openai")
                .replace("/aiassistant", "/__private/aiassistant")
            )
        else:
            base_url = data_agent_url.removesuffix("/openai").replace(
                "/aiassistant", "/__private/aiassistant"
            )

        get_thread_url = f'{base_url}/threads/fabric?tag="{thread_name}"'
        headers = {
            "Authorization": f"Bearer {self.token.token}",
            "Accept": "application/json",
            "Content-Type": "application/json",
            "ActivityId": str(uuid.uuid4()),
        }

        response = requests.get(get_thread_url, headers=headers)
        response.raise_for_status()
        thread = response.json()
        thread["name"] = thread_name
        return thread

    def ask(
        self,
        question: str,
        timeout: int = 120,
        thread_name: Optional[str] = None,
    ) -> dict:
        """Ask a question and return a structured result dict."""
        if not question.strip():
            raise ValueError("Question cannot be empty")

        client = self._get_openai_client()
        assistant = client.beta.assistants.create(model="not used")
        thread = self._get_existing_or_create_new_thread(
            data_agent_url=self.data_agent_url, thread_name=thread_name
        )

        client.beta.threads.messages.create(
            thread_id=thread["id"], role="user", content=question
        )

        run = client.beta.threads.runs.create(
            thread_id=thread["id"], assistant_id=assistant.id
        )

        start_time = time.time()
        while run.status in ("queued", "in_progress"):
            if time.time() - start_time > timeout:
                break
            time.sleep(2)
            run = client.beta.threads.runs.retrieve(
                thread_id=thread["id"], run_id=run.id
            )

        messages = client.beta.threads.messages.list(
            thread_id=thread["id"], order="asc"
        )

        # Extract steps for metadata
        steps_data = []
        try:
            steps = client.beta.threads.runs.steps.list(
                thread_id=thread["id"], run_id=run.id
            )
            for step in steps.data:
                step_info = {
                    "id": step.id,
                    "type": getattr(step, "type", "unknown"),
                    "status": getattr(step, "status", "unknown"),
                }
                if (
                    hasattr(step, "step_details")
                    and step.step_details
                    and hasattr(step.step_details, "tool_calls")
                    and step.step_details.tool_calls
                ):
                    tc = step.step_details.tool_calls[0]
                    if hasattr(tc, "function"):
                        step_info["tool"] = getattr(tc.function, "name", "N/A")
                steps_data.append(step_info)
        except Exception:
            pass

        # Extract assistant response text
        answer_text = ""
        for msg in messages.data:
            if msg.role == "assistant":
                try:
                    content = msg.content[0]
                    if hasattr(content, "text") and hasattr(content.text, "value"):
                        answer_text = content.text.value
                    else:
                        answer_text = str(content)
                except (IndexError, AttributeError):
                    answer_text = str(msg.content)

        # Cleanup thread (best-effort)
        try:
            client.beta.threads.delete(thread_id=thread["id"])
        except Exception:
            pass

        return {
            "answer": answer_text or "No response received from the data agent.",
            "status": run.status,
            "steps": steps_data,
            "thread_name": thread["name"],
        }
