import json
import time
from datetime import datetime, timezone

import pytest

import mcp_timer as m

SERVER = {"type": "http", "url": "https://mcp.example", "headers": {"Authorization": "Bearer secret"}}


@pytest.fixture(autouse=True)
def home(tmp_path, monkeypatch):
    """A made-up home folder, and a stand-in for "claude mcp" that edits the file like the real one."""
    monkeypatch.setattr(m, "CLAUDE_JSON", tmp_path / ".claude.json")
    monkeypatch.setattr(m, "SESSIONS", tmp_path / "projects")
    monkeypatch.setattr(m, "STATE", tmp_path / "config" / "state.json")
    write({"a": SERVER, "b": SERVER})

    def claude(action, *rest):
        servers = m.running()
        if action == "remove":
            assert m.load()["parked"][rest[-1]] == servers.pop(rest[-1])     # saved first
        else:
            servers[rest[-2]] = json.loads(rest[-1])
        write(servers)
    monkeypatch.setattr(m, "claude", claude)


def write(servers):
    m.CLAUDE_JSON.write_text(json.dumps({"mcpServers": servers, "other": 1}))


def end(name, seconds):
    state = m.load()
    state["until"][name] = time.time() + seconds
    m.save(state)


def test_off_and_on_gives_back_the_same_server():
    m.main(["off", "a"])
    assert list(m.running()) == ["b"]
    m.main(["on", "a", "2"])
    assert m.running()["a"] == SERVER
    assert m.load()["until"]["a"] == pytest.approx(time.time() + 7200, abs=5)


def test_state_is_private():
    m.main(["off", "a"])
    assert m.STATE.stat().st_mode & 0o777 == 0o600


def test_off_all_respects_keep():
    m.main(["keep", "b"])
    m.main(["off", "all"])
    assert list(m.running()) == ["b"]


def test_sweep():
    m.main(["sweep"])                           # first sweep only starts the clock
    assert set(m.running()) == {"a", "b"}
    end("a", -1)
    m.main(["sweep"])
    assert list(m.running()) == ["b"]


def test_sweep_leaves_a_server_in_use(tmp_path):
    (tmp_path / "projects" / "x").mkdir(parents=True)
    line = {"timestamp": datetime.now(timezone.utc).isoformat(), "message": {"content": [{"type": "tool_use", "name": "mcp__a__search"}]}}
    (tmp_path / "projects" / "x" / "s.jsonl").write_text("broken\n" + json.dumps(line, separators=(",", ":")) + "\n")
    end("a", -1), end("b", -1)
    m.main(["sweep"])
    assert list(m.running()) == ["a"]


@pytest.mark.parametrize("args", [["on", "nope"], ["off", "nope"], ["on", "a", "soon"], ["what"]])
def test_mistakes(args):
    with pytest.raises(SystemExit) as e:
        m.main(args)
    assert e.value.code
    assert set(m.running()) == {"a", "b"}


def test_no_claude_settings_yet():
    m.CLAUDE_JSON.unlink()
    m.main([]), m.main(["sweep"])
