import sqlite3
import time
from datetime import datetime

from textual.app import App, ComposeResult
from textual.containers import Container, VerticalScroll
from textual.widgets import Header, Footer, Input, Button, Log, Static
from textual.worker import Worker, get_current_worker

# Assuming these files are in the same directory
from web_automator import attach_to_chrome, get_ai_response
from desktop_automator import get_desktop_ai_response

DB_FILE = "ai_responses.db"

# --- Configuration ---
# Define which services to use and their type
ENABLED_SERVICES = {
    "gemini": "web",
    "deepseek": "web",
    # "manus": "web", # Disabled by default as it's a guess
    "chatgpt": "desktop",
    "claude": "desktop",
}

class Chart(Static):
    """A widget for displaying simple text-based bar charts."""
    def update_chart(self, title: str, data: dict):
        lines = [f"{title}", "---"]
        if not data:
            self.update("\n".join(lines))
            return

        max_val = max(data.values()) if data else 0
        for service, value in data.items():
            # Scale bar to a reasonable length (e.g., 30 chars max)
            bar_len = int((value / max_val) * 30) if max_val > 0 else 0
            bar = "█" * bar_len
            lines.append(f"{service.ljust(10)}: {value:<7.2f} {bar}")
        self.update("\n".join(lines))

class MainDashboard(App):
    """A Textual app to send prompts to multiple AIs."""

    CSS_PATH = "dashboard.css"
    BINDINGS = [
        ("d", "toggle_dark", "Toggle dark mode"),
        ("q", "quit", "Quit")
    ]

    def __init__(self):
        super().__init__()
        self.web_driver = None
        self.latency_data = {}
        self.token_data = {}
        self.active_workers = 0

    def compose(self) -> ComposeResult:
        yield Header()
        yield Footer()
        with Container(id="main-container"):
            with VerticalScroll(id="left-pane"):
                yield Static("Enter your prompt below:", classes="label")
                yield Input(placeholder="e.g., Write a sea shanty about Python", id="prompt-input")
                yield Button("Send to All AIs", variant="primary", id="send-button")
            with VerticalScroll(id="middle-pane"):
                yield Static("Activity Log:", classes="label")
                yield Log(id="activity-log", auto_scroll=True)
            with VerticalScroll(id="right-pane"):
                yield Static("Metrics:", classes="label")
                yield Chart("Latency (seconds)", id="latency-chart")
                yield Chart("\nEstimated Tokens", id="token-chart")

    def on_mount(self) -> None:
        self.log_message("Welcome, Captain! Connecting to Chrome...")
        try:
            self.web_driver = attach_to_chrome()
            if self.web_driver:
                self.log_message("[green]Successfully attached to Chrome.[/green]")
            else:
                self.log_message("[bold red]Failed to attach to Chrome.[/bold red]")
                self.log_message('Ensure Chrome is running with arg: --remote-debugging-port=9222')
        except Exception as e:
            self.log_message(f"[bold red]Error connecting to Chrome: {e}[/bold red]")
        self.query_one(Input).focus()

    def on_button_pressed(self, event: Button.Pressed) -> None:
        prompt = self.query_one(Input).text
        if not prompt:
            self.log_message("[yellow]Please enter a prompt first.[/yellow]")
            return

        event.button.disabled = True
        self.log_message(f"\n[bold]Aye aye! Sending prompt to all AIs...[/bold]")
        self.latency_data.clear()
        self.token_data.clear()
        self.active_workers = len(ENABLED_SERVICES)

        for service, service_type in ENABLED_SERVICES.items():
            self.run_worker(self.run_ai_query, service, service_type, prompt, name=f"worker_{service}")

    def run_ai_query(self, service_name: str, service_type: str, prompt: str) -> None:
        worker = get_current_worker()
        self.call_from_thread(self.log_message, f"Querying {service_name}...")

        start_time = time.time()
        response = ""
        try:
            if service_type == "web":
                if not self.web_driver:
                    raise Exception("Web driver not available.")
                response = get_ai_response(self.web_driver, service_name, prompt)
            elif service_type == "desktop":
                response = get_desktop_ai_response(service_name, prompt)

            latency = time.time() - start_time
            estimated_tokens = len(response or "") // 4

            if not worker.is_cancelled:
                self.save_to_db(prompt, service_name, response, latency, estimated_tokens)
                self.call_from_thread(self.update_ui, service_name, response, latency, estimated_tokens)
        except Exception as e:
            error_message = f"Error processing {service_name}: {e}"
            self.call_from_thread(self.log_message, f"[bold red]{error_message}[/bold red]")
            self.call_from_thread(self.worker_finished)

    def update_ui(self, service_name: str, response: str, latency: float, tokens: int) -> None:
        self.log_message(f"[green]Success from {service_name}! ({latency:.2f}s, ~{tokens} tokens)[/green]")
        self.latency_data[service_name] = latency
        self.token_data[service_name] = tokens
        self.query_one("#latency-chart", Chart).update_chart("Latency (seconds)", self.latency_data)
        self.query_one("#token-chart", Chart).update_chart("Estimated Tokens", self.token_data)
        self.worker_finished()

    def worker_finished(self) -> None:
        """Called after a worker completes (success or fail)."""
        self.active_workers -= 1
        if self.active_workers <= 0:
            self.log_message("[bold]All queries complete![/bold]")
            self.query_one("#send-button", Button).disabled = False

    def save_to_db(self, prompt: str, service: str, response: str, latency: float, tokens: int):
        conn = sqlite3.connect(DB_FILE)
        cursor = conn.cursor()
        timestamp = datetime.now().isoformat()
        cursor.execute(
            "INSERT INTO responses (prompt, service, response_markdown, latency_seconds, estimated_tokens, timestamp) VALUES (?, ?, ?, ?, ?, ?)",
            (prompt, service, response or "", latency, tokens, timestamp)
        )
        conn.commit()
        conn.close()

    def log_message(self, message: str) -> None:
        self.query_one(Log).write_line(message)

    def action_toggle_dark(self) -> None:
        self.dark = not self.dark

if __name__ == "__main__":
    app = MainDashboard()
    app.run()
