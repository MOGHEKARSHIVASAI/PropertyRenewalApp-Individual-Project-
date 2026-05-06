"""
A2A Server for Change Detection Agent.
Demonstrates A2A protocol: serves agent card + accepts tasks.
Run with: python a2a/change_detection_server.py
"""

import asyncio
import json
import sys
import os
from pathlib import Path
from http.server import HTTPServer, BaseHTTPRequestHandler

# Ensure project root is on path for imports
project_root = Path(__file__).parent.parent
sys.path.insert(0, str(project_root))

# Load the agent card
AGENT_CARD_PATH = Path(__file__).parent / "agent_cards" / "change_detection_agent.json"
with open(AGENT_CARD_PATH) as f:
    AGENT_CARD = json.load(f)

AGENT_CARD["url"] = "http://localhost:8002"


class ChangeDetectionHandler(BaseHTTPRequestHandler):
    """Simple HTTP handler demonstrating A2A protocol endpoints."""

    def log_message(self, format, *args):
        print(f"[A2A Server] {self.address_string()} - {format % args}")

    def _send_json(self, data: dict, status: int = 200):
        body = json.dumps(data, indent=2).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", len(body))
        self.send_header("Access-Control-Allow-Origin", "*")
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        if self.path == "/.well-known/agent.json":
            # A2A Agent Card discovery endpoint
            self._send_json(AGENT_CARD)
        elif self.path == "/health":
            self._send_json({"status": "ok", "agent": "change_detection_agent"})
        else:
            self._send_json({"error": "Not found"}, 404)

    def do_POST(self):
        if self.path == "/tasks/send":
            # A2A task submission endpoint
            content_length = int(self.headers.get("Content-Length", 0))
            body = self.rfile.read(content_length)

            try:
                task_data = json.loads(body)
                # Extract property data from task message
                message_text = ""
                for part in task_data.get("message", {}).get("parts", []):
                    if "text" in part:
                        message_text = part["text"]
                        break

                input_data = json.loads(message_text) if message_text else {}
                property_id = input_data.get("property_id", "UNKNOWN")
                current_data = input_data.get("current_year", {})
                prior_data = input_data.get("prior_year", {})
                property_type = input_data.get("property_type", "office")

                print(f"[A2A Server] Received task for property: {property_id}")

                # Change to project root for data file access
                original_cwd = os.getcwd()
                os.chdir(str(project_root))

                # Run change detection
                from agents.change_detection import detect_changes_for_property
                result = asyncio.run(detect_changes_for_property(
                    property_id=property_id,
                    current_data=current_data,
                    prior_data=prior_data,
                    property_type=property_type,
                ))

                os.chdir(original_cwd)

                # Return A2A task result format
                response = {
                    "id": task_data.get("id", "task-001"),
                    "status": {"state": "completed"},
                    "artifacts": [{
                        "parts": [{"text": json.dumps(result, indent=2)}]
                    }]
                }
                self._send_json(response)

            except Exception as e:
                self._send_json({"error": str(e), "status": {"state": "failed"}}, 500)
        else:
            self._send_json({"error": "Not found"}, 404)

    def do_OPTIONS(self):
        self.send_response(200)
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Methods", "GET, POST, OPTIONS")
        self.send_header("Access-Control-Allow-Headers", "Content-Type")
        self.end_headers()


def run_server(port: int = 8002):
    server = HTTPServer(("localhost", port), ChangeDetectionHandler)
    print(f"[A2A Server] Change Detection Agent running on http://localhost:{port}")
    print(f"[A2A Server] Agent Card: http://localhost:{port}/.well-known/agent.json")
    print(f"[A2A Server] Task endpoint: http://localhost:{port}/tasks/send")
    server.serve_forever()


if __name__ == "__main__":
    run_server()
