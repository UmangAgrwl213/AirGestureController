import cv2
import json
import os
import time
import asyncio
import logging
import re
import threading
from contextlib import asynccontextmanager
from typing import Optional
from authlib.integrations.starlette_client import OAuth
from fastapi import Depends, FastAPI, HTTPException, Request
from fastapi.responses import RedirectResponse, StreamingResponse
from fastapi.templating import Jinja2Templates
from pydantic import BaseModel, field_validator
from modules.config_io import write_json_atomic
from modules.engine import GestureEngine
from starlette.middleware.sessions import SessionMiddleware


class GlobalState:
    engine: Optional[GestureEngine] = None
    event_loop: Optional[asyncio.AbstractEventLoop] = None
    event_queues: set[asyncio.Queue] = set()
    last_heartbeat: Optional[float] = None
    shutdown_flag = False


state = GlobalState()


@asynccontextmanager
async def lifespan(_app):
    state.event_loop = asyncio.get_running_loop()
    state.event_queues = set()
    state.shutdown_flag = False
    try:
        yield
    finally:
        if state.engine:
            state.engine.stop()
        state.event_queues.clear()
        state.event_loop = None


app = FastAPI(title="AirGesture Professional Web", lifespan=lifespan)

session_secret = os.environ.get("SESSION_SECRET")
if not session_secret or len(session_secret) < 32:
    raise RuntimeError("Set SESSION_SECRET to a random value of at least 32 characters.")

session_cookie_secure = os.environ.get("SESSION_COOKIE_SECURE", "true").lower()
if session_cookie_secure not in {"true", "false"}:
    raise RuntimeError("SESSION_COOKIE_SECURE must be either 'true' or 'false'.")

google_allowed_emails = frozenset(
    email.strip().casefold()
    for email in os.environ.get("GOOGLE_ALLOWED_EMAILS", "").split(",")
    if email.strip()
)
if not google_allowed_emails:
    raise RuntimeError("Set GOOGLE_ALLOWED_EMAILS to the permitted Google email address(es).")

google_client_id = os.environ.get("GOOGLE_CLIENT_ID")
google_client_secret = os.environ.get("GOOGLE_CLIENT_SECRET")
google_redirect_uri = os.environ.get("GOOGLE_REDIRECT_URI")

app.add_middleware(
    SessionMiddleware,
    secret_key=session_secret,
    same_site="lax",
    https_only=session_cookie_secure == "true",
    max_age=60 * 60 * 24 * 7,
)

oauth = OAuth()
oauth.register(
    name="google",
    server_metadata_url="https://accounts.google.com/.well-known/openid-configuration",
    client_id=google_client_id,
    client_secret=google_client_secret,
    client_kwargs={"scope": "openid email profile"},
)

# Setup for frontend
templates = Jinja2Templates(directory="templates")
if not os.path.exists("templates"):
    os.makedirs("templates")

def monitor_heartbeat():
    """Background task to check if the browser is still alive."""
    while not state.shutdown_flag:
        last_heartbeat = state.last_heartbeat
        if last_heartbeat is not None and time.time() - last_heartbeat > 300:
            print("\n[!] NO_HEARTBEAT_DETECTED: Browser closed or disconnected.")
            print("[!] SHUTTING_DOWN_BIO_LINK...")
            if state.engine:
                state.engine.stop()
            state.shutdown_flag = True
            # Force exit after a small delay
            time.sleep(1)
            os._exit(0)
        time.sleep(2)

# Start heartbeat monitor
threading.Thread(target=monitor_heartbeat, daemon=True).start()

async def require_user(request: Request):
    user = request.session.get("user")
    if not user:
        raise HTTPException(status_code=401, detail="Google authentication required.")
    return user

def engine_callback(message, source_engine=None):
    loop = state.event_loop
    if loop is None or loop.is_closed():
        logging.getLogger(__name__).warning(
            "Dropping engine event because the web event loop is unavailable."
        )
        return
    loop.call_soon_threadsafe(_handle_engine_event, message, source_engine)

class ConfigModel(BaseModel):
    settings: dict
    mappings: dict[str, dict]

    @field_validator("mappings")
    @classmethod
    def validate_mapping_names(cls, mappings):
        if len(mappings) > 128:
            raise ValueError("A maximum of 128 gesture mappings is allowed.")
        if any(
            not re.fullmatch(r"[a-z0-9_]{1,64}", name)
            for name in mappings
        ):
            raise ValueError("Gesture mapping names must use lowercase letters, digits, and underscores.")
        return mappings


def _broadcast_engine_event(message):
    for event_queue in tuple(state.event_queues):
        event_queue.put_nowait(message)


