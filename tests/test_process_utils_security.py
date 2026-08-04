from pathlib import Path
import os
import sys
from tempfile import TemporaryDirectory
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.services import executor, process_utils


def test_sanitized_subprocess_env_removes_credentials() -> None:
    source = {
        "PATH": os.environ.get("PATH", ""),
        "OPENAI_API_KEY": "secret-key",
        "GH_TOKEN": "secret-token",
        "CUSTOM_PASSWORD": "secret-password",
        "SAFE_SETTING": "visible",
    }
    with patch.dict(os.environ, source, clear=True):
        env = process_utils.sanitized_subprocess_env()

    assert env["SAFE_SETTING"] == "visible"
    assert "OPENAI_API_KEY" not in env
    assert "GH_TOKEN" not in env
    assert "CUSTOM_PASSWORD" not in env


def test_generated_solver_receives_sanitized_environment() -> None:
    with TemporaryDirectory() as temp_dir:
        root = Path(temp_dir)
        script = root / "code" / "solver.py"
        script.parent.mkdir(parents=True)
        script.write_text("print('ok')", encoding="utf-8")
        with (
            patch("app.services.executor.sanitized_subprocess_env", return_value={"SAFE_SETTING": "visible"}),
            patch("app.services.executor.subprocess.run") as runner,
        ):
            runner.return_value.returncode = 0
            runner.return_value.stdout = "ok"
            runner.return_value.stderr = ""
            executor.run_python_script(root, "code/solver.py", "artifacts/run.log")

    assert runner.call_args.kwargs["env"] == {"SAFE_SETTING": "visible"}
