"""Offline crash-window experiment using the public PipelineOrchestrator.run API.

Each worker is a separate Python process. os._exit simulates abrupt process
loss at a precisely controlled boundary, not power loss or storage corruption.
"""
from __future__ import annotations

import json
import os
from pathlib import Path
import sqlite3
import subprocess
import sys

import pytest

from dagpipe.dag import DAGNode, FilesystemCheckpoint, PipelineOrchestrator
from dagpipe.router import ModelRouter


INVOICE_TEXT = "Invoice synthetic-001: 125.00"
INVOICE = {"invoice_id": "synthetic-001", "amount_cents": 12500}
CRASH_EXIT = 73
MODES = ("scratch", "resume", "idempotent")
FAULTS = ("before_write", "after_write", "after_checkpoint")


def _initialize_ledger(path):
    with sqlite3.connect(path) as db:
        db.executescript("""
            CREATE TABLE attempts (invoice_id TEXT NOT NULL, amount INTEGER NOT NULL);
            CREATE TABLE accepted (operation_key TEXT UNIQUE, invoice_id TEXT NOT NULL,
                                   amount INTEGER NOT NULL);
            CREATE TABLE executions (node TEXT NOT NULL);
        """)


def _record_execution(path, node):
    with sqlite3.connect(path) as db:
        db.execute("INSERT INTO executions VALUES (?)", (node,))


def _post_invoice(path, invoice, deduplicate):
    # The key describes the business operation, not the transient pipeline run.
    # NULL keys deliberately allow the non-idempotent baseline to append twice.
    key = f"post-invoice:v1:{invoice['invoice_id']}" if deduplicate else None
    with sqlite3.connect(path) as db:
        db.execute("INSERT INTO attempts VALUES (?, ?)",
                   (invoice["invoice_id"], invoice["amount_cents"]))
        db.execute(
            "INSERT INTO accepted VALUES (?, ?, ?) "
            "ON CONFLICT(operation_key) DO NOTHING",
            (key, invoice["invoice_id"], invoice["amount_cents"]),
        )
    # The ledger transaction has committed before the checkpoint can be saved.
    return {"posted": True, **invoice}


class FaultCheckpoint(FilesystemCheckpoint):
    def __init__(self, directory, fault):
        super().__init__(directory)
        self.fault = fault

    def save(self, node_id, data):
        if node_id == "post" and self.fault == "after_write":
            os._exit(CRASH_EXIT)
        super().save(node_id, data)
        if node_id == "post" and self.fault == "after_checkpoint":
            os._exit(CRASH_EXIT)


def _worker(directory, mode, fault, fresh):
    ledger = directory / "ledger.sqlite3"

    def mock_model(invoice_text):
        assert invoice_text == INVOICE_TEXT
        return dict(INVOICE)

    def extract(context, model):
        _record_execution(ledger, "extract")
        return model(context["invoice_text"])

    def post(context, model):
        _record_execution(ledger, "post")
        if fault == "before_write":
            os._exit(CRASH_EXIT)
        return _post_invoice(ledger, context["extract"], mode == "idempotent")

    def report(context, model):
        _record_execution(ledger, "report")
        posted = context["post"]
        matched = (posted["invoice_id"] == context["expected"]["invoice_id"]
                   and posted["amount_cents"] == context["expected"]["amount_cents"])
        return {**posted, "matched": matched}

    nodes = [
        DAGNode("extract", "extract"),
        DAGNode("post", "post", depends_on=["extract"], is_deterministic=True),
        DAGNode("report", "report", depends_on=["post"], is_deterministic=True),
    ]
    router = ModelRouter(mock_model, mock_model, mock_model)
    orchestrator = PipelineOrchestrator(
        nodes, {"extract": extract, "post": post, "report": report},
        router=router, checkpoint_backend=FaultCheckpoint(directory / "checkpoints", fault),
    )
    state, run = orchestrator.run(
        initial_state={"invoice_text": INVOICE_TEXT, "expected": INVOICE}, fresh=fresh,
    )
    print(json.dumps({"state": state, "restored": run.nodes_restored,
                      "executed": run.nodes_executed}))


def _launch(directory, mode, fault="none", fresh=False):
    return subprocess.run(
        [sys.executable, str(Path(__file__).resolve()), "--worker",
         str(directory), mode, fault, str(int(fresh))],
        capture_output=True, text=True, timeout=20, check=False,
    )


