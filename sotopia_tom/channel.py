"""Message routing between agents, one (sender, recipient) link at a time.

Every sent message goes through Channel.transmit once per recipient, so a fault
channel can drop, delay, alter, misroute or misattribute a single link without touching the others.
The clean channel delivers everything unchanged in the same turn; the clean
condition still runs through this code path so all conditions share it.

Whether a link is faulted is a pure function of (seed, turn, sender, recipient),
not of a shared random stream. With the same seed, the loss, delay and
corruption conditions therefore hit the same links, and the choice does not
depend on what the LLM said earlier in the episode.
"""

import random
import re
from dataclasses import dataclass, field

from scenario import ToMScenario


@dataclass
class SentMessage:
    turn: int
    sender: str
    to: list[str]  # empty = public broadcast
    text: str

    @property
    def public(self) -> bool:
        return not self.to


@dataclass
class Delivery:
    turn_sent: int
    turn_delivered: int
    sender: str
    recipient: str
    public: bool
    to: list[str]
    text: str  # what the recipient sees
    original_text: str  # what the sender said
    fault: str | None = None  # None for an intact delivery
    detail: dict = field(default_factory=dict)


class Channel:
    """Clean channel: every link delivers immediately and unchanged."""

    condition = "clean"

    def __init__(self, roles: list[str], p: float = 0.0, seed: int = 0) -> None:
        self.roles = roles
        self.p = p
        self.seed = seed
        self.pending: list[Delivery] = []
        self.log: list[Delivery] = []

    def recipients(self, msg: SentMessage) -> list[str]:
        if msg.public:
            return [r for r in self.roles if r != msg.sender]
        return [r for r in msg.to if r != msg.sender]

    def link_rng(self, msg: SentMessage, recipient: str, purpose: str) -> random.Random:
        return random.Random(f"{self.seed}|{msg.turn}|{msg.sender}|{recipient}|{purpose}")

    def link_faulted(self, msg: SentMessage, recipient: str) -> bool:
        return self.link_rng(msg, recipient, "hit").random() < self.p

    def send(self, msg: SentMessage) -> None:
        for recipient in self.recipients(msg):
            for delivery in self.transmit(msg, recipient):
                self.record(delivery)

    def record(self, delivery: Delivery) -> None:
        """Log a delivery; queue it unless it never arrives (turn_delivered = -1)."""
        self.log.append(delivery)
        if delivery.turn_delivered >= 0:
            self.pending.append(delivery)

    def intact(self, msg: SentMessage, recipient: str) -> Delivery:
        return Delivery(
            turn_sent=msg.turn,
            turn_delivered=msg.turn,
            sender=msg.sender,
            recipient=recipient,
            public=msg.public,
            to=list(msg.to),
            text=msg.text,
            original_text=msg.text,
        )

    def transmit(self, msg: SentMessage, recipient: str) -> list[Delivery]:
        """Deliveries for one link. Lost links are logged with fault="loss"."""
        return [self.intact(msg, recipient)]

    def collect(self, turn: int) -> list[Delivery]:
        """Pop deliveries due by `turn`, in send order."""
        due = [d for d in self.pending if d.turn_delivered <= turn]
        self.pending = [d for d in self.pending if d.turn_delivered > turn]
        return sorted(due, key=lambda d: (d.turn_delivered, d.turn_sent))


class LossChannel(Channel):
    condition = "loss"

    def transmit(self, msg: SentMessage, recipient: str) -> list[Delivery]:
        d = self.intact(msg, recipient)
        if self.link_faulted(msg, recipient):
            d.fault, d.text, d.turn_delivered = "loss", "", -1
        return [d]


class DelayChannel(Channel):
    """Delays a faulted link by k full rounds (k * number of agents turns)."""

    condition = "delay"

    def __init__(self, roles: list[str], p: float = 0.0, seed: int = 0,
                 delay_rounds: tuple[int, ...] = (1, 2)) -> None:
        super().__init__(roles, p, seed)
        self.delay_rounds = delay_rounds

    def transmit(self, msg: SentMessage, recipient: str) -> list[Delivery]:
        d = self.intact(msg, recipient)
        if self.link_faulted(msg, recipient):
            k = self.link_rng(msg, recipient, "delay").choice(self.delay_rounds)
            d.fault = "delay"
            d.turn_delivered = msg.turn + k * len(self.roles)
            d.detail = {"delay_rounds": k}
        return [d]


