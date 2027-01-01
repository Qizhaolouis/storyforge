"""Chapter generation with an explicit AI-freedom dial.

Reader-first design: the user gives a rough direction, the system keeps
the story bible (characters, timeline, world) coherent behind the scenes,
and the freedom dial decides how much the AI may invent.

  freedom 0-25   Strict: expand the outline only. No new characters,
                 no new events, locked facts are absolute.
  freedom 26-60  Balanced: invent scenes, dialogue, minor characters.
                 Bible facts and locked timeline events still hold.
  freedom 61-100 Reader mode: invent subplots and twists the user did
                 not think of. Only premise, tone, taboos, and locked
                 facts constrain generation. Surprise is the product.

Backends:
  - MockGenerator: offline, deterministic, no key. For demo and tests.
  - OpenAICompatibleGenerator: any /chat/completions endpoint via
    STORYFORGE_API_KEY, STORYFORGE_BASE_URL, STORYFORGE_MODEL.
"""

from __future__ import annotations

import json
import os
import urllib.request
from dataclasses import dataclass

from .core import Chapter, Project


def freedom_rules(freedom: int) -> str:
    if freedom <= 25:
        return (
            "STRICT MODE. Expand only what the chapter outline states. "
            "Do not invent new characters, events, or revelations. "
            "Every bible fact and locked timeline event is absolute."
        )
    if freedom <= 60:
        return (
            "BALANCED MODE. You may invent scenes, dialogue, sensory "
            "detail, and minor characters. You may not contradict bible "
            "facts, character status, or locked timeline events, and the "
            "chapter must end where the outline ends."
        )
    return (
        "READER MODE. The reader gave only a rough direction and wants "
        "to be surprised. Invent subplots, twists, and characters they "
        "did not think of. Respect only the premise, tone, taboos, "
        "established character identities, and locked timeline events. "
        "End on a hook that makes the reader tap 'next chapter'."
    )


def build_prompt(project: Project, chapter: Chapter,
                 steering: str = "", taboos: str = "") -> str:
    chars = "\n".join(
        f"- {c.name} ({c.role or 'character'}, {c.status}): "
        f"{c.description} Traits: {', '.join(c.traits)}. Goal: {c.goals}"
        for c in project.characters
    ) or "- (none defined yet; invent as needed)"
    timeline = "\n".join(
        f"- [{e.when or e.order}] {e.title}: {e.description}"
        + (" [LOCKED]" if e.locked else "")
        for e in project.sorted_timeline()
    ) or "- (none defined yet)"
    previous = ""
    prev = project.chapter(chapter.number - 1)
    if prev and prev.text:
        previous = f"\nPrevious chapter ending:\n{prev.text[-1200:]}\n"

    return f"""You are writing chapter {chapter.number} of a novel.

Title: {project.title}
Premise: {project.premise}
Genre: {project.genre}
Tone: {project.tone}
World notes: {'; '.join(project.world_notes) or '(none)'}
Taboos (never include): {taboos or '(none)'}

Characters (story bible):
{chars}

Timeline (story bible):
{timeline}
{previous}
Chapter outline / reader direction: {chapter.outline or '(none; surprise the reader)'}
Point of view: {chapter.pov or '(choose)'}
Reader steering for this chapter: {steering or '(none)'}

AI freedom: {chapter.freedom}/100
{freedom_rules(chapter.freedom)}
{mode_rules(project)}

Write the chapter prose only. No meta commentary, no chapter summary.
Aim for 1200-2000 words. Match the language of the premise."""


