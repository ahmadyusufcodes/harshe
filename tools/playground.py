"""Run the local playground: .voice/bin/python tools/playground.py"""
import json
from http.server import BaseHTTPRequestHandler, HTTPServer

from voice import ROOT, Voice

FILES = {
    "/": ("docs/play.html", "text/html"),
    "/play.js": ("docs/play.js", "text/javascript"),
    "/harshe.js": ("docs/harshe.js", "text/javascript"),
    "/font.ttf": ("dist/Harshe-Regular.ttf", "font/ttf"),
    "/keys.json": ("dist/harshe-keyboard.json", "application/json"),
}


class Handler(BaseHTTPRequestHandler):
    def reply(self, code, data, mime="text/plain; charset=utf-8"):
        self.send_response(code)
        self.send_header("Content-Type", mime)
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        if self.path not in FILES:
            return self.send_error(404)
        file, mime = FILES[self.path]
        self.reply(200, (ROOT/file).read_bytes(), mime)

    def do_POST(self):
        if self.path != "/speak" or self.headers.get("Content-Type") != "application/json":
            return self.send_error(400)
        if self.headers.get("Host") not in ("127.0.0.1:8765", "localhost:8765"):
            return self.send_error(403)
        try:
            size = int(self.headers.get("Content-Length", 0))
            if not 0 < size <= 4096:
                raise ValueError("Invalid request size.")
            body = json.loads(self.rfile.read(size))
            if not isinstance(body["text"], str):
                raise ValueError("Expected Harshe text.")
            audio = voice.render(body["text"], float(body["speed"]))
        except (ValueError, KeyError, TypeError) as e:
            return self.reply(400, str(e).encode())
        self.reply(200, audio, "audio/wav")


if __name__ == "__main__":
    voice = Voice()
    with HTTPServer(("127.0.0.1", 8765), Handler) as server:
        print("Harshe: http://127.0.0.1:8765", flush=True)
        server.serve_forever()
