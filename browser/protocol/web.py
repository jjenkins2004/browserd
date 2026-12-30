"""What browserd's two web servers share, mcp.py's and the browserd page's: a port held alone, the checks a request's
body must pass, and the writing of an answer. Who may ask is each server's own to say, in Handler.refusal."""

import json
import sys
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Any

from .. import system


class Server(ThreadingHTTPServer):
    allow_reuse_address = system.REUSE_ADDRESS

    def __init__(self, host, port, handler):
        super().__init__((host, port), handler)
        self.hosts = {"%s:%d" % (name, self.server_port) for name in (host, "localhost")}

    def server_bind(self):
        system.bind_exclusive(self.socket)
        super().server_bind()

    def handle_error(self, request, client_address):
        kind = sys.exc_info()[0]
        if kind is not None and issubclass(kind, ConnectionError):
            self.dropped(kind.__name__)
        else:
            super().handle_error(request, client_address)

    def dropped(self, how):
        pass  # a client closing a kept-alive connection, or giving up before its reply, is no fault of the server


class Handler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"
    server: Any
    max_body = 0  # bytes
    answer_headers = {}

    def log_message(self, format, *args):
        pass  # mcp.Server logs each tool call itself, and the browserd page polls every 2s

    def refusal(self) -> tuple[int, str] | None:
        raise NotImplementedError

    def error(self, text, code=0) -> dict:
        return {"error": text}

    def act(self, body):
        raise NotImplementedError

    def do_POST(self):
        refused = self.refusal()
        if refused:
            return self.refuse(*refused)
        if self.headers.get_content_type() != "application/json":
            return self.refuse(415, "send application/json")
        try:
            size = int(self.headers.get("Content-Length") or 0)
        except ValueError:
            size = -1
        if not 0 < size <= self.max_body:
            return self.refuse(413 if size > self.max_body else 400,
                               "a body of 1 byte to %d bytes is required" % self.max_body)
        try:
            body = json.loads(self.rfile.read(size))
        except ValueError:
            return self.send(400, self.error("the body is not JSON", -32700))
        return self.act(body)

    def refuse(self, status, text):
        self.close_connection = True  # the body, if any, was never read
        self.send(status, self.error(text))

    def send(self, status, body, headers={}):
        self.write(status, json.dumps(body).encode(), {**headers, "Content-Type": "application/json"})

    def write(self, status, data=b"", headers={}):
        self.send_response(status)
        for name, value in {**headers, "Content-Length": str(len(data)), **self.answer_headers}.items():
            self.send_header(name, value)
        if self.close_connection:
            self.send_header("Connection", "close")
        self.end_headers()
        self.wfile.write(data)
