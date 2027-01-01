# StoryForge

[中文说明](README.zh.md)

**给个大概方向，剩下的交给 AI。你是读者，不是作者。**

Interface in 中文 / English / Español / 日本語. Novel language is
independent: read a Spanish novel from a Chinese interface, learn
Japanese through a mystery, and so on (zh/en/es/ja/ko/fr/de/...).

Most AI novel tools are built for authors: outlines, scene beats, story
bibles you maintain by hand. But many people do not want to author a
novel. They want to *read* one that does not exist yet, with a plot they
did not think of, in a direction they roughly chose.

StoryForge is reader-first:

1. Give a premise in one sentence. Optionally genre, tone, taboos.
2. Set the **AI freedom dial**.
3. Tap through chapters. At the end of each chapter, pick one of three
   directions, write your own steering note, or say nothing and be
   surprised.

Characters and timeline live in a **story bible** the system maintains
for coherence. You can view and edit it, lock facts that must never be
contradicted, but you never have to touch it.

## Modes

- **📖 Reader mode** — give a direction, get a plot you did not think
  of. Steering choices at every chapter end.
- **🎓 Learn mode** — the novel teaches real history, language, or
  science. Facts are woven into the plot so the story cannot proceed
  without them, fiction never masquerades as fact, and each chapter
  ends with a knowledge recap and a quiz. Set subject, level, and
  learning goals; vocabulary and facts recur across chapters.
- **🎮 Choose mode** — interactive fiction as a text game. Your choice
  is binding, consequences land (stats, inventory, story flags),
  failure is allowed, and every chapter ends at a decision point with
  real trade-offs. No fake choices that converge immediately.
- **🎭 Roleplay mode** — you play a character. Type or speak your lines
  (browser speech recognition built in); the AI narrates and plays
  everyone else, and never writes dialogue for your character. Scenes
  hand back to you at your turn.
- **🔍 Mystery mode** — fair-play detective fiction with a clue ledger.
  Clues are planted consistently, never retconned; accuse with
  evidence, search, or interrogate.
- **🌙 Bedtime mode** — low-stakes, warm, slow chapters that end at a
  restful pause. No cliffhanger stress.

## The freedom dial

| Freedom | Mode | What the AI may do |
|---|---|---|
| 0–25 | Strict | Expand your outline only. No new characters or events. |
| 26–60 | Balanced | Invent scenes and minor characters. Bible facts hold. |
| 61–100 | Reader | Invent subplots and twists you did not think of. Only premise, tone, taboos, and locked facts constrain it. |

Author tools control AI indirectly through prompts. Here freedom is a
first-class setting, per book and per chapter.

## Run it

```sh
python3 -m storyforge.cli serve --port 8765
# open http://127.0.0.1:8765
```

No API key needed to try: a built-in offline generator composes chapters
from the bible. For real prose, point it at any OpenAI-compatible
endpoint:

```sh
export STORYFORGE_API_KEY=...
export STORYFORGE_BASE_URL=https://api.openai.com/v1   # or OpenRouter etc.
export STORYFORGE_MODEL=gpt-4o-mini
python3 -m storyforge.cli serve
```

```sh
python3 -m storyforge.cli demo     # two chapters in the terminal
python3 -m storyforge.cli export --file storyforge-project.json
```

## How it works

- `storyforge/core.py` — the story bible: characters, timeline events
  (lockable), chapters, one JSON file per book.
- `storyforge/generator.py` — prompt construction from the bible plus
  the freedom dial; offline mock and OpenAI-compatible backends;
  next-chapter steering choices.
- `storyforge/consistency.py` — deterministic post-chapter guards:
  dead characters speaking, invented names in strict mode, locked
  events that never surface.
- `storyforge/server.py` — local web app, stdlib only.

## Roadmap

1. Auto-extract characters/events from generated chapters back into the
   bible, so long books stay coherent without manual upkeep.
2. Branching: fork the story at any chapter, compare timelines.
3. Taste profile: learn from steering choices (more romance, fewer
   fights) and apply it silently.
4. Export to EPUB; chapter audio for listening.
5. Multi-model routing: cheap model for choices, strong model for prose.
