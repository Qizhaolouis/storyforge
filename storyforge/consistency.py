"""Consistency checks between generated prose and the story bible.

Cheap, deterministic guards that run after every chapter:
- a dead character acting/speaking in a later chapter
- unknown capitalized names appearing repeatedly (possible invented
  character the bible does not know about; fine at high freedom,
  flagged at low freedom)
- locked timeline events whose key terms never appear by their chapter
"""

from __future__ import annotations

import re
from dataclasses import dataclass

from .core import Chapter, Project
from .repetition import repetition_report


@dataclass
class Issue:
    severity: str   # error | warning
    message: str


def check_chapter(project: Project, chapter: Chapter) -> list[Issue]:
    issues: list[Issue] = []
    text = chapter.text
    if not text:
        return issues

    for c in project.characters:
        if c.status == "dead" and c.name in text:
            # Mentioning the dead is fine; dialogue attribution is not.
            if re.search(rf"{re.escape(c.name)}[^。\n]{{0,12}}(说|道|笑道|said|asked)",
                         text):
                issues.append(Issue(
                    "error",
                    f"{c.name} is marked dead in the bible but speaks in "
                    f"chapter {chapter.number}."))

    if chapter.freedom <= 25:
        known = {c.name for c in project.characters}
        candidates = re.findall(r"\b[A-Z][a-z]{2,}\b", text)
        for name in sorted(set(candidates)):
            if name not in known and candidates.count(name) >= 3:
                issues.append(Issue(
                    "warning",
                    f"'{name}' appears {candidates.count(name)} times but "
                    f"is not in the bible (strict mode invents nobody)."))

    report = repetition_report(text)
    if report["score"] > 0.02 and report["phrases"]:
        worst = ", ".join(f"'{p}'×{c}" for p, c in report["phrases"][:5])
        issues.append(Issue(
            "warning",
            f"Repetitive wording (score {report['score']}): {worst}. "
            f"Rewrite those passages with fresh phrasing."))

    for event in project.timeline:
        if event.locked and event.chapter == chapter.number:
            key = event.title.split()[0] if event.title.split() else ""
            if key and key not in text and event.title not in text:
                issues.append(Issue(
                    "warning",
                    f"Locked event '{event.title}' is scheduled for "
                    f"chapter {chapter.number} but never surfaces."))
    return issues
