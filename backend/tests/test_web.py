"""Which page "/" serves: the built Next.js one if it exists, else the plain one."""

from app import main


def test_home_prefers_the_next_build(tmp_path, monkeypatch):
    monkeypatch.setattr(main, "WEB", tmp_path)
    assert main.home_page() == main.STATIC / "index.html"

    (tmp_path / "index.html").write_text("built")
    assert main.home_page() == tmp_path / "index.html"