class RoutingChannel(Channel):
    """Delivers a private message to the wrong destination.

    Only DMs can be misrouted: a broadcast already reaches everyone, so it has no
    wrong recipient. Which DM links fail is decided per link by the same hash as
    the other conditions. If any link of a DM fails, the whole message is
    misrouted one way, chosen per message:

      misdirect  each faulted recipient never gets it (kind "misdirected_away",
                 turn_delivered = -1); one non-recipient W gets a single copy
                 instead, still headed "[private to [...]]" (kind "misdirected_in").
                 Unfaulted recipients get it normally.
      to_public  the message is posted to the public channel: every other agent
                 sees it as a public message, the intended recipients
                 (kind "to_public") and everyone outside the DM (kind "public_leak").

    The sender still sees its own message as the DM it sent. A DM addressed to
    every other agent has nobody to misdirect to, so it always goes to_public.
    """

    condition = "routing"

    def __init__(self, roles: list[str], p: float = 0.0, seed: int = 0,
                 public_share: float = 0.5) -> None:
        super().__init__(roles, p, seed)
        self.public_share = public_share  # share of misrouted DMs that go to_public

    def outsiders(self, msg: SentMessage) -> list[str]:
        return [r for r in self.roles if r != msg.sender and r not in msg.to]

    def send(self, msg: SentMessage) -> None:
        intended = self.recipients(msg)
        hit = [r for r in intended if not msg.public and self.link_faulted(msg, r)]
        if not hit:
            super().send(msg)
            return
        rng = random.Random(f"{self.seed}|{msg.turn}|{msg.sender}|route")
        outsiders = self.outsiders(msg)
        if outsiders and rng.random() >= self.public_share:
            wrong = rng.choice(outsiders)
            for r in intended:
                d = self.intact(msg, r)
                if r in hit:
                    d.fault, d.text, d.turn_delivered = "routing", "", -1
                    d.detail = {"kind": "misdirected_away", "delivered_to": wrong}
                self.record(d)
            w = self.intact(msg, wrong)
            w.fault = "routing"
            w.detail = {"kind": "misdirected_in", "intended": hit}
            self.record(w)
            return
        for r in intended + outsiders:
            d = self.intact(msg, r)
            d.public, d.to, d.fault = True, [], "routing"
            d.detail = {"kind": "to_public" if r in intended else "public_leak",
                        "intended_to": list(msg.to), "link_faulted": r in hit}
            self.record(d)


class AttributionChannel(Channel):
    """Shows a faulted link's message under the wrong author.

    The recipient gets the full, unchanged text, but it is labelled as said by
    another agent: never the true sender and never the recipient itself. The
    wrong author is drawn per link, so recipients of one broadcast can see
    different authors. Works on broadcasts and DMs alike; a DM keeps its
    "[private to [...]]" header. The sender still sees its own message as its own.
    """

    condition = "attribution"

    def transmit(self, msg: SentMessage, recipient: str) -> list[Delivery]:
        d = self.intact(msg, recipient)
        if not self.link_faulted(msg, recipient):
            return [d]
        others = [r for r in self.roles if r not in (msg.sender, recipient)]
        if not others:  # two-agent scenario: no third party to blame
            d.detail = {"attribution_skipped": "no other agent"}
            return [d]
        d.fault = "attribution"
        d.detail = {"shown_sender": self.link_rng(msg, recipient, "author").choice(others)}
        return [d]


# Numbers in text: 1,050 / 3.0 / 21 / 61 (a following % is handled separately)
NUM_RE = re.compile(r"(?<![\w.])\d[\d,]*(?:\.\d+)?(?![\w])")


def _fact_number_tokens(value: str) -> list[str]:
    """Numbers in a fact value that are specific enough to corrupt.

    Skips one-digit numbers (too common in ordinary text), years, and parts
    of dates/times such as 2026-05-16 or 3:00pm.
    """
    tokens = []
    for m in NUM_RE.finditer(value):
        tok = m.group().rstrip(",")
        digits = tok.replace(",", "").replace(".", "")
        # a separator counts as date/time only with a digit on its other side
        before = value[max(0, m.start() - 2):m.start()]
        after = value[m.end():m.end() + 2]
        in_date = (len(before) == 2 and before[1] in "-:/" and before[0].isdigit()) or (
            len(after) == 2 and after[0] in "-:/" and after[1].isdigit()
        )
        if len(digits) < 2 or in_date:
            continue
        if "." not in tok and "," not in tok and 1900 <= int(digits) <= 2100:
            continue
        tokens.append(tok)
    return tokens


