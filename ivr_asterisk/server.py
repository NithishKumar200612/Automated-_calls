import tempfile
from http.server import BaseHTTPRequestHandler, HTTPServer
from transformers import AutoModel

model = AutoModel.from_pretrained("ARTPARK-IISc/SraVaani-1.5",
                                  trust_remote_code=True, token=True).eval()

class Handler(BaseHTTPRequestHandler):
    def do_POST(self):
        audio = self.rfile.read(int(self.headers["Content-Length"]))
        with tempfile.NamedTemporaryFile(suffix=".wav") as f:
            f.write(audio)
            f.flush()
            text = model.transcribe([f.name], return_hypotheses=True)[0].text
        self.send_response(200)
        self.end_headers()
        self.wfile.write(text.encode("utf-8"))

print("SraVaani ready", flush=True)
HTTPServer(("127.0.0.1", 5005), Handler).serve_forever()
