import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.services.paper_fill import fill_paper_with_results


def write_json(path: Path, payload: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")


def test_computed_manifest_delegates_to_computed_backfill() -> None:
    with TemporaryDirectory() as temp_dir:
        root = Path(temp_dir)
        write_json(root / "artifacts" / "analysis.json", {"recommended_problem": {"tasks": ["问题一"]}})
        write_json(root / "metadata.json", {"paper_options": {"target_body_pages": 20}})
        write_json(root / "results" / "computed_manifest.json", {"per_problem_results": [{"problem_index": 1}]})

        expected = {"paper_result_filled": "paper/main_result_filled.tex"}
        with patch("app.services.paper_fill.integrate_existing_code_results", return_value=expected) as computed_fill, patch(
            "app.services.paper_fill.render_filled_latex", side_effect=AssertionError("legacy fill must not run")
        ):
            artifacts = fill_paper_with_results(root)

        assert artifacts == expected
        computed_fill.assert_called_once_with(
            root,
            {"recommended_problem": {"tasks": ["问题一"]}},
            {"target_body_pages": 20},
        )


def test_missing_legacy_results_preserves_main_tex() -> None:
    with TemporaryDirectory() as temp_dir:
        root = Path(temp_dir)
        write_json(root / "artifacts" / "analysis.json", {"recommended_problem": {}})
        main_tex = root / "paper" / "main.tex"
        main_tex.parent.mkdir(parents=True)
        main_tex.write_text("original paper\n", encoding="utf-8")

        try:
            fill_paper_with_results(root)
        except FileNotFoundError as exc:
            assert "已保留 paper/main.tex" in str(exc)
        else:
            raise AssertionError("missing legacy results must stop before overwriting the paper")

        assert main_tex.read_text(encoding="utf-8") == "original paper\n"
        assert not (root / "paper" / "main_autofilled.tex").exists()


if __name__ == "__main__":
    test_computed_manifest_delegates_to_computed_backfill()
    test_missing_legacy_results_preserves_main_tex()
    print("paper_fill_routing_tests_ok")
