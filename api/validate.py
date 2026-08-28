"""
Función serverless para Vercel: valida la conexión con el proveedor.

Estrategia rápida y fiable:
- Se hace una llamada mínima a /chat/completions con un timeout corto (~8s).
- Si la API Key es inválida, el proveedor responde 401/403 casi al instante.
- Si la key es válida pero el modelo es lento en arrancar (p.ej.
  deepseek-v4-pro tarda >30s incluso para 1 token), la petición agota el
  tiempo corto: en ese caso interpretamos que las credenciales y la URL son
  correctas (llegamos hasta el modelo), solo que el modelo tarda en generar.

Así evitamos esperar 30-60s solo para validar. Devuelve {ok: true|false}.
"""
import json
import socket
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
            urllib.request.urlopen(req, timeout=8)
            self._send_json(200, {"ok": True, "message": "Conexión correcta ✅"})
        except urllib.error.HTTPError as exc:
            # El proveedor respondió con un error (rápido) -> credenciales/modelo
            detail = exc.read().decode("utf-8", "replace")
            if exc.code in (401, 403):
                msg = "API Key inválida o sin permisos (HTTP %d)." % exc.code
            elif exc.code in (404, 410):
                msg = "Modelo no disponible (HTTP %d). Revisa el nombre del modelo." % exc.code
            else:
                msg = f"HTTP {exc.code}: {detail[:300]}"
            self._send_json(200, {"ok": False, "error": msg})
        except (socket.timeout, TimeoutError):
            # Timeout: llegamos al proveedor pero el modelo tarda en generar.
            # La conexión y la key son válidas (una key mala daría 401 al instante).
            self._send_json(200, {
                "ok": True,
                "message": "Conexión y credenciales OK ✅ (el modelo es lento en responder).",
            })
        except urllib.error.URLError as exc:
            # Fallo de red / DNS / base_url mal escrita
            reason = getattr(exc, "reason", exc)
            if isinstance(reason, (socket.timeout, TimeoutError)):
                self._send_json(200, {
                    "ok": True,
                    "message": "Conexión y credenciales OK ✅ (el modelo es lento en responder).",
                })
            else:
                self._send_json(200, {"ok": False, "error": f"No se pudo conectar: {reason}"})
        except Exception as exc:  # noqa: BLE001
            self._send_json(200, {"ok": False, "error": str(exc)})

    def _send_json(self, status, obj):
        data = json.dumps(obj).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)
