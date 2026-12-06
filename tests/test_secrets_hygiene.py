import os
import re
import subprocess
from pathlib import Path

import pytest

from mcp_server import config as mcp_config
from src import config as app_config

ROOT = Path(__file__).resolve().parents[1]
ENV_PATH = ROOT / ".env"
EXAMPLE_PATH = ROOT / ".env.example"
SECRET_KEYS = (
    "API_KEY_USER",
    "API_KEY_MODERATOR",
    "MCP_IDENTITY_SECRET",
    "MCP_APPROVAL_SECRET",
)
MCP_SECRET_KEYS = ("MCP_IDENTITY_SECRET", "MCP_APPROVAL_SECRET")
PLACEHOLDER = "CHANGE_ME_GENERATE_WITH_secrets.token_urlsafe_32"


def _read_env(path: Path) -> dict[str, str]:
    values: dict[str, str] = {}
    if not path.exists():
        return values
    for line in path.read_text(encoding="utf-8").splitlines():
        match = re.match(r"^\s*([A-Za-z_][A-Za-z0-9_]*)\s*=\s*(.*)$", line)
        if match:
            values[match.group(1)] = match.group(2).strip().strip("\"'")
    return values


def _tracked_files() -> list[Path]:
    result = subprocess.run(
        ["git", "ls-files", "-z"],
        cwd=ROOT,
        capture_output=True,
        check=True,
    )
    return [ROOT / item.decode("utf-8") for item in result.stdout.split(b"\0") if item]


def test_current_secrets_are_not_in_tracked_files():
    values = _read_env(ENV_PATH)
    secrets = {
        key: value
        for key, value in values.items()
        if key in SECRET_KEYS and len(value) >= 8 and value != PLACEHOLDER
    }
    if not secrets:
        pytest.skip("aucune valeur secrète actuelle dans .env")

    leaked: list[str] = []
    for path in _tracked_files():
        try:
            content = path.read_bytes()
        except OSError:
            continue
        for key, value in secrets.items():
            if value.encode("utf-8") in content:
                leaked.append(f"{path.relative_to(ROOT)}:{key}")
    assert not leaked, "valeurs secrètes présentes dans des fichiers suivis: " + ", ".join(leaked)


@pytest.mark.parametrize(
    ("module", "keys"),
    [
        (app_config, SECRET_KEYS),
        (mcp_config, MCP_SECRET_KEYS),
    ],
)
def test_config_has_no_non_empty_secret_defaults(module, keys):
    source = Path(module.__file__).read_text(encoding="utf-8")
    for key in keys:
        default_pattern = re.compile(
            rf'os\.getenv\(\s*["\']{key}["\']\s*,\s*["\'][^"\']+["\']'
        )
        assert not default_pattern.search(source), (
            f"{Path(module.__file__).name} contient une valeur par défaut pour {key}"
        )
        assert f'_required("{key}")' in source, (
            f"{Path(module.__file__).name} ne déclare pas {key} comme obligatoire"
        )


def test_env_example_contains_only_placeholders():
    values = _read_env(EXAMPLE_PATH)
    example = EXAMPLE_PATH.read_text(encoding="utf-8")
    assert "secrets.token_urlsafe(32)" in example
    for key in SECRET_KEYS:
        assert values.get(key) == PLACEHOLDER, f"{key} doit rester un placeholder dans .env.example"


@pytest.mark.parametrize(
    ("module", "keys"),
    [
        (app_config, SECRET_KEYS),
        (mcp_config, MCP_SECRET_KEYS),
    ],
)
def test_settings_refuse_to_start_without_each_secret(monkeypatch, module, keys):
    for missing in keys:
        for key in keys:
            monkeypatch.setenv(key, "unit-test-value-not-a-real-secret")
        monkeypatch.delenv(missing, raising=False)
        with pytest.raises(RuntimeError, match=missing):
            module.get_settings()
