# Repository Guidelines

## Project Structure & Module Organization
This repository is a Python desktop-computer-vision project for hand-gesture control. The desktop dashboard is the primary interface; the FastAPI dashboard is optional.

- `launcher.py`: compatibility launcher; starts the desktop app by default and the optional web dashboard with `--web`.
- `ui.py`: desktop dashboard, simulation/live-camera controls, and configuration UI.
- `server.py`: optional FastAPI web dashboard.
- `main.py`: standalone camera and gesture-control loop.
- `modules/`: reusable components:
  - `hand_tracking.py` for landmark detection.
  - `controller.py` for gesture-to-action behavior.
  - `engine.py` for the live camera engine.
  - `google_auth.py` for desktop Google sign-in.
  - `simulation.py` for the camera-free preview.
- `assets/`: static project assets (images, docs, or reference files).

Keep reusable runtime logic in `modules/` and keep top-level scripts thin.

## Build, Test, and Development Commands
- Install dependencies: `pip install -r requirements.txt`
- Start the desktop app: `python launcher.py`
- Start the optional web dashboard: `python launcher.py --web`

Configure Google OAuth desktop credentials and `GOOGLE_ALLOWED_EMAILS` before using the desktop app. The web dashboard additionally requires its web OAuth credentials and `SESSION_SECRET`; see `DESIGN.md`.

## Coding Style & Naming Conventions
- Follow PEP 8 with 4-space indentation.
- Use `snake_case` for functions/variables, `PascalCase` for classes, lowercase module names.
- Keep functions focused; move reusable logic from scripts into `modules/`.
- Prefer explicit imports and short, descriptive names (`cam_index`, `lm_list`, `detector`).

If you add formatting/lint tooling, prefer `black` and `ruff` and document any new commands here.

## Testing Guidelines
Automated tests live under `tests/` and use `unittest`:

Run them with: `python -m unittest discover -s tests -v`

For camera-dependent behavior, include manual verification steps in PR notes (device, OS, camera index used).

## Commit & Pull Request Guidelines
Git history is currently minimal, so use Conventional Commits going forward:

- `feat: add pinch gesture smoothing`
- `fix: handle camera read failure on startup`
- `docs: update launcher instructions`

PRs should include:
- Clear summary of behavior changes and affected files.
- Linked issue (if available).
- Manual test notes (command run, expected vs. actual behavior).
- Short demo screenshot/GIF for UI or gesture-flow changes.

## Security & Configuration Tips
- Do not commit virtual environments, secrets, or local machine paths.
- Pin critical dependency versions when reproducibility issues appear (especially `mediapipe`).
- Validate platform-specific behavior (Windows camera/device permissions) before release.
