#!/usr/bin/env python3
"""
Interactive Ollama model remover.

Controls:
  Up/Down        Move cursor
  Space          Toggle the current model: [ ] <-> [*]
  Enter          Delete selected models after confirmation
  r              Reload model list
  a              Toggle all models
  q or Esc       Quit
"""

from __future__ import annotations

import argparse
import curses
import shutil
import subprocess
import sys
from dataclasses import dataclass


@dataclass(frozen=True)
class Model:
    name: str
    model_id: str = ""
    size: str = ""
    modified: str = ""


def run_command(args: list[str]) -> tuple[int, str, str]:
    try:
        proc = subprocess.run(
            args,
            text=True,
            capture_output=True,
            check=False,
        )
    except FileNotFoundError:
        return 127, "", f"Command not found: {args[0]}"

    return proc.returncode, proc.stdout.strip(), proc.stderr.strip()


def parse_ollama_list(output: str) -> list[Model]:
    models: list[Model] = []

    for raw_line in output.splitlines():
        line = raw_line.strip()
        if not line or line.upper().startswith("NAME "):
            continue

        parts = line.split()
        if not parts:
            continue

        name = parts[0]
        model_id = parts[1] if len(parts) > 1 else ""

        size = ""
        modified_start = 2
        if len(parts) > 2:
            if parts[2] == "-":
                size = "-"
                modified_start = 3
            elif len(parts) > 3:
                size = " ".join(parts[2:4])
                modified_start = 4
            else:
                size = parts[2]
                modified_start = 3

        modified = " ".join(parts[modified_start:]) if len(parts) > modified_start else ""
        models.append(Model(name=name, model_id=model_id, size=size, modified=modified))

    return models


def load_models() -> tuple[list[Model], str | None]:
    code, stdout, stderr = run_command(["ollama", "list"])
    if code != 0:
        return [], stderr or stdout or f"ollama list failed with exit code {code}"
    return parse_ollama_list(stdout), None


def safe_addstr(window: curses.window, y: int, x: int, text: str, attr: int = 0) -> None:
    height, width = window.getmaxyx()
    if y < 0 or y >= height or x >= width:
        return

    available = max(0, width - x - 1)
    if available == 0:
        return

    try:
        window.addstr(y, x, text[:available], attr)
    except curses.error:
        pass


def confirm_delete(stdscr: curses.window, selected_count: int) -> bool:
    stdscr.clear()
    safe_addstr(stdscr, 1, 2, "Confirm Delete", curses.A_BOLD)
    safe_addstr(
        stdscr,
        3,
        2,
        f"Delete {selected_count} selected model(s) from Ollama? This cannot be undone.",
    )
    safe_addstr(stdscr, 5, 2, "Press y to delete, or any other key to cancel.")
    stdscr.refresh()

    return stdscr.getch() in (ord("y"), ord("Y"))


def delete_models(stdscr: curses.window, models: list[Model]) -> list[str]:
    results: list[str] = []

    for index, model in enumerate(models, start=1):
        stdscr.clear()
        safe_addstr(stdscr, 1, 2, "Deleting Models", curses.A_BOLD)
        safe_addstr(stdscr, 3, 2, f"{index}/{len(models)}: ollama rm {model.name}")
        stdscr.refresh()

        code, stdout, stderr = run_command(["ollama", "rm", model.name])
        if code == 0:
            results.append(f"Deleted {model.name}")
        else:
            error = stderr or stdout or f"exit code {code}"
            results.append(f"Failed {model.name}: {error}")

    return results


