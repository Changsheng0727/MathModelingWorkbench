from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import zipfile

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.services.extractors import UploadLimitError, extract_zip_to_empty_directory, unpack_upload


def write_zip(path: Path, rows: list[tuple[str, bytes]]) -> None:
    with zipfile.ZipFile(path, "w", compression=zipfile.ZIP_DEFLATED) as archive:
        for name, content in rows:
            archive.writestr(name, content)


def test_zip_member_limit_is_enforced() -> None:
    with TemporaryDirectory() as temp_dir:
        root = Path(temp_dir)
        archive = root / "many.zip"
        raw = root / "raw"
        write_zip(archive, [(f"{index}.txt", b"x") for index in range(3)])

        try:
            unpack_upload(archive, raw, max_zip_members=2)
        except UploadLimitError:
            pass
        else:
            raise AssertionError("ZIP member limit should reject the archive")

        assert list(raw.iterdir()) == []


def test_zip_total_size_and_compression_ratio_are_enforced() -> None:
    with TemporaryDirectory() as temp_dir:
        root = Path(temp_dir)
        archive = root / "large.zip"
        write_zip(archive, [("payload.txt", b"0" * 4096)])

        for raw, kwargs in [
            (root / "raw-size", {"max_zip_extracted_bytes": 100}),
            (root / "raw-ratio", {"max_zip_compression_ratio": 2}),
        ]:
            try:
                unpack_upload(archive, raw, **kwargs)
            except UploadLimitError:
                pass
            else:
                raise AssertionError("ZIP resource limit should reject the archive")
            assert list(raw.iterdir()) == []


def test_zip_slip_and_absolute_paths_are_rejected() -> None:
    with TemporaryDirectory() as temp_dir:
        root = Path(temp_dir)
        for name in ["../escape.txt", "/absolute.txt", "C:/drive.txt", "..\\escape.txt"]:
            archive = root / f"unsafe-{len(list(root.glob('unsafe-*.zip')))}.zip"
            raw = root / f"raw-{archive.stem}"
            write_zip(archive, [(name, b"blocked")])
            try:
                unpack_upload(archive, raw)
            except ValueError:
                pass
            else:
                raise AssertionError(f"unsafe member should be rejected: {name}")
            assert not (root / "escape.txt").exists()


def test_stream_limit_failure_leaves_raw_directory_empty() -> None:
    with TemporaryDirectory() as temp_dir:
        root = Path(temp_dir)
        archive = root / "stream.zip"
        raw = root / "raw"
        raw.mkdir()
        write_zip(archive, [("payload.bin", b"a" * 2048)])

        with zipfile.ZipFile(archive) as handle:
            try:
                extract_zip_to_empty_directory(handle, handle.infolist(), raw, 128)
            except UploadLimitError:
                pass
            else:
                raise AssertionError("streamed extraction limit should reject oversized output")

        assert list(raw.iterdir()) == []
        assert not list(root.glob(".raw-extract-*"))
