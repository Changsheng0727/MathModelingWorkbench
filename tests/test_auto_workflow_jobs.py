from contextlib import contextmanager
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from unittest.mock import Mock, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import app.services.auto_workflow_jobs as jobs


@contextmanager
def isolated_job_state(ledger_path: Path):
    with jobs._LOCK:
        saved_jobs = dict(jobs._JOBS)
        saved_futures = dict(jobs._FUTURES)
        saved_project_jobs = dict(jobs._PROJECT_JOBS)
        saved_ledger_loaded = jobs._LEDGER_LOADED
        jobs._JOBS.clear()
        jobs._FUTURES.clear()
        jobs._PROJECT_JOBS.clear()
        jobs._LEDGER_LOADED = True
    try:
        with patch.object(jobs, "_LEDGER_PATH", ledger_path):
            yield
    finally:
        with jobs._LOCK:
            jobs._JOBS.clear()
            jobs._JOBS.update(saved_jobs)
            jobs._FUTURES.clear()
            jobs._FUTURES.update(saved_futures)
            jobs._PROJECT_JOBS.clear()
            jobs._PROJECT_JOBS.update(saved_project_jobs)
            jobs._LEDGER_LOADED = saved_ledger_loaded


def assert_submission_failed(project_id: str, expected_stage: str) -> dict:
    assert jobs.get_project_auto_workflow_job(project_id) == {}
    assert project_id not in jobs._PROJECT_JOBS
    assert len(jobs._JOBS) == 1
    job = next(iter(jobs._JOBS.values()))
    assert job["status"] == "failed"
    assert job["overall_status"] == "failed"
    assert job["finished_at"]
    assert expected_stage in job["error"]
    return job


def test_registration_failure_rolls_back_project_mapping() -> None:
    with TemporaryDirectory() as temp_dir:
        root = Path(temp_dir) / "project"
        root.mkdir()
        ledger_path = Path(temp_dir) / "jobs.json"
        original_save_json = jobs.save_json

        def fail_ledger_write(path: Path, payload: object) -> None:
            if Path(path) == ledger_path:
                raise OSError("ledger unavailable")
            original_save_json(path, payload)

        executor = Mock()
        with isolated_job_state(ledger_path), patch.object(jobs, "save_json", side_effect=fail_ledger_write), patch.object(
            jobs, "_EXECUTOR", executor
        ):
            try:
                jobs.start_auto_workflow_job("project-registration", root)
            except OSError as exc:
                assert str(exc) == "ledger unavailable"
            else:
                raise AssertionError("registration failure should be surfaced")

            failed = assert_submission_failed("project-registration", "registration")
            progress = jobs.load_json(root / "artifacts" / "auto_workflow_progress.json")
            assert progress["status"] == "failed"
            assert "registration" in progress["detail"]
            assert progress["auto_job"]["id"] == failed["id"]
            executor.submit.assert_not_called()


def test_progress_failure_rolls_back_project_mapping() -> None:
    with TemporaryDirectory() as temp_dir:
        root = Path(temp_dir) / "project"
        root.mkdir()
        ledger_path = Path(temp_dir) / "jobs.json"
        original_write_progress = jobs.write_job_progress
        statuses: list[str] = []

        def fail_queued_progress(path: Path, job: dict, status: str) -> None:
            statuses.append(status)
            if status == "queued":
                raise OSError("progress unavailable")
            original_write_progress(path, job, status)

        executor = Mock()
        with isolated_job_state(ledger_path), patch.object(jobs, "write_job_progress", side_effect=fail_queued_progress), patch.object(
            jobs, "_EXECUTOR", executor
        ):
            try:
                jobs.start_auto_workflow_job("project-progress", root)
            except OSError as exc:
                assert str(exc) == "progress unavailable"
            else:
                raise AssertionError("progress failure should be surfaced")

            assert_submission_failed("project-progress", "progress_write")
            assert statuses == ["queued", "failed"]
            metadata = jobs.load_json(root / "metadata.json")
            assert metadata["auto_workflow_status"] == "failed"
            assert "progress_write" in metadata["auto_workflow_progress"]["detail"]
            executor.submit.assert_not_called()


def test_executor_submit_failure_rolls_back_project_mapping() -> None:
    with TemporaryDirectory() as temp_dir:
        root = Path(temp_dir) / "project"
        root.mkdir()
        ledger_path = Path(temp_dir) / "jobs.json"
        executor = Mock()
        executor.submit.side_effect = RuntimeError("executor stopped")

        with isolated_job_state(ledger_path), patch.object(jobs, "_EXECUTOR", executor):
            try:
                jobs.start_auto_workflow_job("project-submit", root)
            except RuntimeError as exc:
                assert str(exc) == "executor stopped"
            else:
                raise AssertionError("executor failure should be surfaced")

            failed = assert_submission_failed("project-submit", "executor_submit")
            assert failed["id"] not in jobs._FUTURES
            progress = jobs.load_json(root / "artifacts" / "auto_workflow_progress.json")
            assert progress["status"] == "failed"
            assert "executor_submit" in progress["detail"]
            assert progress["current_step"] is None
            assert progress["can_resume"] is True


if __name__ == "__main__":
    test_registration_failure_rolls_back_project_mapping()
    test_progress_failure_rolls_back_project_mapping()
    test_executor_submit_failure_rolls_back_project_mapping()
    print("auto_workflow_jobs_tests_ok")
