"""Safe repository file collection and secret masking for LLM context."""

import os
import re
from pathlib import Path

SKIP_DIRS = {".git", "node_modules", ".venv", "venv", "__pycache__", ".next", "dist", "build"}
TEXT_EXTS = {".py", ".js", ".ts", ".tsx", ".jsx", ".md", ".json", ".yml", ".yaml", ".toml"}
MAX_CONTEXT_CHARS = 24000
MAX_FILE_CHARS = 3000

SECRET_PATTERNS = [
    re.compile(r"\b(sk-[A-Za-z0-9_-]{16,}|ghp_[A-Za-z0-9]{20,}|AIza[0-9A-Za-z_-]{20,}|AKIA[0-9A-Z]{16})\b"),
    re.compile(r"(?i)(api_key|secret|token|password)\s*[:=]\s*['\"][^'\"]{6,}['\"]"),
]


def mask_secrets(text: str) -> str:
    """Replace potential secret values with [REDACTED]."""
    masked = text
    for pattern in SECRET_PATTERNS:
        masked = pattern.sub("[REDACTED]", masked)
    return masked


def build_repo_context(repo_dir: Path) -> tuple[str, list[str]]:
    """Collect masked text snippets and relative file paths from a cloned repo."""
    files: list[str] = []
    chunks: list[str] = []
    total = 0

    for current, dirs, names in os.walk(repo_dir, followlinks=False):
        dirs[:] = sorted(d for d in dirs if d not in SKIP_DIRS and not (Path(current) / d).is_symlink())
        for name in sorted(names):
            path = Path(current) / name
            if path.is_symlink() or name.startswith(".env") or path.suffix.lower() not in TEXT_EXTS:
                continue
            rel = str(path.relative_to(repo_dir)).replace("\\", "/")
            files.append(rel)
            if total >= MAX_CONTEXT_CHARS:
                continue
            raw = path.read_text(encoding="utf-8", errors="ignore")[:MAX_FILE_CHARS]
            snippet = f"--- FILE: {rel} ---\n{mask_secrets(raw)}\n"
            chunks.append(snippet)
            total += len(snippet)

    return "\n".join(chunks), files
