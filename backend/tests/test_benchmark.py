"""Tests for `math-tutor --benchmark` (eval/benchmark.py). The AI itself isn't called."""

from eval import benchmark


def test_describes_this_computer():
    info = benchmark.computer()
    assert set(info) == {"System", "Processor", "Threads", "Memory"}
    assert all(info.values())
    assert info["Memory"].endswith(" GB")


def test_report_lists_each_job_with_its_speed():
    results = [
        {"task": "sums", "passed": 5, "total": 5, "timed_out": 0, "median_seconds": 1.2},
        {"task": "questions", "passed": 3, "total": 5, "timed_out": 1, "median_seconds": 6.0},
    ]
    text = benchmark.report({"Threads": "8"}, {"AI model": "qwen2.5:1.5b"}, results)
    assert "Threads: 8" in text and "AI model: qwen2.5:1.5b" in text
    assert "  sums       5/5, 1.2 s" in text
    assert "  questions  3/5, 6.0 s, 1 timed out" in text


def test_without_the_ai_it_still_reports_the_computer(monkeypatch, capsys):
    monkeypatch.setattr(benchmark, "_ollama", lambda path: None)
    assert benchmark.main() == 0
    out = capsys.readouterr().out
    assert "Processor: " in out
    assert "AI helper: not running, so the AI wasn't measured" in out
    assert "AI replies" not in out


def test_says_when_the_model_is_not_downloaded(monkeypatch, capsys):
    answers = {"/api/version": {"version": "0.40.0"}, "/api/tags": {"models": []}}
    monkeypatch.setattr(benchmark, "_ollama", answers.get)
    benchmark.main()
    assert "the AI model isn't downloaded yet" in capsys.readouterr().out


def test_finds_the_model_with_or_without_its_tag(monkeypatch):
    monkeypatch.setattr(benchmark.settings, "OLLAMA_MODEL", "qwen2.5:1.5b")
    assert benchmark._model_installed({"models": [{"name": "qwen2.5:1.5b"}]})
    assert not benchmark._model_installed({"models": [{"name": "qwen2.5:0.5b"}]})
    monkeypatch.setattr(benchmark.settings, "OLLAMA_MODEL", "gemma3")
    assert benchmark._model_installed({"models": [{"name": "gemma3:latest"}]})
