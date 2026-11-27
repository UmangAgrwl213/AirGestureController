# AirGestureController

AirGestureController is a computer vision project designed to control computer functions using hand gestures. It leverages MediaPipe for hand tracking and OpenCV for video processing.

## Project Overview

The project aims to provide a touchless interface by translating hand movements and gestures captured by a webcam into system commands (like mouse movement, clicks, or keyboard shortcuts) using PyAutoGUI.

### Main Technologies
- **Python**: Core programming language.
- **MediaPipe**: For high-fidelity hand and finger tracking.
- **OpenCV**: For real-time computer vision and image processing.
- **PyAutoGUI**: For controlling the mouse and keyboard based on detected gestures.
- **NumPy**: For mathematical operations on landmark coordinates.

### Architecture
- **Entry Points**: 
    - `launcher.py`: Recommended entry point. Checks MediaPipe compatibility and launches the selected interface.
    - `ui.py`: The "AirGesture Terminal" dashboard for configuration and control.
    - `main.py`: The core hand tracking and system control loop.
- **Modules**:
    - `modules/hand_tracking.py`: Encapsulates MediaPipe Hand tracking logic.
    - `modules/controller.py`: Logic for mapping detected gestures to system actions (Mouse, Hotkeys, Media).

## Building and Running

### Prerequisites
- **Python**: 3.10 or 3.11 (Recommended).
  - *Note*: This project pins MediaPipe 0.10.9 and uses its legacy `solutions` API.
- Webcam

### Setup (Recommended via `uv`)
1. Ensure `uv` is installed (`pip install uv`).
2. Create and prepare the environment:
   ```powershell
   uv venv --python 3.10
   uv pip install -r requirements.txt
   ```

### Execution
Launch the full dashboard:
```powershell
python launcher.py
```

To bypass the launcher (if in a compatible environment):
```powershell
python ui.py
```

The Docker build installs the fully pinned dependency set from
`requirements-docker.lock`. Update that lock when changing dependencies.
The base image is pinned by digest. When the system package layer is rebuilt,
`apt` uses the current Debian Bookworm repositories so it can pick up security
updates. System package versions can therefore vary between builds.

## Standalone Desktop Application

The project can be bundled into a standalone Windows executable that doesn't require a Python installation.

### Building the App
To rebuild the executable:
1. Ensure PyInstaller is installed: `pip install pyinstaller`
2. Run the build command: `pyinstaller AirGestureController.spec`

### Using the App
Run `AirGestureController.exe` from `dist/AirGestureController/` to open the
desktop dashboard. Configure the desktop Google OAuth environment variables
described in `DESIGN.md` before launching. The dashboard reads and saves
`config.json` in the working directory, so launch it from a writable directory
and place any existing configuration there.

## Development Conventions

- **Modularity**: New features should be added as modules within the `modules/` directory.
- **Class-Based Design**: Prefer encapsulating complex logic (like detection or control) within classes.
- **Documentation**: Use inline comments to explain logic, especially coordinate transformations and gesture definitions.
- **Citations**: Some parts of the code use `[cite: ...]` comments; maintain this style if following specific tutorials or documentation.

## TODO / Roadmap
- [ ] Implement gesture recognition logic in `modules/controller.py`.
- [ ] Integrate `PyAutoGUI` for mouse control (movement and clicks).
- [ ] Add support for multiple gestures (e.g., scrolling, volume control).
- [ ] Improve detection robustness in varying lighting conditions.
