"""Repetition guard: the #1 tell of AI prose is repeated wording.

Models fall into their own grooves: the same phrases, sentence shapes,
and sensory details recur chapter after chapter because earlier text in
context raises their probability. Countermeasures implemented here:

1. Measure: extract repeated phrases (Chinese 4-grams, English
   trigrams) from previous chapters.
2. Ban: inject the worst offenders into the next chapter's prompt as an
   explicit avoid-list.
3. Report: flag repetition inside a finished chapter so an editor pass
   (human or model) knows exactly what to rewrite.
"""

from __future__ import annotations

import re
from collections import Counter

from .core import Project

_STOP_ZH = {"的时候", "没有说话", "看着对方", "点了点头"}
_STOP_EN = {"of the", "in the", "to the", "and the"}


def repeated_phrases(text: str, min_count: int = 3,
                     limit: int = 20) -> list[tuple[str, int]]:
    """Most repeated phrases in a text, worst first."""
    counts: Counter[str] = Counter()
    # Chinese: sliding 4-grams over CJK runs.
    for run in re.findall(r"[\u4e00-\u9fff]{4,}", text):
        for i in range(len(run) - 3):
            gram = run[i:i + 4]
            if gram not in _STOP_ZH:
                counts[gram] += 1
    # English: word trigrams.
    words = re.findall(r"[a-z']+", text.lower())
    for i in range(len(words) - 2):
        gram = " ".join(words[i:i + 3])
        if gram not in _STOP_EN:
            counts[gram] += 1
    ranked = [(p, c) for p, c in counts.most_common() if c >= min_count]
    return ranked[:limit]


def avoid_list(project: Project, upto_chapter: int,
               limit: int = 15) -> list[str]:
    """Phrases overused in earlier chapters; ban them in the next one."""
    corpus = "\n".join(
        ch.text for ch in project.chapters
        if ch.number < upto_chapter and ch.text)
    if not corpus:
        return []
    return [phrase for phrase, _ in repeated_phrases(corpus, limit=limit)]


def repetition_report(text: str) -> dict:
    phrases = repeated_phrases(text)
    total = max(len(text), 1)
    repeated_chars = sum(len(p) * c for p, c in phrases)
    return {
        "phrases": phrases,
        "score": round(repeated_chars / total, 4),  # share of text repeated
    }
