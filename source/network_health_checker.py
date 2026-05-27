#!/usr/bin/env python3
from __future__ import annotations

import threading
import tkinter as tk
from tkinter import ttk

from network_checks import interpret_results, response_time_label, run_all_checks


COLOR_MAP = {
    "green": "#1f7a3a",
    "yellow": "#a66a00",
    "red": "#b00020",
    "neutral": "#444444",
}


class NetworkHealthCheckerApp:
    def __init__(self, root: tk.Tk):
        self.root = root
        self.root.title("Network Health Checker")
        self.root.geometry("560x520")
        self.root.minsize(520, 480)

        self.last_results_text = "No check has been run yet."

        self._build_ui()

    def _build_ui(self) -> None:
        self.root.columnconfigure(0, weight=1)

        main = ttk.Frame(self.root, padding=18)
        main.grid(row=0, column=0, sticky="nsew")
        main.columnconfigure(0, weight=1)

        title = ttk.Label(main, text="Network Health Checker", font=("TkDefaultFont", 18, "bold"))
        title.grid(row=0, column=0, sticky="w")

        subtitle = ttk.Label(main, text="Click one button to check your internet and network basics.")
        subtitle.grid(row=1, column=0, sticky="w", pady=(4, 14))

        self.status_label = ttk.Label(main, text="Not checked yet", font=("TkDefaultFont", 16, "bold"))
        self.status_label.grid(row=2, column=0, sticky="w")

        self.message_label = ttk.Label(main, text="Click Check Network Health to begin.", wraplength=500)
        self.message_label.grid(row=3, column=0, sticky="we", pady=(6, 12))

        button_row = ttk.Frame(main)
        button_row.grid(row=4, column=0, sticky="w", pady=(0, 14))

        self.check_button = ttk.Button(button_row, text="Check Network Health", command=self.start_check)
        self.check_button.grid(row=0, column=0, padx=(0, 8))

        self.copy_button = ttk.Button(button_row, text="Copy Results", command=self.copy_results)
        self.copy_button.grid(row=0, column=1)

        details = ttk.LabelFrame(main, text="Details", padding=12)
        details.grid(row=5, column=0, sticky="nsew", pady=(0, 12))
        details.columnconfigure(1, weight=1)

        self.detail_vars = {
            "Local IP": tk.StringVar(value="Not checked"),
            "Public IP": tk.StringVar(value="Not checked"),
            "Router/Gateway": tk.StringVar(value="Not checked"),
            "DNS": tk.StringVar(value="Not checked"),
            "Internet": tk.StringVar(value="Not checked"),
            "Response time": tk.StringVar(value="Not checked"),
            "Last checked": tk.StringVar(value="Never"),
        }

        for row, (label, var) in enumerate(self.detail_vars.items()):
            ttk.Label(details, text=f"{label}:").grid(row=row, column=0, sticky="w", padx=(0, 12), pady=2)
            ttk.Label(details, textvariable=var).grid(row=row, column=1, sticky="w", pady=2)

        next_steps_frame = ttk.LabelFrame(main, text="Suggested next steps", padding=12)
        next_steps_frame.grid(row=6, column=0, sticky="nsew", pady=(0, 12))
        next_steps_frame.columnconfigure(0, weight=1)

        self.next_steps_label = ttk.Label(next_steps_frame, text="No action needed yet.", wraplength=500)
        self.next_steps_label.grid(row=0, column=0, sticky="we")

        note = ttk.Label(
            main,
            text="Note: These checks are basic indicators. VPNs, firewalls, captive portals, or some networks may affect results.",
            wraplength=500,
            foreground="#555555",
        )
        note.grid(row=7, column=0, sticky="we", pady=(4, 0))

    def start_check(self) -> None:
        self.check_button.configure(state="disabled")
        self.status_label.configure(text="Checking...", foreground=COLOR_MAP["neutral"])
        self.message_label.configure(text="Running basic network checks. This may take a few seconds.")
        self.next_steps_label.configure(text="Please wait...")

        thread = threading.Thread(target=self._run_check_thread, daemon=True)
        thread.start()

    def _run_check_thread(self) -> None:
        try:
            results = run_all_checks()
            summary = interpret_results(results)
            self.root.after(0, lambda: self.show_results(results, summary))
        except Exception as exc:  # defensive: GUI should never crash from a check failure
            self.root.after(0, lambda: self.show_error(exc))

    def show_results(self, results, summary) -> None:
        color = COLOR_MAP.get(summary.level, COLOR_MAP["neutral"])
        self.status_label.configure(text=summary.title, foreground=color)
        self.message_label.configure(text=summary.message)

        response_label = response_time_label(results.response_seconds)
        if results.response_seconds is not None:
            response_text = f"{response_label} ({results.response_seconds:.2f}s)"
        else:
            response_text = response_label

        checked_at = results.checked_at.strftime("%Y-%m-%d %H:%M:%S") if results.checked_at else "Unknown"

        self.detail_vars["Local IP"].set(results.local_ip or "Not found")
        self.detail_vars["Public IP"].set(results.public_ip or "Not available")
        self.detail_vars["Router/Gateway"].set(results.gateway or "Not detected")
        self.detail_vars["DNS"].set("Working" if results.dns_ok else "Problem detected")
        self.detail_vars["Internet"].set("Reachable" if results.internet_ok else "Not reachable")
        self.detail_vars["Response time"].set(response_text)
        self.detail_vars["Last checked"].set(checked_at)

        self.next_steps_label.configure(text="\n".join(f"• {step}" for step in summary.next_steps))
        self.last_results_text = self.format_results_text(results, summary)
        self.check_button.configure(state="normal")

    def show_error(self, exc: Exception) -> None:
        self.status_label.configure(text="Some checks could not be completed", foreground=COLOR_MAP["yellow"])
        self.message_label.configure(text="The app could not finish the network check, but it did not change any network settings.")
        self.next_steps_label.configure(text="• Try checking again.\n• If this keeps happening, restart the app.")
        self.last_results_text = f"Network Health Checker error: {exc}"
        self.check_button.configure(state="normal")

    def format_results_text(self, results, summary) -> str:
        lines = [
            "Network Health Checker Results",
            "================================",
            f"Status: {summary.title}",
            f"Explanation: {summary.message}",
            "",
            "Details:",
        ]
        for label, var in self.detail_vars.items():
            lines.append(f"- {label}: {var.get()}")
        lines.extend(["", "Suggested next steps:"])
        lines.extend(f"- {step}" for step in summary.next_steps)
        return "\n".join(lines)

    def copy_results(self) -> None:
        self.root.clipboard_clear()
        self.root.clipboard_append(self.last_results_text)
        self.root.update_idletasks()
        self.copy_button.configure(text="Copied")
        self.root.after(1500, lambda: self.copy_button.configure(text="Copy Results"))


def main() -> None:
    root = tk.Tk()
    app = NetworkHealthCheckerApp(root)
    root.mainloop()


if __name__ == "__main__":
    main()
