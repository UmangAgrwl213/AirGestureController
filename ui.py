import customtkinter as ctk
import json
import os
import queue
import sys
import cv2
import threading
from datetime import datetime
from PIL import Image
from tkinter import messagebox
from modules.config_io import write_json_atomic
from modules.engine import GestureEngine
from modules.google_auth import GoogleAuthenticationError, authenticate_google_user
from modules.simulation import GestureSimulation

# --- HIGH-FIDELITY DESIGN TOKENS (The "A" Tier) ---
COLORS = {
    "background": "#08090A",       # Absolute Matte Obsidian
    "sidebar": "#040506",          # Deepest Black
    "surface": "#121417",          # Slightly elevated surface
    "surface_glass": "#1A1D21",    # Glassmorphism base
    "accent_primary": "#A8C3B0",   # Premium Desaturated Sage
    "accent_secondary": "#D4A373", # Brushed Copper
    "accent_glow": "#4C6B5F",      # Deep accent glow
    "text_h1": "#FFFFFF",
    "text_body": "#9BA3AF",
    "text_muted": "#6B7280",
    "border_subtle": "#21262D",
    "status_active": "#52B788",
    "status_error": "#E63946"
}

# Layout constants for the "Rhythm"
P_SM = 8
P_MD = 16
P_LG = 32
RADIUS = 12

class GlassCard(ctk.CTkFrame):
    """Custom high-fidelity card with simulated glassmorphism and subtle lighting."""
    def __init__(self, parent, title="", **kwargs):
        super().__init__(parent, fg_color=COLORS["surface"], 
                         border_color=COLORS["border_subtle"], border_width=1, 
                         corner_radius=RADIUS, **kwargs)
        if title:
            header_frame = ctk.CTkFrame(self, fg_color="transparent")
            header_frame.pack(fill="x", padx=P_MD, pady=(P_MD, 0))
            
            # Subtle accent indicator
            ctk.CTkLabel(header_frame, text="┃", text_color=COLORS["accent_primary"], 
                          font=("Consolas", 18, "bold")).pack(side="left")
            
            self.title_label = ctk.CTkLabel(header_frame, text=title.upper(), 
                                            font=("Rajdhani", 14, "bold") if sys.platform != "win32" else ("Consolas", 12, "bold"),
                                            text_color=COLORS["text_h1"])
            self.title_label.pack(side="left", padx=P_SM)

