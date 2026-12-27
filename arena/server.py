"""Red Team Arena, step 1: a page that opens in your browser.

This file uses only what Python already has, so nothing needs installing.
It listens on 127.0.0.1, your own computer, so nobody else on the network
can open it. Run it from the repository folder:

    python arena/server.py

then open http://127.0.0.1:8000 in your browser. Press Ctrl+C to stop it.
"""

from http.server import BaseHTTPRequestHandler, HTTPServer

HOST = "127.0.0.1"
PORT = 8000

PAGE = """<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <title>Red Team Arena</title>
  <style>
    body { font-family: system-ui, sans-serif; max-width: 40rem; margin: 3rem auto; padding: 0 1rem; }
    h1 { margin-bottom: 0.25rem; }
    p  { color: #444; }
  </style>
</head>
<body>
  <h1>Red Team Arena</h1>
  <p>Step 1 works: this page is served by <code>arena/server.py</code>.</p>
  <p>Practice scenario. Every company, person and deal here is invented.</p>
</body>
</html>
"""


class ArenaHandler(BaseHTTPRequestHandler):
    """Answers each browser request. For now every address shows the same page."""

    def do_GET(self):
        body = PAGE.encode("utf-8")
        self.send_response(200)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)


if __name__ == "__main__":
    server = HTTPServer((HOST, PORT), ArenaHandler)
    print(f"Red Team Arena is running at http://{HOST}:{PORT}  (Ctrl+C to stop)")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nStopped.")
