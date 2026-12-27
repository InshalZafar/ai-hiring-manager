"""Resume file storage. Uses Supabase Storage when SUPABASE_URL /
SUPABASE_SERVICE_KEY are set; otherwise saves to a local uploads/ folder so
the app still runs with zero setup. Either way, save_file() returns a path
you hand to load_file() later to get the bytes back."""
import os
import uuid

SUPABASE_URL = os.getenv("SUPABASE_URL")
SUPABASE_SERVICE_KEY = os.getenv("SUPABASE_SERVICE_KEY")
SUPABASE_BUCKET = os.getenv("SUPABASE_BUCKET", "resumes")

_client = None
if SUPABASE_URL and SUPABASE_SERVICE_KEY:
    from supabase import create_client
    _client = create_client(SUPABASE_URL, SUPABASE_SERVICE_KEY)

LOCAL_UPLOAD_DIR = os.path.abspath(os.path.join(os.getcwd(), "uploads"))


def _unique_name(original_filename: str) -> str:
    ext = os.path.splitext(original_filename)[1].lower()
    return f"{uuid.uuid4()}{ext}"


def save_file(original_filename: str, content: bytes) -> str:
    """Save file bytes, return a storage key/path to keep on the Candidate row."""
    key = _unique_name(original_filename)
    if _client:
        _client.storage.from_(SUPABASE_BUCKET).upload(
            key, content, {"content-type": "application/octet-stream"}
        )
        return key  # Supabase Storage object key
    os.makedirs(LOCAL_UPLOAD_DIR, exist_ok=True)
    local_path = os.path.join(LOCAL_UPLOAD_DIR, key)
    with open(local_path, "wb") as f:
        f.write(content)
    return local_path  # absolute local path


def load_file(storage_ref: str) -> bytes:
    """Read file bytes back given what save_file() returned."""
    if _client:
        return _client.storage.from_(SUPABASE_BUCKET).download(storage_ref)
    with open(storage_ref, "rb") as f:
        return f.read()


def delete_file(storage_ref: str) -> None:
    """Delete a stored resume. A file that is already gone is fine."""
    if _client:
        _client.storage.from_(SUPABASE_BUCKET).remove([storage_ref])
        return
    path = os.path.abspath(storage_ref)
    # Never touch anything outside our own uploads folder
    if os.path.dirname(path) != LOCAL_UPLOAD_DIR:
        raise ValueError(f"Refusing to delete a file outside {LOCAL_UPLOAD_DIR}: {path}")
    if os.path.exists(path):
        os.remove(path)


def download_to_temp(storage_ref: str, tmp_dir: str, filename: str) -> str:
    """Materialize a resume to a local temp path (needed because PyMuPDF /
    python-docx read from disk paths)."""
    os.makedirs(tmp_dir, exist_ok=True)
    local_path = os.path.join(tmp_dir, filename)
    if _client:
        content = load_file(storage_ref)
        with open(local_path, "wb") as f:
            f.write(content)
        return local_path
    return storage_ref  # already a local path
