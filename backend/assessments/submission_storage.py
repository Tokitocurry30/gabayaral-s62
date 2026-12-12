import hashlib
import logging
import os
from pathlib import Path
import secrets
from urllib.parse import urlsplit
from django.conf import settings
from django.core.exceptions import ValidationError
from django.core.validators import URLValidator

logger = logging.getLogger(__name__)
MAX_FILES = 5
MAX_FILE_BYTES = 10 * 1024 * 1024
MAX_TOTAL_BYTES = 25 * 1024 * 1024
TYPES = {".pdf": ("application/pdf", b"%PDF-"), ".png": ("image/png", b"\x89PNG\r\n\x1a\n"), ".jpg": ("image/jpeg", b"\xff\xd8\xff"), ".jpeg": ("image/jpeg", b"\xff\xd8\xff")}

class SubmissionError(Exception):
    def __init__(self, message, status=400):
        super().__init__(message)
        self.status = status


def validate_link(value):
    if not isinstance(value, str) or not value or len(value) > 2048 or any(c.isspace() or ord(c) < 32 for c in value) or "\\" in value:
        raise SubmissionError("Invalid HTTPS link.")
    try:
        URLValidator(schemes=["https"])(value)
        parts = urlsplit(value)
        if not parts.hostname or parts.username is not None or parts.password is not None:
            raise ValueError
    except (ValidationError, ValueError):
        raise SubmissionError("Invalid HTTPS link.")
    return value


def validate_files(files):
    if not 1 <= len(files) <= MAX_FILES or sum(f.size for f in files) > MAX_TOTAL_BYTES:
        raise SubmissionError("Upload 1–5 files, up to 25 MiB total.")
    for f in files:
        ext = Path(f.name).suffix.lower()
        if ext not in TYPES or not 0 < f.size <= MAX_FILE_BYTES or len(f.name) > 255:
            raise SubmissionError("Only PDF, PNG and JPEG files up to 10 MiB are allowed.")
        mime, signature = TYPES[ext]
        f.seek(0)
        header = f.read(len(signature))
        f.seek(0)
        if header != signature:
            raise SubmissionError("File signature does not match its extension.")


def private_root():
    return Path(getattr(settings, "PRIVATE_SUBMISSION_ROOT", Path(settings.BASE_DIR).parent / "gabayaral_private_submissions")).resolve()


def private_uploads_available():
    if settings.GABAYARAL_ENVIRONMENT not in {"STAGING", "PRODUCTION"}:
        return True
    root = getattr(settings, "PRIVATE_SUBMISSION_ROOT", None)
    return bool(root and Path(root).is_dir() and os.access(root, os.W_OK))


def store_file(upload):
    if not private_uploads_available():
        raise SubmissionError("Private file storage is unavailable.", 503)
    root = private_root()
    root.mkdir(mode=0o700, parents=True, exist_ok=True)
    key = secrets.token_hex(32)
    path = root / key
    digest = hashlib.sha256()
    size = 0
    output = path.open("xb")
    try:
        with output:
            for chunk in upload.chunks():
                size += len(chunk)
                if size > MAX_FILE_BYTES:
                    raise SubmissionError("File exceeds size limit.")
                digest.update(chunk)
                output.write(chunk)
        if size != upload.size:
            raise SubmissionError("File size mismatch.")
    except Exception:
        path.unlink(missing_ok=True)
        raise
    return {"original_filename": upload.name, "storage_key": key, "content_type": TYPES[Path(upload.name).suffix.lower()][0], "size_bytes": size, "sha256": digest.hexdigest()}


def cleanup_files(records):
    for record in records:
        try:
            (private_root() / record["storage_key"]).unlink(missing_ok=True)
        except OSError:
            logger.exception("Could not remove rolled-back submission file")
