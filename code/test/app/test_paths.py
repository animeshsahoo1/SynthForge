"""The server's folders for saved configurations and run packs."""

import logging
from pathlib import Path

from synthforge.api import paths


def test_uses_the_folder_from_the_environment_when_it_can_be_written(tmp_path, monkeypatch):
    monkeypatch.setenv("SYNTHFORGE_STORE_DIR", str(tmp_path / "data"))
    assert paths.data_dir("SYNTHFORGE_STORE_DIR", "x") == tmp_path / "data"
    assert (tmp_path / "data").is_dir()


def test_without_the_variable_it_uses_a_temporary_folder(monkeypatch):
    monkeypatch.delenv("SYNTHFORGE_STORE_DIR", raising=False)
    assert paths.data_dir("SYNTHFORGE_STORE_DIR", "synthforge_test") == Path(paths.tempfile.gettempdir()) / "synthforge_test"


def test_falls_back_with_a_warning_when_the_folder_cannot_be_written(tmp_path, monkeypatch, caplog):
    blocked = tmp_path / "file-not-folder"
    blocked.write_text("a file, so nothing can be created below it")
    monkeypatch.setenv("SYNTHFORGE_RUNS_DIR", str(blocked / "runs"))
    with caplog.at_level(logging.WARNING, logger="synthforge"):
        got = paths.data_dir("SYNTHFORGE_RUNS_DIR", "synthforge_test")
    assert got == Path(paths.tempfile.gettempdir()) / "synthforge_test"
    assert "cannot be written to" in caplog.text