def _executions(directory):
    with sqlite3.connect(directory / "ledger.sqlite3") as db:
        return [row[0] for row in db.execute("SELECT node FROM executions ORDER BY rowid")]


def _ledger_metrics(directory):
    with sqlite3.connect(directory / "ledger.sqlite3") as db:
        attempts, unique_invoices = db.execute(
            "SELECT COUNT(*), COUNT(DISTINCT invoice_id) FROM attempts"
        ).fetchone()
        accepted, total = db.execute(
            "SELECT COUNT(*), COALESCE(SUM(amount), 0) FROM accepted"
        ).fetchone()
    return attempts, accepted, attempts - unique_invoices, total


def _successful_output(result):
    assert result.returncode == 0, result.stderr
    return json.loads(result.stdout)


@pytest.fixture(scope="module")
def uninterrupted(tmp_path_factory):
    directory = tmp_path_factory.mktemp("uninterrupted")
    _initialize_ledger(directory / "ledger.sqlite3")
    result = _successful_output(_launch(directory, "resume"))
    assert result["state"]["report"] == {"posted": True, **INVOICE, "matched": True}
    assert _ledger_metrics(directory) == (1, 1, 0, INVOICE["amount_cents"])
    assert _executions(directory) == ["extract", "post", "report"]
    assert (result["executed"], result["restored"]) == (3, 0)
    print("uninterrupted: attempts=1 accepted=1 duplicates=0 replayed=[] "
          "output_correct=True ledger_correct=True")
    return result["state"]


@pytest.mark.parametrize("mode", MODES)
@pytest.mark.parametrize("fault", FAULTS)
def test_invoice_recovery(tmp_path, uninterrupted, mode, fault):
    _initialize_ledger(tmp_path / "ledger.sqlite3")
    crashed = _launch(tmp_path, mode, fault)
    assert crashed.returncode == CRASH_EXIT, crashed.stderr
    first_execution = _executions(tmp_path)
    assert first_execution == ["extract", "post"]
    checkpoints = tmp_path / "checkpoints"
    assert (checkpoints / "extract.json").is_file()
    assert (checkpoints / "post.json").is_file() == (fault == "after_checkpoint")
    assert not (checkpoints / "report.json").exists()
    prior_writes = int(fault != "before_write")
    assert _ledger_metrics(tmp_path) == (
        prior_writes, prior_writes, 0, prior_writes * INVOICE["amount_cents"],
    )

    # Same ledger and checkpoints, but a fresh Python process and orchestrator.
    recovered = _successful_output(_launch(tmp_path, mode, fresh=mode == "scratch"))
    second_execution = _executions(tmp_path)[len(first_execution):]
    replayed = [node for node in second_execution if node in first_execution]
    attempts, accepted, duplicates, total = _ledger_metrics(tmp_path)
    output_correct = recovered["state"] == uninterrupted
    ledger_correct = accepted == 1 and total == INVOICE["amount_cents"]

    expected_replay = (
        ["extract", "post"] if mode == "scratch"
        else [] if fault == "after_checkpoint" else ["post"]
    )
    expected_attempts = 1 + int(
        fault == "after_write" or (fault == "after_checkpoint" and mode == "scratch")
    )
    expected_accepted = 1 if mode == "idempotent" else expected_attempts
    assert replayed == expected_replay
    assert second_execution == expected_replay + ["report"]
    assert recovered["executed"] == len(second_execution)
    assert recovered["restored"] == 3 - len(second_execution)
    assert (attempts, accepted, duplicates) == (
        expected_attempts, expected_accepted, expected_attempts - 1,
    )
    assert total == expected_accepted * INVOICE["amount_cents"]
    assert output_correct
    assert ledger_correct == (expected_accepted == 1)
    print(f"{mode}/{fault}: attempts={attempts} accepted={accepted} "
          f"duplicates={duplicates} replayed={replayed} "
          f"output_correct={output_correct} ledger_correct={ledger_correct}")


if __name__ == "__main__":
    if len(sys.argv) != 6 or sys.argv[1] != "--worker":
        raise SystemExit("Run with pytest; --worker is reserved for the child process.")
    _worker(Path(sys.argv[2]), sys.argv[3], sys.argv[4], bool(int(sys.argv[5])))
