# Mi Chat IA

Un chat estilo ChatGPT que funciona con cualquier proveedor compatible con la API
de OpenAI (Nvidia, OpenAI, etc.). Tú pones tu propia API Key.

## ¿Por qué hay un proxy? (el problema del CORS)

Si abres `chat.html` directamente con doble clic (`file://`), el navegador bloquea
las llamadas a la API por seguridad (CORS): verás `Failed to fetch` o
`blocked by CORS policy`. Esto **no** se puede arreglar solo con HTML.

La solución es un pequeño **proxy**: el navegador habla con el proxy (mismo origen,
sin CORS) y el proxy reenvía la petición al proveedor. Hay dos formas de usarlo:
en tu escritorio con Python, o desplegado en Vercel.

---

## 🚀 Desplegar en Vercel

La estructura del repo ya está lista para Vercel:

```
chatSandBox/
├── chat.html            # La interfaz (se sirve en la raíz "/")
├── vercel.json          # Reescribe "/" -> "/chat.html"
├── .python-version      # Fija Python 3.12 para las funciones
├── requirements.txt     # Vacío: las funciones solo usan la stdlib
└── api/
    ├── chat.py          # Proxy de streaming  -> /api/chat
    └── validate.py      # Validar conexión    -> /api/validate
```

### Opción 1 — Desde la web de Vercel (más fácil)
1. Ve a [vercel.com](https://vercel.com) e inicia sesión con GitHub.
2. **Add New… → Project** e importa el repo `fallegri/chatSandBox`.
3. Deja la configuración por defecto y pulsa **Deploy**.
4. Abre la URL que te da Vercel (ej. `https://chat-sand-box.vercel.app`).

### Opción 2 — Con la CLI
```bash
npm i -g vercel
vercel          # despliegue de previsualización
vercel --prod   # despliegue a producción
```

Una vez desplegado:
1. Abre tu URL de Vercel.
2. Clic en **⚙ Configuración**, elige proveedor y pega tu **API Key**.
3. Pulsa **🔌 Validar conexión** (usa `/api/validate`).
4. Escribe y pulsa **Enter**. La respuesta llega en streaming vía `/api/chat`.

> El HTML detecta que corre bajo `https://` y enruta automáticamente por el proxy,
> así que **no hay CORS**. Tu API Key viaja del navegador a tu función de Vercel,
> que la reenvía al proveedor (no se guarda en el servidor).

---

## 💻 Ejecutar en tu escritorio (alternativa sin Vercel)

Requiere Python 3.10+.

```bash
pip install -r requirements-local.txt
python server.py
```

Abre **http://localhost:8000**. El servidor local (FastAPI) sirve el HTML y hace
de proxy igual que en Vercel.

---

## Archivos

| Archivo                  | Para qué                                              |
|--------------------------|-------------------------------------------------------|
| `chat.html`              | La interfaz completa (UI + lógica).                   |
| `api/chat.py`            | Proxy de streaming (Vercel).                          |
| `api/validate.py`        | Validación de conexión (Vercel).                      |
| `vercel.json`            | Rutas de Vercel.                                      |
| `.python-version`        | Versión de Python para las funciones de Vercel.       |
| `requirements.txt`       | Vacío (las funciones usan solo la stdlib).            |
| `server.py`              | Servidor local FastAPI (escritorio).                  |
| `requirements-local.txt` | Dependencias del servidor local.                      |

## Seguridad

- Tu API Key se guarda **solo en tu navegador** (localStorage) y se envía únicamente
  al proxy (local o de Vercel), que la reenvía al proveedor.
- Nunca la subas a un repositorio público.
