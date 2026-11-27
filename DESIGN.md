# AirGesture: Design System & Architecture Spec

## 1. Aesthetic Vision: "Industrial Minimal"
The application moves away from generic consumer GUI patterns toward a high-density, tool-first aesthetic inspired by professional telemetry and terminal interfaces.

### Core Principles
- **Functional Density**: Information is prioritized over white space. Every pixel should serve a functional purpose.
- **Monospaced Hierarchy**: Use of **Consolas** or **Roboto Mono** to create a technical, "under-the-hood" atmosphere.
- **High Contrast Dark Mode**: Deep black backgrounds (#0A0A0A) with vivid primary accents (Electric Blue #3B8ED0) and status-driven colors (Success: #2ECC71, Warning: #F1C40F, Critical: #E74C3C).
- **Brutalist Borders**: Thin, sharp 1px borders (#333333) instead of soft shadows to define boundaries.

## 2. Technical Architecture

### A. The Kinematic Engine (`modules/engine.py`)
- **Physics**: Implementation of the **One Euro Filter** (1€ Filter). 
  - *Low Speed*: High smoothing to eliminate hand tremor jitter.
  - *High Speed*: Low smoothing to eliminate cursor lag during flick movements.
- **Multi-Threading**: The engine operates in a dedicated thread, emitting frames to the UI at 30-60 FPS without blocking interaction.
- **Temporal Analysis**: Gesture triggers use a "Frame-Window" debounce (2-frame minimum) to ensure intentionality.

### B. The Mapping Matrix (`ui.py`)
- **Master-Detail Layout**: A list of all supported gestures (Pinch, Fist, Victory, Palm, etc.) with immediate access to:
  - Action Type (Click, Hotkey, Press)
  - Parameter Value (Key name or Button index)
  - Macro Recorder (Listening mode)
  - Build Presets (Quick-apply standard actions)
- **Hot-Reloading**: Changes in the Matrix are written to `config.json` and immediately detected by the Engine's polling loop.

### C. The Compatibility Launcher (`launcher.py`)
- **Environment Check**: Verifies the MediaPipe legacy `solutions` API is importable.
- **Fallback**: Searches for Python 3.11 and then 3.10 when the selected interpreter is incompatible.
- **Interface Selection**: Starts the desktop UI by default or the optional web dashboard with `--web`.

### D. The Integrated Terminal
- **Purpose**: Real-time observability.
- **Style**: Green-on-Black scrolling textbox.
- **Log Levels**: 
  - `>>` (System Event)
  - `[!]` (Error/Warning)
  - `TRGR:` (Gesture Activation)

## 3. Gesture Library

| ID | Name | Detection Logic | Suggested Use |
|----|------|-----------------|---------------|
| 00 | PINCH_INDEX | Index-Thumb distance < threshold | Left Click |
| 01 | PINCH_MIDDLE | Middle-Thumb distance < threshold | Right Click |
| 02 | FIST | Sum(Fingers) == 0 | Show Desktop |
| 03 | SWIPE_UP/DOWN | Vertical velocity > threshold | Volume / Scrolling |
| 04 | VICTORY | [0, 1, 1, 0, 0] finger state | App Switcher |

## 4. Design Guidelines for Future UI Overhaul
- **Icons**: Use **Lucide-React** or **Heroicons** SVG paths.
- **Buttons**: Square corners (0-4px radius) for a rugged feel.
- **Feed Overlay**: Add a scan-line effect or minimal crosshair over the live camera feed.

## 5. Desktop Application (Primary)
The desktop application is the primary interface. Launch it with
`python launcher.py` (or `python ui.py` directly). Configure a Google OAuth
client of type **Desktop app** and the allowed account, then start the app:

```powershell
$env:GOOGLE_DESKTOP_CLIENT_ID = "<desktop-client-id>"
$env:GOOGLE_DESKTOP_CLIENT_SECRET = "<desktop-client-secret>"
$env:GOOGLE_ALLOWED_EMAILS = "<your-google-email>"
python ui.py
```

Select **SIGN IN WITH GOOGLE** to authenticate in the system browser; the app
returns through a temporary local callback. The desktop uses an explicit email
allowlist. After sign-in, choose **SIMULATION** for a camera-free preview or
**LIVE CAMERA** to run hand tracking and mapped system actions. The optional
web dashboard can be launched with `python launcher.py --web`.

The simulation feed animates without opening a camera or sending mouse or
keyboard input. Choose a gesture and select **EMULATE GESTURE** to preview the
gesture state and its analytics log entry.

## 6. Optional Docker Web Dashboard
Build the browser dashboard image with `docker build -f dockerfile -t air-gesture-controller .`
and run it with a configured Google OAuth client. The image pins the Debian
base digest and Python dependencies. A fresh system package layer resolves
packages from current Debian Bookworm repositories so it can pick up security
updates.

```powershell
docker run --rm -p 8000:8000 `
  -e SESSION_SECRET="<long-random-secret>" `
  -e SESSION_COOKIE_SECURE=false `
  -e GOOGLE_CLIENT_ID="<google-client-id>" `
  -e GOOGLE_CLIENT_SECRET="<google-client-secret>" `
  -e GOOGLE_ALLOWED_EMAILS="<your-google-email>" `
  -e GOOGLE_REDIRECT_URI="http://localhost:8000/auth/callback" `
  air-gesture-controller
```

Register the redirect URI in the Google OAuth client settings, set
`GOOGLE_ALLOWED_EMAILS` to the exact permitted address or comma-separated
addresses, then open `http://localhost:8000`. The app redirects directly to
Google sign-in; there is no local username/password page. `SESSION_SECRET` must
be at least 32 characters. `SESSION_COOKIE_SECURE` defaults to `true`; set it
to `false` only for local HTTP development, and use HTTPS in deployment.
The container runs a virtual X display and does not control the host desktop.
Camera access is not available unless a camera device is explicitly passed
through to the container. Store OAuth credentials and the session secret in
environment variables or a deployment secret manager; do not commit them.
Use a separate Google OAuth client of type **Web application** for the optional
web dashboard; its client ID, secret, and callback URI are distinct from the
desktop client's configuration.