class DashboardPage(ctk.CTkFrame):
    def __init__(self, parent, controller):
        super().__init__(parent, fg_color="transparent")
        self.controller = controller
        self.pending_logs = []
        self.typing_log = False
        self.setup_ui()

    def setup_ui(self):
        self.grid_columnconfigure(0, weight=1)
        self.grid_rowconfigure(0, weight=1)

        self.container = ctk.CTkFrame(self, fg_color="transparent")
        self.container.grid(row=0, column=0, sticky="nsew", padx=P_LG, pady=P_LG)
        self.container.grid_columnconfigure(0, weight=3)
        self.container.grid_columnconfigure(1, weight=1)
        self.container.grid_rowconfigure(0, weight=3)
        self.container.grid_rowconfigure(1, weight=1)

        # 1. Main View (Sensor Analytics)
        self.monitor_card = GlassCard(self.container, title="Sensor Stream")
        self.monitor_card.grid(row=0, column=0, sticky="nsew", padx=(0, P_MD), pady=(0, P_MD))
        
        self.cam_label = ctk.CTkLabel(self.monitor_card, text="SIGN IN TO START THE ENGINE",
                                       font=("Consolas", 14), text_color=COLORS["text_body"])
        self.cam_label.pack(expand=True, fill="both", padx=P_MD, pady=P_MD)

        # 2. Control Module
        self.ctrl_card = GlassCard(self.container, title="Engine Controls")
        self.ctrl_card.grid(row=0, column=1, sticky="nsew", pady=(0, P_MD))

        # Status readout
        self.status_frame = ctk.CTkFrame(self.ctrl_card, fg_color="#0A0B0D", corner_radius=6)
        self.status_frame.pack(fill="x", padx=P_MD, pady=P_MD)
        
        self.status_dot = ctk.CTkLabel(self.status_frame, text="●", text_color=COLORS["status_error"], font=("Consolas", 20))
        self.status_dot.pack(side="left", padx=(12, 8), pady=12)
        
        self.status_text = ctk.CTkLabel(self.status_frame, text="GOOGLE_AUTH_REQUIRED",
                                         font=("Consolas", 12, "bold"), text_color=COLORS["text_h1"])
        self.status_text.pack(side="left", pady=12)

        self.engine_mode_var = ctk.StringVar(value="SIMULATION")
        self.engine_mode_menu = ctk.CTkComboBox(
            self.ctrl_card,
            values=["SIMULATION", "LIVE CAMERA"],
            variable=self.engine_mode_var,
            command=self.controller.update_engine_mode,
            state="disabled",
            font=("Consolas", 11),
            fg_color=COLORS["sidebar"],
            border_color=COLORS["border_subtle"],
        )
        self.engine_mode_menu.pack(fill="x", padx=P_MD, pady=(0, P_SM))

        self.launch_btn = ctk.CTkButton(self.ctrl_card, text="START SIMULATION",
                                        command=self.controller.toggle_engine, 
                                        state="disabled",
                                        height=60, corner_radius=RADIUS, 
                                        fg_color=COLORS["accent_primary"],
                                        text_color=COLORS["sidebar"],
                                        hover_color=COLORS["accent_glow"],
                                        font=("Consolas", 14, "bold"))
        self.launch_btn.pack(fill="x", padx=P_MD, pady=P_MD)

        self.sim_gesture_var = ctk.StringVar(value="open_palm")
        self.sim_gesture_menu = ctk.CTkComboBox(
            self.ctrl_card,
            values=list(GestureSimulation.gestures),
            variable=self.sim_gesture_var,
            state="disabled",
            font=("Consolas", 11),
            fg_color=COLORS["sidebar"],
            border_color=COLORS["border_subtle"],
        )
        self.sim_gesture_menu.pack(fill="x", padx=P_MD, pady=(0, P_SM))
        self.simulate_btn = ctk.CTkButton(
            self.ctrl_card,
            text="EMULATE GESTURE",
            command=self.controller.simulate_gesture,
            state="disabled",
            height=36,
            fg_color="transparent",
            border_width=1,
            border_color=COLORS["accent_secondary"],
            text_color=COLORS["accent_secondary"],
            hover_color=COLORS["surface_glass"],
            font=("Consolas", 11, "bold"),
        )
        self.simulate_btn.pack(fill="x", padx=P_MD, pady=(0, P_MD))

        # 3. Log Module (The Bottom "Drawer")
        self.log_card = GlassCard(self.container, title="Real-Time Analytics")
        self.log_card.grid(row=1, column=0, columnspan=2, sticky="nsew")
        
        self.log_text = ctk.CTkTextbox(self.log_card, font=("Consolas", 11), 
                                        fg_color="transparent", text_color=COLORS["accent_primary"])
        self.log_text.pack(fill="both", expand=True, padx=P_MD, pady=P_SM)
        self.log_text.insert("end", ">> SYSTEM::READY_FOR_BIO_LINK\n")
        self.log_text.configure(state="disabled")

    def log(self, message):
        self.pending_logs.append(f">> {message}\n")
        if not self.typing_log:
            self.typing_log = True
            self._type_next_log()

    def _type_next_log(self, character_index=0):
        if not self.pending_logs:
            self.typing_log = False
            return

        message = self.pending_logs[0]
        if character_index >= len(message):
            self.pending_logs.pop(0)
            self.after(0, self._type_next_log)
            return

        self.log_text.configure(state="normal")
        self.log_text.insert("end", message[character_index])
        self.log_text.see("end")
        self.log_text.configure(state="disabled")
        self.after(5, lambda: self._type_next_log(character_index + 1))

