#!/usr/bin/env python3
"""
Utilities for running Selenium through authenticated HTTP proxies.

Chrome headless cannot respond to proxy authentication prompts, so simply
setting `--proxy-server=http://user:pass@host:port` fails with HTTP 407.  This
module exposes a tiny local proxy (AuthenticatedProxyBridge) that injects the
credentials before forwarding traffic to the upstream proxy, plus helpers to
configure Selenium to use that bridge.
"""

import base64
import select
import socket
import socketserver
import threading
from contextlib import contextmanager
from typing import Optional

from selenium.webdriver.chrome.options import Options


class _ThreadedTCPServer(socketserver.ThreadingMixIn, socketserver.TCPServer):
    daemon_threads = True
    allow_reuse_address = True


def _make_proxy_handler(upstream_host: str, upstream_port: int, auth_header: str):
    class ProxyRequestHandler(socketserver.StreamRequestHandler):
        buffer_size = 65536

        def handle(self):
            try:
                request_line = self.rfile.readline().decode("latin1")
            except UnicodeDecodeError:
                return

            if not request_line:
                return

            method, *_ = request_line.strip().split()
            if method.upper() != "CONNECT":
                self._send_error(405, "Only CONNECT supported by proxy helper")
                return

            target = request_line.split()[1]
            self._handle_connect(target)

        def _handle_connect(self, target: str):
            try:
                upstream = socket.create_connection((upstream_host, upstream_port), timeout=30)
            except OSError:
                self._send_error(502, "Failed to reach upstream proxy")
                return

            connect_payload = (
                f"CONNECT {target} HTTP/1.1\r\n"
                f"Host: {target}\r\n"
                f"Proxy-Authorization: {auth_header}\r\n"
                "Proxy-Connection: Keep-Alive\r\n"
                "\r\n"
            )
            upstream.sendall(connect_payload.encode("latin1"))

            if not self._drain_upstream_response(upstream):
                upstream.close()
                self._send_error(502, "Upstream proxy refused tunnel")
                return

            self.wfile.write(b"HTTP/1.1 200 Connection Established\r\n\r\n")
            self.wfile.flush()
            self._pipe(self.connection, upstream)

        def _drain_upstream_response(self, upstream: socket.socket) -> bool:
            response_line = self._read_line(upstream)
            if not response_line or not response_line.startswith(b"HTTP/"):
                return False
            status_ok = b" 200" in response_line
            while True:
                line = self._read_line(upstream)
                if not line or line in (b"\r\n", b"\n"):
                    break
            return status_ok

        def _read_line(self, sock: socket.socket) -> bytes:
            data = b""
            while not data.endswith(b"\n"):
                chunk = sock.recv(1)
                if not chunk:
                    break
                data += chunk
            return data

        def _pipe(self, client_sock: socket.socket, upstream_sock: socket.socket):
            sockets = [client_sock, upstream_sock]
            while True:
                readable, _, _ = select.select(sockets, [], [], 30)
                if not readable:
                    break
                if client_sock in readable:
                    data = client_sock.recv(self.buffer_size)
                    if not data:
                        break
                    upstream_sock.sendall(data)
                if upstream_sock in readable:
                    data = upstream_sock.recv(self.buffer_size)
                    if not data:
                        break
                    client_sock.sendall(data)
            client_sock.close()
            upstream_sock.close()

        def _send_error(self, status: int, message: str):
            body = f"{status} {message}"
            response = f"HTTP/1.1 {status} {message}\r\nContent-Length: {len(body)}\r\n\r\n{body}"
            try:
                self.wfile.write(response.encode("latin1"))
                self.wfile.flush()
            except OSError:
                pass

    return ProxyRequestHandler


class AuthenticatedProxyBridge:
    """
    Context manager exposing a local unauthenticated proxy for Chrome/requests.
    """

    def __init__(self, upstream_host: str, upstream_port: str, username: str, password: str):
        if not all([upstream_host, upstream_port, username, password]):
            raise RuntimeError("Proxy credentials missing; set PROXY_* values.")

        auth_string = f"{username}:{password}".encode("utf-8")
        self.auth_header = "Basic " + base64.b64encode(auth_string).decode("ascii")
        self.upstream_host = upstream_host
        self.upstream_port = int(upstream_port)
        self.listen_host = "127.0.0.1"
        self.listen_port = None
        self._server = None
        self._thread = None

    def __enter__(self):
        handler_cls = _make_proxy_handler(self.upstream_host, self.upstream_port, self.auth_header)
        self._server = _ThreadedTCPServer((self.listen_host, 0), handler_cls)
        self.listen_port = self._server.server_address[1]
        self._thread = threading.Thread(target=self._server.serve_forever, daemon=True)
        self._thread.start()
        return self

    def __exit__(self, exc_type, exc, tb):
        if self._server:
            self._server.shutdown()
            self._server.server_close()
        if self._thread:
            self._thread.join(timeout=2)

    @property
    def proxy_url(self) -> str:
        return f"http://{self.listen_host}:{self.listen_port}"


@contextmanager
def maybe_proxy_context(proxy_host: str, proxy_port: str, username: str, password: str):
    """
    Helper that yields an AuthenticatedProxyBridge when credentials exist,
    otherwise behaves like a no-op context manager returning None.
    """
    if all([proxy_host, proxy_port, username, password]):
        with AuthenticatedProxyBridge(proxy_host, proxy_port, username, password) as bridge:
            yield bridge
    else:
        yield None


def apply_proxy_to_options(chrome_options: Options, proxy_url: Optional[str]) -> None:
    """
    Add the correct proxy flags to Chrome options if `proxy_url` is provided.
    """
    if proxy_url:
        chrome_options.add_argument(f"--proxy-server={proxy_url}")
        chrome_options.add_argument("--proxy-bypass-list=<-loopback>")
