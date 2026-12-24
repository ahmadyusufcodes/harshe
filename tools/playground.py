"""Run the local playground: .voice/bin/python tools/playground.py"""
import errno
from http.client import HTTPConnection, HTTPException
import json
import os
import sys
import tempfile
import shutil
import wave
from urllib.parse import urlsplit, parse_qs
from http.server import BaseHTTPRequestHandler, HTTPServer

from boko2harshe import transliterate_report
from lexicon import Lexicon
from voice import ROOT, Voice
from lab import Lab, spectrum

_lexicon = None


def get_lexicon():
    """Load the Kaikki+overrides lexicon once, on first use."""
    global _lexicon
    if _lexicon is None:
        _lexicon = Lexicon.load_or_build()
    return _lexicon

FILES = {
    "/lab": ("docs/lab.html", "text/html"),
    "/lab.js": ("docs/lab.js", "text/javascript"),
    "/mic.js": ("docs/mic.js", "text/javascript"),
    "/": ("docs/play.html", "text/html"),
    "/play.js": ("docs/play.js", "text/javascript"),
    "/harshe.js": ("docs/harshe.js", "text/javascript"),
    "/font.ttf": ("dist/Harshe-Regular.ttf", "font/ttf"),
    "/keys.json": ("dist/harshe-keyboard.json", "application/json"),
}


class Handler(BaseHTTPRequestHandler):
    # Limit the time an idle browser preconnection can block the local server.
    timeout = 3

    def log_request(self, code="-", size="-"):
        self.log_message("%s %s %s",self.command,urlsplit(self.path).path,code)

    def local(self):
        host = self.headers.get("Host")
        return (host in (f"127.0.0.1:{port}", f"localhost:{port}") and
                self.headers.get("Origin", "http://"+host) == "http://"+host and
                self.headers.get("Sec-Fetch-Site") not in ("cross-site","same-site"))

    def send_json(self, data):
        self.reply(200, json.dumps(data,ensure_ascii=False).encode(), "application/json")

    def end_headers(self):
        self.send_header("X-Frame-Options", "DENY")
        self.send_header("Cross-Origin-Resource-Policy", "same-origin")
        super().end_headers()

    def reply(self, code, data, mime="text/plain; charset=utf-8"):
        self.send_response(code)
        self.send_header("Content-Type", mime)
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        if not self.local():
            return self.send_error(403)
        if self.path == "/favicon.ico":
            return self.reply(204,b"")
        if self.path == "/catalogue":
            return self.send_json(list(lab.prompts.values()))
        if self.path == "/state":
            return self.send_json(lab.state())
        if self.path == "/coverage":
            return self.send_json(lab.coverage())
        if self.path.startswith("/spectrum/"):
            row = lab.db.execute("SELECT audio FROM takes WHERE id=?", (self.path[10:],)).fetchone()
            return self.reply(200,spectrum(row[0]),"application/octet-stream") if row else self.send_error(404)
        if self.path.startswith("/take/"):
            row = lab.db.execute("SELECT audio FROM takes WHERE id=?", (self.path[6:],)).fetchone()
            return self.reply(200,row[0],"audio/wav") if row else self.send_error(404)
        if self.path == "/dataset.zip":
            with tempfile.TemporaryFile() as out:
                lab.export(out)
                self.send_response(200)
                self.send_header("Content-Type","application/zip")
                self.send_header("Cache-Control","no-store")
                self.send_header("Content-Length", str(out.tell()))
                self.end_headers()
                out.seek(0)
                shutil.copyfileobj(out,self.wfile)
            return
        if self.path not in FILES:
            return self.send_error(404)
        file, mime = FILES[self.path]
        self.reply(200, (ROOT/file).read_bytes(), mime)

    def do_POST(self):
        if not self.local():
            return self.send_error(403)
        try:
            size = int(self.headers.get("Content-Length", 0))
            if self.path.startswith("/record?") and self.headers.get("Content-Type")=="audio/wav":
                if not 0 < size <= 12000000:
                    raise ValueError("Maximum recording size is 12 MB.")
                q = parse_qs(urlsplit(self.path).query)
                return self.send_json(lab.take(q["id"][0],q["speaker"][0],q["dialect"][0],
                                               self.rfile.read(size)))
            if not 0 < size <= 16384 or self.headers.get("Content-Type") != "application/json":
                raise ValueError("Invalid request size.")
            body = json.loads(self.rfile.read(size))
            if self.path == "/action":
                return self.send_json(lab.action(body))
            if self.path == "/boko2harshe":
                text = body.get("text")
                if not isinstance(text, str):
                    raise ValueError("Expected Boko text.")
                text = text.strip()
                if not text:
                    raise ValueError("Enter some Boko text.")
                if len(text) > 2000:
                    raise ValueError("Use up to 2000 characters.")
                return self.send_json(transliterate_report(text, get_lexicon()))
            if self.path == "/recorded":
                return self.reply(200,lab.recorded(body["text"],body["speaker"],body["dialect"]),"audio/wav")
            if self.path != "/speak":
                return self.send_error(404)
            if not isinstance(body["text"], str):
                raise ValueError("Expected Harshe text.")
            audio = voice.render(body["text"], float(body["speed"]))
        except (ValueError, KeyError, TypeError, wave.Error, EOFError) as e:
            return self.reply(400, str(e).encode())
        self.reply(200, audio, "audio/wav")


if __name__ == "__main__":
    port = int(sys.argv[1]) if len(sys.argv)>1 else 8765
    url = f"http://127.0.0.1:{port}/lab"
    try:
        server = HTTPServer(("127.0.0.1", port), Handler)
    except OSError as exc:
        if exc.errno != errno.EADDRINUSE:
            raise
        conn = HTTPConnection("127.0.0.1", port, timeout=3)
        try:
            conn.request("GET", "/lab")
            response = conn.getresponse()
            if response.status == 200 and b"<title>Harshe Lab" in response.read(512):
                print(f"Harshe Lab is already running: {url}")
                sys.exit(0)
        except (OSError, HTTPException):
            pass
        finally:
            conn.close()
        sys.exit(f"Port {port} is busy. Could not confirm Harshe Lab. Check with: lsof -nP -iTCP:{port} -sTCP:LISTEN")
    with server:
        lab = Lab(os.environ.get("HARSHE_HOME", ROOT/".harshe-lab"))
        voice = Voice()
        print(f"Harshe Lab: {url}", flush=True)
        server.serve_forever()
