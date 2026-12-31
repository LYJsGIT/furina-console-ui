"""Only the switches are active in offline mode."""
from dataclasses import dataclass

from qq_candidate._onebot import offline


@dataclass(frozen=True)
class Choices:
    personal: bool = False
    group: bool = False


ITEMS = {}
Library = Reactions = checked_png = choose = offline
