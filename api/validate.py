"""
Función serverless para Vercel: valida la conexión con el proveedor.

El navegador llama a /api/validate con {base_url, api_key, model} y esta
función hace una llamada mínima al proveedor para comprobar que las
credenciales y el modelo funcionan. Devuelve {ok: true} o {ok: false, error}.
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
        model = payload.get("model") or ""

        if not base_url or not api_key or not model:
            self._send_json(200, {"ok": False, "error": "Faltan base_url, api_key o model."})
            return

        req = urllib.request.Request(
            f"{base_url}/chat/completions",
            data=json.dumps({
                "model": model,
                "messages": [{"role": "user", "content": "ping"}],
                "max_tokens": 1,
                "stream": False,
            }).encode("utf-8"),
            headers={
                "Content-Type": "application/json",
                "Authorization": f"Bearer {api_key}",
            },
            method="POST",
        )

        try:
            urllib.request.urlopen(req, timeout=30)
            self._send_json(200, {"ok": True, "message": "Conexión correcta ✅"})
        except urllib.error.HTTPError as exc:
            detail = exc.read().decode("utf-8", "replace")
            self._send_json(200, {"ok": False, "error": f"HTTP {exc.code}: {detail[:400]}"})
        except Exception as exc:  # noqa: BLE001
            self._send_json(200, {"ok": False, "error": str(exc)})

    def _send_json(self, status, obj):
        data = json.dumps(obj).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)
