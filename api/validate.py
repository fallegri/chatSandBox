"""
Función serverless para Vercel: valida la conexión con el proveedor.

El navegador llama a /api/validate con {base_url, api_key, model}. La función
hace una llamada mínima a /chat/completions (max_tokens=1) para comprobar de
verdad que la API Key es válida y que el modelo funciona. Devuelve
{ok: true} o {ok: false, error}.

Nota: se usa /chat/completions (no /models) porque en algunos proveedores
(como Nvidia) /models es público y responde igual con una key inválida, con
lo que no serviría para validar credenciales.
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
                "messages": [{"role": "user", "content": "hi"}],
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
            urllib.request.urlopen(req, timeout=55)
            self._send_json(200, {"ok": True, "message": "Conexión correcta ✅"})
        except urllib.error.HTTPError as exc:
            detail = exc.read().decode("utf-8", "replace")
            if exc.code in (401, 403):
                msg = "API Key inválida o sin permisos (HTTP %d)." % exc.code
            elif exc.code == 404:
                msg = "Modelo no encontrado (HTTP 404). Revisa el nombre del modelo."
            else:
                msg = f"HTTP {exc.code}: {detail[:300]}"
            self._send_json(200, {"ok": False, "error": msg})
        except Exception as exc:  # noqa: BLE001
            self._send_json(200, {
                "ok": False,
                "error": f"{exc} (el modelo puede ser muy lento; prueba a enviar un mensaje directamente).",
            })

    def _send_json(self, status, obj):
        data = json.dumps(obj).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)
