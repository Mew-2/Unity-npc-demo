from __future__ import annotations

import re
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]

if not (ROOT / ".git").exists():
    pytest.skip("repository checks require a git checkout", allow_module_level=True)


def _git(*args: str, check: bool = True) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        ["git", *args],
        cwd=ROOT,
        text=True,
        encoding="utf-8",
        errors="replace",
        capture_output=True,
        check=check,
    )


def test_local_artifacts_are_ignored_and_untracked() -> None:
    tracked = _git("ls-files").stdout.splitlines()
    forbidden_prefixes = (
        "DawnAndDusk/Assets/_LocalTest/",
        "server/.venv/",
        "server/logs/",
        ".tmp/",
    )
    assert not any(path.startswith(forbidden_prefixes) for path in tracked)

    for ignored_path in (
        "DawnAndDusk/Assets/_LocalTest/example",
        "server/.venv/example",
        "server/logs/turns.jsonl",
        ".tmp/example.md",
    ):
        result = _git("check-ignore", "-q", ignored_path, check=False)
        assert result.returncode == 0, ignored_path


def test_no_deepseek_key_like_secret_is_tracked() -> None:
    result = _git(
        "grep",
        "-I",
        "-n",
        "-E",
        r"sk-[A-Za-z0-9_-]{20,}",
        check=False,
    )
    assert result.returncode == 1, (
        "potential API key found in tracked files:\n" + result.stdout
    )


def test_markdown_local_links_resolve() -> None:
    markdown_files = [ROOT / "README.md", *sorted((ROOT / "docs").glob("*.md"))]
    link_pattern = re.compile(r"!?\[[^\]]*\]\(([^)\s]+)")
    for markdown in markdown_files:
        for target in link_pattern.findall(markdown.read_text(encoding="utf-8")):
            if target.startswith(("http://", "https://", "mailto:", "#")):
                continue
            path_part = target.split("#", 1)[0]
            if path_part:
                assert (markdown.parent / path_part).resolve().exists(), (
                    f"broken local link in {markdown.relative_to(ROOT)}: {target}"
                )


def test_unity_handoff_contract() -> None:
    version = (ROOT / "DawnAndDusk/ProjectSettings/ProjectVersion.txt").read_text(
        encoding="utf-8"
    )
    assert "m_EditorVersion: 2022.3.62f3c1" in version

    editor_sources = "\n".join(
        path.read_text(encoding="utf-8", errors="replace")
        for path in (ROOT / "DawnAndDusk/Assets/Editor").glob("*.cs")
    )
    for menu in (
        "Tools/DawnAndDusk/Build Kawaii Animator",
        "Tools/DawnAndDusk/Build Apartment Demo",
        "Tools/DawnAndDusk/Bake House NavMesh",
    ):
        assert f'[MenuItem("{menu}")]' in editor_sources
