import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from storyforge.consistency import check_chapter
from storyforge.core import Chapter, Character, Project, TimelineEvent
from storyforge.generator import MockGenerator, build_prompt, freedom_rules
from storyforge.server import App


def sample_project():
    return Project(
        title="记忆棋局", premise="棋手赌上记忆", genre="悬疑",
        characters=[
            Character(name="林晚", role="主角", description="棋手"),
            Character(name="沈先生", role="庄家", description="微笑"),
        ],
        timeline=[TimelineEvent(title="输掉记忆", when="三年前",
                                order=1, locked=True)],
    )


class FreedomTest(unittest.TestCase):
    def test_freedom_bands(self):
        self.assertIn("STRICT", freedom_rules(0))
        self.assertIn("BALANCED", freedom_rules(50))
        self.assertIn("READER", freedom_rules(90))

    def test_prompt_carries_bible_and_locked_facts(self):
        project = sample_project()
        prompt = build_prompt(project, Chapter(number=1, freedom=90),
                              steering="多一点感情线", taboos="不要超自然")
        self.assertIn("林晚", prompt)
        self.assertIn("[LOCKED]", prompt)
        self.assertIn("不要超自然", prompt)
        self.assertIn("READER MODE", prompt)


class GeneratorTest(unittest.TestCase):
    def test_mock_chapter_and_choices(self):
        project = sample_project()
        result = MockGenerator().generate(
            project, Chapter(number=1, freedom=85))
        self.assertIn("林晚", result.text)
        self.assertEqual(len(result.choices), 3)

    def test_high_freedom_adds_twist(self):
        project = sample_project()
        strict = MockGenerator().generate(
            project, Chapter(number=1, freedom=10)).text
        free = MockGenerator().generate(
            project, Chapter(number=1, freedom=95)).text
        self.assertNotIn("秘密", strict)
        self.assertIn("秘密", free)


class ConsistencyTest(unittest.TestCase):
    def test_dead_character_speaking_flagged(self):
        project = sample_project()
        project.characters[1].status = "dead"
        chapter = Chapter(number=5, freedom=50,
                          text="沈先生笑道：「好久不见。」")
        issues = check_chapter(project, chapter)
        self.assertTrue(any(i.severity == "error" for i in issues))

    def test_clean_chapter_passes(self):
        project = sample_project()
        chapter = Chapter(number=1, freedom=50, text="林晚推开门。")
        self.assertEqual(check_chapter(project, chapter), [])


class ModeTest(unittest.TestCase):
    def test_learn_mode_prompt_and_quiz(self):
        project = sample_project()
        project.mode = "learn"
        project.learning_subject = "唐朝历史"
        project.learning_goals = ["安史之乱"]
        prompt = build_prompt(project, Chapter(number=1, freedom=70))
        self.assertIn("LEARN MODE", prompt)
        self.assertIn("invent history", prompt)
        result = MockGenerator().generate(
            project, Chapter(number=1, freedom=70))
        self.assertIn("知识点", result.text)
        self.assertIn("小测验", result.text)

    def test_choose_mode_state_delta_applies(self):
        import tempfile
        with tempfile.TemporaryDirectory() as tmp:
            app = App(Path(tmp) / "game.json")
            out = app.generate({
                "title": "地牢", "premise": "你醒在地牢里",
                "mode": "choose", "freedom": 80,
                "steering": "推开铁门"})
            project = out["project"]
            self.assertIn("勇气", project["stats"])
            self.assertIn("旧钥匙", project["inventory"])
            self.assertTrue(any("风险" in c for c in out["choices"]))


    def test_roleplay_never_speaks_for_player(self):
        project = sample_project()
        project.mode = "roleplay"
        project.player_character = "林晚"
        prompt = build_prompt(project, Chapter(number=1, freedom=70))
        self.assertIn("NEVER write dialogue", prompt)
        result = MockGenerator().generate(
            project, Chapter(number=1, freedom=70),
            steering="我不会再赌了")
        self.assertIn("林晚：「我不会再赌了」", result.text)
        self.assertIn("轮到你了", result.text)

    def test_mystery_clue_ledger_and_bedtime(self):
        project = sample_project()
        project.mode = "mystery"
        result = MockGenerator().generate(
            project, Chapter(number=1, freedom=70))
        self.assertTrue(result.state_delta["clues_add"])
        project.mode = "bedtime"
        result = MockGenerator().generate(
            project, Chapter(number=1, freedom=70))
        self.assertIn("晚安", result.text)


    def test_novel_language_independent_of_premise(self):
        project = sample_project()
        project.language = "es"
        prompt = build_prompt(project, Chapter(number=1, freedom=70))
        self.assertIn("in Spanish", prompt)
        result = MockGenerator().generate(
            project, Chapter(number=1, freedom=70))
        self.assertIn("capítulo", result.text)
        project.language = "ja"
        result = MockGenerator().generate(
            project, Chapter(number=1, freedom=70))
        self.assertIn("扉", result.text)


    def test_repetition_guard_bans_overused_phrases(self):
        from storyforge.repetition import avoid_list, repeated_phrases
        text = "他的心跳得很快。" * 5 + "她的心跳得很快。" * 3
        phrases = dict(repeated_phrases(text))
        self.assertTrue(any("心跳" in p for p in phrases))
        project = sample_project()
        project.chapters.append(Chapter(number=1, text=text))
        banned = avoid_list(project, upto_chapter=2)
        self.assertTrue(banned)
        prompt = build_prompt(project, Chapter(number=2, freedom=70))
        self.assertIn(banned[0], prompt)


    def test_surprise_engine_hidden_arc(self):
        from storyforge.twists import generate_secret_arc, surprise_directive
        arc = generate_secret_arc("记忆棋局", "棋手赌上记忆", "zh")
        self.assertEqual(len(arc.twists), 3)
        early = surprise_directive(arc, chapter=1)
        self.assertIn("Foreshadow", early)
        reveal = surprise_directive(arc, chapter=3)
        self.assertIn("REVEAL NOW", reveal)
        # Secrets never leak into the public project payload.
        import tempfile
        with tempfile.TemporaryDirectory() as tmp:
            app = App(Path(tmp) / "novel.json")
            out = app.generate({"title": "记忆棋局",
                                "premise": "棋手赌上记忆", "freedom": 85})
            self.assertNotIn("secret_twists", out["project"])
            self.assertTrue(app.project.secret_twists)


    def test_intensity_dial_and_age_gate(self):
        from storyforge.generator import intensity_rules
        project = sample_project()
        project.intensity = 80
        self.assertIn("Adult romance", intensity_rules(project))
        self.assertIn("adult (18+)", intensity_rules(project))
        import tempfile
        with tempfile.TemporaryDirectory() as tmp:
            app = App(Path(tmp) / "novel.json")
            app.generate({"premise": "都市重逢", "intensity": 90})
            self.assertEqual(app.project.intensity, 60)  # capped, no 18+
            app.generate({"intensity": 90, "adult_confirmed": True})
            self.assertEqual(app.project.intensity, 90)


class AppTest(unittest.TestCase):
    def test_generate_flow_persists(self):
        import tempfile
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "novel.json"
            app = App(path)
            out = app.generate({
                "title": "记忆棋局", "premise": "棋手赌上记忆",
                "freedom": 85, "steering": ""})
            self.assertEqual(len(out["choices"]), 3)
            self.assertEqual(len(out["project"]["chapters"]), 1)
            reloaded = Project.load(path)
            self.assertEqual(reloaded.title, "记忆棋局")
            self.assertIn("第1章", reloaded.export_markdown())


if __name__ == "__main__":
    unittest.main()
