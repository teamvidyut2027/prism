"""Run bundles round-trip, and public (hosted) mode protects shipped data and the paid-model budget."""
import pytest
from fastapi import HTTPException
from fastapi.testclient import TestClient

from prism import server, store


def _seed_run(run_id="r1"):
    store.create_run(run_id, "prism-sample", "oracle:pixels", "Pixel oracle", "2026-12-08T10:00:00",
                     {"base_per_family": None}, 2)
    store.save_responses([{"run_id": run_id, "qid": f"q{i}", "task_id": "t", "raw": '"4"', "parsed": '"4"',
                           "correct": 1, "err": 0.0, "confidence": None, "latency_ms": 1.0, "in_tok": 0,
                           "out_tok": 0, "note": "", "cached": 0} for i in range(2)])
    store.update_run(run_id, status="done", n_done=2, metrics={"overall": {"acc": 1.0}})


def test_run_bundle_round_trip():
    _seed_run("bundle-run")
    bundle = store.export_runs(["bundle-run"])
    store.delete_run("bundle-run")
    assert store.import_runs(bundle) == ["bundle-run"]
    assert store.import_runs(bundle) == []                       # already present: kept, not duplicated
    r = store.get_run("bundle-run")
    assert r["metrics"]["overall"]["acc"] == 1.0 and r["status"] == "done"
    assert len(store.get_responses("bundle-run")) == 2


@pytest.fixture
def public(monkeypatch):
    monkeypatch.setattr(server, "PUBLIC", True)
    monkeypatch.setattr(server, "_paid_log", [])
    return TestClient(server.app)


def test_public_health_and_delete_guard(public):
    _seed_run("keep-me")
    h = public.get("/api/health").json()
    assert h["public"] is True and h["limits"]["paid_items_per_hour"] > 0
    assert public.delete("/api/runs/keep-me").status_code == 403
    assert store.get_run("keep-me") is not None


def test_public_build_guards(public):
    body = {"name": "prism-core", "per_cell": 1, "families": ["bars"], "difficulties": [1]}
    assert public.post("/api/datasets", json=body).status_code == 403      # shipped dataset name
    body["name"], body["per_cell"] = "visitor-set", 50
    assert public.post("/api/datasets", json=body).status_code == 403      # too large


def test_paid_budget_is_enforced(monkeypatch):
    monkeypatch.setattr(server, "_paid_log", [])
    monkeypatch.setitem(server.LIMITS, "paid_items_per_hour", 5)
    server._paid_budget_take(3)
    server._paid_budget_take(2)
    with pytest.raises(HTTPException) as e:
        server._paid_budget_take(1)
    assert e.value.status_code == 429


def test_private_mode_is_unrestricted():
    _seed_run("gone")
    c = TestClient(server.app)
    assert server.PUBLIC is False
    assert c.delete("/api/runs/gone").status_code == 200
