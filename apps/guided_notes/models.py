"""Serializable import records; persisted as sidecar manifests, not DB tables.

The Guided Notes source concepts are not additional logical database tables.
Each manifest keeps a source workbook and its runtime-discovered worksheet map
together so later activity questions can refer to the correct source targets.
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
    original_filename: str
    source_path: str
    source_sha256: str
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

    def to_dict(self) -> dict[str, Any]:
        result = asdict(self)
        result["prompts"] = [asdict(prompt) for prompt in self.prompts]
        return result

    @classmethod
    def from_dict(cls, payload: dict[str, Any]) -> "GuidedNotesImport":
        values = dict(payload)
        values["prompts"] = tuple(PromptMapping(**item) for item in values["prompts"])
        return cls(**values)