def _handle_engine_event(message, source_engine):
    if source_engine is not None and source_engine is not state.engine:
        return
    if message == "ENGINE_RESOURCES_RELEASED":
        state.engine = None
    _broadcast_engine_event(message)

@app.get("/auth/login")
async def google_login(request: Request):
    if not google_client_id or not google_client_secret or not google_redirect_uri:
        raise HTTPException(
            status_code=503,
            detail=(
                "Set GOOGLE_CLIENT_ID, GOOGLE_CLIENT_SECRET, and GOOGLE_REDIRECT_URI "
                "to enable Google sign-in."
            ),
        )
    return await oauth.google.authorize_redirect(request, google_redirect_uri)

@app.get("/auth/callback", name="google_callback")
async def google_callback(request: Request):
    if request.query_params.get("error"):
        raise HTTPException(status_code=401, detail="Google sign-in was not completed.")

    token = await oauth.google.authorize_access_token(request)
    user_info = token.get("userinfo")
    email = user_info.get("email") if user_info else None
    if (
        not user_info
        or not user_info.get("sub")
        or not isinstance(email, str)
        or user_info.get("email_verified") is not True
    ):
        raise HTTPException(status_code=403, detail="Google did not verify this account.")

    if email.casefold() not in google_allowed_emails:
        raise HTTPException(status_code=403, detail="This Google account is not permitted.")

    request.session["user"] = {
        "sub": user_info["sub"],
        "email": email,
        "name": user_info.get("name") or email,
    }
    return RedirectResponse("/", status_code=303)

@app.post("/auth/logout")
async def logout(request: Request):
    if state.engine:
        state.engine.stop()
        state.engine = None
    request.session.clear()
    return RedirectResponse("/auth/login", status_code=303)

@app.get("/")
async def index(request: Request):
    user = request.session.get("user")
    if not user:
        return RedirectResponse("/auth/login", status_code=303)
    state.last_heartbeat = time.time() # Reset on load
    return templates.TemplateResponse(request, "index.html", {"user": user})

@app.post("/heartbeat")
async def heartbeat(user: dict = Depends(require_user)):
    state.last_heartbeat = time.time()
    return {"status": "alive"}

@app.get("/config")
async def get_config(user: dict = Depends(require_user)):
    if os.path.exists("config.json"):
        with open("config.json", "r") as f:
            return json.load(f)
    return {"settings": {"smoothing": 7, "camera_id": 1}, "mappings": {}}

@app.post("/config")
async def save_config(config: ConfigModel, user: dict = Depends(require_user)):
    write_json_atomic("config.json", config.model_dump())
    if state.engine:
        state.engine.smoothing = config.settings.get("smoothing", 7)
    return {"status": "success"}

def gen_frames():
    while True:
        if state.engine and state.engine.running:
            frame = state.engine.get_frame()
            if frame is not None:
                ret, buffer = cv2.imencode('.jpg', frame)
                frame_bytes = buffer.tobytes()
                yield (b'--frame\r\n'
                       b'Content-Type: image/jpeg\r\n\r\n' + frame_bytes + b'\r\n')
        else:
            time.sleep(0.1)
        time.sleep(0.03)

@app.get("/video_feed")
async def video_feed(user: dict = Depends(require_user)):
    return StreamingResponse(gen_frames(), media_type="multipart/x-mixed-replace; boundary=frame")

@app.post("/engine/toggle")
async def toggle_engine(user: dict = Depends(require_user)):
    if state.engine is None or not state.engine.is_alive():
        with open("config.json", "r") as f:
            data = json.load(f)
            cam_id = data.get("settings", {}).get("camera_id", 1)
            smooth = data.get("settings", {}).get("smoothing", 7)
        engine = GestureEngine(camera_id=cam_id, smoothing=smooth)
        engine.callback = lambda message: engine_callback(message, engine)
        state.engine = engine
        engine.start()
        return {"status": "starting"}
    else:
        engine = state.engine
        state.engine = None
        engine.stop()
        return {"status": "stopped"}

@app.get("/events")
async def event_stream(user: dict = Depends(require_user)):
    if state.event_loop is None:
        raise HTTPException(status_code=503, detail="Engine event stream is unavailable.")
    event_queue = asyncio.Queue()
    state.event_queues.add(event_queue)

    async def event_generator():
        try:
            while True:
                message = await event_queue.get()
                yield f"data: {message}\n\n"
        finally:
            state.event_queues.discard(event_queue)

    return StreamingResponse(event_generator(), media_type="text/event-stream")

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="127.0.0.1", port=8000)
