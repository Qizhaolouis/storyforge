"""CLI: storyforge serve | demo | export"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from . import __version__
from .core import Chapter, Character, Project, TimelineEvent
from .generator import MockGenerator
from .server import main as serve_main


def demo() -> int:
    project = Project(
        title="记忆棋局",
        premise="一个落魄棋手在地下棋局里赌上了自己的记忆，赢一局，忘一段过去",
        genre="都市悬疑", tone="冷峻、慢热、反转多", default_freedom=85,
        characters=[
            Character(name="林晚", role="主角",
                      description="前职业棋手，记忆有缺口",
                      traits=["冷静", "执拗"], goals="找回失去的记忆"),
            Character(name="沈先生", role="庄家",
                      description="地下棋局的主人，永远微笑",
                      traits=["温和", "危险"], goals="收集别人的记忆"),
        ],
        timeline=[
            TimelineEvent(title="林晚输掉了三年记忆", when="三年前",
                          order=1, locked=True),
            TimelineEvent(title="林晚收到第二张邀请函", when="今晚",
                          order=2),
        ],
    )
    generator = MockGenerator()
    for number in (1, 2):
        chapter = Chapter(number=number, freedom=85, status="drafted")
        result = generator.generate(project, chapter)
        chapter.text = result.text
        project.chapters.append(chapter)
        print(f"\n===== 第{number}章 =====\n")
        print(result.text)
        print("\n接下来你想看哪条线？")
        for i, choice in enumerate(result.choices, 1):
            print(f"  {i}. {choice}")
    return 0


def main(argv: list[str] | None = None) -> int:
    argv = list(sys.argv[1:] if argv is None else argv)
    if not argv or argv[0] in ("-h", "--help"):
        print("storyforge serve [--port 8765] [--file novel.json]\n"
              "storyforge demo\n"
              "storyforge export [--file novel.json]")
        return 0
    if argv[0] in ("-V", "--version"):
        print(f"storyforge {__version__}")
        return 0
    if argv[0] == "serve":
        return serve_main(argv[1:])
    if argv[0] == "demo":
        return demo()
    if argv[0] == "export":
        parser = argparse.ArgumentParser()
        parser.add_argument("--file", default="storyforge-project.json")
        args = parser.parse_args(argv[1:])
        print(Project.load(Path(args.file)).export_markdown())
        return 0
    print(f"unknown command: {argv[0]}", file=sys.stderr)
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
