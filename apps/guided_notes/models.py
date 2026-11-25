"""Serializable import records; persisted as sidecar manifests, not DB tables.

The Guided Notes source concepts are not additional logical database tables.
Each manifest records which Google Sheets spreadsheet was imported and its
runtime-discovered worksheet map, so export can write each winning answer
back into the corresponding blank cell of that same spreadsheet.
"""
from dataclasses import asdict, dataclass
from typing import Any


@dataclass(frozen=True)
class PromptMapping:
    prompt_id: str
    section_number: str
    sub_item: str | None
    marker_text: str | None
    prompt_text: str
    source_locator: dict[str, str]
    answer_target: dict[str, str]


@dataclass(frozen=True)
class ParsedGuidedNotes:
    worksheet_name: str
    header_labels: dict[str, str]
    layout_kind: str
    prompts: tuple[PromptMapping, ...]

    @property
    def prompt_count(self) -> int:
        return len(self.prompts)

    @property
    def section_count(self) -> int:
        return len({prompt.section_number for prompt in self.prompts})


@dataclass(frozen=True)
class GuidedNotesImport:
    import_id: str
    owner_id: str
    spreadsheet_id: str
    spreadsheet_title: str
    worksheet_name: str
    header_labels: dict[str, str]
    layout_kind: str
    prompts: tuple[PromptMapping, ...]
    created_at: str

    @property
    def prompt_count(self) -> int:
        return len(self.prompts)

    @property
    def section_count(self) -> int:
        return len({prompt.section_number for prompt in self.prompts})

    @property
    def spreadsheet_url(self) -> str:
        return f"https://docs.google.com/spreadsheets/d/{self.spreadsheet_id}/edit"

    def to_dict(self) -> dict[str, Any]:
        result = asdict(self)
        result["prompts"] = [asdict(prompt) for prompt in self.prompts]
        return result

    @classmethod
    def from_dict(cls, payload: dict[str, Any]) -> "GuidedNotesImport":
        values = dict(payload)
        values["prompts"] = tuple(PromptMapping(**item) for item in values["prompts"])
        return cls(**values)
