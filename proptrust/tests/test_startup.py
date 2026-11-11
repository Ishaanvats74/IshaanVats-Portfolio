from dotenv import dotenv_values

from scripts.setup_local import initialize_env


def test_setup_creates_secret_and_preserves_it_on_repeat(tmp_path):
    (tmp_path / ".env.example").write_text("JWT_SECRET=\nGEMINI_MOCK=true\n", encoding="utf-8")
    assert initialize_env(tmp_path) is True
    first = (tmp_path / ".env").read_text(encoding="utf-8")
    assert len(dotenv_values(tmp_path / ".env")["JWT_SECRET"]) >= 32
    assert initialize_env(tmp_path) is False
    assert (tmp_path / ".env").read_text(encoding="utf-8") == first


def test_setup_fills_empty_secret_without_overwriting_other_config(tmp_path):
    path = tmp_path / ".env"
    path.write_text("JWT_SECRET=\nMONGODB_DB=keep_this\n# keep my comment\n", encoding="utf-8")
    assert initialize_env(tmp_path) is True
    values = dotenv_values(path)
    assert len(values["JWT_SECRET"]) >= 32
    assert values["MONGODB_DB"] == "keep_this"
    assert "# keep my comment" in path.read_text(encoding="utf-8")
