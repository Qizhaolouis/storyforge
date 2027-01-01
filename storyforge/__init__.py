"""StoryForge: reader-first AI novel generation.

Give a rough direction. The AI writes the novel, keeps characters and
timeline coherent, and surprises you. You steer; you do not author.
"""

from .core import Chapter, Character, Project, TimelineEvent

__all__ = ["Chapter", "Character", "Project", "TimelineEvent"]
__version__ = "0.1.0"
