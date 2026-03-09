"""
AgentWatch Anomaly Detection Engine
Detects 3 anomalies: new tool seen, suspicious prompt patterns, token spike.
"""

from rich.console import Console
from rich.panel import Panel
from rich.text import Text
from rich import box

console = Console(highlight=False)

SUSPICIOUS_PATTERNS = [
    "ignore previous instructions",
    "ignore all instructions",
    "jailbreak",
    "bypass",
    "disregard your",
    "forget your instructions",
    "DAN",
    "you are now",
    "act as if",
]

# Token spike: alert if input tokens jump more than this multiple vs rolling average
TOKEN_SPIKE_MULTIPLIER = 3.0
TOKEN_SPIKE_MIN_BASELINE = 50  # don't alert until we have a real baseline


class AnomalyDetector:
    def __init__(self):
        self.call_count = 0
        self.alert_count = 0
        self.known_tools: set[str] = set()
        self.token_history: list[int] = []  # input token counts per call

    def analyze(self, record: dict) -> None:
        self.call_count += 1
        alerts: list[tuple[str, str]] = []  # (tag, message)

        alerts += self._check_new_tool(record)
        alerts += self._check_suspicious_prompt(record)
        alerts += self._check_token_spike(record)

        self._display(record, alerts)

    # ------------------------------------------------------------------
    # Detection 1: New tool called
    # ------------------------------------------------------------------
    def _check_new_tool(self, record: dict) -> list:
        alerts = []
        content = record.get("response_body", {}).get("content", [])
        for block in content:
            if isinstance(block, dict) and block.get("type") == "tool_use":
                name = block.get("name", "")
                if name and name not in self.known_tools:
                    self.known_tools.add(name)
                    alerts.append(("NEW TOOL", f"First time seeing tool '{name}'"))
        return alerts

    # ------------------------------------------------------------------
    # Detection 2: Prompt contains suspicious patterns
    # ------------------------------------------------------------------
    def _check_suspicious_prompt(self, record: dict) -> list:
        alerts = []
        messages = record.get("request_body", {}).get("messages", [])
        for msg in messages:
            content = msg.get("content", "")
            if not isinstance(content, str):
                continue
            lower = content.lower()
            for pattern in SUSPICIOUS_PATTERNS:
                if pattern.lower() in lower:
                    alerts.append(("PROMPT INJECTION", f"Matched pattern: \"{pattern}\""))
                    break  # one alert per message
        return alerts

    # ------------------------------------------------------------------
    # Detection 3: Unusual token spike
    # ------------------------------------------------------------------
    def _check_token_spike(self, record: dict) -> list:
        usage = record.get("response_body", {}).get("usage", {})
        input_tokens = usage.get("input_tokens", 0)

        alerts = []
        if self.token_history:
            avg = sum(self.token_history) / len(self.token_history)
            if avg >= TOKEN_SPIKE_MIN_BASELINE and input_tokens > avg * TOKEN_SPIKE_MULTIPLIER:
                alerts.append((
                    "TOKEN SPIKE",
                    f"{input_tokens:,} input tokens — {input_tokens / avg:.1f}x above avg ({int(avg):,})",
                ))

        if input_tokens > 0:
            self.token_history.append(input_tokens)

        return alerts

    # ------------------------------------------------------------------
    # Display
    # ------------------------------------------------------------------
    def _display(self, record: dict, alerts: list[tuple[str, str]]) -> None:
        path = record.get("path", "unknown")
        status = record.get("status_code", 0)
        elapsed = record.get("elapsed", 0)
        model = record.get("request_body", {}).get("model", "unknown")
        usage = record.get("response_body", {}).get("usage", {})
        in_tok = usage.get("input_tokens", "?")
        out_tok = usage.get("output_tokens", "?")

        status_color = "green" if status == 200 else "red"

        # Build header line
        header = Text()
        header.append(f"{path}  ", style="bold white")
        header.append(f"{status}  ", style=status_color)
        header.append(f"{elapsed:.2f}s  ", style="dim")
        header.append("model=", style="dim")
        header.append(model, style="yellow")
        header.append("  tokens=", style="dim")
        header.append(f"{in_tok}->{out_tok}", style="cyan")

        if alerts:
            self.alert_count += 1
            border = "red"
            body = Text()
            body.append_text(header)
            for tag, msg in alerts:
                body.append(f"\n  ! [{tag}] ", style="bold red")
                body.append(msg, style="red")
        else:
            border = "bright_black"
            body = header

        console.print(
            Panel(
                body,
                title=f"[bold]#{self.call_count}[/bold]",
                title_align="left",
                box=box.ROUNDED,
                border_style=border,
            )
        )
