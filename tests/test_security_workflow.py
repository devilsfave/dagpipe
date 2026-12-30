"""Regression for the dependency audit being accidentally commented out."""
from pathlib import Path

import yaml


def test_security_workflow_runs_dependency_audit():
    workflow_path = Path(__file__).resolve().parents[1] / ".github/workflows/security.yml"
    workflow = yaml.safe_load(workflow_path.read_text(encoding="utf-8"))
    job = workflow["jobs"]["audit"]
    commands = [
        (line.strip(), step)
        for step in job["steps"]
        for line in step.get("run", "").splitlines()
        if line.strip() and not line.lstrip().startswith("#")
    ]
    names = [command for command, _ in commands]
    install = names.index("python -m pip install pip-audit .")
    uninstall = names.index("python -m pip uninstall -y dagpipe-core")
    audit = names.index("pip-audit --strict")
    assert install < uninstall < audit
    assert not job.get("continue-on-error", False)
    assert not commands[audit][1].get("continue-on-error", False)
