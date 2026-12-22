"""DagPipe — Checkpoint Persistence

Saves validated node output to disk as JSON after each successful node.
On resume, completed nodes are skipped — never restart from scratch.

Checkpoints stored in: {checkpoint_dir}/{node_id}.json
"""
import json
import os
import tempfile
from pathlib import Path

_DEFAULT_CHECKPOINT_DIR = Path(".dagpipe/checkpoints")


def _checkpoint_path(
    node_id: str,
    directory: Path = _DEFAULT_CHECKPOINT_DIR,
) -> Path:
    """Return the checkpoint file path for a node."""
    return _node_path(node_id, directory, ".json")


def _node_path(node_id: str, directory: Path, suffix: str) -> Path:
    """Keep node-derived filenames inside the checkpoint directory."""
    if (not isinstance(node_id, str) or not node_id or node_id in {".", ".."}
            or any(c in node_id for c in ("/", "\\", "\x00", ":"))
            or node_id.endswith((".failed", ".override"))):
        raise ValueError(f"Invalid checkpoint node ID: {node_id!r}")
    return Path(directory) / f"{node_id}{suffix}"


def _atomic_write(path: Path, content: str) -> None:
    """Replace a complete file atomically; preserve the previous file on failure."""
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, name = tempfile.mkstemp(prefix=".dagpipe-", suffix=".tmp", dir=path.parent)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as handle:
            handle.write(content)
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(name, path)
    finally:
        Path(name).unlink(missing_ok=True)


def _read_json_dict(path: Path) -> dict | None:
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (ValueError, OSError):
        return None
    return data if isinstance(data, dict) else None


def checkpoint(
    node_id: str,
    output: dict,
    directory: Path = _DEFAULT_CHECKPOINT_DIR,
) -> None:
    """Save validated node output to disk.

    Args:
        node_id: DAG node identifier (e.g. "pm_spec", "write_db")
        output: Validated output dict (already passed Pydantic schema)
        directory: Directory to store checkpoint files
    """
    path = _checkpoint_path(node_id, directory)
    _atomic_write(path, json.dumps(output, indent=2, ensure_ascii=False))


def restore(
    node_id: str,
    directory: Path = _DEFAULT_CHECKPOINT_DIR,
) -> dict | None:
    """Load checkpoint for a node.

    Args:
        node_id: DAG node identifier
        directory: Directory where checkpoint files are stored

    Returns:
        Output dict if checkpoint exists, None otherwise.
    """
    path = _checkpoint_path(node_id, directory)
    return _read_json_dict(path)


def checkpoint_exists(
    node_id: str,
    directory: Path = _DEFAULT_CHECKPOINT_DIR,
) -> bool:
    """Check if a checkpoint exists for the given node.

    Args:
        node_id: DAG node identifier
        directory: Directory where checkpoint files are stored
    """
    return _checkpoint_path(node_id, directory).exists()


def clear_checkpoints(
    directory: Path = _DEFAULT_CHECKPOINT_DIR,
) -> None:
    """Wipe all checkpoints for a fresh pipeline run.

    Args:
        directory: Directory to clear checkpoint files from
    """
    if directory.exists():
        for f in directory.glob("*.json"):
            f.unlink()


def list_checkpoints(
    directory: Path = _DEFAULT_CHECKPOINT_DIR,
) -> list[str]:
    """Return list of node IDs that have saved checkpoints.

    Args:
        directory: Directory where checkpoint files are stored
    """
    if not directory.exists():
        return []
    return sorted(f.stem for f in directory.glob("*.json"))
