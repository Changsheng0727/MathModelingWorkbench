from pathlib import Path
import sys
from tempfile import TemporaryDirectory

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.services.auto_workflow import load_resumable_steps, run_step
from app.services.store import save_json


def run_false_step(required: bool) -> dict:
    with TemporaryDirectory() as temp_dir:
        root = Path(temp_dir)
        report = {
            "started_at": "2026-01-01T00:00:00",
            "workflow_strategy": {},
            "steps": [],
        }
        run_step(
            root,
            {},
            report,
            "test_step",
            "测试阶段",
            lambda: {"success": False, "detail": "阶段未完成"},
            required=required,
        )
        return report["steps"][-1]


def test_required_false_result_blocks_workflow() -> None:
    step = run_false_step(required=True)

    assert step["status"] == "failed"
    assert step["success"] is False


def test_optional_false_result_remains_warning() -> None:
    step = run_false_step(required=False)

    assert step["status"] == "warning"


def test_resume_prefers_current_run_progress_over_old_report() -> None:
    with TemporaryDirectory() as temp_dir:
        root = Path(temp_dir)
        artifacts = root / "artifacts"
        save_json(
            artifacts / "auto_workflow_report.json",
            {"run_id": "old-run", "steps": [{"id": "old", "status": "success", "required": True}]},
        )
        save_json(
            artifacts / "auto_workflow_progress.json",
            {"run_id": "current-run", "steps": [{"id": "current", "status": "success", "required": True}]},
        )

        steps = load_resumable_steps(root, "current-run")

    assert [step["id"] for step in steps] == ["current"]


def test_resume_rejects_reports_from_other_or_legacy_runs() -> None:
    with TemporaryDirectory() as temp_dir:
        root = Path(temp_dir)
        artifacts = root / "artifacts"
        save_json(
            artifacts / "auto_workflow_progress.json",
            {"run_id": "other-run", "steps": [{"id": "other", "status": "success", "required": True}]},
        )
        save_json(
            artifacts / "auto_workflow_report.json",
            {"steps": [{"id": "legacy", "status": "success", "required": True}]},
        )

        steps = load_resumable_steps(root, "current-run")

    assert steps == []


def test_resume_stops_before_required_warning() -> None:
    with TemporaryDirectory() as temp_dir:
        root = Path(temp_dir)
        save_json(
            root / "artifacts" / "auto_workflow_progress.json",
            {
                "run_id": "current-run",
                "steps": [
                    {"id": "ready", "status": "success", "required": True},
                    {"id": "incomplete", "status": "warning", "required": True},
                    {"id": "later", "status": "success", "required": False},
                ],
            },
        )

        steps = load_resumable_steps(root, "current-run")

    assert [step["id"] for step in steps] == ["ready"]


if __name__ == "__main__":
    test_required_false_result_blocks_workflow()
    test_optional_false_result_remains_warning()
    test_resume_prefers_current_run_progress_over_old_report()
    test_resume_rejects_reports_from_other_or_legacy_runs()
    test_resume_stops_before_required_warning()
    print("auto_workflow_required_step_tests_ok")