class GesturesPage(ctk.CTkFrame):
    def __init__(self, parent, controller):
        super().__init__(parent, fg_color="transparent")
        self.controller = controller
        
        base_gestures = GestureSimulation.gestures
        self.gestures = []
        for g in base_gestures:
            self.gestures.append(f"{g}_right")
            self.gestures.append(f"{g}_left")
        self.setup_ui()

    def setup_ui(self):
        self.grid_columnconfigure(0, weight=1)
        self.grid_rowconfigure(1, weight=1)

        header = ctk.CTkFrame(self, fg_color="transparent")
        header.grid(row=0, column=0, sticky="ew", padx=P_LG, pady=P_LG)
        ctk.CTkLabel(header, text="MAPPING_ARCHITECTURE", font=("Consolas", 28, "bold"), text_color=COLORS["text_h1"]).pack(side="left")
        
        self.matrix_card = GlassCard(self, title="Macro Definitions")
        self.matrix_card.grid(row=1, column=0, sticky="nsew", padx=P_LG, pady=(0, P_LG))

        self.scroll_frame = ctk.CTkScrollableFrame(self.matrix_card, fg_color="transparent")
        self.scroll_frame.pack(fill="both", expand=True, padx=P_SM, pady=P_SM)
        self.scroll_frame.grid_columnconfigure(2, weight=1)

        self.ui_elements = {}
        for i, gesture in enumerate(self.gestures):
            name = gesture.replace("_", " ").upper()
            row = ctk.CTkFrame(self.scroll_frame, fg_color="transparent")
            row.grid(row=i, column=0, columnspan=6, sticky="ew", pady=2)
            row.grid_columnconfigure(2, weight=1)

            ctk.CTkLabel(row, text=f"{i:02d}", font=("Consolas", 10), text_color=COLORS["text_muted"]).grid(row=0, column=0, padx=10)
            ctk.CTkLabel(row, text=name, font=("Consolas", 11, "bold"), width=180, anchor="w", text_color=COLORS["text_h1"]).grid(row=0, column=1, padx=5)

            config = self.controller.mappings.get(gesture, {"action": "press", "key": "space"})
            action_var = ctk.StringVar(value=config.get("action", "press"))
            cb = ctk.CTkComboBox(row, values=["click", "hotkey", "press", "scroll", "drag"], variable=action_var, 
                                 width=100, font=("Consolas", 11), fg_color=COLORS["sidebar"], border_color=COLORS["border_subtle"],
                                 command=lambda action, g=gesture: self.controller.update_mapping_action(g, action))
            cb.grid(row=0, column=2, padx=2, sticky="w")

            val_var = ctk.StringVar(value=self.get_config_val(config))
            ent = ctk.CTkEntry(row, textvariable=val_var, width=140, font=("Consolas", 11),
                               fg_color=COLORS["sidebar"], border_color=COLORS["border_subtle"])
            ent.grid(row=0, column=3, padx=5)
            val_var.trace_add(
                "write",
                lambda *args, g=gesture, var=val_var: self.controller.update_mapping_val(g, var.get()),
            )

            rec_btn = ctk.CTkButton(row, text="CAPTURE", width=60, height=28, font=("Consolas", 10, "bold"), 
                                     fg_color="transparent", border_width=1, border_color=COLORS["accent_secondary"],
                                     text_color=COLORS["accent_secondary"], hover_color="#2A1A1A",
                                     command=lambda g=gesture: self.start_recording(g))
            rec_btn.grid(row=0, column=4, padx=5)

            enabled_var = ctk.BooleanVar(value=gesture in self.controller.mappings)
            enabled_switch = ctk.CTkSwitch(
                row,
                text="ACTIVE",
                variable=enabled_var,
                width=76,
                font=("Consolas", 9, "bold"),
                progress_color=COLORS["accent_primary"],
                command=lambda g=gesture: self.toggle_mapping(g),
            )
            enabled_switch.grid(row=0, column=5, padx=(5, 10))

            self.ui_elements[gesture] = {
                "action": action_var,
                "value": val_var,
                "action_widget": cb,
                "value_widget": ent,
                "rec_btn": rec_btn,
                "enabled": enabled_var,
            }
            self.set_mapping_controls(gesture, enabled_var.get())

    def set_mapping_controls(self, gesture, enabled):
        state = "normal" if enabled else "disabled"
        elements = self.ui_elements[gesture]
        elements["action_widget"].configure(state=state)
        elements["value_widget"].configure(state=state)
        elements["rec_btn"].configure(state=state)

    def toggle_mapping(self, gesture):
        enabled = self.ui_elements[gesture]["enabled"].get()
        self.set_mapping_controls(gesture, enabled)
        self.controller.set_mapping_enabled(gesture, enabled)

    def get_config_val(self, config):
        a = config.get("action")
        if a in {"click", "drag"}:
            return str(config.get("button", "left"))
        if a == "hotkey":
            return ",".join(config.get("keys", []))
        if a == "scroll":
            return str(config.get("amount", 100))
        return str(config.get("key", ""))

    def start_recording(self, gesture):
        if hasattr(self, 'recording_for') and self.recording_for:
            self.ui_elements[self.recording_for]["rec_btn"].configure(text="CAPTURE", fg_color="transparent")
        self.recording_for = gesture
        self.ui_elements[gesture]["rec_btn"].configure(text="LISTENING", fg_color="#301A10")
        self.focus_set()

    def handle_keypress(self, key_name):
        if hasattr(self, 'recording_for') and self.recording_for:
            self.ui_elements[self.recording_for]["value"].set(key_name)
            self.ui_elements[self.recording_for]["action"].set("press")
            self.ui_elements[self.recording_for]["rec_btn"].configure(text="CAPTURE", fg_color="transparent")
            self.recording_for = None
            self.controller.save_mappings()

