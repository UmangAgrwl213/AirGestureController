import argparse
import subprocess
import sys


def compatible_command(python_command, web_mode):
    if web_mode:
        return python_command + [
            "-m",
            "uvicorn",
            "server:app",
            "--host",
            "127.0.0.1",
            "--port",
            "8000",
        ]
    return python_command + ["ui.py"]


def check_mediapipe():
    try:
        import mediapipe as mp
        _ = mp.solutions.hands
        return True
    except (ImportError, AttributeError):
        return False

def main():
    parser = argparse.ArgumentParser(description="Launch AirGesture desktop or web UI.")
    parser.add_argument(
        "--web",
        action="store_true",
        help="Launch the optional local web dashboard instead of the desktop app.",
    )
    args = parser.parse_args()
    interface = "web dashboard" if args.web else "desktop app"
    print(f"--- AirGesture {interface.title()} Launcher ---")
    
    # 1. Environment Check
    if not check_mediapipe():
        print("\nERROR: Incompatible Python environment detected.")
        print("MediaPipe legacy 'solutions' are unavailable in this Python environment.")
        
        print("\nAttempting to locate compatible Python 3.10/3.11...")
        for ver in ["3.11", "3.10"]:
            try:
                # Check if this specific version is available and compatible
                result = subprocess.run(["py", f"-{ver}", "-c", "import mediapipe as mp; _ = mp.solutions.hands"], 
                                         capture_output=True, text=True)
                if result.returncode == 0:
                    print(f"Found compatible Python {ver}. Starting selected interface...")
                    subprocess.run(compatible_command(["py", f"-{ver}"], args.web))
                    return
            except FileNotFoundError:
                continue
        
        print("\nCould not find a compatible environment automatically.")
        print("Please use Python 3.10 or 3.11.")
        input("\nPress Enter to exit...")
        return

    if args.web:
        print("Starting the optional web dashboard at http://127.0.0.1:8000")
    else:
        print("Starting the desktop dashboard...")
    subprocess.run(compatible_command([sys.executable], args.web))


if __name__ == "__main__":
    main()
