"""Portable summaries from the submitted agent's perspective."""

import json
from dataclasses import asdict, dataclass
from pathlib import Path


@dataclass(frozen=True)
class BenchmarkResult:
    settings: dict
    matches: list[dict]
    missing: list[dict]
    versions: dict

    @property
    def complete(self) -> bool:
        return not self.missing and all(match["completed"] for match in self.matches)

    @property
    def summary(self) -> dict[str, int]:
        done = [match for match in self.matches if match["completed"]]
        margins = [match["score_for"] - match["score_against"] for match in done]
        return {
            "completed": len(done),
            "incomplete": len(self.matches) - len(done),
            "missing": len(self.missing),
            "wins": sum(m > 0 for m in margins),
            "losses": sum(m < 0 for m in margins),
            "draws": margins.count(0),
            "score_for": sum(match["score_for"] for match in done),
            "score_against": sum(match["score_against"] for match in done),
        }

    def to_dict(self) -> dict:
        return {
            "format": "vgai-benchmark-v1",
            "verification": "local",
            "complete": self.complete,
            "summary": self.summary,
            **asdict(self),
        }

    def save(self, path: str | Path) -> None:
        data = json.dumps(self.to_dict(), indent=2, allow_nan=False)
        target = Path(path).expanduser()
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(data + "\n", encoding="utf-8")
