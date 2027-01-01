"""StoryForge core: the story bible.

A project is one JSON file holding everything the AI must respect:
characters, timeline events, world notes, chapter outlines, and the
generated chapters. The bible is the contract; the AI freedom dial
decides how far generation may stray from it.
"""

from __future__ import annotations

import json
import uuid
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any


def _id() -> str:
    return uuid.uuid4().hex[:8]


@dataclass
class Character:
    name: str
    role: str = ""                 # protagonist / antagonist / supporting
    description: str = ""
    traits: list[str] = field(default_factory=list)
    goals: str = ""
    status: str = "alive"          # alive / dead / missing / unknown
    relationships: dict[str, str] = field(default_factory=dict)
    id: str = field(default_factory=_id)


@dataclass
class TimelineEvent:
    title: str
    when: str = ""                 # free text: "Year 3, spring" / "Day 12"
    order: float = 0.0             # sort key; fractional = insert between
    description: str = ""
    characters: list[str] = field(default_factory=list)  # character names
    chapter: int | None = None     # chapter where it happens, if known
    locked: bool = False           # locked events may never be contradicted
    id: str = field(default_factory=_id)


@dataclass
class Chapter:
    number: int
    title: str = ""
    outline: str = ""              # what the user wants to happen
    pov: str = ""                  # point-of-view character name
    text: str = ""                 # generated / edited prose
    freedom: int = 50              # AI freedom used for this chapter
    status: str = "outline"        # outline / drafted / revised / final
    id: str = field(default_factory=_id)


@dataclass
class Project:
    title: str
    premise: str = ""
    genre: str = ""
    tone: str = ""
    world_notes: list[str] = field(default_factory=list)
    characters: list[Character] = field(default_factory=list)
    timeline: list[TimelineEvent] = field(default_factory=list)
    chapters: list[Chapter] = field(default_factory=list)
    default_freedom: int = 50      # 0 = strict to bible, 100 = free rein
    intensity: int = 30            # romance intensity dial, any mode
    adult_confirmed: bool = False  # 18+ confirmed for intensity > 60
    mode: str = "reader"           # reader | learn | choose | roleplay |
                                   # mystery | bedtime
    player_character: str = ""     # roleplay: character the user plays
    language: str = "auto"         # novel language: auto|zh|en|es|ja|ko|fr|de
    clues: list[str] = field(default_factory=list)  # mystery: clue ledger
    surprise_engine: bool = True   # hidden twists beyond user instruction
    secret_twists: list[dict] = field(default_factory=list)  # never in UI
    # Learn mode: real knowledge woven into the fiction.
    learning_subject: str = ""     # e.g. "唐朝历史" / "Spanish B1" / "物理"
    learning_level: str = ""       # e.g. "入门" / "高考" / "B1"
    learning_goals: list[str] = field(default_factory=list)
    # Choose mode: text-game state. Choices have consequences.
    stats: dict[str, int] = field(default_factory=dict)      # 体力/金钱/好感...
    inventory: list[str] = field(default_factory=list)
    flags: list[str] = field(default_factory=list)           # story flags set

    # -- lookups -------------------------------------------------------------
    def character(self, name: str) -> Character | None:
        for c in self.characters:
            if c.name.lower() == name.lower():
                return c
        return None

    def chapter(self, number: int) -> Chapter | None:
        for ch in self.chapters:
            if ch.number == number:
                return ch
        return None

    def sorted_timeline(self) -> list[TimelineEvent]:
        return sorted(self.timeline, key=lambda e: e.order)

    # -- persistence -----------------------------------------------------------
    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "Project":
        return cls(
            title=data["title"],
            premise=data.get("premise", ""),
            genre=data.get("genre", ""),
            tone=data.get("tone", ""),
            world_notes=data.get("world_notes", []),
            characters=[Character(**c) for c in data.get("characters", [])],
            timeline=[TimelineEvent(**e) for e in data.get("timeline", [])],
            chapters=[Chapter(**c) for c in data.get("chapters", [])],
            default_freedom=data.get("default_freedom", 50),
            intensity=data.get("intensity", 30),
            adult_confirmed=data.get("adult_confirmed", False),
            mode=data.get("mode", "reader"),
            player_character=data.get("player_character", ""),
            language=data.get("language", "auto"),
            clues=data.get("clues", []),
            surprise_engine=data.get("surprise_engine", True),
            secret_twists=data.get("secret_twists", []),
            learning_subject=data.get("learning_subject", ""),
            learning_level=data.get("learning_level", ""),
            learning_goals=data.get("learning_goals", []),
            stats=data.get("stats", {}),
            inventory=data.get("inventory", []),
            flags=data.get("flags", []),
        )

    def save(self, path: str | Path) -> None:
        Path(path).write_text(
            json.dumps(self.to_dict(), ensure_ascii=False, indent=2),
            encoding="utf-8",
        )

    @classmethod
    def load(cls, path: str | Path) -> "Project":
        return cls.from_dict(json.loads(Path(path).read_text(encoding="utf-8")))

    def export_markdown(self) -> str:
        lines = [f"# {self.title}", ""]
        if self.premise:
            lines += [f"*{self.premise}*", ""]
        for ch in sorted(self.chapters, key=lambda c: c.number):
            lines.append(f"## Chapter {ch.number}"
                         + (f": {ch.title}" if ch.title else ""))
            lines.append("")
            lines.append(ch.text or f"_(outline: {ch.outline})_")
            lines.append("")
        return "\n".join(lines)
