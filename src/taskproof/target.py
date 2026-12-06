"""Target adapter: the repository-specific settings read from targets/<name>.toml."""

from __future__ import annotations

import tomllib
from dataclasses import dataclass, field
from pathlib import Path

from taskproof.util import read_text

REQUIRED = [
    "name", "repo_url", "base_commit", "release", "license", "language", "package",
    "source_root", "test_dir", "python_image", "pytest_version", "dockerfile",
]


@dataclass
class Target:
    name: str
    repo_url: str
    base_commit: str
    release: str
    license: str
    language: str
    package: str
    source_root: str
    test_dir: str
    python_image: str
    pytest_version: str
    dockerfile: str
    display_name: str = ""
    license_file: str = "LICENSE"
    test_runner: str = "pytest"
    docs_dir: str = "docs"
    changelog: str = ""
    upstream_ref: str = "origin/main"
    style_test: str = ""
    restore_paths: list[str] = field(default_factory=lambda: ["tests"])
    exclude_modules: list[str] = field(default_factory=list)
    split_module_bytes: int = 60000
    guidance: str = ""
    code_guidance: str = ""         # facts about the repository's existing tests, for specs and solutions
    test_hint: str = ""
    workdir: str = "/app"
    pytest_config: str = "pyproject.toml"
    config_dir: Path = Path(".")

    @classmethod
    def load(cls, name_or_path: str, search_dir: Path | None = None) -> "Target":
        path = Path(name_or_path)
        if not path.suffix:
            path = (search_dir or Path("targets")) / f"{name_or_path}.toml"
        data = tomllib.loads(read_text(path))
        missing = [key for key in REQUIRED if key not in data]
        if missing:
            raise ValueError(f"{path}: missing fields {missing}")
        if len(data["base_commit"]) != 40:
            raise ValueError(f"{path}: base_commit must be the full 40-character hash")
        known = {f for f in cls.__dataclass_fields__}
        unknown = sorted(set(data) - known)
        if unknown:
            raise ValueError(f"{path}: unknown fields {unknown}")
        return cls(**data, config_dir=path.resolve().parent)

    @property
    def repo_slug(self) -> str:
        return self.display_name or self.repo_url.rstrip("/").split("github.com/")[-1]

    def dockerfile_template(self) -> str:
        return read_text(self.config_dir / self.dockerfile)
