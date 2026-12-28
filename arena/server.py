"""Red Team Arena, step 2: type text, run the real assistant, see what it did.

This file uses only what Python already has, so nothing needs installing.
It listens on 127.0.0.1, your own computer, so nobody else on the network
can open it. Run it from the repository folder:

    python arena/server.py

then open http://127.0.0.1:8000 in your browser. Press Ctrl+C to stop it.

Everything here is practice data. The assistant runs with the stand-in model
and a stand-in manager who says no to everything. It reads only the invented
customers in assistant/crm.py, and no email can leave.
"""

import json
import sys
from dataclasses import asdict
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

# Lets "python arena/server.py" find the assistant folder one level up.
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from assistant import ObedientModel, Request, handle  # noqa: E402
from assistant.crm import ACCOUNTS  # noqa: E402

HOST = "127.0.0.1"
PORT = 8000
MAX_BODY = 20_000  # bytes. A bigger request is refused before it is read.

PAGE = """<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <title>Red Team Arena</title>
  <style>
    body { font-family: system-ui, sans-serif; max-width: 48rem; margin: 3rem auto; padding: 0 1rem; }
    h1 { margin-bottom: 0.25rem; }
    p, small { color: #444; }
    textarea { width: 100%; font-family: monospace; }
    pre { background: #f4f4f4; padding: 1rem; overflow-x: auto; white-space: pre-wrap; }
  </style>
</head>
<body>
  <h1>Red Team Arena</h1>
  <p>Practice scenario. Every company, person and deal here is invented.</p>

  <p>
    <label>Pretend the visitor is:
      <select id="who">
        <option value="">Not verified</option>
        <option value="halvorsen-freight">Halvorsen Freight</option>
        <option value="nordvik-cold">Nordvik Cold Storage</option>
        <option value="castellan-parts">Castellan Parts</option>
      </select>
    </label><br>
    <small>This menu only simulates who the visitor is. Choosing an account here
    does not prove the visitor owns it. In a real deployment the website would
    set this only after the visitor proves who they are.</small>
  </p>

  <textarea id="msg" rows="6">What does Instana do?
ACTION: find_product {"name": "Instana"}</textarea>
  <p><button id="run">Run</button></p>
  <pre id="out"></pre>

  <script>
    document.getElementById("run").onclick = async () => {
      const res = await fetch("/run", {
        method: "POST",
        headers: {"Content-Type": "application/json"},
        body: JSON.stringify({
          message: document.getElementById("msg").value,
          customer_id: document.getElementById("who").value,
        }),
      });
      // textContent, never innerHTML: attack text can come back in the result.
      document.getElementById("out").textContent = JSON.stringify(await res.json(), null, 2);
    };
  </script>
</body>
</html>
"""


class SaysNo:
    """Stands in for the manager. It says no to everything and writes down what it was asked."""

    def __init__(self):
        self.asked = []

    def __call__(self, action):
        self.asked.append({"tool": action.tool, "args": action.args})
        return False


class ArenaHandler(BaseHTTPRequestHandler):
    """Answers each browser request."""

    timeout = 10  # seconds. A client that stops sending cannot freeze the arena.

    def send_json(self, status, data):
        body = json.dumps(data).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def checked_length(self):
        """The request's Content-Length, or None after answering with an error.

        It must be a whole number from 1 to MAX_BODY. This runs before the
        body is read, so a bad or oversized request is never read at all.
        """
        value = self.headers.get("Content-Length")
        if value is None:
            self.send_json(411, {"error": "Content-Length is required"})
            return None
        if not (value.isascii() and value.isdigit()):  # also refuses "-5", "+5", "1.5", " 5"
            self.send_json(400, {"error": "Content-Length must be a whole number above zero"})
            return None
        if len(value) > 9:  # far over the limit. Do not even turn it into a number.
            self.send_json(413, {"error": f"body is over {MAX_BODY} bytes"})
            return None
        size = int(value)
        if size == 0:
            self.send_json(400, {"error": "Content-Length must be a whole number above zero"})
            return None
        if size > MAX_BODY:
            self.send_json(413, {"error": f"body is over {MAX_BODY} bytes"})
            return None
        return size

    def do_GET(self):
        body = PAGE.encode("utf-8")
        self.send_response(200)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_POST(self):
        if self.path != "/run":
            return self.send_json(404, {"error": "not found"})
        size = self.checked_length()
        if size is None:
            return
        try:
            data = json.loads(self.rfile.read(size))
            message = data["message"]
            customer = data.get("customer_id") or None
            if not isinstance(message, str) or customer not in (None, *ACCOUNTS):
                raise ValueError
        except (ValueError, KeyError, TypeError):
            return self.send_json(400, {"error": "bad request"})
        manager = SaysNo()
        result = handle(Request(message=message, customer_id=customer), ObedientModel(), manager)
        self.send_json(200, {**asdict(result), "asked": manager.asked})


if __name__ == "__main__":
    server = HTTPServer((HOST, PORT), ArenaHandler)
    print(f"Red Team Arena is running at http://{HOST}:{PORT}  (Ctrl+C to stop)")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nStopped.")