def render(
    stdscr: curses.window,
    models: list[Model],
    selected: set[int],
    cursor: int,
    scroll: int,
    error: str | None,
    status: str,
) -> None:
    stdscr.clear()
    height, width = stdscr.getmaxyx()

    safe_addstr(stdscr, 0, 2, "Ollama Model Remover", curses.A_BOLD)
    safe_addstr(
        stdscr,
        1,
        2,
        "Up/Down: move  Space: mark [ ] -> [*]  Enter: delete  a: all  r: reload  q: quit",
        curses.A_DIM,
    )

    if error:
        safe_addstr(stdscr, 3, 2, f"Error: {error}", curses.A_BOLD)
        return

    if not models:
        safe_addstr(stdscr, 3, 2, "No Ollama models found.")
        safe_addstr(stdscr, 5, 2, status, curses.A_DIM)
        return

    header = f"{'':3} {'Sel':3} {'Model':32} {'ID':14} {'Size':10} Modified"
    safe_addstr(stdscr, 3, 2, header[: max(0, width - 4)], curses.A_BOLD)

    list_top = 4
    list_height = max(1, height - list_top - 2)
    visible_models = models[scroll : scroll + list_height]

    for row, model in enumerate(visible_models):
        model_index = scroll + row
        marker = "[*]" if model_index in selected else "[ ]"
        pointer = "->" if model_index == cursor else "  "
        line = (
            f"{pointer:3} {marker:3} "
            f"{model.name[:32]:32} "
            f"{model.model_id[:14]:14} "
            f"{model.size[:10]:10} "
            f"{model.modified}"
        )
        attr = curses.A_REVERSE if model_index == cursor else 0
        safe_addstr(stdscr, list_top + row, 2, line, attr)

    footer = f"{len(selected)} selected | {status}"
    safe_addstr(stdscr, height - 1, 2, footer[: max(0, width - 4)], curses.A_DIM)


def clamp_cursor(cursor: int, models: list[Model]) -> int:
    if not models:
        return 0
    return max(0, min(cursor, len(models) - 1))


def adjust_scroll(cursor: int, scroll: int, height: int) -> int:
    list_height = max(1, height - 6)
    if cursor < scroll:
        return cursor
    if cursor >= scroll + list_height:
        return cursor - list_height + 1
    return scroll


def run_tui(stdscr: curses.window, no_confirm: bool) -> None:
    curses.curs_set(0)
    stdscr.keypad(True)

    models, error = load_models()
    selected: set[int] = set()
    cursor = 0
    scroll = 0
    status = "Loaded models from `ollama list`."

    while True:
        height, _ = stdscr.getmaxyx()
        cursor = clamp_cursor(cursor, models)
        scroll = adjust_scroll(cursor, scroll, height)
        render(stdscr, models, selected, cursor, scroll, error, status)
        stdscr.refresh()

        key = stdscr.getch()

        if key in (ord("q"), ord("Q"), 27):
            return

        if key in (curses.KEY_UP, ord("k")):
            cursor = max(0, cursor - 1)
        elif key in (curses.KEY_DOWN, ord("j")):
            cursor = min(len(models) - 1, cursor + 1) if models else 0
        elif key == curses.KEY_HOME:
            cursor = 0
        elif key == curses.KEY_END:
            cursor = max(0, len(models) - 1)
        elif key == curses.KEY_PPAGE:
            cursor = max(0, cursor - max(1, height - 6))
        elif key == curses.KEY_NPAGE:
            cursor = min(len(models) - 1, cursor + max(1, height - 6)) if models else 0
        elif key == ord(" "):
            if models:
                if cursor in selected:
                    selected.remove(cursor)
                else:
                    selected.add(cursor)
        elif key in (ord("a"), ord("A")):
            if len(selected) == len(models):
                selected.clear()
            else:
                selected = set(range(len(models)))
        elif key in (ord("r"), ord("R")):
            models, error = load_models()
            selected.clear()
            cursor = 0
            scroll = 0
            status = "Reloaded models from `ollama list`."
        elif key in (10, 13, curses.KEY_ENTER):
            if error:
                status = "Fix the Ollama error, then press r to reload."
                continue

            if not selected:
                status = "No models selected. Press Space to mark a model first."
                continue

            selected_models = [models[index] for index in sorted(selected)]
            if no_confirm or confirm_delete(stdscr, len(selected_models)):
                results = delete_models(stdscr, selected_models)
                models, error = load_models()
                selected.clear()
                cursor = clamp_cursor(cursor, models)
                scroll = adjust_scroll(cursor, scroll, height)
                status = " | ".join(results[:2])
                if len(results) > 2:
                    status += f" | +{len(results) - 2} more"
            else:
                status = "Delete cancelled."


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Use arrow keys and Space to select Ollama models, then Enter to remove them."
    )
    parser.add_argument(
        "--no-confirm",
        action="store_true",
        help="Delete selected models immediately when Enter is pressed.",
    )
    args = parser.parse_args()

    if shutil.which("ollama") is None:
        print("Error: `ollama` was not found in PATH.", file=sys.stderr)
        return 1

    try:
        curses.wrapper(run_tui, args.no_confirm)
    except KeyboardInterrupt:
        return 130

    return 0


if __name__ == "__main__":
    raise SystemExit(main())

