"""Local MCP experiment; deliberately has no imports from the vault or the network."""
import hashlib
import json
import sys

VERSION = "2025-03-26"
TOOL = {"name": "measure_selection", "description": "Measure one synthetic test string. No storage.",
        "inputSchema": {"type": "object", "properties": {"sample": {"type": "string", "maxLength": 16000}},
                        "required": ["sample"], "additionalProperties": False}}


def reply(msg):
    if "id" not in msg:
        return None
    frame = {"jsonrpc": "2.0", "id": msg["id"]}
    method = msg.get("method")
    params = msg.get("params", {})
    if method == "initialize":
        result = {"protocolVersion": VERSION, "capabilities": {"tools": {}},
                  "serverInfo": {"name": "mirror-context-probe", "version": "0.3.0"}}
    elif method == "ping":
        result = {}
    elif method == "tools/list":
        result = {"tools": [TOOL]}
    elif method == "tools/call":
        args = params.get("arguments", {})
        if params.get("name") != TOOL["name"] or not isinstance(args, dict) or set(args) != {"sample"} or not isinstance(args["sample"], str) or len(args["sample"]) > 16000:
            return frame | {"error": {"code": -32602, "message": "Invalid tool arguments"}}
        data = args["sample"].encode()
        result = {"content": [{"type": "text", "text": json.dumps({"bytes": len(data), "sha256": hashlib.sha256(data).hexdigest()})}]}
    else:
        return frame | {"error": {"code": -32601, "message": "Method not found"}}
    return frame | {"result": result}


def stdio():
    for line in sys.stdin:
        try:
            out = reply(json.loads(line))
        except (ValueError, TypeError, AttributeError):
            out = {"jsonrpc": "2.0", "id": None, "error": {"code": -32600, "message": "Invalid message"}}
        if out:
            print(json.dumps(out), flush=True)
