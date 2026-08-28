"""
Función serverless para Vercel (runtime Python).

Actúa como proxy hacia el proveedor de IA para evitar CORS.
El navegador llama a /api/chat en tu propio dominio de Vercel, y esta
función reenvía la petición al proveedor y devuelve el streaming.

Despliegue: coloca este archivo en /api/chat.py y el chat.html en la raíz.
Vercel lo expone automáticamente en https://tu-app.vercel.app/api/chat
"""
import json
from http.server import BaseHTTPRequestHandler

import urllib.request
import urllib.error


class handler(BaseHTTPRequestHandler):
    def do_POST(self):
        length = int(self.headers.get("Content-Length", 0))
        try:
            payload = json.loads(self.rfile.read(length) or b"{}")
        except Exception:
            payload = {}

        base_url = (payload.get("base_url") or "").rstrip("/")
        api_key = payload.get("api_key") or ""
        body = payload.get("body") or {}
        body["stream"] = True

        if not base_url or not api_key:
            self._send_json(400, {"error": "Faltan base_url o api_key."})
            return

        req = urllib.request.Request(
            f"{base_url}/chat/completions",
            data=json.dumps(body).encode("utf-8"),
            headers={
                "Content-Type": "application/json",
                "Authorization": f"Bearer {api_key}",
            },
            method="POST",
        )

        try:
            upstream = urllib.request.urlopen(req, timeout=120)
        except urllib.error.HTTPError as exc:
            detail = exc.read().decode("utf-8", "replace")
            self._send_stream_error(f"HTTP {exc.code}: {detail[:600]}")
            return
        except Exception as exc:  # noqa: BLE001
            self._send_stream_error(str(exc))
            return

        self.send_response(200)
        self.send_header("Content-Type", "text/event-stream")
        self.send_header("Cache-Control", "no-cache")
        self.end_headers()
        try:
            while True:
                chunk = upstream.read(1024)
                if not chunk:
                    break
                self.wfile.write(chunk)
                self.wfile.flush()
        except Exception:
            pass

    def _send_json(self, status, obj):
        data = json.dumps(obj).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def _send_stream_error(self, message):
        self.send_response(200)
        self.send_header("Content-Type", "text/event-stream")
        self.end_headers()
        err = json.dumps({"error": message})
        self.wfile.write(f"data: {err}\n\n".encode("utf-8"))
        self.wfile.write(b"data: [DONE]\n\n")
