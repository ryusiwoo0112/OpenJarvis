"""Stale server registrations must never block a new server.

A server killed without running its cleanup (closed terminal, Ctrl+C in Git
Bash, Task Manager) leaves ``server.pid``/``server.json`` behind. Windows
reuses PIDs quickly, so that PID soon names an unrelated process and every
later ``jarvis serve`` failed with "Another server is already registered".
"""

from __future__ import annotations

import socket

import pytest

from openjarvis.cli import daemon_cmd

SERVE_ARGV = [
    r"C:\repo\.venv\Scripts\python.exe",
    r"C:\repo\.venv\Scripts\jarvis.exe",
    "serve",
]


@pytest.fixture
def windows(tmp_path, monkeypatch):
    monkeypatch.setattr(daemon_cmd, "_PID_FILE", tmp_path / "server.pid")
    monkeypatch.setattr(daemon_cmd, "_STATE_FILE", tmp_path / "server.json")
    monkeypatch.setattr(daemon_cmd, "DEFAULT_CONFIG_DIR", tmp_path)
    monkeypatch.setattr(daemon_cmd.sys, "platform", "win32")
    monkeypatch.setattr(daemon_cmd, "_pid_alive", lambda pid: True)
    procs = {
        17532: {"created_at": 1000.0, "argv": SERVE_ARGV},
        25452: {"created_at": 2000.0, "argv": SERVE_ARGV},
    }

    def identity(pid):
        proc = procs.get(pid)
        return None if proc is None else {"pid": pid, "created_at": proc["created_at"]}

    monkeypatch.setattr(daemon_cmd, "_portable_process_identity", identity)
    monkeypatch.setattr(
        daemon_cmd, "_process_argv", lambda pid: (procs.get(pid) or {}).get("argv")
    )
    monkeypatch.setattr(daemon_cmd, "_accepting_connections", lambda *a, **k: True)
    return procs


def _identity_file():
    return daemon_cmd._PID_FILE.with_suffix(".identity.json")


def test_windows_registration_records_creation_time(windows):
    daemon_cmd.record_server_state(17532, "127.0.0.1", 8000)
    assert daemon_cmd._read_pid_identity() == {"pid": 17532, "created_at": 1000.0}
    assert daemon_cmd._read_pid() == 17532


def test_recycled_windows_pid_is_cleared(windows):
    daemon_cmd.record_server_state(17532, "127.0.0.1", 8000)
    # The server was killed; Windows handed PID 17532 to another program.
    windows[17532] = {"created_at": 5000.0, "argv": [r"C:\Windows\explorer.exe"]}

    assert daemon_cmd._read_pid() is None
    assert not daemon_cmd._PID_FILE.exists()
    assert not daemon_cmd._STATE_FILE.exists()
    assert not _identity_file().exists()


def test_new_server_replaces_recycled_pid_registration(windows):
    daemon_cmd.record_server_state(17532, "127.0.0.1", 8000)
    windows[17532] = {"created_at": 5000.0, "argv": [r"C:\Windows\explorer.exe"]}

    daemon_cmd.record_server_state(25452, "127.0.0.1", 8000)

    assert daemon_cmd._read_pid_file() == 25452
    assert daemon_cmd._read_state()["pid"] == 25452


def test_legacy_registration_of_unrelated_process_is_stale(windows):
    # Files written by older versions carry no identity.
    daemon_cmd._PID_FILE.write_text("17532")
    windows[17532]["argv"] = [r"C:\Program Files\Steam\steam.exe"]

    daemon_cmd.record_server_state(25452, "127.0.0.1", 8000)

    assert daemon_cmd._read_pid_file() == 25452


