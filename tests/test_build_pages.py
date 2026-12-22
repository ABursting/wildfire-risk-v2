import importlib.util
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def _mod():
    spec = importlib.util.spec_from_file_location("build_pages", ROOT / "scripts" / "build_pages.py")
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def test_pages_build_is_self_contained(tmp_path):
    files = _mod().build(tmp_path / "_site")
    names = {p.relative_to(tmp_path / "_site").as_posix() for p in files}
    assert "index.html" in names and ".nojekyll" in names
    assert {f"data/{n}" for n in _mod().DATA_FILES} <= names
    assert not any(n.startswith(("a/", "b/", "v0/")) for n in names)          # prototypes not published
    for p in files:
        if p.suffix in {".js", ".html", ".css"}:
            assert "../data/" not in p.read_text()