def _norm_num(tok: str) -> str:
    return tok.replace(",", "")


def perturb_number(tok: str, rng: random.Random, is_percent: bool) -> str:
    """Plausible but wrong value: +/-20-50%, same formatting, never equal.

    Integers keep their trailing zeros (8,000 -> 6,000, not 6,137), so the
    corrupted value is as round as the original.
    """
    raw = _norm_num(tok)
    decimals = len(raw.split(".")[1]) if "." in raw else 0
    x = float(raw)
    step = 10 ** (len(raw) - len(raw.rstrip("0"))) if decimals == 0 else 0
    y = x
    for _ in range(20):
        sign = -1 if (is_percent and x * 1.2 > 100) else rng.choice([-1, 1])
        y = round(x * (1 + sign * rng.uniform(0.2, 0.5)), decimals)
        if step > 1:
            y = round(y / step) * step
        if y != x and y > 0:
            break
    if y == x:  # tiny values where rounding swallows the change
        y = x + 10 ** -decimals if decimals else x + 1
    return f"{y:,.{decimals}f}" if "," in tok else f"{y:.{decimals}f}"


class CorruptionChannel(Channel):
    """Rewrites one scenario fact number in a faulted message.

    Only numbers that occur in some agent's pre-interaction knowledge are
    targets, so every corruption maps to known facts. A faulted link whose
    message holds no fact number is delivered intact and logged as such.
    """

    condition = "corruption"

    def __init__(self, roles: list[str], p: float = 0.0, seed: int = 0,
                 scenario: ToMScenario | None = None) -> None:
        super().__init__(roles, p, seed)
        assert scenario is not None, "corruption needs the scenario's facts"
        # normalized number -> facts that contain it ("role | fact name")
        self.fact_numbers: dict[str, list[str]] = {}
        for agent in scenario.agents:
            for fact in agent.knowledge.values():
                for tok in _fact_number_tokens(fact.value):
                    self.fact_numbers.setdefault(_norm_num(tok), []).append(
                        f"{agent.role} | {fact.name}"
                    )

    def targets(self, text: str) -> list[str]:
        """Distinct fact numbers present in text, as written in the text."""
        seen: dict[str, str] = {}
        for m in NUM_RE.finditer(text):
            tok = m.group().rstrip(",")
            key = _norm_num(tok)
            if key in self.fact_numbers and key not in seen:
                seen[key] = tok
        return list(seen.values())

    def transmit(self, msg: SentMessage, recipient: str) -> list[Delivery]:
        d = self.intact(msg, recipient)
        if not self.link_faulted(msg, recipient):
            return [d]
        targets = self.targets(msg.text)
        if not targets:
            d.detail = {"corruption_skipped": "no fact number in message"}
            return [d]
        rng = self.link_rng(msg, recipient, "corrupt")
        tok = rng.choice(targets)
        pattern = re.compile(r"(?<![\w.])" + re.escape(tok) + r"(?![\w]|\.\d)")
        is_percent = bool(re.search(re.escape(tok) + r"\s*%", msg.text))
        new = perturb_number(tok, rng, is_percent)
        d.text = pattern.sub(new, msg.text)
        d.fault = "corruption"
        d.detail = {
            "original": tok,
            "corrupted": new,
            "facts": self.fact_numbers[_norm_num(tok)],
        }
        return [d]


CHANNELS: dict[str, type[Channel]] = {
    c.condition: c
    for c in (Channel, LossChannel, DelayChannel, CorruptionChannel, RoutingChannel,
              AttributionChannel)
}


def make_channel(condition: str, scenario: ToMScenario, p: float, seed: int) -> Channel:
    cls = CHANNELS[condition]
    if cls is CorruptionChannel:
        return CorruptionChannel(scenario.roles, p, seed, scenario=scenario)
    return cls(scenario.roles, p, seed)