@pytest.mark.parametrize(
    "argv",
    [
        SERVE_ARGV,
        [r"C:\repo\.venv\Scripts\jarvis.exe", "serve"],
        [r"C:\Python313\python.exe", "-m", "openjarvis.cli", "serve", "--port", "8000"],
    ],
)
def test_legacy_live_server_is_kept_and_migrated(windows, argv):
    daemon_cmd._PID_FILE.write_text("17532")
    windows[17532]["argv"] = argv

    assert daemon_cmd._read_pid() == 17532
    assert daemon_cmd._read_pid_identity() == {"pid": 17532, "created_at": 1000.0}


def test_running_server_is_still_respected(windows):
    daemon_cmd.record_server_state(17532, "127.0.0.1", 8000)

    with pytest.raises(RuntimeError, match="Another server is already registered"):
        daemon_cmd.record_server_state(25452, "127.0.0.1", 8001)

    assert daemon_cmd._read_pid_file() == 17532


def test_unverifiable_process_that_stopped_serving_is_replaced(windows, monkeypatch):
    # Access denied: the PID cannot be verified, but nothing listens on the
    # registered address any more, so it cannot be the running server.
    daemon_cmd.record_server_state(17532, "127.0.0.1", 8000)
    del windows[17532]
    monkeypatch.setattr(daemon_cmd, "_accepting_connections", lambda *a, **k: False)

    daemon_cmd.record_server_state(25452, "127.0.0.1", 8001)

    assert daemon_cmd._read_pid_file() == 25452


def test_new_server_bound_to_the_same_address_proves_old_one_gone(windows):
    daemon_cmd.record_server_state(17532, "127.0.0.1", 8000)
    del windows[17532]  # unverifiable, and a probe would reach the new server

    daemon_cmd.record_server_state(25452, "127.0.0.1", 8000)

    assert daemon_cmd._read_pid_file() == 25452


def test_pending_launch_is_not_judged_by_its_port(windows, monkeypatch):
    daemon_cmd._write_pid(17532, "127.0.0.1", 8000, ready=False, launch_token="a")
    monkeypatch.setattr(daemon_cmd, "_accepting_connections", lambda *a, **k: False)

    with pytest.raises(RuntimeError):
        daemon_cmd._write_pid(25452, "127.0.0.1", 8001, ready=False, launch_token="b")
    with daemon_cmd._state_lock():
        assert daemon_cmd._read_serving_pid_unlocked() == 17532


def test_start_check_drops_a_registration_that_stopped_serving(windows, monkeypatch):
    daemon_cmd.record_server_state(17532, "127.0.0.1", 8000)
    monkeypatch.setattr(daemon_cmd, "_accepting_connections", lambda *a, **k: False)

    with daemon_cmd._state_lock():
        assert daemon_cmd._read_serving_pid_unlocked() is None
    assert not daemon_cmd._PID_FILE.exists()


def test_cleanup_never_touches_memory_or_history(windows, tmp_path):
    data = ["memory.db", "traces.db", "agents.db", "knowledge.db", "config.toml"]
    for name in data:
        (tmp_path / name).write_bytes(b"keep me")
    daemon_cmd.record_server_state(17532, "127.0.0.1", 8000)
    windows[17532] = {"created_at": 5000.0, "argv": [r"C:\Windows\explorer.exe"]}

    daemon_cmd.record_server_state(25452, "127.0.0.1", 8000)

    for name in data:
        assert (tmp_path / name).read_bytes() == b"keep me"


def test_accepting_connections_probes_a_real_socket():
    listener = socket.socket()
    listener.bind(("127.0.0.1", 0))
    listener.listen()
    port = listener.getsockname()[1]
    try:
        assert daemon_cmd._accepting_connections("0.0.0.0", port)
    finally:
        listener.close()
    assert not daemon_cmd._accepting_connections("127.0.0.1", port, timeout=0.5)


def test_portable_identity_of_this_process():
    import os

    identity = daemon_cmd._portable_process_identity(os.getpid())
    assert identity is not None and identity["pid"] == os.getpid()
    assert daemon_cmd._is_serve_command(SERVE_ARGV)
