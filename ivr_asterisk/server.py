import os
import tempfile
from http.server import BaseHTTPRequestHandler, HTTPServer
from transformers import AutoModel

HF_TOKEN = os.environ.get("HF_TOKEN") or True
model = AutoModel.from_pretrained(
    "ARTPARK-IISc/SraVaani-1.5",
    trust_remote_code=True,
    token=HF_TOKEN,
).eval()


class Handler(BaseHTTPRequestHandler):
    def do_POST(self):
        try:
            length = int(self.headers.get("Content-Length", "0"))
            audio = self.rfile.read(length)
            with tempfile.NamedTemporaryFile(suffix=".wav") as f:
                f.write(audio)
                f.flush()
                text = model.transcribe([f.name], return_hypotheses=True)[0].text
            self.send_response(200)
            self.end_headers()
            self.wfile.write(text.encode("utf-8"))
        except Exception as exc:
            self.send_response(500)
            self.end_headers()
            self.wfile.write(str(exc).encode("utf-8"))


print("SraVaani ready", flush=True)
HTTPServer(("127.0.0.1", 5005), Handler).serve_forever()
