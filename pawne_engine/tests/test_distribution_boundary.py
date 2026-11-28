# HIGH-LEVEL, OUT-OF-SYSTEM WORK
"""The installable distribution must not absorb preserved engine generations."""
from pathlib import Path
import re


ROOT = Path(__file__).resolve().parents[2]


def test_only_active_package_families_are_selected_for_distribution():
    text = (ROOT / "pyproject.toml").read_text(encoding="utf-8")
    section = re.search(r"\[tool\.setuptools\.packages\.find\](.*?)(?:\n\[|\Z)", text, re.S)
    assert section is not None
    include = re.search(r"^include\s*=\s*\[(.*?)\]", section.group(1), re.M | re.S)
    assert include is not None
    selected = re.findall(r'["\']([^"\']+)["\']', include.group(1))
    assert selected == ["pawne_engine*", "doodle_director*"]
    assert not any(name.startswith(("build", "engine_96969", "engine_mp4", "runtime")) for name in selected)
