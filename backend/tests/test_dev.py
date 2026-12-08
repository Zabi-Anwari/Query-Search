"""The development runner (python -m api.dev)."""

from api import dev


def test_dev_runner_watches_both_packages_and_passes_the_port(monkeypatch, capsys):
    calls = {}
    monkeypatch.setattr(dev, "run_process", lambda *paths, **kwargs: calls.update(paths=paths, **kwargs))
    monkeypatch.setattr("sys.argv", ["api.dev", "--port", "8123"])
    dev.main()
    assert calls["paths"] == tuple(dev.WATCHED)
    assert all(path.is_dir() for path in dev.WATCHED)
    assert calls["target"] is dev.serve
    assert calls["args"] == ("127.0.0.1", 8123)
    assert "Watching" in capsys.readouterr().out
