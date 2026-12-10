import json
import os
import sys
from typing import Any


def respond(message: dict[str, Any]) -> None:
    request_id = message.get("id")
    method = message.get("method")
    if request_id is None:
        return

    if method == "initialize":
        result = {
            "protocolVersion": "2024-11-05",
            "capabilities": {"tools": {}},
            "serverInfo": {"name": "szclient-test", "version": "1.0.0"},
        }
    elif method == "tools/list":
        result = {
            "tools": [
                {
                    "name": "echo",
                    "description": "Devuelve el texto recibido.",
                    "inputSchema": {
                        "type": "object",
                        "properties": {"text": {"type": "string"}},
                        "required": ["text"],
                    },
                },
                {
                    "name": "crash",
                    "description": "Termina el proceso sin responder.",
                    "inputSchema": {"type": "object", "properties": {}},
                },
            ]
        }
    elif method == "tools/call":
        params = message.get("params", {})
        if params.get("name") == "crash":
            os._exit(1)
        arguments = params.get("arguments", {})
        result = {
            "content": [{"type": "text", "text": arguments.get("text", "")}],
            "isError": False,
        }
    else:
        sys.stdout.write(
            json.dumps(
                {
                    "jsonrpc": "2.0",
                    "id": request_id,
                    "error": {"code": -32601, "message": "Method not found"},
                }
            )
            + "\n"
        )
        sys.stdout.flush()
        return

    sys.stdout.write(
        json.dumps({"jsonrpc": "2.0", "id": request_id, "result": result}) + "\n"
    )
    sys.stdout.flush()


def main() -> None:
    for line in sys.stdin:
        respond(json.loads(line))


if __name__ == "__main__":
    main()
