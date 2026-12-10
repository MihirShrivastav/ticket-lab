from ticketlab.research import store
from ticketlab.research.study import catalog_check, make_schedule
from ticketlab.llm import ProviderConfig
from ticketlab.research.llm_io import TARGET_ACTION_SCHEMA, structured_parameters


def test_schedule_is_reproducible_and_balanced():
    jobs = make_schedule(["a", "b"], ["one", "two"], 3, 19)
    assert jobs == make_schedule(["a", "b"], ["one", "two"], 3, 19)
    assert len(jobs) == 12
    assert len({(j["model"], j["case_id"], j["repetition"]) for j in jobs}) == 12


def test_catalog_does_not_assume_missing_capabilities():
    catalog = [{"id": "a", "architecture": {"input_modalities": ["text", "image"]},
                "supported_parameters": ["structured_outputs"]}]
    ready, missing = catalog_check(["a", "b"], catalog)
    assert ready["ready_for_live_screen"]
    assert not missing["listed"] and not missing["ready_for_live_screen"]


def test_pinned_route_disables_fallback():
    config = ProviderConfig(provider="openrouter", base_url="https://openrouter.ai/api/v1",
                            model="example/model", api_key="test", routing_provider="provider/variant")
    routing = structured_parameters(config, "target_action", TARGET_ACTION_SCHEMA)["provider"]
    assert routing == {"require_parameters": True, "order": ["provider/variant"], "allow_fallbacks": False}


def test_report_retains_failed_trials_and_missing_cost(tmp_path, monkeypatch):
    monkeypatch.setattr(store, "DATABASE", tmp_path / "research.sqlite")
    monkeypatch.setattr(store, "TRACE_DIR", tmp_path / "traces")
    store.create_trial("a", pair_id=None, variant="baseline", mutation=None,
                       config={"model": "model-a", "study_id": "study"}, prompt_hash="hash")
    store.record_step("a", 0, virtual_time="now", screenshot=b"image", action=None,
                      observation={}, provider={"usage": {"prompt_tokens": 10, "completion_tokens": 4, "cost": 0.01},
                                                "elapsed_seconds": 1.0})
    store.record_step("a", 1, virtual_time="now", screenshot=b"image", action=None,
                      observation={}, provider={"request_failed": True})
    store.fail_trial("a", "provider error")
    row = store.study_report("study")["models"]["model-a"]
    assert (row["submitted"], row["failed"], row["completed"]) == (1, 1, 0)
    assert row["prompt_tokens"] == 10 and row["reported_cost_usd"] == 0.01
    assert row["requests_missing_usage"] == 1 and row["requests_missing_cost"] == 1
