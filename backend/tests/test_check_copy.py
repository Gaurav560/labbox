"""What Check copies of a learner's files: their work, never what a build tool makes again. After a lesson's own
`mvn package` the jar alone was over the limit and every Check was refused (24 December 2026)."""
import pytest
from fastapi import HTTPException

from app import checker


def put(root, files: dict[str, int | str]) -> None:
    for name, what in files.items():
        p = root / name
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_bytes(b"x" * what) if isinstance(what, int) else p.write_text(what)


def copied(root) -> set[str]:
    return {str(p.relative_to(root)) for p in root.rglob("*") if p.is_file()}


def test_build_folders_stay_behind(tmp_path):
    src, dst = tmp_path / "src", tmp_path / "dst"
    put(src, {"03-api/pom.xml": "<project/>", "03-api/src/main/java/App.java": "class App {}", "03-api/target/app.jar": 60 * 1024 * 1024,
              "Cargo.toml": "[workspace]", "target/debug/app": 10, "01-one/Cargo.toml": "[package]", "01-one/src/main.rs": "fn main() {}"})
    checker.copy_workspace(src, dst)
    assert copied(dst) == {"03-api/pom.xml", "03-api/src/main/java/App.java", "Cargo.toml", "01-one/Cargo.toml", "01-one/src/main.rs"}


def test_a_learners_own_folder_called_target_is_copied(tmp_path):
    src, dst = tmp_path / "src", tmp_path / "dst"
    put(src, {"05-files/target/report.txt": "mine", "05-files/main.py": "print(1)", "build/notes.txt": "mine too"})
    checker.copy_workspace(src, dst)
    assert copied(dst) == {"05-files/target/report.txt", "05-files/main.py", "build/notes.txt"}


def test_too_big_names_the_largest_files(tmp_path, monkeypatch):
    monkeypatch.setattr(checker, "MAX_COPY_BYTES", 3 * 1024 * 1024)
    src = tmp_path / "src"
    put(src, {"data/log.bin": 2 * 1024 * 1024, "video.mp4": 5 * 1024 * 1024, "main.py": "print(1)"})
    with pytest.raises(HTTPException) as e:
        checker.copy_workspace(src, tmp_path / "dst")
    assert e.value.status_code == 413
    assert "video.mp4 (5 MB), data/log.bin (2 MB)" in e.value.detail and "`rm video.mp4`" in e.value.detail
