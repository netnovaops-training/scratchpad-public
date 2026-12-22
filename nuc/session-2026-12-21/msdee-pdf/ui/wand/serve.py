"""Tiny local static server for wand dev tests (localhost is a secure context, so getUserMedia works)."""
import http.server, threading, functools, socketserver
def serve(root, port=8765):
    h = functools.partial(http.server.SimpleHTTPRequestHandler, directory=root)
    http.server.SimpleHTTPRequestHandler.log_message = lambda *a: None
    socketserver.ThreadingTCPServer.allow_reuse_address = True
    s = socketserver.ThreadingTCPServer(("127.0.0.1", port), h)
    threading.Thread(target=s.serve_forever, daemon=True).start()
    return s
