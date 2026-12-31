from dataclasses import dataclass

MODES = ('off', 'mention', 'all')


@dataclass(frozen=True)
class Policy:
    mode: str = 'off'
    groups: bool = False
    friends: bool = False
    voice: bool = False

    def __post_init__(self):
        if (self.mode not in MODES or type(self.groups) is not bool or
                type(self.friends) is not bool or type(self.voice) is not bool
                or (self.mode == 'off' and self.voice)):
            raise ValueError('invalid social options')

    def remembers(self, kind):
        return (kind == 'group' and self.groups) or (kind == 'friend' and self.friends)

    def replies(self, event):
        return (event.kind == 'group' and
                (self.mode == 'all' or (self.mode == 'mention' and event.mentioned)))
