"""
Demo program for non-blocking backend mechanisms.

This demo launches one backend server, one client, and simulates two users.
It can demonstrate threading, callback, and coroutine server modes.
"""

import argparse
import collections
import collections.abc
import socket
import threading
import time

# Compatibility for Python 3.11+ where MutableMapping moved to collections.abc.
if not hasattr(collections, "MutableMapping"):
    collections.MutableMapping = collections.abc.MutableMapping

from daemon import backend as backend_module


class DemoClient:
    """A single client application that serves two simulated users."""

    def __init__(self, host, port, mode):
        self.host = host
        self.port = port
        self.mode = mode
        self._print("Client initialized with mode: {}".format(self.mode))

    def _print(self, message):
        now = time.strftime("%H:%M:%S")
        print("[Client {}] {}".format(now, message))

    def send_request(self, user_name, path):
        self._print("{} -> connect".format(user_name))
        request = (
            "GET {} HTTP/1.1\r\n"
            "Host: {}:{}\r\n"
            "Connection: close\r\n"
            "\r\n"
        ).format(path, self.host, self.port).encode("utf-8")

        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
            sock.settimeout(5)
            sock.connect((self.host, self.port))
            self._print("{} -> send request {}".format(user_name, path))
            sock.sendall(request)

            chunks = []
            while True:
                data = sock.recv(1024)
                if not data:
                    break
                chunks.append(data)

        response = b"".join(chunks).decode("utf-8", errors="ignore")
        first_line = response.splitlines()[0] if response else "NO RESPONSE"
        self._print("{} <- response {}".format(user_name, first_line))

    def run_two_users(self):
        self._print("Start demo flow with 2 concurrent users")
        user_a = threading.Thread(
            target=self.send_request, args=("USER-1", "/index.html"), daemon=True
        )
        user_b = threading.Thread(
            target=self.send_request, args=("USER-2", "/login.html"), daemon=True
        )

        user_a.start()
        user_b.start()

        user_a.join()
        user_b.join()
        self._print("Demo flow completed")


def run_backend_server(host, port):
    """Start backend server with currently selected mode."""
    backend_module.create_backend(host, port, routes={})


def main():
    parser = argparse.ArgumentParser(
        prog="NonBlockingDemo",
        description="Demonstrate non-blocking backend modes with 1 client and 2 users.",
    )
    parser.add_argument("--server-ip", default="127.0.0.1")
    parser.add_argument("--server-port", type=int, default=9100)
    parser.add_argument(
        "--mode",
        choices=["threading", "callback", "coroutine"],
        default=None,
        help="Optional override. If omitted, use daemon/backend.py mode_async.",
    )
    args = parser.parse_args()

    if args.mode:
        backend_module.mode_async = args.mode

    print("[Demo] Selected mode: {}".format(backend_module.mode_async))
    print("[Demo] Flow: backend start -> client init -> USER-1/USER-2 concurrent requests")

    backend_thread = threading.Thread(
        target=run_backend_server,
        args=(args.server_ip, args.server_port),
        daemon=True,
    )
    backend_thread.start()

    # Give server time to bind/listen before users connect.
    time.sleep(1.0)

    client = DemoClient(args.server_ip, args.server_port, backend_module.mode_async)
    client.run_two_users()

    # Keep process alive briefly so backend logs remain visible after user flow ends.
    time.sleep(1.0)
    print("[Demo] End.")


if __name__ == "__main__":
    main()
