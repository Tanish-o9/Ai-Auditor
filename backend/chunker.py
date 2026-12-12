"""Tree-sitter function chunking for Python, JavaScript, and TypeScript."""

import os
from pathlib import Path
import tree_sitter_javascript as tsjs
import tree_sitter_python as tspy
import tree_sitter_typescript as tsts
from tree_sitter import Language, Parser
from context import SKIP_DIRS, mask_secrets

LANGUAGES = {
    ".py": Language(tspy.language()),
    ".js": Language(tsjs.language()),
    ".jsx": Language(tsjs.language()),
    ".ts": Language(tsts.language_typescript()),
    ".tsx": Language(tsts.language_tsx()),
}
FUNC_NODES = {"function_definition", "function_declaration", "method_definition", "arrow_function"}
DOC_EXTS = {".md", ".json", ".yml", ".yaml", ".toml"}
MAX_CHUNK_CHARS = 3000


def split_functions(code: bytes, ext: str, rel_path: str) -> list[dict[str, str]]:
    """Split source code into masked function chunks using Tree-sitter."""
    lang = LANGUAGES.get(ext)
    if not lang:
        return []
    tree = Parser(lang).parse(code)
    chunks: list[dict[str, str]] = []

    def walk(node) -> None:
        if node.type in FUNC_NODES:
            snippet = mask_secrets(code[node.start_byte:node.end_byte].decode("utf-8", errors="ignore"))
            name_node = node.child_by_field_name("name")
            name = name_node.text.decode("utf-8", errors="ignore") if name_node else node.type
            chunks.append({"file": rel_path, "name": name, "content": snippet[:MAX_CHUNK_CHARS]})
            return
        for child in node.children:
            walk(child)

    walk(tree.root_node)
    if not chunks and code.strip():
        text = mask_secrets(code.decode("utf-8", errors="ignore"))[:MAX_CHUNK_CHARS]
        chunks.append({"file": rel_path, "name": "module", "content": text})
    return chunks


def chunk_repository(repo_dir: Path) -> tuple[list[dict[str, str]], list[str]]:
    """Extract masked function and doc chunks plus relative file paths."""
    chunks: list[dict[str, str]] = []
    files: list[str] = []
    for current, dirs, names in os.walk(repo_dir, followlinks=False):
        dirs[:] = sorted(d for d in dirs if d not in SKIP_DIRS and not (Path(current) / d).is_symlink())
        for name in sorted(names):
            path = Path(current) / name
            if path.is_symlink() or name.startswith(".env"):
                continue
            ext = path.suffix.lower()
            if ext not in LANGUAGES and ext not in DOC_EXTS:
                continue
            rel = str(path.relative_to(repo_dir)).replace("\\", "/")
            files.append(rel)
            raw = path.read_bytes()
            if ext in LANGUAGES:
                chunks.extend(split_functions(raw, ext, rel))
            elif raw.strip():
                text = mask_secrets(raw.decode("utf-8", errors="ignore"))[:MAX_CHUNK_CHARS]
                chunks.append({"file": rel, "name": "document", "content": text})
    return chunks, files
