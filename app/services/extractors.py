from __future__ import annotations

import shutil
import tempfile
import zipfile
from pathlib import Path, PurePosixPath


ALLOWED_EXTENSIONS = {
    ".zip",
    ".pdf",
    ".docx",
    ".xlsx",
    ".xls",
    ".csv",
    ".txt",
    ".md",
}

MAX_ZIP_MEMBERS = 1200
MAX_ZIP_EXTRACTED_BYTES = 1024 * 1024 * 1024
MAX_ZIP_COMPRESSION_RATIO = 200.0
COPY_CHUNK_BYTES = 1024 * 1024


class UploadLimitError(ValueError):
    pass


def validate_upload_name(filename: str) -> None:
    suffix = Path(filename).suffix.lower()
    if suffix not in ALLOWED_EXTENSIONS:
        raise ValueError(f"暂不支持的文件类型：{suffix}")


def save_upload(file_obj, destination: Path) -> Path:
    destination.parent.mkdir(parents=True, exist_ok=True)
    with destination.open("wb") as fh:
        shutil.copyfileobj(file_obj, fh)
    return destination


def normalize_upload_relative_path(filename: str) -> PurePosixPath:
    normalized = filename.replace("\\", "/").strip("/")
    path = PurePosixPath(normalized)
    if not normalized or path.is_absolute() or any(part in {"", ".", ".."} for part in path.parts):
        raise ValueError(f"上传文件路径不安全：{filename}")
    if any(":" in part for part in path.parts):
        raise ValueError(f"上传文件路径不安全：{filename}")
    return path


def safe_folder_target(raw_dir: Path, filename: str) -> Path:
    relative = normalize_upload_relative_path(filename)
    target = (raw_dir / Path(*relative.parts)).resolve()
    root = raw_dir.resolve()
    if root not in target.parents and target != root:
        raise ValueError(f"上传文件路径不安全：{filename}")
    return target


def unpack_upload(
    upload_path: Path,
    raw_dir: Path,
    *,
    max_zip_members: int = MAX_ZIP_MEMBERS,
    max_zip_extracted_bytes: int = MAX_ZIP_EXTRACTED_BYTES,
    max_zip_compression_ratio: float = MAX_ZIP_COMPRESSION_RATIO,
) -> None:
    raw_dir.mkdir(parents=True, exist_ok=True)
    suffix = upload_path.suffix.lower()
    if suffix == ".zip":
        with zipfile.ZipFile(upload_path) as zf:
            members = zf.infolist()
            validate_zip_members(
                members,
                raw_dir,
                max_members=max_zip_members,
                max_extracted_bytes=max_zip_extracted_bytes,
                max_compression_ratio=max_zip_compression_ratio,
            )
            extract_zip_to_empty_directory(zf, members, raw_dir, max_zip_extracted_bytes)
    else:
        shutil.copy2(upload_path, raw_dir / upload_path.name)


def validate_zip_members(
    members: list[zipfile.ZipInfo],
    raw_dir: Path,
    *,
    max_members: int,
    max_extracted_bytes: int,
    max_compression_ratio: float,
) -> None:
    if len(members) > max_members:
        raise UploadLimitError(f"ZIP 文件成员过多，请控制在 {max_members} 个以内。")

    total_bytes = 0
    for member in members:
        safe_extract_target(raw_dir, member.filename)
        if member.is_dir():
            continue
        total_bytes += member.file_size
        if total_bytes > max_extracted_bytes:
            raise UploadLimitError(f"ZIP 解压后总大小超过限制：{max_extracted_bytes} 字节。")
        ratio = member.file_size / member.compress_size if member.compress_size else float("inf")
        if member.file_size and ratio > max_compression_ratio:
            raise UploadLimitError(
                f"ZIP 成员压缩比异常：{member.filename}（{ratio:.1f}:1，限制 {max_compression_ratio:g}:1）。"
            )


def extract_zip_to_empty_directory(
    zf: zipfile.ZipFile,
    members: list[zipfile.ZipInfo],
    raw_dir: Path,
    max_extracted_bytes: int,
) -> None:
    stage_dir = Path(tempfile.mkdtemp(prefix=f".{raw_dir.name}-extract-", dir=raw_dir.parent))
    extracted_bytes = 0
    try:
        for member in members:
            target = safe_extract_target(stage_dir, member.filename)
            if member.is_dir():
                target.mkdir(parents=True, exist_ok=True)
                continue
            target.parent.mkdir(parents=True, exist_ok=True)
            with zf.open(member) as src, target.open("wb") as dst:
                while chunk := src.read(COPY_CHUNK_BYTES):
                    extracted_bytes += len(chunk)
                    if extracted_bytes > max_extracted_bytes:
                        raise UploadLimitError(f"ZIP 解压后总大小超过限制：{max_extracted_bytes} 字节。")
                    dst.write(chunk)

        if any(raw_dir.iterdir()):
            raise ValueError("ZIP 解压目标目录必须为空。")
        raw_dir.rmdir()
        stage_dir.replace(raw_dir)
    finally:
        if stage_dir.exists():
            shutil.rmtree(stage_dir, ignore_errors=True)


def safe_extract_target(raw_dir: Path, member_name: str) -> Path:
    normalized = member_name.replace("\\", "/")
    relative = PurePosixPath(normalized)
    if relative.is_absolute() or any(part in {"", ".", ".."} or ":" in part for part in relative.parts):
        raise ValueError(f"压缩包中存在不安全路径：{member_name}")
    target = (raw_dir / Path(*relative.parts)).resolve()
    root = raw_dir.resolve()
    if root not in target.parents and target != root:
        raise ValueError(f"压缩包中存在不安全路径：{member_name}")
    return target
