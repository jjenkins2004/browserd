"""MCP over HTTP, only the slice Claude Code uses: one JSON-RPC message per POST, answered as plain JSON, or as an event
stream when it must also say the tool list changed. README.md, "Agent Gotchas & Invariants", says why."""

import json
import secrets
import time
import traceback

from . import web

PATH = "/mcp"
SESSION = "Mcp-Session-Id"
LIST_CHANGED = {"jsonrpc": "2.0", "method": "notifications/tools/list_changed"}
SUPPORTED_VERSIONS = ("2025-06-18", "2025-03-26")
FALLBACK_VERSION = "2025-06-18"


class ToolError(Exception):
    pass


def log(line):
    print("%s %s" % (time.strftime("%H:%M:%S"), line), flush=True)


def said(text):
    return [{"type": "text", "text": text}]


def _failed(text):
    return {"content": said(text), "isError": True}


def _refused(why, given):
    return "refused: %s; given %s" % (why, json.dumps(given, ensure_ascii=False))


def error(message_id, code, text):
    return {"jsonrpc": "2.0", "id": message_id, "error": {"code": code, "message": text}}


class Server(web.Server):
    def __init__(self, host, port, tools, name, version="1"):
        self.tools = {tool["name"]: tool for tool in tools}
        self.info = {"name": name, "version": version}  # browserd start tells this server from another program by name
        self.sessions = set()
        super().__init__(host, port, Handler)

    def dropped(self, how):
        log("a client dropped its connection (%s)" % how)

    def dispatch(self, message):
        asked, method, params = message["id"], message["method"], message.get("params") or {}
        if not isinstance(params, dict):
            if method == "tools/call":
                log("tools/call " + _refused("params are not an object", params))
            return error(asked, -32602, "params must be an object")
        if method == "initialize":
            version = params.get("protocolVersion")
            result = {"protocolVersion": version if version in SUPPORTED_VERSIONS else FALLBACK_VERSION,
                      "capabilities": {"tools": {"listChanged": True}}, "serverInfo": self.info}
        elif method == "ping":
            result = {}
        elif method == "tools/list":
            result = {"tools": [{key: tool[key] for key in ("name", "description", "inputSchema")}
                                for tool in self.tools.values()]}
        elif method == "tools/call":
            name, arguments = params.get("name"), params.get("arguments")
            tool = self.tools.get(name) if isinstance(name, str) else None
            if tool is None:
                log("%r %s" % (name, _refused("no such tool", arguments)))
                return error(asked, -32602, "unknown tool %r" % name)
            if arguments and not isinstance(arguments, dict):
                log("%s %s" % (name, _refused("arguments are not an object", arguments)))
                return error(asked, -32602, "arguments must be an object")
            result = self.call(tool, arguments or {})
        else:
            return error(asked, -32601, "method %r is not supported" % method)
        return {"jsonrpc": "2.0", "id": asked, "result": result}

    def call(self, tool, arguments):
        began, refused = time.monotonic(), ""
        try:
            returned = tool["run"](arguments)
            if isinstance(returned, str):
                returned = said(returned)
            # A dict is a whole result, for a tool that returns images or sets isError itself.
            result = returned if isinstance(returned, dict) else {"content": returned}
        except ToolError as exc:
            # A call refused before its session's log records it, as with no open session, is written nowhere else, so
            # its line also holds what it was given.
            refused = "; " + _refused(exc, arguments)
            result = _failed(str(exc))
        except Exception:
            # A bug in a tool must not take the server down; the agent sees it and the log keeps the trace.
            log(traceback.format_exc().rstrip())
            result = _failed("internal error in %s: %s" % (tool["name"], traceback.format_exc(limit=1).strip()))
        ended = "failed" if result.get("isError") else "ok"
        # One line, since calls run at once.
        log("%s %s %.1fs%s" % (tool["name"], ended, time.monotonic() - began, refused))
        return result


class Handler(web.Handler):
    max_body = 5 << 20

    def refusal(self):
        if self.path != PATH:
            return 404, "the MCP endpoint is %s" % PATH
        if self.headers.get("Origin") is not None or self.headers.get("Host") not in self.server.hosts:
            return 403, "requests from web pages are refused"
        return None

    def error(self, text, code=-32600):
        return error(None, code, text)

    def do_GET(self):
        self.write(405)

    do_DELETE = do_GET

    def act(self, body):
        if not isinstance(body, dict) or body.get("jsonrpc") != "2.0":
            return self.send(400, self.error("one JSON-RPC 2.0 message per request"))
        if "method" not in body or "id" not in body:
            return self.write(202)  # a notification, or a client's answer to a request, though this server sends none
        session, headers = self.headers.get(SESSION), {}
        if body["method"] == "initialize":
            session = secrets.token_hex(16)
            headers = {SESSION: session}
            self.server.sessions.add(session)
        known = session is None or session in self.server.sessions
        answer = self.server.dispatch(body)
        if known:
            return self.send(200, answer, headers)
        # A session from before a restart lists tools this process may not have: tell it, and it lists them again.
        data = "".join("event: message\ndata: %s\n\n" % json.dumps(message) for message in (LIST_CHANGED, answer))
        self.write(200, data.encode(), {"Content-Type": "text/event-stream"})
        self.server.sessions.add(session)  # only once sent, so a client that dropped the answer is told again
