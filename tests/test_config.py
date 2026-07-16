from pathlib import Path

from src import config


def test_project_root_resolves_to_repo():
    assert (config.PROJECT_ROOT / "home.py").exists()
    assert config.MOCKS_DIR == config.SRC_DIR / "mocks"


def test_paths_are_pathlib():
    for p in (config.IMAGES_DIR, config.AUTH_FILE, config.BG_IMAGE, config.MOCKS_DIR):
        assert isinstance(p, Path)


def test_institution_code_mapping():
    assert config.institution_code("Walden University") == "waldenu"
    assert config.institution_code("University of Arizona Global Campus") == "uagc"
    assert config.institution_code("Unknown School") is None


def test_defaults_when_no_secrets(monkeypatch):
    # Isolate from any real .streamlit/secrets.toml on disk.
    monkeypatch.setattr(config, "_secrets", lambda: {})
    assert config.model() == config.DEFAULT_MODEL
    assert config.anthropic_key() is None
    assert config.canvas_token("uagc") is None
    assert config.cookie_key() is None


def test_secret_accessors_read_values(monkeypatch):
    monkeypatch.setattr(config, "_secrets", lambda: {
        "anthropic_key": "sk-ant-test",
        "model": "claude-test",
        "canvas": {"uagc": "tok-uagc"},
        "auth": {"cookie_key": "ck"},
    })
    assert config.anthropic_key() == "sk-ant-test"
    assert config.model() == "claude-test"
    assert config.canvas_token("uagc") == "tok-uagc"
    assert config.canvas_token("waldenu") is None
    assert config.cookie_key() == "ck"
