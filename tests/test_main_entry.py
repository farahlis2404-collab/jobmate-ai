from src import main


def test_main_runs_the_analysis_with_safe_defaults(monkeypatch):
    captured = {}
    monkeypatch.setattr(main, "run_job_analysis", lambda **kwargs: captured.update(kwargs) or {})

    main.main()

    assert captured["save_application"] is False
    assert captured["use_mock_llm"] is True
    assert captured["generate_cover_letter"] is False
    assert captured["app_status"] == "interested"


def test_main_passes_plain_string_paths_not_tuples(monkeypatch):
    captured = {}
    monkeypatch.setattr(main, "run_job_analysis", lambda **kwargs: captured.update(kwargs) or {})

    main.main()

    assert captured["app_tracker_path"] == "data/applications.json"
    assert captured["jd_path"] == "data/sample_jd.txt"
    assert captured["profile_path"] == "data/candidate_profile.example.json"
    assert captured["match_report_output_path"] == "outputs/match_report.md"
    for key in ("jd_path", "profile_path", "app_tracker_path", "app_notes"):
        assert isinstance(captured[key], str), key
