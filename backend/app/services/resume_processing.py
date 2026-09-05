import os
import zipfile
from typing import List

import fitz  # PyMuPDF
import docx

from .analysis import analyze_resume

SUPPORTED_EXTS = (".pdf", ".docx", ".txt")


def extract_text_from_file(path: str) -> str:
    ext = path.lower()
    if ext.endswith(".pdf"):
        doc = fitz.open(path)
        return "\n".join(page.get_text() for page in doc)
    if ext.endswith(".docx"):
        d = docx.Document(path)
        return "\n".join(p.text for p in d.paragraphs)
    if ext.endswith(".txt"):
        return open(path, encoding="utf-8", errors="ignore").read()
    raise ValueError(f"Unsupported file type: {path}")


def unpack_zip(zip_path: str, dest_dir: str) -> List[str]:
    """Extract a resumes.zip into dest_dir and return paths of every supported
    resume file found inside (recursing into subfolders, skipping junk like
    __MACOSX/.DS_Store)."""
    os.makedirs(dest_dir, exist_ok=True)
    extracted: List[str] = []
    with zipfile.ZipFile(zip_path) as zf:
        for member in zf.namelist():
            base = os.path.basename(member)
            if not base or base.startswith(".") or "__MACOSX" in member:
                continue
            if not base.lower().endswith(SUPPORTED_EXTS):
                continue
            target_path = os.path.join(dest_dir, base)
            # avoid collisions if two resumes share a filename
            root, ext = os.path.splitext(target_path)
            i = 1
            while os.path.exists(target_path):
                target_path = f"{root}_{i}{ext}"
                i += 1
            with zf.open(member) as src, open(target_path, "wb") as dst:
                dst.write(src.read())
            extracted.append(target_path)
    return extracted


def process_resume_file(job_description: str, file_path: str) -> dict:
    """Extract text from a single resume file and run the LangGraph ATS
    workflow against the given job's real description."""
    if file_path.lower().endswith(".zip"):
        raise ValueError("ZIP files must be unpacked with unpack_zip() before calling this function")
    resume_text = extract_text_from_file(file_path)
    return analyze_resume(resume_text, job_description)
