#
# Copyright (C) 2026 pdnguyen of HCMC University of Technology VNU-HCM.
# All rights reserved.
# This file is part of the CO3093/CO3094 course.
#
# AsynapRous release
#
# The authors hereby grant to Licensee personal permission to use
# and modify the Licensed Source Code for the sole purpose of studying
# while attending the course
#

"""
daemon.backend
~~~~~~~~~~~~~~~~~

This module provides a backend object to manage and persist backend daemon. 
It implements a basic backend server using Python's socket and threading libraries.
It supports handling multiple client connections concurrently and routing requests using a
custom HTTP adapter.

Requirements:
--------------
- socket: provide socket networking interface.
- threading: Enables concurrent client handling via threads.
- response: response utilities.
- httpadapter: the class for handling HTTP requests.
- CaseInsensitiveDict: provides dictionary for managing headers or routes.


Notes:
------
- The server create daemon threads for client handling.
- The current implementation error handling is minimal, socket errors are printed to the console.
- The actual request processing is delegated to the HttpAdapter class.

Usage Example:
--------------
>>> create_backend("127.0.0.1", 9000, routes={})

"""

import socket
import threading
import argparse

import asyncio
import inspect

from .response import *
from .httpadapter import HttpAdapter
from .dictionary import CaseInsensitiveDict

import selectors
sel = selectors.DefaultSelector()

#mode_async = "callback"
mode_async = "coroutine"
# mode_async = "threading"


def handle_client(ip, port, conn, addr, routes):
    """
    Initializes an HttpAdapter instance and delegates the client handling logic to it.

    :param ip (str): IP address of the server.
    :param port (int): Port number the server is listening on.
    :param conn (socket.socket): Client connection socket.
    :param addr (tuple): client address (IP, port).
    :param routes (dict): Dictionary of route handlers.
    """
    print("[Backend] Invoke handle_client accepted connection from {}".format(addr))
    daemon = HttpAdapter(ip, port, conn, addr, routes)

    # Handle client
    daemon.handle_client(conn, addr, routes)


def _safe_close_socket(conn):
    """Shutdown and close a socket safely."""
    if conn is None:
        return
    try:
        conn.shutdown(socket.SHUT_RDWR)
    except OSError:
        pass
    try:
        conn.close()
    except OSError:
        pass


def _accept_callback(server, ip, port, routes):
    """Accept callback used by selector loop in callback mode."""
    conn, addr = server.accept()
    conn.setblocking(False)
    print("[Backend] callback accepted connection from {}".format(addr))
    sel.register(conn, selectors.EVENT_READ, (_read_callback, ip, port, addr, routes))


def _read_callback(conn, ip, port, addr, routes):
    """Read callback used by selector loop in callback mode."""
    try:
        handle_client_callback(conn, ip, port, addr, routes)
    finally:
        try:
            sel.unregister(conn)
        except Exception:
            pass
        _safe_close_socket(conn)


# Callback for handling new client (itself run in sync mode)
def handle_client_callback(conn, ip, port, addr, routes):
    """
    Initialize connection instance and delegates the client handling logic to it.

    :param conn: Client connection socket.
    :param ip (str): IP address of the server.
    :param port (int): Port number the server is listening on.
    :param addr: Client address.
    :param routes (dict): Dictionary of route handlers.
    """
    print("[Backend] Invoke handle_client_callback accepted connection from {}".format(addr))

    daemon = HttpAdapter(ip, port, conn, addr, routes)
    daemon.handle_client(conn, addr, routes)


# Coroutine async/await for handling new client
async def handle_client_coroutine(reader, writer, ip, port, routes):
    """
    Coroutine in async communication to initialize connection instance
    then delegates the client handling logic to it.

    :param reader (StreamReader): Stream reader wrapper.
    :param writer (StreamWriter): Stream write wrapper.
    """
    addr = writer.get_extra_info("peername")
    print("[Backend] Invoke handle_client_coroutine accepted connection from {}".format(addr))

    daemon = HttpAdapter(ip, port, None, addr, routes)
    await daemon.handle_client_coroutine(reader, writer)

    try:
        writer.close()
        await writer.wait_closed()
    except Exception:
        pass


async def async_server(ip="0.0.0.0", port=7000, routes={}):
    print("[Backend] async_server **ASYNC** listening on port {}".format(port))
    if routes != {}:
        print("[Backend] route settings")
        for key, value in routes.items():
            isCoFunc = ""
            if inspect.iscoroutinefunction(value):
               isCoFunc += "**ASYNC** "
            print("   + ('{}', '{}'): {}{}".format(key[0], key[1], isCoFunc, str(value)))

    async_server_instance = await asyncio.start_server(
        lambda r, w: handle_client_coroutine(r, w, ip, port, routes),
        ip,
        port,
    )
    async with async_server_instance:
        await async_server_instance.serve_forever()
    return


def run_backend(ip, port, routes):
    """
    Starts the backend server, binds to the specified IP and port, and listens for incoming
    connections. Each connection is handled in a separate thread, via callbacks, or asyncio.

    :param ip (str): IP address to bind the server.
    :param port (int): Port number to listen on.
    :param routes (dict): Dictionary of route handlers.
    """
    global mode_async

    print("[Backend] run_backend with routes={}".format(routes))
    
    # Process async stream for registering the service and terminate
    if mode_async == "coroutine":
       asyncio.run(async_server(ip, port, routes))
       return

    # Process socket object
    server = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    server.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)

    try:
        server.bind((ip, port))
        server.listen(50)

        print("[Backend] Listening on port {}".format(port))
        if routes != {}:
            print("[Backend] route settings")
            for key, value in routes.items():
               isCoFunc = ""
               if inspect.iscoroutinefunction(value):
                  isCoFunc += "**ASYNC** "
               print("   + ('{}', '{}'): {}{}".format(key[0], key[1], isCoFunc, str(value)))

        # @bksysnet: We provide various mechanisms to handle client connection
        #            student can merge and provide dynamic selection later
        #            this provider simplify by using mode selection variable
        #            change global variable mode_async to select the mechanism

        if mode_async == "callback":
            # Event-driven architecture implementation
            server.setblocking(False)
            sel.register(server, selectors.EVENT_READ, (_accept_callback, ip, port, routes))
            while True:
                events = sel.select(timeout=None)
                for key, _ in events:
                    callback, cb_ip, cb_port, *rest = key.data
                    callback(key.fileobj, cb_ip, cb_port, *rest)
            return

        # Synchronous loop for Threading mode
        while True:
            # Accept connection
            conn, addr = server.accept()

            if mode_async == "threading":
                client_thread = threading.Thread(
                    target=handle_client,
                    args=(ip, port, conn, addr, routes),
                    daemon=True,
                )
                client_thread.start()
            else:
                # Fallback to synchronous handler if mode is invalid.
                handle_client(ip, port, conn, addr, routes)

    except socket.error as e:
      print("Socket error: {}".format(e))
    finally:
        try:
            sel.unregister(server)
        except Exception:
            pass
        _safe_close_socket(server)


def create_backend(ip, port, routes={}):
    """
    Entry point for creating and running the backend server.

    :param ip (str): IP address to bind the server.
    :param port (int): Port number to listen on.
    :param routes (dict, optional): Dictionary of route handlers. Defaults to empty dict.
    """
    run_backend(ip, port, routes)