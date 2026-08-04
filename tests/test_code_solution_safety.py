from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.services.code_solution import SCRIPT_RELATIVE, run_computed_solver


def test_invalid_static_evidence_blocks_solver_execution() -> None:
    with TemporaryDirectory() as temp_dir:
        root = Path(temp_dir)
        script_path = root / SCRIPT_RELATIVE
        script_path.parent.mkdir(parents=True)
        script_path.write_text("print('unsafe placeholder')\n", encoding="utf-8")

        with patch("app.services.code_solution.run_python_script") as runner:
            try:
                run_computed_solver(root)
            except ValueError as exc:
                assert "静态安全校验" in str(exc)
            else:
                raise AssertionError("invalid solver code must not execute")

        runner.assert_not_called()


if __name__ == "__main__":
    test_invalid_static_evidence_blocks_solver_execution()
    print("code_solution_safety_tests_ok")