def mode_rules(project: Project) -> str:
    """Mode-specific generation contract, on top of the freedom dial."""
    if project.mode == "learn":
        goals = "; ".join(project.learning_goals) or "(choose sensible ones)"
        return f"""
LEARN MODE. This novel teaches real {project.learning_subject or 'knowledge'} \
at {project.learning_level or 'beginner'} level. Learning goals: {goals}.
Rules:
- Weave 2-4 real, verifiable facts or language points into the plot so
  the story cannot proceed without them. Facts must be accurate; never
  invent history, dates, vocabulary meanings, or science.
- Fiction may bend around facts, never through them. Mark nothing
  fictional as real.
- For language learning: introduce new words in context, reuse earlier
  words in later chapters, keep grammar at the stated level.
- End the chapter with a short recap section: the knowledge points
  used, then 2 quiz questions (answers upside-down style at the end).
- The reader should finish each chapter knowing something true."""
    if project.mode == "choose":
        stats = ", ".join(f"{k}={v}" for k, v in project.stats.items()) \
            or "(none yet; establish 3-5 stats)"
        inventory = ", ".join(project.inventory) or "(empty)"
        return f"""
CHOOSE MODE (interactive fiction / text game). The reader is the player;
their last choice is binding and its consequences must land in this
chapter, good or bad. Current stats: {stats}. Inventory: {inventory}.
Flags set: {', '.join(project.flags) or '(none)'}.
Rules:
- Second person or close third person on the player character.
- Choices must matter: different choices, genuinely different outcomes.
  No fake choices that converge immediately.
- Track stat changes, items gained/lost, and flags explicitly at the
  end of the chapter in a state block.
- Failure is allowed and interesting; do not rescue the player.
- End at a decision point with 3 choices that trade off risk, cost,
  and information."""
    return """
READER MODE. The user is a reader, not an author. They gave a rough
direction; deliver a plot they did not think of."""


@dataclass
class GeneratedChapter:
    text: str
    choices: list[str]   # steering options offered to the reader next
    state_delta: dict = None  # choose mode: stat/item/flag changes

    def __post_init__(self):
        if self.state_delta is None:
            self.state_delta = {}


class MockGenerator:
    """Offline generator: composes a chapter from the bible so the whole
    product works with no API key. Deterministic for tests."""

    def generate(self, project: Project, chapter: Chapter,
                 steering: str = "", taboos: str = "") -> GeneratedChapter:
        zh = any("\u4e00" <= ch <= "\u9fff" for ch in project.premise)
        names = [c.name for c in project.characters] or (
            ["林晚"] if zh else ["Mara"])
        hero = chapter.pov or names[0]
        other = next((n for n in names if n != hero), names[0])
        direction = steering or chapter.outline or project.premise
        freedom = chapter.freedom

        if zh:
            paragraphs = [
                f"第{chapter.number}章的故事，从{hero}推开那扇门开始。"
                f"{direction}——这句话在{hero}心里转了很久，直到此刻才落到实处。",
                f"{other}站在光影交界处，看着{hero}，半晌才说："
                f"「你终于还是来了。」{hero}没有回答，只是把手里的东西攥得更紧了些。",
            ]
            if freedom > 60:
                paragraphs.append(
                    f"谁也没料到，{other}身后还站着一个人。那人报出的名字，"
                    f"让{hero}瞬间想起了多年前那个雨夜——一个本该被埋掉的秘密，"
                    f"就这样毫无征兆地回到了桌面上。")
            elif freedom > 25:
                paragraphs.append(
                    f"屋里的气氛一点点沉下去。{hero}注意到{other}的目光"
                    f"几次扫过窗外，像是在等什么，又像是在怕什么。")
            paragraphs.append(
                f"临走时，{other}忽然压低声音：「下一次见面，就不是这个价了。」"
                f"{hero}走进夜色里，心跳得比来时快得多。事情，远没有结束。")
            choices = [
                f"让{hero}连夜去查那个秘密",
                f"让{other}主动找上门摊牌",
                "时间跳到三天后，局势突变",
            ]
        else:
            paragraphs = [
                f"Chapter {chapter.number} began the moment {hero} pushed "
                f"open the door. {direction} — the thought had circled for "
                f"weeks, and now it had finally landed.",
                f"{other} stood where the light gave out, watching. "
                f"\"You came after all,\" {other} said. {hero} did not "
                f"answer, only held on tighter to what they carried.",
            ]
            if freedom > 60:
                paragraphs.append(
                    f"Nobody expected the third figure behind {other}. "
                    f"The name they gave dragged {hero} straight back to "
                    f"a rainy night years ago, and a secret that was "
                    f"supposed to stay buried was suddenly on the table.")
            elif freedom > 25:
                paragraphs.append(
                    f"The room settled into silence. {hero} noticed "
                    f"{other} glancing at the window, again and again, "
                    f"as if waiting for something. Or fearing it.")
            paragraphs.append(
                f"At the door, {other} lowered their voice. \"Next time, "
                f"the price changes.\" {hero} stepped into the night "
                f"with a faster heartbeat than they arrived with. "
                f"This was nowhere near over.")
            choices = [
                f"{hero} investigates the secret that same night",
                f"{other} comes to force a confrontation",
                "Jump three days ahead; everything has shifted",
            ]
        state_delta: dict = {}
        if project.mode == "learn":
            subject = project.learning_subject or ("历史" if zh else "history")
            goals = project.learning_goals or [subject]
            if zh:
                paragraphs.append(
                    f"【本章知识点 · {subject}】\n"
                    + "\n".join(f"· {g}（真实知识点，剧情为载体）" for g in goals[:3])
                    + "\n\n【小测验】\n1. 本章出现的知识点是什么？\n"
                      "2. 它在剧情里起了什么作用？\n"
                      "（答案：见上方知识点列表）")
                choices = ["继续剧情，带入下一个知识点",
                           "换个场景复习本章知识点", "提高难度"]
            else:
                paragraphs.append(
                    f"[Knowledge points · {subject}]\n"
                    + "\n".join(f"- {g} (real fact, carried by the plot)"
                                for g in goals[:3])
                    + "\n\n[Quiz]\n1. What did this chapter teach?\n"
                      "2. How did the plot depend on it?")
                choices = ["Continue with the next knowledge point",
                           "Review this chapter's points in a new scene",
                           "Raise the difficulty"]
        elif project.mode == "choose":
            # Deterministic consequence of the player's last choice.
            seed = sum(ord(c) for c in (steering or direction))
            delta = (seed % 5) - 1          # -1..+3
            stat = "勇气" if zh else "courage"
            item = "旧钥匙" if zh else "old key"
            state_delta = {"stats": {stat: delta}, "items_add": [item],
                           "flags_add": [f"chapter-{chapter.number}-choice"]}
            if zh:
                paragraphs.append(
                    f"【状态变化】{stat} {'+' if delta >= 0 else ''}{delta}，"
                    f"获得物品：{item}。你的选择已经产生了后果，而且不可撤销。")
                choices = ["用旧钥匙开那扇锁着的门（风险：未知）",
                           "先去打听消息（代价：时间）",
                           "直接摊牌（风险：正面冲突）"]
            else:
                paragraphs.append(
                    f"[State change] {stat} {'+' if delta >= 0 else ''}{delta}, "
                    f"gained item: {item}. Your choice has consequences, "
                    f"and they cannot be undone.")
                choices = ["Use the old key on the locked door (risk: unknown)",
                           "Gather information first (cost: time)",
                           "Force a confrontation (risk: direct conflict)"]
        return GeneratedChapter(text="\n\n".join(paragraphs), choices=choices,
                                state_delta=state_delta)


