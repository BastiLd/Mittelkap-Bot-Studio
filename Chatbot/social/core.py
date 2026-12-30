"""Plain data passed between the platforms, the rules and the worker. No network, no database."""
from __future__ import annotations

from dataclasses import dataclass, field


@dataclass(slots=True)
class ChatMessage:
    platform: str                 # twitch | youtube
    message_id: str
    user_id: str
    name: str                     # display name without @
    text: str
    level: str = "alle"           # one of schema.LEVELS, as reported by the platform
    login: str = ""               # lower-case account name; used for @mentions on Twitch
    own_bot: bool = False         # written by one of our connected bot accounts
    emotes: int = 0               # platform emotes in the text (emoji are counted separately)
    created: float = 0.0


@dataclass(slots=True)
class Action:
    """One thing the worker (or the test chat) should do, in the given order.

    kind        fields used
    say         persona, text, reply_to (message id or "")
    pause       user_id, user_name, seconds, reason, persona   -> platform timeout
    unpause     user_id, user_name, persona
    delete      message_id, user_id, user_name, reason
    ban         user_id, user_name, reason, persona
    unban       user_id, user_name, persona
    shoutout    user_name                                       -> platform shoutout where available
    log         text, log_kind
    """
    kind: str
    platform: str
    persona: str = "jarvis"
    text: str = ""
    user_id: str = ""
    user_name: str = ""
    seconds: int = 0
    reason: str = ""
    message_id: str = ""
    reply_to: str = ""
    log_kind: str = ""
    actor: str = ""               # who caused it: a name, "Automatik" or a website account
    pause_id: int = 0             # row in social_pauses, set for pause/unpause
    # Sent only if the action before it really worked, e.g. "X hat jetzt Pause".
    needs_success: bool = False
    # Ordered with a button of the website. That also works while Jarvis and Ultron are switched off.
    website: bool = False


@dataclass(slots=True)
class StreamInfo:
    live: bool = False
    title: str = ""
    game: str = ""
    viewers: int = 0
    started: float = 0.0
    channel: str = ""


@dataclass(slots=True)
class Heard:
    """Result of understanding a spoken-style request such as "Ultron, gib Max 5 Minuten Pause"."""
    intent: str                   # see language.INTENTS
    persona: str                  # who was addressed
    target: str = ""              # user name without @
    seconds: int = 0
    reason: str = ""
    text: str = ""                # prize, message to repeat, title ...
    link: str = ""                # link name
    keyword: str = ""
    winners: int = 1
    score: float = 0.0
    extra: dict = field(default_factory=dict)
