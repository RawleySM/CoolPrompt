import json
import time
import threading
from datetime import datetime
from playwright.sync_api import sync_playwright, BrowserContext

from textual.app import App, ComposeResult
from textual.containers import Container, VerticalScroll
from textual.widgets import Header, Footer, Input, Button, Log, Static
from textual.worker import get_current_worker

# Import from our custom modules
from web_automator import get_ai_response, USER_DATA_DIR, BROWSER_CONFIG
from database import setup_database, DB_FILE
import sqlite3

class Chart(Static):
    """A widget for displaying simple text-based bar charts."""
    def update_chart(self, title: str, data: dict):
        lines = [f"[bold]{title}[/bold]", "---"]
        if not data:
            self.update("\n".join(lines))
            return

        max_val = max(data.values()) if data else 1
        for service, value in sorted(data.items()):
            # Scale bar to a reasonable length (e.g., 20 chars max)
            bar_len = int((value / max_val) * 20) if max_val > 0 else 0
            bar = "█" * bar_len
            lines.append(f"{service.ljust(10)}: {value:<7.2f} {bar}")
        self.update("\n".join(lines))

class MainDashboard(App):
    """A Textual app to send prompts to multiple AIs in parallel."""

    CSS_PATH = "dashboard.css"
    BINDINGS = [("d", "toggle_dark", "Toggle dark mode"), ("q", "quit", "Quit")]

    def __init__(self):
        super().__init__()
        self.playwright = sync_playwright().start()
        self.browser_context: BrowserContext = None
        self.latency_data = {}
        self.token_data = {}
        self.active_workers = 0

    def compose(self) -> ComposeResult:
        yield Header()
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
        yield Footer()

    def on_mount(self) -> None:
        self.log_message("Welcome, Captain!")
        self.log_message("Setting up database...")
        if setup_database():
            self.log_message("[green]Database is ready.[/green]")
        else:
            self.log_message("[bold red]Database setup failed.[/bold red]")

        self.log_message("Launching persistent browser context... This may take a moment.")
        # Running headed is better for the user, as they can see what's happening and intervene if needed.
        # The user can change headless=True if they prefer.
        self.browser_context = self.playwright.chromium.launch_persistent_context(USER_DATA_DIR, headless=True)
        self.log_message(f"[green]Browser context launched.[/green]")
        self.log_message("Ready for your command.")
        self.query_one(Input).focus()

    def on_button_pressed(self, event: Button.Pressed) -> None:
        prompt = self.query_one(Input).text
        if not prompt:
            self.log_message("[yellow]Please enter a prompt first.[/yellow]")
            return

        event.button.disabled = True
        self.log_message(f"\n[bold]Aye aye! Sending prompt to all configured AIs...[/bold]")
        self.latency_data.clear()
        self.token_data.clear()
        self.query_one("#latency-chart", Chart).update_chart("Latency (seconds)", self.latency_data)
        self.query_one("#token-chart", Chart).update_chart("Estimated Tokens", self.token_data)
        self.active_workers = len(BROWSER_CONFIG)

        for service in BROWSER_CONFIG.keys():
            self.run_worker(self.run_ai_query, service, prompt, name=f"worker_{service}", thread=True)

    def run_ai_query(self, service_name: str, prompt: str) -> None:
        self.call_from_thread(self.log_message, f"Querying {service_name}...")

        start_time = time.time()
        try:
            response = get_ai_response(self.browser_context, service_name, prompt)
            latency = time.time() - start_time
            estimated_tokens = len(response or "") // 4

            self.save_to_db(prompt, service_name, response, latency, estimated_tokens)
            self.call_from_thread(self.update_ui, service_name, response, latency, estimated_tokens)
        except Exception as e:
            error_message = f"Error processing {service_name}: {e}"
            self.call_from_thread(self.log_message, f"[bold red]{error_message}[/bold red]")
            # Still call worker_finished to ensure the button is re-enabled
            self.call_from_thread(self.worker_finished)

    def update_ui(self, service_name: str, response: str, latency: float, tokens: int) -> None:
        self.log_message(f"[green]Success from {service_name}! ({latency:.2f}s, ~{tokens} tokens)[/green]")
        self.latency_data[service_name] = latency
        self.token_data[service_name] = tokens
        self.query_one("#latency-chart", Chart).update_chart("Latency (seconds)", self.latency_data)
        self.query_one("#token-chart", Chart).update_chart("Estimated Tokens", self.token_data)
        self.worker_finished()

    def worker_finished(self) -> None:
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

    def on_unmount(self) -> None:
        self.log_message("Closing browser context...")
        if self.browser_context:
            self.browser_context.close()
        self.playwright.stop()
        self.log_message("Safe travels, Captain!")

if __name__ == "__main__":
    app = MainDashboard()
    app.run()