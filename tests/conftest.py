"""Isolate all pytest tests from live user runtime config, journal, and caches."""

from __future__ import annotations

import os
from pathlib import Path

os.environ.setdefault("STRATDESK_DISABLE_FYERS_NETWORK", "1")

import pytest


@pytest.fixture(autouse=True)
def _isolate_user_data_files(monkeypatch, tmp_path: Path):
    import app.config as cfg_mod
    import app.journal as j_mod
    import app.main as main_mod
    import app.positions as pos_mod
    import app.providers.fyers_provider as fp_mod
    import app.users as users_mod

    monkeypatch.setattr(cfg_mod, "SETTINGS_PATH", tmp_path / "runtime_settings.json")
    monkeypatch.setattr(fp_mod, "LAST_CHAINS_PATH", tmp_path / "last_chains.json")
    monkeypatch.setattr(fp_mod, "MASTER_CACHE_PATH", tmp_path / "fo_master.json")
    if hasattr(main_mod, "journal"):
        monkeypatch.setattr(main_mod.journal, "_path", tmp_path / "trading_journal.json")
    if hasattr(main_mod, "paper_positions"):
        monkeypatch.setattr(main_mod.paper_positions, "_path", tmp_path / "paper_positions.json")
        monkeypatch.setattr(main_mod.paper_positions, "_positions", [])
    if hasattr(main_mod, "live_combos"):
        monkeypatch.setattr(main_mod.live_combos, "_path", tmp_path / "live_combos.json")
        monkeypatch.setattr(main_mod.live_combos, "_combos", [])
    if hasattr(main_mod, "users"):
        monkeypatch.setattr(main_mod.users, "_path", tmp_path / "allowed_users.json")
        monkeypatch.setattr(main_mod.users, "users", {})
    monkeypatch.setattr(pos_mod, "PAPER_POSITIONS_PATH", tmp_path / "paper_positions.json")
    monkeypatch.setattr(pos_mod, "LIVE_COMBOS_PATH", tmp_path / "live_combos.json")
    monkeypatch.setattr(j_mod, "JOURNAL_PATH", tmp_path / "trading_journal.json")
    monkeypatch.setattr(users_mod, "USERS_PATH", tmp_path / "allowed_users.json")
