"""A websocket client for Chrome DevTools, written here as browserd installs no Python package: RFC 6455 cut down to one
local, trusted, text-only connection."""

import base64
import contextlib
import hashlib
import os
import socket
from urllib.parse import urlparse

GUID = "258EAFA5-E914-47DA-95CA-C5AB0DC85B11"

CONTINUATION, TEXT, BINARY, CLOSE, PING, PONG = 0x0, 0x1, 0x2, 0x8, 0x9, 0xA


class WebSocketError(Exception):
    pass


class Timeout(WebSocketError):
    pass


def _masked(payload, mask):
    # One integer XOR over the whole payload: a loop over its bytes takes about 40 ms a megabyte.
    key = (mask * (len(payload) // 4 + 1))[:len(payload)]
    return (int.from_bytes(payload, "little") ^ int.from_bytes(key, "little")).to_bytes(len(payload), "little")


class WebSocket:
    def __init__(self, url, timeout=20.0):
        parts = urlparse(url)
        if parts.scheme != "ws":
            raise WebSocketError("only ws:// is supported, not %r" % url)
        self._socket = socket.create_connection((parts.hostname, parts.port or 80), timeout)
        self._buffer = b""
        self._closed = False
        self._handshake(parts)

    def _handshake(self, parts):
        key = base64.b64encode(os.urandom(16)).decode()
        path = (parts.path or "/") + ("?" + parts.query if parts.query else "")
        asked = ("GET %s HTTP/1.1" % path, "Host: %s:%d" % (parts.hostname, parts.port or 80), "Upgrade: websocket",
                 "Connection: Upgrade", "Sec-WebSocket-Key: %s" % key, "Sec-WebSocket-Version: 13", "", "")
        self._socket.sendall("\r\n".join(asked).encode())
        head = b""
        while not head.endswith(b"\r\n\r\n"):
            head += self._read(1)
        lines = head.decode("latin1").split("\r\n")
        if " 101" not in lines[0]:
            raise WebSocketError("the server refused to upgrade: %s" % lines[0])
        accepted = [line.split(":", 1)[1].strip() for line in lines if line.lower().startswith("sec-websocket-accept:")]
        if not accepted:
            raise WebSocketError("the server sent no accept key")
        if accepted[0] != base64.b64encode(hashlib.sha1((key + GUID).encode()).digest()).decode():
            raise WebSocketError("the server's accept key does not match")

    def _read(self, count):
        while len(self._buffer) < count:
            try:
                chunk = self._socket.recv(65536)
            except socket.timeout:
                raise Timeout("the browser sent nothing back in time")
            if not chunk:
                raise WebSocketError("the browser closed the connection")
            self._buffer += chunk
        out, self._buffer = self._buffer[:count], self._buffer[count:]
        return out

    def _send_frame(self, opcode, payload):
        if self._closed:
            raise WebSocketError("the connection is closed")
        size = len(payload)
        if size < 126:
            length = bytes([0x80 | size])
        elif size < 1 << 16:
            length = bytes([0x80 | 126]) + size.to_bytes(2, "big")
        else:
            length = bytes([0x80 | 127]) + size.to_bytes(8, "big")
        mask = os.urandom(4)
        self._socket.sendall(bytes([0x80 | opcode]) + length + mask + _masked(payload, mask))

    def _read_frame(self):
        first, second = self._read(2)
        size = second & 0x7F
        if size > 125:
            size = int.from_bytes(self._read(2 if size == 126 else 8), "big")
        mask = self._read(4) if second & 0x80 else None
        payload = self._read(size)
        return first & 0x80, first & 0x0F, _masked(payload, mask) if mask else payload

    def send(self, text):
        self._send_frame(TEXT, text.encode("utf-8"))

    def recv(self):
        parts = []
        while True:
            final, opcode, payload = self._read_frame()
            if opcode == PING:
                self._send_frame(PONG, payload)
            elif opcode == CLOSE:
                self._closed = True
                raise WebSocketError("the browser closed the connection")
            elif opcode == BINARY:
                raise WebSocketError("a binary frame arrived; DevTools should only send text")
            elif opcode != PONG:
                parts.append(payload)
                if final:
                    return b"".join(parts).decode("utf-8")

    def settimeout(self, seconds):
        self._socket.settimeout(seconds)

    def close(self):
        if not self._closed:
            with contextlib.suppress(OSError, WebSocketError):
                self._send_frame(CLOSE, b"")
            self._closed = True
        self._socket.close()

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        self.close()
