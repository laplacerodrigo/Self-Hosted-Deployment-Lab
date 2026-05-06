import json
import threading
from datetime import datetime
from pathlib import Path
from tkinter import Canvas, messagebox

import customtkinter as ctk

from server_client import ServerClient


APP_DIR = Path(__file__).parent
CONFIG_FILE = APP_DIR / "config.json"
REFRESH_INTERVAL_MS = 1000
ESTIMATED_PLUGGED_POWER_WATTS = 15.0


def load_config():
    if CONFIG_FILE.exists():
        with CONFIG_FILE.open("r", encoding="utf-8") as file:
            return json.load(file)

    return {
        "host": "",
        "port": 22,
        "username": "",
    }


class StatusCard(ctk.CTkFrame):
    def __init__(self, parent, title, value="Waiting"):
        super().__init__(
            parent,
            corner_radius=8,
            border_width=1,
            border_color="#1f3b45",
            fg_color="#0f172a",
        )
        self.grid_columnconfigure(0, weight=1)

        self.title_label = ctk.CTkLabel(
            self,
            text=title,
            text_color="#8fdad1",
            font=ctk.CTkFont(size=13, weight="bold"),
        )
        self.title_label.grid(row=0, column=0, sticky="w", padx=14, pady=(12, 4))

        self.value_label = ctk.CTkLabel(
            self,
            text=value,
            text_color="#f8fafc",
            font=ctk.CTkFont(size=18, weight="bold"),
            wraplength=320,
            justify="left",
        )
        self.value_label.grid(row=1, column=0, sticky="w", padx=14, pady=(0, 12))

    def set_value(self, value, color="#f8fafc"):
        self.value_label.configure(text=value or "No data", text_color=color)


class LineChart(ctk.CTkFrame):
    def __init__(self, parent, title, unit="", max_value=None):
        super().__init__(
            parent,
            corner_radius=8,
            border_width=1,
            border_color="#1f3b45",
            fg_color="#0f172a",
        )
        self.unit = unit
        self.max_value = max_value
        self.values = []
        self.max_points = 60

        self.grid_columnconfigure(0, weight=1)
        self.grid_rowconfigure(1, weight=1)

        self.title_label = ctk.CTkLabel(
            self,
            text=title,
            text_color="#8fdad1",
            font=ctk.CTkFont(size=14, weight="bold"),
        )
        self.title_label.grid(row=0, column=0, sticky="w", padx=14, pady=(12, 0))

        self.canvas = Canvas(
            self,
            height=190,
            bg="#020617",
            highlightthickness=0,
            bd=0,
        )
        self.canvas.grid(row=1, column=0, sticky="nsew", padx=14, pady=14)
        self.canvas.bind("<Configure>", lambda event: self.draw())

    def add_value(self, value):
        if value is None:
            return

        self.values.append(value)
        self.values = self.values[-self.max_points:]
        self.draw()

    def draw(self):
        self.canvas.delete("all")
        width = max(self.canvas.winfo_width(), 80)
        height = max(self.canvas.winfo_height(), 80)
        padding_left = 44
        padding_right = 18
        padding_top = 28
        padding_bottom = 30
        plot_width = width - padding_left - padding_right
        plot_height = height - padding_top - padding_bottom

        self.canvas.create_rectangle(0, 0, width, height, fill="#020617", outline="")

        if not self.values:
            self.canvas.create_text(
                width / 2,
                height / 2,
                text="Waiting for live data",
                fill="#64748b",
                font=("Arial", 10),
            )
            return

        top_value = self.max_value or max(max(self.values) * 1.25, 1)

        for index in range(5):
            ratio = index / 4
            y = padding_top + ratio * plot_height
            label_value = top_value * (1 - ratio)
            self.canvas.create_line(
                padding_left,
                y,
                width - padding_right,
                y,
                fill="#12313a",
            )
            self.canvas.create_text(
                padding_left - 8,
                y,
                anchor="e",
                text=f"{label_value:.0f}",
                fill="#64748b",
                font=("Arial", 9),
            )

        self.canvas.create_line(
            padding_left,
            padding_top,
            padding_left,
            height - padding_bottom,
            fill="#1f4b55",
        )
        self.canvas.create_line(
            padding_left,
            height - padding_bottom,
            width - padding_right,
            height - padding_bottom,
            fill="#1f4b55",
        )

        points = []
        x_step = 0 if len(self.values) == 1 else plot_width / (len(self.values) - 1)

        for index, value in enumerate(self.values):
            x = padding_left + index * x_step
            y_ratio = min(max(value / top_value, 0), 1)
            y = (height - padding_bottom) - y_ratio * plot_height
            points.extend([x, y])

        if len(points) >= 4:
            self.canvas.create_line(*points, fill="#5eead4", width=2, smooth=True)

        latest_x = points[-2]
        latest_y = points[-1]
        latest = self.values[-1]

        self.canvas.create_oval(
            latest_x - 4,
            latest_y - 4,
            latest_x + 4,
            latest_y + 4,
            fill="#2dd4bf",
            outline="",
        )
        self.canvas.create_text(
            width - padding_right,
            padding_top - 12,
            anchor="e",
            text=f"{latest:.1f}{self.unit}",
            fill="#f8fafc",
            font=("Arial", 11, "bold"),
        )


