#!/usr/bin/env python3
"""Keep the MCP servers of Claude Code off, and switch one on for a few hours when you need it.

    mcp_timer.py                    what is on, and until when
    mcp_timer.py on NAME [HOURS]    switch on (4 hours if you do not say)
    mcp_timer.py off NAME           switch off now
    mcp_timer.py off all            switch off everything you have not marked with keep
    mcp_timer.py keep NAME          leave this one on for good ("unkeep NAME" takes that back)
    mcp_timer.py sweep              switch off what ran out. Run it every hour, for example with cron

A server that Claude used within the last hours stays on, sweep does not cut it off in the middle of work.
Only servers you added for yourself ("claude mcp add -s user") are touched, not those of a project or a plugin.
"""
import json
import os
import subprocess
import sys
import time
from datetime import datetime
from pathlib import Path

HOME = Path.home()
CONFIG = os.environ.get("CLAUDE_CONFIG_DIR")
CLAUDE_JSON = Path(CONFIG, ".claude.json") if CONFIG else HOME / ".claude.json"
SESSIONS = (Path(CONFIG) if CONFIG else HOME / ".claude") / "projects"
STATE = Path(os.environ.get("XDG_CONFIG_HOME") or HOME / ".config") / "mcp-timer" / "state.json"
HOURS = 4


def load() -> dict:
    state = {"keep": [], "parked": {}, "until": {}}
    if STATE.exists():
        state.update(json.loads(STATE.read_text(encoding="utf-8")))
    return state


def save(state: dict) -> None:
    """The definitions can hold keys, so only you may read the file."""
    STATE.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    tmp = STATE.with_suffix(".tmp")
    tmp.unlink(missing_ok=True)
    with os.fdopen(os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600), "w", encoding="utf-8") as f:
        json.dump(state, f, indent=1)
    tmp.replace(STATE)


def running() -> dict:
    return json.loads(CLAUDE_JSON.read_text(encoding="utf-8")).get("mcpServers", {}) if CLAUDE_JSON.exists() else {}


def claude(*args: str) -> None:
    try:
        p = subprocess.run([os.environ.get("CLAUDE", "claude"), "mcp", *args], capture_output=True, text=True, timeout=90)
    except FileNotFoundError:
        sys.exit("claude not found. Set CLAUDE to its full path")
    if p.returncode:
        sys.exit(f"claude mcp {args[0]} failed: {(p.stderr or p.stdout).strip()[:300]}")


def switch_on(state: dict, name: str, hours: float) -> None:
    if name not in running():
        if name not in state["parked"]:
            sys.exit(f"unknown server: {name}")
        claude("add-json", "-s", "user", name, json.dumps(state["parked"][name]))
    state["until"][name] = time.time() + hours * 3600
    save(state)


def switch_off(state: dict, name: str) -> None:
    state["parked"][name] = running()[name]
    save(state)                                 # saved before it is removed, so it cannot get lost
    claude("remove", "-s", "user", name)
    state["until"].pop(name, None)
    save(state)


def last_used(names: list, since: float) -> dict:
    """When Claude last used a tool of these servers, from its own session files."""
    last = {}
    for path in SESSIONS.rglob("*.jsonl"):
        try:
            if path.stat().st_mtime < since:
                continue
            with path.open(encoding="utf-8", errors="ignore") as f:
                for line in f:
                    for name in names:
                        if f'"mcp__{name}__' in line and '"tool_use"' in line:
                            stamp = datetime.fromisoformat(json.loads(line)["timestamp"].replace("Z", "+00:00"))
                            last[name] = max(last.get(name, 0), stamp.timestamp())
        except (OSError, ValueError, KeyError, TypeError):
            continue
    return last


def sweep(state: dict) -> list:
    window, now, off = HOURS * 3600, time.time(), []
    names = [n for n in running() if n not in state["keep"]]
    used = last_used(names, now - window) if names else {}
    for name in names:
        if name not in state["until"]:          # switched on by hand: its time starts now
            state["until"][name] = now + window
            save(state)
        elif max(state["until"][name], used.get(name, 0) + window) <= now:
            switch_off(state, name)
            off.append(name)
    return off


def status(state: dict) -> None:
    on = running()
    for name in sorted(on):
        until = state["until"].get(name)
        note = "always" if name in state["keep"] else time.strftime("until %a %H:%M", time.localtime(until)) if until else "no end set"
        print(f"on   {name}  ({note})")
    for name in sorted(set(state["parked"]) - set(on)):
        print(f"off  {name}")


def main(args: list) -> None:
    state = load()
    match args:
        case []:
            status(state)
        case ["on", name, *rest] if len(rest) < 2:
            try:
                hours = float(rest[0]) if rest else HOURS
            except ValueError:
                sys.exit(f"not a number of hours: {rest[0]}")
            switch_on(state, name, hours)
            print(f"{name} is on for {hours:g} h. A session that is open already needs /mcp to see it")
        case ["off", name]:
            names = [n for n in running() if n not in state["keep"]] if name == "all" else [name]
            for n in names:
                if n not in running():
                    sys.exit(f"not on: {n}")
                switch_off(state, n)
                print(f"{n} is off")
        case ["keep", name]:
            state["keep"] = sorted({*state["keep"], name})
            save(state)
        case ["unkeep", name]:
            state["keep"] = [n for n in state["keep"] if n != name]
            save(state)
        case ["sweep"]:
            for name in sweep(state):
                print(f"{name} is off")
        case _:
            sys.exit(__doc__)


if __name__ == "__main__":
    main(sys.argv[1:])