class OpenAICompatibleGenerator:
    def __init__(self, api_key: str | None = None,
                 base_url: str | None = None,
                 model: str | None = None) -> None:
        self.api_key = api_key or os.environ.get("STORYFORGE_API_KEY", "")
        self.base_url = (base_url or os.environ.get(
            "STORYFORGE_BASE_URL", "https://api.openai.com/v1")).rstrip("/")
        self.model = model or os.environ.get("STORYFORGE_MODEL", "gpt-4o-mini")
        if not self.api_key:
            raise ValueError("STORYFORGE_API_KEY is not set")

    def _chat(self, prompt: str) -> str:
        req = urllib.request.Request(
            f"{self.base_url}/chat/completions",
            data=json.dumps({
                "model": self.model,
                "messages": [{"role": "user", "content": prompt}],
                "temperature": 0.9,
            }).encode(),
            headers={"Content-Type": "application/json",
                     "Authorization": f"Bearer {self.api_key}"},
        )
        with urllib.request.urlopen(req, timeout=180) as resp:
            data = json.loads(resp.read())
        return data["choices"][0]["message"]["content"]

    def generate(self, project: Project, chapter: Chapter,
                 steering: str = "", taboos: str = "") -> GeneratedChapter:
        text = self._chat(build_prompt(project, chapter, steering, taboos))
        choices_raw = self._chat(
            "Given this chapter ending, propose exactly 3 short, distinct "
            "directions the story could take next, one per line, no "
            f"numbering. Match the chapter's language.\n\n{text[-1500:]}"
        )
        choices = [line.strip("-• ").strip()
                   for line in choices_raw.splitlines() if line.strip()][:3]
        return GeneratedChapter(text=text, choices=choices)


def default_generator():
    """Real model if a key is configured, offline mock otherwise."""
    if os.environ.get("STORYFORGE_API_KEY"):
        return OpenAICompatibleGenerator()
    return MockGenerator()
