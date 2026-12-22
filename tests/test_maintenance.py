"""Regression coverage for checkpoint recovery and installable MCP integration."""
import json
from pathlib import Path

import pytest

from dagpipe.checkpoints import checkpoint, restore
from dagpipe.dag import DAGNode, FilesystemCheckpoint, PipelineOrchestrator, StaleCheckpointError
from dagpipe.registry import ModelRegistry


@pytest.mark.parametrize("node_id", ["../escape", "/absolute", "a/b", "a\\b", "", "a.failed", "a.override"])
def test_invalid_node_ids_are_rejected(tmp_path, node_id):
    with pytest.raises(ValueError, match="Invalid checkpoint"):
        checkpoint(node_id, {"ok": True}, tmp_path)
    with pytest.raises(ValueError):
        FilesystemCheckpoint(tmp_path).save_override(node_id, {})
    assert not list(tmp_path.iterdir())


def test_atomic_write_failure_preserves_previous_data(tmp_path, monkeypatch):
    checkpoint("step", {"old": True}, tmp_path)

    def fail(*args):
        raise OSError("interrupted replacement")

    monkeypatch.setattr("dagpipe.checkpoints.os.replace", fail)
    with pytest.raises(OSError):
        checkpoint("step", {"new": True}, tmp_path)
    assert restore("step", tmp_path) == {"old": True}
    assert [p.name for p in tmp_path.iterdir()] == ["step.json"]


@pytest.mark.parametrize("data", [b"[]", b"null", b"42", b"\xff", b"{"])
def test_invalid_checkpoint_payload_is_not_restored(tmp_path, data):
    (tmp_path / "step.json").write_bytes(data)
    assert restore("step", tmp_path) is None


def _upstream_old(context, model=None):
    return {"value": 1}


def _upstream_new(context, model=None):
    return {"value": 2}


def _downstream(context, model=None):
    return {"value": context["upstream"]["value"] * 10}


def _pipeline(tmp_path, upstream, strict=False):
    nodes = [
        DAGNode("upstream", "upstream", is_deterministic=True),
        DAGNode("downstream", "downstream", depends_on=["upstream"], is_deterministic=True),
    ]
    return PipelineOrchestrator(nodes, {"upstream": upstream, "downstream": _downstream},
                                checkpoint_backend=FilesystemCheckpoint(str(tmp_path)),
                                strict_checkpoint=strict)


def test_stale_upstream_rebuilds_downstream(tmp_path):
    assert _pipeline(tmp_path, _upstream_old).run()["downstream"]["value"] == 10
    with pytest.warns(UserWarning, match="stale"):
        assert _pipeline(tmp_path, _upstream_new).run()["downstream"]["value"] == 20
    assert _pipeline(tmp_path, _upstream_new).run()["downstream"]["value"] == 20


def test_strict_stale_preserves_files(tmp_path):
    _pipeline(tmp_path, _upstream_old).run()
    original = (tmp_path / "downstream.json").read_bytes()
    with pytest.raises(StaleCheckpointError):
        _pipeline(tmp_path, _upstream_new, strict=True).run()
    assert (tmp_path / "downstream.json").read_bytes() == original


def test_corrupt_upstream_invalidates_downstream(tmp_path):
    _pipeline(tmp_path, _upstream_old).run()
    (tmp_path / "upstream.json").write_text("[]")
    with pytest.warns(UserWarning, match="missing dependency"):
        assert _pipeline(tmp_path, _upstream_new).run()["downstream"]["value"] == 20


def test_duplicate_node_ids_fail(tmp_path):
    node = DAGNode("same", "fn", is_deterministic=True)
    with pytest.raises(ValueError, match="Duplicate DAG"):
        PipelineOrchestrator([node, node], {"fn": _upstream_old}, checkpoint_backend=FilesystemCheckpoint(tmp_path))


def test_initial_state_collision_does_not_clear_existing_checkpoint(tmp_path):
    _pipeline(tmp_path, _upstream_old).run()
    with pytest.raises(ValueError, match="collide"):
        _pipeline(tmp_path, _upstream_old).run(initial_state={"upstream": 5}, fresh=True)
    assert (tmp_path / "upstream.json").exists()


def test_registry_handles_non_object_cache(tmp_path):
    (tmp_path / "model_registry.json").write_text("[]")
    registry = ModelRegistry(cache_dir=tmp_path, auto_refresh=False)
    assert registry.get_available_models("groq")


def test_registry_failure_keeps_cache_stale(tmp_path, monkeypatch):
    registry = ModelRegistry(cache_dir=tmp_path, auto_refresh=False)
    def fail():
        raise OSError("offline")
    monkeypatch.setattr(registry, "_fetch_litellm_pricing", fail)
    assert registry.force_refresh()["failed"]
    assert registry._is_cache_stale()


def test_mcp_missing_credentials(monkeypatch):
    from dagpipe.mcp_server import generate_pipeline
    monkeypatch.delenv("GROQ_API_KEY", raising=False)
    assert generate_pipeline("test")["status"] == "error"


def test_mcp_unique_output_and_configured_model(monkeypatch):
    from dagpipe import mcp_server
    from types import SimpleNamespace
    models = []
    def fake_create(**kwargs):
        models.append(kwargs["model"])
        return SimpleNamespace(choices=[SimpleNamespace(message=SimpleNamespace(content="ok"))])
    client = SimpleNamespace(chat=SimpleNamespace(completions=SimpleNamespace(create=fake_create)))
    monkeypatch.setattr(mcp_server, "Groq", lambda **kwargs: client)
    monkeypatch.setenv("GROQ_API_KEY", "test-only")
    monkeypatch.setenv("DAGPIPE_GROQ_MODEL", "configured-test-model")
    def fake_generator(description, call, output_path):
        assert call([]) == "ok"
        output_path.write_bytes(b"fake test zip")
        return {"packager": {"files_included": ["runner.py"]}}
    monkeypatch.setattr(mcp_server, "run_generator", fake_generator)
    a = mcp_server.generate_pipeline("same request")
    b = mcp_server.generate_pipeline("same request")
    assert a["status"] == b["status"] == "success"
    assert a["zip_path"] != b["zip_path"]
    assert models == ["configured-test-model"] * 2
    for result in [a, b]:
        path = Path(result["zip_path"])
        path.unlink()
        path.parent.rmdir()


def test_mcp_stdio_handshake(monkeypatch):
    """Launch the actual server process and verify tool discovery over stdio."""
    import asyncio
    import os
    import sys
    from fastmcp import Client
    from fastmcp.client.transports import StdioTransport

    monkeypatch.delenv("GROQ_API_KEY", raising=False)
    env = dict(os.environ)

    async def verify():
        async with Client(StdioTransport(command=sys.executable,
                                         args=["-m", "dagpipe.mcp_server"], env=env)) as client:
            assert any(tool.name == "generate_pipeline" for tool in await client.list_tools())
    asyncio.run(verify())