class SettingsPage(ctk.CTkFrame):
    def __init__(self, parent, controller):
        super().__init__(parent, fg_color="transparent")
        self.controller = controller
        self.setup_ui()

    def setup_ui(self):
        self.grid_columnconfigure(0, weight=1)
        ctk.CTkLabel(self, text="ENGINE_CALIBRATION", font=("Consolas", 28, "bold"), text_color=COLORS["text_h1"]).pack(pady=P_LG, padx=P_LG, anchor="w")

        # 1€ Filter Calibration
        card = GlassCard(self, title="Precision Physics")
        card.pack(fill="x", padx=P_LG, pady=P_SM)
        ctk.CTkLabel(card, text="MOTION_SMOOTHING_THRESHOLD", font=("Consolas", 11)).pack(padx=P_MD, pady=(P_MD, 0), anchor="w")
        self.smooth_slider = ctk.CTkSlider(card, from_=1, to=20, number_of_steps=19, 
                                          button_color=COLORS["accent_primary"],
                                          button_hover_color=COLORS["accent_secondary"],
                                          command=self.controller.update_smoothing)
        self.smooth_slider.set(self.controller.current_settings.get("smoothing", 7))
        self.smooth_slider.pack(fill="x", padx=P_MD, pady=(P_SM, P_MD))

        # Hardware Sensor Selection
        card2 = GlassCard(self, title="Hardware interface")
        card2.pack(fill="x", padx=P_LG, pady=P_SM)
        ctk.CTkLabel(card2, text="ACTIVE_IMAGING_SENSOR_ID", font=("Consolas", 11)).pack(padx=P_MD, pady=(P_MD, 0), anchor="w")
        self.cam_var = ctk.StringVar(value=str(self.controller.current_settings.get("camera_id", 1)))
        ctk.CTkComboBox(card2, values=["0", "1", "2"], variable=self.cam_var, 
                         fg_color=COLORS["sidebar"], border_color=COLORS["border_subtle"],
                         command=self.controller.update_camera).pack(padx=P_MD, pady=(P_SM, P_MD), anchor="w")

        # Confidence Calibration
        card3 = GlassCard(self, title="Neural Sensitivity")
        card3.pack(fill="x", padx=P_LG, pady=P_SM)
        
        ctk.CTkLabel(card3, text="DETECTION_CONFIDENCE", font=("Consolas", 11)).pack(padx=P_MD, pady=(P_MD, 0), anchor="w")
        self.det_slider = ctk.CTkSlider(card3, from_=0.1, to=1.0, number_of_steps=90,
                                        button_color=COLORS["accent_primary"],
                                        command=self.controller.update_detection_con)
        self.det_slider.set(self.controller.current_settings.get("detection_confidence", 0.8))
        self.det_slider.pack(fill="x", padx=P_MD, pady=(P_SM, P_SM))

        ctk.CTkLabel(card3, text="TRACKING_CONFIDENCE", font=("Consolas", 11)).pack(padx=P_MD, pady=(P_MD, 0), anchor="w")
        self.track_slider = ctk.CTkSlider(card3, from_=0.1, to=1.0, number_of_steps=90,
                                          button_color=COLORS["accent_primary"],
                                          command=self.controller.update_tracking_con)
        self.track_slider.set(self.controller.current_settings.get("tracking_confidence", 0.8))
        self.track_slider.pack(fill="x", padx=P_MD, pady=(P_SM, P_MD))

