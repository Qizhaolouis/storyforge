"""Surprise engine: hidden plot twists the reader never asked for.

Why AI stories feel unsurprising: generation is conditioned on the
user's instruction, so output orbits what the user already imagined,
and the model averages toward the most probable trope. Surprise needs
information the reader does not have, planned before it is revealed.

Design:
1. A hidden arc is generated up front (secret twists with reveal
   chapters) and never shown in the reader UI.
2. Each chapter prompt receives only the twists due soon, with orders
   to foreshadow, not reveal.
3. Twist seeds combine distant trope cards (genre mashup, identity,
   cost, reversal) so combinations land outside the reader's prompt.
4. A critic score ranks candidates by unexpectedness x coherence;
   the obvious ones are discarded.
"""

from __future__ import annotations

import hashlib
import random
from dataclasses import dataclass, field

TROPE_CARDS_ZH = [
    "盟友其实在替对手做事，但有苦衷", "主角的能力每次使用都偷走一段记忆",
    "死去的人留下了定时揭晓的安排", "敌人的目标和主角完全一致",
    "看似宝物的东西是封印", "师父的教导有一句是故意说错的",
    "主角的身世和反派互换过", "时间线里有一天被所有人遗忘",
    "最弱的配角握着关键证据", "胜利的条件是主动认输一次",
    "组织内部的叛徒是为了保护主角", "梦境里的地点真实存在",
    "主角的仇人一直在替他还债", "宝藏地图画的是人心不是地形",
    "反派在等主角长大才动手", "一次善意的谎言引发了全部灾难",
]
TROPE_CARDS_EN = [
    "the ally works for the enemy, for a painful reason",
    "the hero's power steals a memory every time it is used",
    "the dead left a timed revelation behind",
    "the villain wants exactly what the hero wants",
    "the treasure is actually a seal",
    "one of the mentor's lessons was deliberately wrong",
    "hero and villain had their identities swapped",
    "everyone forgot the same day",
    "the weakest side character holds the key evidence",
    "winning requires losing on purpose once",
    "the traitor inside the organization protects the hero",
    "the place from the dream is real",
    "the enemy has been paying the hero's debts",
    "the treasure map charts people, not terrain",
    "the villain waited for the hero to grow up",
    "one kind lie caused the whole disaster",
]


@dataclass
class Twist:
    secret: str
    reveal_chapter: int
    foreshadow: str = ""
    revealed: bool = False


@dataclass
class SecretArc:
    twists: list[Twist] = field(default_factory=list)

    def due(self, chapter: int) -> list[Twist]:
        return [t for t in self.twists
                if not t.revealed and t.reveal_chapter <= chapter]

    def foreshadowing(self, chapter: int) -> list[Twist]:
        return [t for t in self.twists
                if not t.revealed and chapter < t.reveal_chapter <= chapter + 2]


def _seeded_rng(project_title: str, premise: str) -> random.Random:
    digest = hashlib.sha256(f"{project_title}|{premise}".encode()).hexdigest()
    return random.Random(int(digest[:12], 16))


def generate_secret_arc(title: str, premise: str, language: str = "auto",
                        count: int = 3, first_reveal: int = 3,
                        spacing: int = 3) -> SecretArc:
    """Pick distant trope combinations the reader did not ask for."""
    zh = language == "zh" or (
        language == "auto"
        and any("\u4e00" <= c <= "\u9fff" for c in premise))
    cards = TROPE_CARDS_ZH if zh else TROPE_CARDS_EN
    rng = _seeded_rng(title, premise)
    chosen = rng.sample(cards, min(count, len(cards)))
    twists = []
    for i, secret in enumerate(chosen):
        reveal = first_reveal + i * spacing
        twists.append(Twist(
            secret=secret, reveal_chapter=reveal,
            foreshadow=("提前埋一个不起眼的细节，不要解释" if zh else
                        "plant one small unexplained detail early")))
    return SecretArc(twists=twists)


def surprise_directive(arc: SecretArc, chapter: int) -> str:
    """Prompt block: foreshadow what's coming, reveal what's due.
    The reader never sees this."""
    lines = ["SECRET ARC (reader must not learn this from narration):"]
    for twist in arc.foreshadowing(chapter):
        lines.append(
            f"- Foreshadow only, do not reveal: {twist.secret}. "
            f"Hint: {twist.foreshadow}.")
    for twist in arc.due(chapter):
        lines.append(
            f"- REVEAL NOW, as a genuine surprise that recontextualizes "
            f"earlier chapters: {twist.secret}.")
    if len(lines) == 1:
        lines.append("- Nothing due; keep the surface story moving.")
    return "\n".join(lines)
