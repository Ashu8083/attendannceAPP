import uuid
from pathlib import Path

from fastapi import UploadFile

ALLOWED_IMAGE_EXTS = {".jpg", ".jpeg", ".png", ".gif", ".webp"}
MAX_FILE_SIZE = 5 * 1024 * 1024  # 5MB


def save_file(
    file: UploadFile,
    subfolder: str,
    allowed_exts: set = ALLOWED_IMAGE_EXTS,
    max_size: int = MAX_FILE_SIZE,
):
    """
    Save an uploaded image inside app/static/uploads/<subfolder>.
    Returns path usable by frontend: /static/uploads/<subfolder>/<filename>
    """
    if not file or not file.filename:
        return None

    ext = Path(file.filename).suffix.lower()
    if ext not in allowed_exts:
        raise ValueError("Invalid file type")

    safe_subfolder = Path(subfolder).name
    if not safe_subfolder or safe_subfolder in (".", ".."):
        raise ValueError("Invalid upload subfolder")

    contents = file.file.read(max_size + 1)
    if len(contents) > max_size:
        raise ValueError("Max file size exceeded")

    project_root = Path(__file__).resolve().parent.parent.parent
    static_root = (project_root / "app" / "static" / "uploads").resolve()
    upload_dir = (static_root / safe_subfolder).resolve()
    if not upload_dir.is_relative_to(static_root):
        raise ValueError("Invalid upload path")
    upload_dir.mkdir(parents=True, exist_ok=True)

    filename = f"{uuid.uuid4()}{ext}"
    save_path = upload_dir / filename
    with open(save_path, "wb") as f:
        f.write(contents)

    return f"/static/uploads/{safe_subfolder}/{filename}"


def delete_static_file(web_path: str) -> bool:
    if not web_path or not web_path.startswith("/static/"):
        return False

    project_root = Path(__file__).resolve().parent.parent.parent
    static_root = (project_root / "app" / "static").resolve()
    fs_path = (project_root / "app" / web_path.lstrip("/")).resolve()

    if not fs_path.is_relative_to(static_root):
        return False

    if fs_path.exists() and fs_path.is_file():
        fs_path.unlink()
        return True
    return False