class ServerMonitorApp(ctk.CTk):
    def __init__(self):
        super().__init__()

        self.config_data = load_config()
        self.client = None
        self.is_refreshing = False
        self.live_refresh_enabled = False
        self.refresh_job = None
        self.energy_wh = 0.0
        self.last_energy_sample = None

        ctk.set_appearance_mode("dark")
        ctk.set_default_color_theme("blue")

        self.title("Server Monitor")
        self.geometry("1180x780")
        self.minsize(980, 660)
        self.configure(fg_color="#020617")

        self.grid_columnconfigure(0, weight=1)
        self.grid_rowconfigure(2, weight=1)

        self.build_header()
        self.build_connection_panel()
        self.build_tabs()
        self.update_local_time()

    def build_header(self):
        header = ctk.CTkFrame(self, fg_color="transparent")
        header.grid(row=0, column=0, sticky="ew", padx=24, pady=(20, 8))
        header.grid_columnconfigure(0, weight=1)

        title = ctk.CTkLabel(
            header,
            text="Server Monitor",
            text_color="#f8fafc",
            font=ctk.CTkFont(size=30, weight="bold"),
        )
        title.grid(row=0, column=0, sticky="w")

        status_panel = ctk.CTkFrame(header, fg_color="transparent")
        status_panel.grid(row=0, column=1, sticky="e")

        self.local_time_label = ctk.CTkLabel(
            status_panel,
            text="--:--:--",
            text_color="#cbd5e1",
            font=ctk.CTkFont(size=13, weight="bold"),
        )
        self.local_time_label.grid(row=0, column=0, padx=(0, 18))

        self.connection_state = ctk.CTkLabel(
            status_panel,
            text="Disconnected",
            text_color="#f87171",
            font=ctk.CTkFont(size=14, weight="bold"),
        )
        self.connection_state.grid(row=0, column=1)

    def build_connection_panel(self):
        panel = ctk.CTkFrame(
            self,
            corner_radius=8,
            border_width=1,
            border_color="#1f3b45",
            fg_color="#0f172a",
        )
        panel.grid(row=1, column=0, sticky="ew", padx=24, pady=8)
        panel.grid_columnconfigure(5, weight=1)

        host_label = ctk.CTkLabel(panel, text="Host", text_color="#8fdad1", font=ctk.CTkFont(size=12, weight="bold"))
        host_label.grid(row=0, column=0, sticky="w", padx=(14, 8), pady=(10, 0))

        self.host_input = ctk.CTkEntry(panel, width=170, placeholder_text="Host")
        self.host_input.insert(0, self.config_data["host"])
        self.host_input.grid(row=1, column=0, padx=(14, 8), pady=(2, 14))

        port_label = ctk.CTkLabel(panel, text="SSH Port", text_color="#8fdad1", font=ctk.CTkFont(size=12, weight="bold"))
        port_label.grid(row=0, column=1, sticky="w", padx=8, pady=(10, 0))

        self.port_input = ctk.CTkEntry(panel, width=72, placeholder_text="Port")
        self.port_input.insert(0, str(self.config_data["port"]))
        self.port_input.grid(row=1, column=1, padx=8, pady=(2, 14))

        user_label = ctk.CTkLabel(panel, text="Username", text_color="#8fdad1", font=ctk.CTkFont(size=12, weight="bold"))
        user_label.grid(row=0, column=2, sticky="w", padx=8, pady=(10, 0))

        self.user_input = ctk.CTkEntry(panel, width=150, placeholder_text="Username")
        self.user_input.insert(0, self.config_data["username"])
        self.user_input.grid(row=1, column=2, padx=8, pady=(2, 14))

        password_label = ctk.CTkLabel(panel, text="SSH Password", text_color="#8fdad1", font=ctk.CTkFont(size=12, weight="bold"))
        password_label.grid(row=0, column=3, sticky="w", padx=8, pady=(10, 0))

        self.password_input = ctk.CTkEntry(panel, width=170, placeholder_text="SSH password", show="*")
        self.password_input.grid(row=1, column=3, padx=8, pady=(2, 14))

        self.connect_button = ctk.CTkButton(panel, text="Connect", command=self.connect_to_server)
        self.connect_button.grid(row=1, column=4, padx=8, pady=(2, 14))

        self.refresh_button = ctk.CTkButton(
            panel,
            text="Refresh Now",
            command=self.refresh_status,
            state="disabled",
        )
        self.refresh_button.grid(row=1, column=5, sticky="e", padx=(8, 14), pady=(2, 14))

    def build_tabs(self):
        self.tabs = ctk.CTkTabview(
            self,
            corner_radius=8,
            border_width=1,
            border_color="#1f3b45",
            fg_color="#020617",
            segmented_button_fg_color="#0f172a",
            segmented_button_selected_color="#14b8a6",
            segmented_button_selected_hover_color="#2dd4bf",
        )
        self.tabs.grid(row=2, column=0, sticky="nsew", padx=24, pady=(8, 24))

        self.overview_tab = self.tabs.add("Overview")
        self.hardware_tab = self.tabs.add("Hardware")
        self.energy_tab = self.tabs.add("Energy")

        self.build_overview_tab()
        self.build_hardware_tab()
        self.build_energy_tab()

    def build_overview_tab(self):
        self.overview_tab.grid_columnconfigure((0, 1, 2), weight=1)
        self.overview_tab.grid_rowconfigure(2, weight=1)

        self.overview_cards = {
            "hostname": StatusCard(self.overview_tab, "Hostname"),
            "uptime": StatusCard(self.overview_tab, "Uptime"),
            "securegate": StatusCard(self.overview_tab, "SecureGate"),
            "cloudflared": StatusCard(self.overview_tab, "Cloudflare Tunnel"),
            "nginx": StatusCard(self.overview_tab, "Nginx"),
            "load": StatusCard(self.overview_tab, "Load Average"),
        }

        positions = [
            ("hostname", 0, 0),
            ("uptime", 0, 1),
            ("load", 0, 2),
            ("securegate", 1, 0),
            ("cloudflared", 1, 1),
            ("nginx", 1, 2),
        ]

        for key, row, column in positions:
            self.overview_cards[key].grid(row=row, column=column, sticky="nsew", padx=8, pady=8)

        logs_frame = ctk.CTkFrame(
            self.overview_tab,
            corner_radius=8,
            border_width=1,
            border_color="#1f3b45",
            fg_color="#0f172a",
        )
        logs_frame.grid(row=2, column=0, columnspan=3, sticky="nsew", padx=8, pady=(14, 8))
        logs_frame.grid_columnconfigure(0, weight=1)
        logs_frame.grid_rowconfigure(1, weight=1)

        logs_title = ctk.CTkLabel(
            logs_frame,
            text="Recent Logs",
            text_color="#8fdad1",
            font=ctk.CTkFont(size=14, weight="bold"),
        )
        logs_title.grid(row=0, column=0, sticky="w", padx=14, pady=(12, 4))

        self.logs_box = ctk.CTkTextbox(
            logs_frame,
            fg_color="#020617",
            text_color="#d1fae5",
            font=ctk.CTkFont(family="Consolas", size=12),
        )
        self.logs_box.grid(row=1, column=0, sticky="nsew", padx=14, pady=(0, 14))
        self.logs_box.insert("1.0", "Connect to your server to load live logs.")
        self.logs_box.configure(state="disabled")

    def build_hardware_tab(self):
        self.hardware_tab.grid_columnconfigure((0, 1), weight=1)
        self.hardware_tab.grid_rowconfigure(1, weight=1)
        self.hardware_tab.grid_rowconfigure(2, weight=1)
        self.hardware_tab.grid_rowconfigure(3, weight=1)

        cards_frame = ctk.CTkFrame(self.hardware_tab, fg_color="transparent")
        cards_frame.grid(row=0, column=0, columnspan=2, sticky="ew", padx=4, pady=(8, 12))
        cards_frame.grid_columnconfigure((0, 1, 2, 3, 4), weight=1)

        self.hardware_cards = {
            "memory": StatusCard(cards_frame, "Memory"),
            "disk": StatusCard(cards_frame, "Disk"),
            "battery": StatusCard(cards_frame, "Battery"),
            "temperature": StatusCard(cards_frame, "Temperature"),
            "load": StatusCard(cards_frame, "Load Average"),
        }

        for column, key in enumerate(["memory", "disk", "battery", "temperature", "load"]):
            self.hardware_cards[key].grid(row=0, column=column, sticky="nsew", padx=6, pady=6)

        self.charts = {
            "battery_percent": LineChart(self.hardware_tab, "Battery Level", "%", max_value=100),
            "temperature": LineChart(self.hardware_tab, "Temperature", " C"),
            "memory_percent": LineChart(self.hardware_tab, "Memory Usage", "%", max_value=100),
            "disk_percent": LineChart(self.hardware_tab, "Disk Usage", "%", max_value=100),
            "load_1": LineChart(self.hardware_tab, "Load Average", ""),
        }

        self.charts["battery_percent"].grid(row=1, column=0, sticky="nsew", padx=8, pady=8)
        self.charts["temperature"].grid(row=1, column=1, sticky="nsew", padx=8, pady=8)
        self.charts["memory_percent"].grid(row=2, column=0, sticky="nsew", padx=8, pady=8)
        self.charts["disk_percent"].grid(row=2, column=1, sticky="nsew", padx=8, pady=8)
        self.charts["load_1"].grid(row=3, column=0, columnspan=2, sticky="nsew", padx=8, pady=8)

    def build_energy_tab(self):
        self.energy_tab.grid_columnconfigure((0, 1), weight=1)
        self.energy_tab.grid_rowconfigure(1, weight=1)
        self.energy_tab.grid_rowconfigure(2, weight=1)

        cards_frame = ctk.CTkFrame(self.energy_tab, fg_color="transparent")
        cards_frame.grid(row=0, column=0, columnspan=2, sticky="ew", padx=4, pady=(8, 12))
        cards_frame.grid_columnconfigure((0, 1, 2, 3), weight=1)

        self.energy_cards = {
            "power_now": StatusCard(cards_frame, "Current Power"),
            "session_energy": StatusCard(cards_frame, "Session Energy"),
            "ac_status": StatusCard(cards_frame, "AC Adapter"),
            "power_source": StatusCard(cards_frame, "Power Source"),
        }

        for column, key in enumerate(["power_now", "session_energy", "ac_status", "power_source"]):
            self.energy_cards[key].grid(row=0, column=column, sticky="nsew", padx=6, pady=6)

        self.energy_charts = {
            "power_now": LineChart(self.energy_tab, "Power Draw", " W"),
            "session_energy": LineChart(self.energy_tab, "Energy Used This Session", " Wh"),
            "battery_percent": LineChart(self.energy_tab, "Battery Level", "%", max_value=100),
        }

        self.energy_charts["power_now"].grid(row=1, column=0, sticky="nsew", padx=8, pady=8)
        self.energy_charts["session_energy"].grid(row=1, column=1, sticky="nsew", padx=8, pady=8)
        self.energy_charts["battery_percent"].grid(row=2, column=0, columnspan=2, sticky="nsew", padx=8, pady=8)

    def update_local_time(self):
        self.local_time_label.configure(
            text=datetime.now().strftime("Local time: %I:%M:%S %p")
        )
        self.after(1000, self.update_local_time)

    def connect_to_server(self):
        host = self.host_input.get().strip()
        username = self.user_input.get().strip()
        password = self.password_input.get()

        try:
            port = int(self.port_input.get().strip())
        except ValueError:
            messagebox.showerror("Invalid port", "Port must be a number.")
            return

        if not host or not username or not password:
            messagebox.showerror("Missing data", "Host, username, and password are required.")
            return

        self.stop_live_refresh()
        self.connect_button.configure(state="disabled", text="Connecting...")

        thread = threading.Thread(
            target=self._connect_worker,
            args=(host, port, username, password),
            daemon=True,
        )
        thread.start()

    def _connect_worker(self, host, port, username, password):
        try:
            if self.client:
                self.client.close()

            client = ServerClient(host, port, username, password)
            client.connect()
            self.client = client
            self.after(0, self._on_connected)
        except Exception as error:
            self.after(0, lambda: self._on_connection_error(error))

    def _on_connected(self):
        self.connection_state.configure(text="Connected", text_color="#5eead4")
        self.connect_button.configure(text="Reconnect", state="normal")
        self.refresh_button.configure(state="normal")
        self.live_refresh_enabled = True
        self.last_energy_sample = None
        self.refresh_status()

    def _on_connection_error(self, error):
        self.connection_state.configure(text="Disconnected", text_color="#f87171")
        self.connect_button.configure(text="Connect", state="normal")
        messagebox.showerror("Connection failed", str(error))

    def refresh_status(self):
        if not self.client or self.is_refreshing:
            return

        self.is_refreshing = True
        self.refresh_button.configure(state="disabled", text="Loading...")
        thread = threading.Thread(target=self._refresh_worker, daemon=True)
        thread.start()

    def _refresh_worker(self):
        try:
            status = self.client.collect_status()
            self.after(0, lambda: self._update_dashboard(status))
        except Exception as error:
            self.after(0, lambda: self._on_refresh_error(error))

    def _update_dashboard(self, status):
        self.update_overview_cards(status)
        self.update_hardware_cards(status)
        self.update_energy(status)
        self.update_charts(status)
        self.update_logs(status)

        self.is_refreshing = False
        self.refresh_button.configure(state="normal", text="Refresh Now")
        self.schedule_next_refresh()

    def update_overview_cards(self, status):
        for key, card in self.overview_cards.items():
            value = status.get(key, "No data")
            color = self.service_color(value) if key in {"securegate", "cloudflared", "nginx"} else "#f8fafc"
            card.set_value(value, color)

    def update_hardware_cards(self, status):
        for key, card in self.hardware_cards.items():
            value = status.get(key, "No data")
            if key == "temperature" and value:
                value = f"{value} C"
            card.set_value(value)

    def update_charts(self, status):
        numeric_keys = ["battery_percent", "temperature", "memory_percent", "disk_percent", "load_1"]
        for key in numeric_keys:
            self.charts[key].add_value(self.parse_float(status.get(key)))

    def update_energy(self, status):
        power_watts, power_source = self.resolve_power_watts(status)
        now = datetime.now()

        if self.last_energy_sample is not None:
            elapsed_hours = (now - self.last_energy_sample).total_seconds() / 3600
            self.energy_wh += power_watts * elapsed_hours

        self.last_energy_sample = now

        ac_online = "Online" if str(status.get("ac_online", "")).strip() == "1" else "Unknown"
        battery_state = status.get("battery_state", "unknown") or "unknown"

        self.energy_cards["power_now"].set_value(f"{power_watts:.1f} W")
        self.energy_cards["session_energy"].set_value(f"{self.energy_wh:.3f} Wh")
        self.energy_cards["ac_status"].set_value(ac_online)
        self.energy_cards["power_source"].set_value(f"{power_source}\nBattery: {battery_state}")

        self.energy_charts["power_now"].add_value(power_watts)
        self.energy_charts["session_energy"].add_value(self.energy_wh)
        self.energy_charts["battery_percent"].add_value(self.parse_float(status.get("battery_percent")))

    def update_logs(self, status):
        logs = [
            "securegate.service",
            status.get("securegate_logs", "No securegate logs"),
            "",
            "cloudflared.service",
            status.get("cloudflared_logs", "No cloudflared logs"),
        ]
        self.logs_box.configure(state="normal")
        self.logs_box.delete("1.0", "end")
        self.logs_box.insert("1.0", "\n".join(logs))
        self.logs_box.see("end")
        self.logs_box.configure(state="disabled")

    def _on_refresh_error(self, error):
        self.is_refreshing = False
        self.refresh_button.configure(state="normal", text="Refresh Now")
        self.connection_state.configure(text="Connection issue", text_color="#fbbf24")
        self.schedule_next_refresh()

    def schedule_next_refresh(self):
        if not self.live_refresh_enabled:
            return

        if self.refresh_job:
            self.after_cancel(self.refresh_job)

        self.refresh_job = self.after(REFRESH_INTERVAL_MS, self.refresh_status)

    def stop_live_refresh(self):
        self.live_refresh_enabled = False
        if self.refresh_job:
            self.after_cancel(self.refresh_job)
            self.refresh_job = None

    @staticmethod
    def service_color(value):
        if value.strip() == "active":
            return "#5eead4"
        return "#f87171"

    @staticmethod
    def parse_float(value):
        try:
            return float(str(value).strip())
        except (TypeError, ValueError):
            return None

    def resolve_power_watts(self, status):
        reported_power = self.parse_float(status.get("power_watts"))
        battery_state = str(status.get("battery_state", "")).strip()

        if reported_power and reported_power > 0:
            return reported_power, "Measured from battery telemetry"

        if battery_state in {"charging", "fully-charged", "pending-charge"}:
            return ESTIMATED_PLUGGED_POWER_WATTS, "Estimated while plugged in"

        return ESTIMATED_PLUGGED_POWER_WATTS, "Estimated fallback"


if __name__ == "__main__":
    app = ServerMonitorApp()
    app.mainloop()
