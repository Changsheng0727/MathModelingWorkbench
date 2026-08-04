from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from unittest.mock import Mock, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.services.docx_export import resolve_image
from app.services.runner import compile_latex


def test_resolve_image_rejects_paths_outside_project() -> None:
    with TemporaryDirectory() as temp_dir:
        workspace = Path(temp_dir)
        root = workspace / "project"
        tex_dir = root / "paper"
        results = root / "results"
        tex_dir.mkdir(parents=True)
        results.mkdir()
        inside = results / "figure.png"
        outside = workspace / "outside.png"
        inside.write_bytes(b"png")
        outside.write_bytes(b"png")

        assert resolve_image(tex_dir, "../results/figure.png") == inside.resolve()
        assert resolve_image(tex_dir, str(outside.resolve())) is None
        assert resolve_image(tex_dir, "../../outside.png") is None


def test_xelatex_disables_shell_escape() -> None:
    with TemporaryDirectory() as temp_dir:
        root = Path(temp_dir)
        paper = root / "paper"
        paper.mkdir()
        (root / "artifacts").mkdir()
        (paper / "main.tex").write_text("paper", encoding="utf-8")
        result = Mock(returncode=1, stdout="", stderr="failed")
        with (
            patch("app.services.runner.find_external_command", return_value="xelatex"),
            patch("app.services.runner.run_external_command", return_value=result) as runner,
            patch("app.services.runner.export_word_document", return_value={"success": False}),
        ):
            compile_latex(root)

    command = runner.call_args.args[0]
    assert "-no-shell-escape" in command
