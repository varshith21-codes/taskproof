"""A candidate task and its artifacts, saved after every stage so a run can be inspected."""

from __future__ import annotations

import re
from dataclasses import asdict, dataclass, field
from pathlib import Path

from taskproof.util import read_json, write_json, write_text


@dataclass
class Candidate:
    slug: str
    area: str
    axis: str
    idea: str
    proposal: dict = field(default_factory=dict)
    spec: dict = field(default_factory=dict)
    instruction: str = ""
    patch: str = ""
    patch2: str = ""
    tests: str = ""
    test_name: str = ""
    f2p: list[str] = field(default_factory=list)
    p2p_count: int = 0
    status: str = "proposed"     # proposed | rejected | validated | accepted
    stage: str = "proposed"
    reasons: list[str] = field(default_factory=list)
    history: list[dict] = field(default_factory=list)
    evidence: dict = field(default_factory=dict)
    models: dict = field(default_factory=dict)

    @property
    def requirement_ids(self) -> list[str]:
        return [r["id"] for r in self.spec.get("requirements", [])]

    def requirement_of(self, nodeid: str) -> str | None:
        name = nodeid.split("::")[-1].split("[")[0]
        match = re.match(r"test_r(\d+)_", name, re.I)
        return f"R{int(match.group(1))}" if match else None

    def note(self, stage: str, **info) -> None:
        self.history.append({"stage": stage, **info})

    def reject(self, reason: str) -> None:
        self.status = "rejected"
        self.reasons.append(reason)

    def save(self, directory: Path) -> None:
        directory = Path(directory)
        write_json(directory / "candidate.json", asdict(self))
        if self.instruction:
            write_text(directory / "instruction.md", self.instruction)
        if self.patch:
            write_text(directory / "solution.patch", self.patch)
        if self.patch2:
            write_text(directory / "solution_2.patch", self.patch2)
        if self.tests and self.test_name:
            write_text(directory / self.test_name, self.tests)

    @classmethod
    def load(cls, directory: Path) -> "Candidate":
        data = read_json(Path(directory) / "candidate.json")
        return cls(**data)
