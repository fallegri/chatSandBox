"""
Servidor local para Mi Chat IA.

Actúa como proxy entre el navegador y el proveedor de IA (Nvidia, OpenAI, etc.)
para evitar el problema de CORS que ocurre al abrir el HTML como archivo local.

El navegador habla con este servidor (mismo origen -> sin CORS) y este servidor
reenvía la petición al proveedor.

Uso:
    pip install -r requirements.txt
    python server.py
    # Abre http://localhost:8000 en tu navegador
"""
import json
import os

import httpx
from fastapi import FastAPI, Request
from fastapi.responses import FileResponse, JSONResponse, StreamingResponse

app = FastAPI(title="Mi Chat IA")

HERE = os.path.dirname(os.path.abspath(__file__))
TIMEOUT = httpx.Timeout(120.0, connect=15.0)


@app.get("/")
async def index():
    """Sirve la interfaz del chat."""
    return FileResponse(os.path.join(HERE, "chat.html"))


def _extract(payload: dict):
    """Saca base_url, api_key y el cuerpo a reenviar del payload del cliente."""
    base_url = (payload.get("base_url") or "").rstrip("/")
    api_key = payload.get("api_key") or ""
    body = payload.get("body") or {}
    return base_url, api_key, body


@app.post("/api/validate")
async def validate(request: Request):
    """
    Prueba la conexión con el proveedor haciendo una llamada mínima.
    Devuelve {ok: true} o {ok: false, error: "..."}.
    """
    payload = await request.json()
    base_url, api_key, _ = _extract(payload)
    model = payload.get("model") or ""

    if not base_url:
        return JSONResponse({"ok": False, "error": "Falta la Base URL."}, status_code=400)
    if not api_key:
        return JSONResponse({"ok": False, "error": "Falta la API Key."}, status_code=400)
    if not model:
        return JSONResponse({"ok": False, "error": "Falta el modelo."}, status_code=400)

    try:
        async with httpx.AsyncClient(timeout=TIMEOUT) as client:
            resp = await client.post(
                f"{base_url}/chat/completions",
                headers={
                    "Content-Type": "application/json",
                    "Authorization": f"Bearer {api_key}",
                },
                json={
                    "model": model,
                    "messages": [{"role": "user", "content": "ping"}],
                    "max_tokens": 1,
                    "stream": False,
                },
            )
        if resp.status_code == 200:
            return {"ok": True, "message": "Conexión correcta ✅"}
        return JSONResponse(
            {"ok": False, "error": f"HTTP {resp.status_code}: {resp.text[:400]}"},
            status_code=200,
        )
    except Exception as exc:  # noqa: BLE001
        return JSONResponse({"ok": False, "error": str(exc)}, status_code=200)


@app.post("/api/chat")
async def chat(request: Request):
    """
    Proxy de streaming hacia el proveedor. Reenvía el cuerpo tal cual y
    transmite la respuesta SSE de vuelta al navegador.
    """
    payload = await request.json()
    base_url, api_key, body = _extract(payload)

    if not base_url or not api_key:
        return JSONResponse(
            {"error": "Faltan base_url o api_key."}, status_code=400
        )

    body["stream"] = True

    async def event_stream():
        try:
            async with httpx.AsyncClient(timeout=TIMEOUT) as client:
                async with client.stream(
                    "POST",
                    f"{base_url}/chat/completions",
                    headers={
                        "Content-Type": "application/json",
                        "Authorization": f"Bearer {api_key}",
                    },
                    json=body,
                ) as resp:
                    if resp.status_code != 200:
                        detail = (await resp.aread()).decode("utf-8", "replace")
                        err = {"error": f"HTTP {resp.status_code}: {detail[:600]}"}
                        yield f"data: {json.dumps(err)}\n\n"
                        yield "data: [DONE]\n\n"
                        return
                    async for chunk in resp.aiter_raw():
                        if chunk:
                            yield chunk.decode("utf-8", "replace")
        except Exception as exc:  # noqa: BLE001
            err = {"error": str(exc)}
            yield f"data: {json.dumps(err)}\n\n"
            yield "data: [DONE]\n\n"

    return StreamingResponse(event_stream(), media_type="text/event-stream")


if __name__ == "__main__":
    import uvicorn

    port = int(os.environ.get("PORT", "8000"))
    print(f"\n  Mi Chat IA corriendo en:  http://localhost:{port}\n")
    uvicorn.run(app, host="127.0.0.1", port=port)
