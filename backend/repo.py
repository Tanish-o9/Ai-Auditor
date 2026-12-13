"""Safe shallow cloning and cleanup for scanned repositories."""

import base64
import os
import shutil
import stat
import tempfile
from pathlib import Path
from git import Repo


def _handle_remove_readonly(func, path: str, _exc_info) -> None:
    """Clear read-only bit so Windows can delete .git pack files."""
    os.chmod(path, stat.S_IWRITE)
    func(path)


def remove_symlinks(root: Path) -> None:
    """Delete any symlinks inside the cloned repository."""
    for current, dirs, files in os.walk(root, followlinks=False):
        for name in files + dirs:
            target = Path(current) / name
            if target.is_symlink():
                target.unlink(missing_ok=True)


def clone_repo_shallow(repo_url: str, access_token: str | None = None) -> Path:
    """Shallow-clone a GitHub repo into a temp directory without symlinks."""
    temp_dir = Path(tempfile.mkdtemp(prefix="ai_auditor_"))
    opts = ["--config", "core.symlinks=false"]
    if access_token:
        basic = base64.b64encode(f"x-access-token:{access_token}".encode("utf-8")).decode("ascii")
        opts.extend(["--config", f"http.extraHeader=Authorization: Basic {basic}"])
    try:
        Repo.clone_from(repo_url, temp_dir, depth=1, multi_options=opts, allow_unsafe_options=True)
        remove_symlinks(temp_dir)
        return temp_dir
    except Exception:
        cleanup_repo(temp_dir)
        raise


def cleanup_repo(repo_dir: Path) -> None:
    """Delete a temporary repository directory."""
    if repo_dir.exists():
        shutil.rmtree(repo_dir, onexc=_handle_remove_readonly)


def check_repo_size(repo_dir: Path, max_mb: int | None = None) -> None:
    """Raise ValueError if cloned repository files exceed the size limit."""
    limit_mb = max_mb if max_mb is not None else int(os.getenv("MAX_REPO_MB", "100"))
    limit_bytes = limit_mb * 1024 * 1024
    total = 0
    for current, dirs, files in os.walk(repo_dir, followlinks=False):
        dirs[:] = [d for d in dirs if d != ".git"]
        for name in files:
            path = Path(current) / name
            if not path.is_symlink():
                total += path.stat().st_size
                if total > limit_bytes:
                    raise ValueError(f"Repository exceeds {limit_mb} MB limit")
