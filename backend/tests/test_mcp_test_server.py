import json
from pathlib import Path
import subprocess
import sys


SERVER_PATH = Path(__file__).parent / "fixtures" / "mcp_test_server.py"


def test_stdio_mcp_server_lists_and_answers_tool_queries() -> None:
    requests = [
        {"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {}},
        {"jsonrpc": "2.0", "method": "notifications/initialized"},
        {"jsonrpc": "2.0", "id": 2, "method": "tools/list"},
        {
            "jsonrpc": "2.0",
            "id": 3,
            "method": "tools/call",
            "params": {"name": "echo", "arguments": {"text": "SzClient MCP test"}},
        },
    ]
    completed = subprocess.run(
        [sys.executable, str(SERVER_PATH)],
        input="".join(json.dumps(request) + "\n" for request in requests),
        capture_output=True,
        check=True,
        text=True,
        timeout=5,
    )
    responses = [json.loads(line) for line in completed.stdout.splitlines()]

    assert responses[0]["result"]["serverInfo"]["name"] == "szclient-test"
    assert responses[1]["result"]["tools"][0]["name"] == "echo"
    assert responses[2]["result"]["content"] == [
        {"type": "text", "text": "SzClient MCP test"}
    ]
