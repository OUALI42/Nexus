from dataclasses import dataclass
from pathlib import Path

PROMPTS_DIR = Path(__file__).parent

# Changing a prompt = adding a new version file, then updating this table.
# A published version file is never edited: past generations must stay traceable.
CURRENT_VERSIONS = {
    "sheet_generation": "v1",
    "quiz_generation": "v3",
}


@dataclass(frozen=True)
class Prompt:
    name: str
    version: str
    text: str

    @property
    def id(self) -> str:
        """Stored with each generation, e.g. "sheet_generation@v1"."""
        return f"{self.name}@{self.version}"


def load_prompt(name: str, version: str) -> Prompt:
    path = PROMPTS_DIR / name / f"{version}.md"
    return Prompt(name=name, version=version, text=path.read_text(encoding="utf-8"))


def current_prompt(name: str) -> Prompt:
    return load_prompt(name, CURRENT_VERSIONS[name])