class MainWindow(ctk.CTk):
    def __init__(self):
        super().__init__()
        self.title("AirGesture Professional Edition")
        self.geometry("1280x880")
        self.configure(fg_color=COLORS["background"])
        
        self.config_path = "config.json"
        self.engine = None
        self._preview_image = None
        self.engine_starting = False
        self.authenticated_user = None
        self.auth_results = queue.Queue()
        self.engine_log_queue = queue.Queue()
        self.auth_dialog = None
        self.load_settings()
        self.setup_sidebar()
        
        self.main_container = ctk.CTkFrame(self, fg_color="transparent", corner_radius=0)
        self.main_container.pack(side="right", fill="both", expand=True)

        self.pages = {}
        for PageClass in (DashboardPage, GesturesPage, SettingsPage):
            page_name = PageClass.__name__
            page = PageClass(self.main_container, self)
            self.pages[page_name] = page
            page.place(relx=0, rely=0, relwidth=1, relheight=1)

        self.show_page("DashboardPage")
        self.bind("<Key>", self.on_key_press)
        self.update_frame()
        self.protocol("WM_DELETE_WINDOW", self.on_closing)
        self.after(100, self.show_google_auth_dialog)

    def setup_sidebar(self):
        self.sidebar = ctk.CTkFrame(self, width=240, corner_radius=0, fg_color=COLORS["sidebar"])
        self.sidebar.pack(side="left", fill="y")
        
        ctk.CTkLabel(self.sidebar, text="AIR_GESTURE", 
                      font=("Consolas", 22, "bold"), 
                      text_color=COLORS["accent_primary"]).pack(pady=(P_LG, 4))
        ctk.CTkLabel(self.sidebar, text="PROFESSIONAL SUITE", 
                      font=("Consolas", 10, "bold"), 
                      text_color=COLORS["accent_secondary"]).pack(pady=(0, 48))
        
        self.nav_btns = {}
        for label, page in [("COMMAND", "DashboardPage"), ("MATRIX", "GesturesPage"), ("PHYSICS", "SettingsPage")]:
            btn = ctk.CTkButton(self.sidebar, text=f"• {label}", corner_radius=0, height=56, 
                                 fg_color="transparent", text_color=COLORS["text_body"],
                                 font=("Consolas", 14, "bold"), anchor="w",
                                 hover_color=COLORS["surface"],
                                 command=lambda p=page: self.show_page(p))
            btn.pack(fill="x", padx=12, pady=1)
            self.nav_btns[page] = btn

        self.account_panel = ctk.CTkFrame(self.sidebar, fg_color=COLORS["surface"], corner_radius=RADIUS)
        self.account_panel.pack(side="bottom", fill="x", padx=12, pady=P_MD)
        self.account_status = ctk.CTkLabel(
            self.account_panel,
            text="GOOGLE SIGN-IN REQUIRED",
            font=("Consolas", 10, "bold"),
            text_color=COLORS["text_body"],
            wraplength=200,
        )
        self.account_status.pack(fill="x", padx=P_MD, pady=(P_MD, P_SM))
        self.signout_btn = ctk.CTkButton(
            self.account_panel,
            text="SIGN OUT",
            command=self.sign_out,
            state="disabled",
            height=32,
            fg_color="transparent",
            border_width=1,
            border_color=COLORS["border_subtle"],
            text_color=COLORS["text_body"],
            hover_color=COLORS["surface_glass"],
            font=("Consolas", 10, "bold"),
        )
        self.signout_btn.pack(fill="x", padx=P_MD, pady=(0, P_MD))

    def show_google_auth_dialog(self):
        if self.authenticated_user:
            return
        if self.auth_dialog is not None and self.auth_dialog.winfo_exists():
            return

        self.auth_dialog = ctk.CTkToplevel(self)
        self.auth_dialog.title("Google sign-in")
        self.auth_dialog.geometry("420x230")
        self.auth_dialog.resizable(False, False)
        self.auth_dialog.transient(self)
        self.auth_dialog.protocol("WM_DELETE_WINDOW", self.on_closing)
        self.auth_dialog.grab_set()

        ctk.CTkLabel(
            self.auth_dialog,
            text="AIR_GESTURE ACCESS",
            font=("Consolas", 20, "bold"),
            text_color=COLORS["accent_primary"],
        ).pack(pady=(P_LG, P_SM))
        ctk.CTkLabel(
            self.auth_dialog,
            text="Continue with your allowed Google account.",
            font=("Consolas", 11),
            text_color=COLORS["text_body"],
        ).pack(pady=P_SM)
        self.auth_status = ctk.CTkLabel(
            self.auth_dialog,
            text="Google sign-in opens in your browser.",
            font=("Consolas", 10),
            text_color=COLORS["text_body"],
            wraplength=360,
        )
        self.auth_status.pack(padx=P_MD, pady=P_SM)
        self.auth_button = ctk.CTkButton(
            self.auth_dialog,
            text="SIGN IN WITH GOOGLE",
            command=self.start_google_sign_in,
            height=42,
            fg_color=COLORS["accent_primary"],
            text_color=COLORS["sidebar"],
            hover_color=COLORS["accent_glow"],
            font=("Consolas", 12, "bold"),
        )
        self.auth_button.pack(fill="x", padx=P_LG, pady=(P_SM, P_LG))
        self.auth_dialog.after(50, self.auth_button.focus_set)

    def start_google_sign_in(self):
        self.auth_button.configure(state="disabled", text="WAITING FOR GOOGLE...")
        self.auth_status.configure(
            text="Complete sign-in in the browser. The desktop app will resume automatically.",
            text_color=COLORS["text_body"],
        )
        threading.Thread(target=self._authenticate_google, daemon=True).start()
        self.after(100, self.poll_google_sign_in)

    def _queue_auth_status(self, message):
        self.auth_results.put(("status", message))
        self._write_auth_log(message)

    @staticmethod
    def _write_auth_log(message):
        try:
            with open("airgesture-auth.log", "a", encoding="utf-8") as log_file:
                timestamp = datetime.now().isoformat(timespec="seconds")
                log_file.write(f"{timestamp} {message}\n")
        except OSError:
            pass

    def _authenticate_google(self):
        try:
            result = authenticate_google_user(
                status_callback=self._queue_auth_status
            )
        except GoogleAuthenticationError as error:
            self.auth_results.put(("error", str(error)))
        else:
            self.auth_results.put(("success", result))

    def poll_google_sign_in(self):
        try:
            result_type, result = self.auth_results.get_nowait()
        except queue.Empty:
            if self.auth_dialog.winfo_exists():
                self.after(100, self.poll_google_sign_in)
            return

        if result_type == "status":
            self.auth_status.configure(text=result, text_color=COLORS["text_body"])
            self.after(100, self.poll_google_sign_in)
            return

        if result_type == "error":
            self._write_auth_log(f"ERROR: {result}")
            self.auth_status.configure(text=result, text_color=COLORS["status_error"])
            self.auth_button.configure(state="normal", text="SIGN IN WITH GOOGLE")
            return

        self.authenticated_user = result
        self.account_status.configure(text=f"SIGNED IN: {result['email']}")
        self.signout_btn.configure(state="normal")
        self.auth_dialog.grab_release()
        self.auth_dialog.destroy()
        self.auth_dialog = None
        self.pages["DashboardPage"].log(f"GOOGLE_AUTHENTICATED: {result['email']}")
        self._set_engine_ui(False)

    def sign_out(self):
        if self.engine:
            self.engine.stop()
            self.engine = None
        self.engine_starting = False
        self.authenticated_user = None
        self.account_status.configure(text="GOOGLE SIGN-IN REQUIRED")
        self.signout_btn.configure(state="disabled")
        self._set_engine_ui(False)
        self.show_google_auth_dialog()

    def _set_engine_ui(self, active):
        dash = self.pages["DashboardPage"]
        simulation_mode = dash.engine_mode_var.get() == "SIMULATION"
        authenticated = self.authenticated_user is not None
        dash.launch_btn.configure(
            text="STOP ENGINE" if active else "START SIMULATION" if simulation_mode else "CONNECT CAMERA",
            state="normal" if authenticated else "disabled",
            fg_color="#2A1A1A" if active else COLORS["accent_primary"],
            text_color=COLORS["accent_secondary"] if active else COLORS["sidebar"],
            border_color=COLORS["accent_secondary"] if active else COLORS["accent_primary"],
        )
        dash.engine_mode_menu.configure(
            state="disabled" if active or not authenticated else "normal"
        )
        dash.sim_gesture_menu.configure(
            state="normal" if active and simulation_mode else "disabled"
        )
        dash.simulate_btn.configure(
            state="normal" if active and simulation_mode else "disabled"
        )
        if not active:
            dash.status_dot.configure(text_color=COLORS["status_error"])
            dash.status_text.configure(
                text="ENGINE_OFFLINE" if authenticated else "GOOGLE_AUTH_REQUIRED"
            )
            dash.cam_label.configure(
                image="",
                text="ENGINE STOPPED" if authenticated else "SIGN IN TO START THE ENGINE",
            )

    def update_engine_mode(self, mode):
        dash = self.pages["DashboardPage"]
        dash.launch_btn.configure(
            text="START SIMULATION" if mode == "SIMULATION" else "CONNECT CAMERA"
        )
        dash.monitor_card.title_label.configure(
            text="SIMULATED SENSOR STREAM" if mode == "SIMULATION" else "LIVE CAMERA STREAM"
        )
        if not self.engine:
            dash.cam_label.configure(
                image="",
                text="START SIMULATION" if mode == "SIMULATION" else "CONNECT A CAMERA",
            )

    def show_page(self, page_name):
        for page in self.pages.values(): page.place_forget()
        self.pages[page_name].place(relx=0, rely=0, relwidth=1, relheight=1)
        for name, btn in self.nav_btns.items():
            is_active = (name == page_name)
            btn.configure(text_color=COLORS["accent_primary"] if is_active else COLORS["text_body"],
                          fg_color=COLORS["surface"] if is_active else "transparent")

    def load_settings(self):
        self.current_settings = {"smoothing": 7, "camera_id": 1, "detection_confidence": 0.8, "tracking_confidence": 0.8}
        if os.path.exists(self.config_path):
            try:
                with open(self.config_path, "r") as f:
                    data = json.load(f)
                    self.current_settings.update(data.get("settings", {}))
                    self.mappings = data.get("mappings", {})
            except (OSError, json.JSONDecodeError, AttributeError, TypeError) as error:
                messagebox.showerror("CONFIG_LOAD_ERROR", str(error))
                self.mappings = {}
        else: self.mappings = {}

    def _queue_engine_log(self, message):
        self.engine_log_queue.put(message)

    def update_frame(self):
        while True:
            try:
                message = self.engine_log_queue.get_nowait()
            except queue.Empty:
                break
            self.pages["DashboardPage"].log(message)

        if self.engine and self.engine.running:
            if self.engine_starting:
                self.engine_starting = False
                dash = self.pages["DashboardPage"]
                dash.status_dot.configure(text_color=COLORS["status_active"])
                dash.status_text.configure(text="LIVE_CAMERA_ACTIVE")
                self._set_engine_ui(True)
            frame = self.engine.get_frame()
            if frame is not None:
                lbl = self.pages["DashboardPage"].cam_label
                w, h = lbl.winfo_width(), lbl.winfo_height()
                if w > 10:
                    frame = cv2.resize(frame, (w, h))
                    img_rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
                    pil_img = Image.fromarray(img_rgb)
                    if self._preview_image is None:
                        self._preview_image = ctk.CTkImage(
                            light_image=pil_img,
                            size=(w, h),
                        )
                        lbl.configure(image=self._preview_image, text="")
                    else:
                        self._preview_image.configure(
                            light_image=pil_img,
                            size=(w, h),
                        )
        elif isinstance(self.engine, GestureEngine) and not self.engine.is_alive():
            self.engine = None
            self.engine_starting = False
            self._set_engine_ui(False)
        self.after(15, self.update_frame)

    def toggle_engine(self):
        dash = self.pages["DashboardPage"]
        if not self.authenticated_user:
            self.show_google_auth_dialog()
            return

        if self.engine and self.engine.running:
            self.engine.stop()
            self.engine = None
            self.engine_starting = False
            self._set_engine_ui(False)
            return

        if isinstance(self.engine, GestureEngine) and self.engine.is_alive():
            return

        mode = dash.engine_mode_var.get()
        try:
            if mode == "SIMULATION":
                self.engine = GestureSimulation(callback=dash.log)
                self.engine.start()
                dash.status_dot.configure(text_color=COLORS["status_active"])
                dash.status_text.configure(text="SIMULATION_ACTIVE")
                self._set_engine_ui(True)
            else:
                self.engine = GestureEngine(
                    camera_id=int(self.current_settings["camera_id"]),
                    smoothing=self.current_settings["smoothing"],
                    callback=self._queue_engine_log,
                )
                self.engine_starting = True
                dash.status_dot.configure(text_color=COLORS["accent_secondary"])
                dash.status_text.configure(text="CONNECTING_TO_CAMERA")
                dash.launch_btn.configure(text="CONNECTING...", state="disabled")
                dash.engine_mode_menu.configure(state="disabled")
                self.engine.start()
        except (ImportError, OSError, RuntimeError, ValueError) as error:
            self.engine = None
            self.engine_starting = False
            self._set_engine_ui(False)
            messagebox.showerror("ENGINE_ERROR", str(error))

    def simulate_gesture(self):
        if isinstance(self.engine, GestureSimulation) and self.engine.running:
            self.engine.simulate_gesture(self.pages["DashboardPage"].sim_gesture_var.get())

    def on_key_press(self, event):
        key = event.keysym.lower()
        mapping = {"return": "enter", "space": "space", "control_l": "ctrl", "alt_l": "alt", "shift_l": "shift", "win_l": "win"}
        self.pages["GesturesPage"].handle_keypress(mapping.get(key, key))

    def update_smoothing(self, val):
        self.current_settings["smoothing"] = int(val)
        if isinstance(self.engine, GestureEngine): self.engine.smoothing = int(val)
        self.save_to_file()

    def update_camera(self, val):
        self.current_settings["camera_id"] = int(val)
        self.save_to_file()

    def update_detection_con(self, val):
        self.current_settings["detection_confidence"] = float(val)
        self.save_to_file()

    def update_tracking_con(self, val):
        self.current_settings["tracking_confidence"] = float(val)
        self.save_to_file()

    def update_mapping_val(self, gesture, val):
        elements = self.pages["GesturesPage"].ui_elements[gesture]
        enabled_var = elements.get("enabled")
        if enabled_var is not None and not enabled_var.get():
            return
        if gesture not in self.mappings:
            self.mappings[gesture] = {"action": "press"}
        act = elements["action"].get()
        mapping = self.mappings[gesture]
        mapping["action"] = act
        if act in {"click", "drag"}:
            mapping["button"] = val
        elif act == "hotkey":
            mapping["keys"] = [key.strip() for key in val.split(",") if key.strip()]
        elif act == "scroll":
            try:
                mapping["amount"] = int(val)
            except ValueError:
                return
        else:
            mapping["key"] = val
        self.save_to_file()

    def update_mapping_action(self, gesture, action):
        elements = self.pages["GesturesPage"].ui_elements[gesture]
        enabled_var = elements.get("enabled")
        if enabled_var is not None and not enabled_var.get():
            return
        mapping = self.mappings.setdefault(gesture, {})
        mapping["action"] = action
        if action in {"click", "drag"}:
            mapping.setdefault("button", "left")
        elif action == "hotkey":
            mapping.setdefault("keys", [])
        elif action == "scroll":
            mapping.setdefault("amount", 100)
        else:
            mapping.setdefault("key", "")
        value_var = self.pages["GesturesPage"].ui_elements[gesture]["value"]
        value_var.set(self.pages["GesturesPage"].get_config_val(mapping))
        self.save_to_file()

    def set_mapping_enabled(self, gesture, enabled):
        if not enabled:
            self.mappings.pop(gesture, None)
            self.save_to_file()
            return

        elements = self.pages["GesturesPage"].ui_elements[gesture]
        action = elements["action"].get()
        value = elements["value"].get()
        mapping = {"action": action}
        if action in {"click", "drag"}:
            mapping["button"] = value or "left"
        elif action == "hotkey":
            mapping["keys"] = [key.strip() for key in value.split(",") if key.strip()]
        elif action == "scroll":
            try:
                mapping["amount"] = int(value)
            except ValueError:
                mapping["amount"] = 100
        else:
            mapping["key"] = value or "space"
        self.mappings[gesture] = mapping
        self.save_to_file()

    def save_mappings(self):
        self.save_to_file()

    def save_to_file(self):
        try:
            write_json_atomic(
                self.config_path,
                {"settings": self.current_settings, "mappings": self.mappings},
            )
        except (OSError, TypeError) as error:
            messagebox.showerror("CONFIG_SAVE_ERROR", str(error))

    def on_closing(self):
        if self.engine: self.engine.stop()
        self.destroy()
        sys.exit(0)

if __name__ == "__main__":
    MainWindow().mainloop()
