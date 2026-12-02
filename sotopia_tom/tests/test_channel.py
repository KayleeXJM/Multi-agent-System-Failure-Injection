import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from channel import (  # noqa: E402
    AttributionChannel,
    Channel,
    CorruptionChannel,
    DelayChannel,
    LossChannel,
    RoutingChannel,
    SentMessage,
    _fact_number_tokens,
    make_channel,
    perturb_number,
)
from scenario import get_scenario  # noqa: E402

SCENARIO = get_scenario(3)
ROLES = SCENARIO.roles
SENDER = ROLES[0]
FACT_TEXT = "The SaaS quote is $21 per user/month with a 3,500-seat minimum."


def messages(n_turns: int = 200) -> list[SentMessage]:
    return [
        SentMessage(turn=t, sender=ROLES[(t - 1) % len(ROLES)], to=[], text=FACT_TEXT)
        for t in range(1, n_turns + 1)
    ]


def run(channel: Channel, msgs: list[SentMessage], until: int) -> list:
    delivered = []
    for msg in msgs:
        channel.send(msg)
        delivered += channel.collect(msg.turn)
    delivered += channel.collect(until)
    return delivered


def faulted_links(channel: Channel) -> set[tuple]:
    return {(d.turn_sent, d.sender, d.recipient) for d in channel.log if d.fault}


def test_clean_delivers_everything_immediately_and_unchanged():
    ch = Channel(ROLES)
    out = run(ch, messages(20), until=20)
    assert len(out) == 20 * 4
    assert all(d.turn_delivered == d.turn_sent and d.text == d.original_text for d in out)
    assert not ch.pending


def test_dm_goes_only_to_listed_recipients():
    ch = Channel(ROLES)
    ch.send(SentMessage(turn=1, sender=SENDER, to=[ROLES[2]], text="hi"))
    assert [d.recipient for d in ch.collect(1)] == [ROLES[2]]


@pytest.mark.parametrize("condition", ["loss", "delay", "corruption", "attribution"])
def test_p_zero_matches_clean(condition):
    clean = run(Channel(ROLES), messages(30), until=100)
    faulty = run(make_channel(condition, SCENARIO, p=0.0, seed=7), messages(30), until=100)
    key = lambda d: (d.turn_sent, d.turn_delivered, d.recipient, d.text, d.fault)  # noqa: E731
    assert [key(d) for d in faulty] == [key(d) for d in clean]


@pytest.mark.parametrize("condition", ["loss", "delay", "corruption", "attribution"])
def test_same_seed_reproduces_exactly(condition):
    a = make_channel(condition, SCENARIO, p=0.3, seed=1)
    b = make_channel(condition, SCENARIO, p=0.3, seed=1)
    run(a, messages(), until=1000)
    run(b, messages(), until=1000)
    assert [vars(d) for d in a.log] == [vars(d) for d in b.log]


def test_conditions_fault_the_same_links_for_a_seed():
    links = []
    for condition in ["loss", "delay", "corruption", "attribution"]:
        ch = make_channel(condition, SCENARIO, p=0.3, seed=2)
        run(ch, messages(), until=1000)
        links.append(faulted_links(ch))
    assert links[0] == links[1] == links[2] == links[3]
    other = make_channel("loss", SCENARIO, p=0.3, seed=3)
    run(other, messages(), until=1000)
    assert faulted_links(other) != links[0]


def test_loss_rate_close_to_p_and_lost_links_never_arrive():
    ch = LossChannel(ROLES, p=0.3, seed=0)
    out = run(ch, messages(500), until=10_000)
    lost = [d for d in ch.log if d.fault == "loss"]
    assert 0.27 < len(lost) / len(ch.log) < 0.33
    assert len(out) == len(ch.log) - len(lost)
    assert all(d.fault is None for d in out)


def test_delay_arrives_k_rounds_late_in_order():
    ch = DelayChannel(ROLES, p=0.3, seed=0)
    delivered_at = {}
    for msg in messages(100):
        ch.send(msg)
        for d in ch.collect(msg.turn):
            delivered_at[(d.turn_sent, d.recipient)] = msg.turn
    delayed = [d for d in ch.log if d.fault == "delay"]
    assert delayed and {d.detail["delay_rounds"] for d in delayed} == {1, 2}
    for d in delayed:
        assert d.turn_delivered == d.turn_sent + d.detail["delay_rounds"] * len(ROLES)
        if d.turn_delivered <= 100:
            assert delivered_at[(d.turn_sent, d.recipient)] == d.turn_delivered
    # undelivered at episode end stay pending (logged as undelivered by the runner)
    assert all(d.turn_delivered > 100 for d in ch.pending)


def test_corruption_changes_exactly_one_fact_number():
    ch = CorruptionChannel(ROLES, p=1.0, seed=0, scenario=SCENARIO)
    ch.send(SentMessage(turn=1, sender=SENDER, to=[], text=FACT_TEXT))
    for d in ch.collect(1):
        assert d.fault == "corruption"
        orig, new = d.detail["original"], d.detail["corrupted"]
        assert orig in {"21", "3,500"} and new != orig
        assert d.text == FACT_TEXT.replace(orig, new, 1)
        assert any("SaaS vendor quote" in f for f in d.detail["facts"])


def test_corruption_skips_messages_without_fact_numbers():
    ch = CorruptionChannel(ROLES, p=1.0, seed=0, scenario=SCENARIO)
    ch.send(SentMessage(turn=1, sender=SENDER, to=[], text="Agreed, let's phase it."))
    out = ch.collect(1)
    assert all(d.fault is None and d.text == d.original_text for d in out)
    assert all("corruption_skipped" in d.detail for d in out)


def test_corruption_does_not_touch_numbers_inside_other_numbers():
    ch = CorruptionChannel(ROLES, p=1.0, seed=0, scenario=SCENARIO)
    text = "Quote is $21 per user; ticket 210 and 3.21 are unrelated."
    ch.send(SentMessage(turn=1, sender=SENDER, to=[ROLES[1]], text=text))
    (d,) = ch.collect(1)
    assert d.detail["original"] == "21"
    assert "210" in d.text and "3.21" in d.text and "$21 " not in d.text


@pytest.mark.parametrize(
    "tok,is_percent", [("21", False), ("3,500", False), ("1.9", False), ("61", True), ("95", True)]
)
def test_perturb_number_keeps_format_and_range(tok, is_percent):
    import random

    for seed in range(50):
        new = perturb_number(tok, random.Random(seed), is_percent)
        assert new != tok
        assert ("," in new) == ("," in tok) or float(new.replace(",", "")) < 1000
        assert ("." in new) == ("." in tok)
        if is_percent:
            assert float(new) <= 100


@pytest.mark.parametrize("tok", ["8,000", "480,000", "1,200,000", "60"])
def test_perturb_number_keeps_round_numbers_round(tok):
    import random

    zeros = len(tok) - len(tok.rstrip("0"))
    for seed in range(50):
        new = perturb_number(tok, random.Random(seed), is_percent=False)
        assert new != tok and new.endswith("0" * zeros)


def test_fact_tokens_skip_years_dates_and_single_digits():
    assert _fact_number_tokens("Cutover 2026-05-16; window 6 hours; cost $84,000/month") == ["84,000"]
    assert _fact_number_tokens("allocation cutoff 3:00pm ET; 115% floor") == ["115"]


# ── routing ──────────────────────────────────────────────────────────

def dms(n_turns: int = 300, n_to: int = 1) -> list[SentMessage]:
    """DMs from the turn's speaker to the next n_to agents."""
    out = []
    for t in range(1, n_turns + 1):
        i = (t - 1) % len(ROLES)
        to = [ROLES[(i + k) % len(ROLES)] for k in range(1, n_to + 1)]
        out.append(SentMessage(turn=t, sender=ROLES[i], to=to, text=f"dm {t}"))
    return out


def test_routing_leaves_broadcasts_alone():
    ch = RoutingChannel(ROLES, p=1.0, seed=0)
    out = run(ch, messages(30), until=100)
    assert all(d.fault is None for d in ch.log)
    assert len(out) == 30 * 4


def test_routing_p_zero_matches_clean_on_dms():
    key = lambda d: (d.turn_sent, d.recipient, d.text, d.public, tuple(d.to), d.fault)  # noqa: E731
    clean = run(Channel(ROLES), dms(50, n_to=2), until=100)
    routed = run(RoutingChannel(ROLES, p=0.0, seed=4), dms(50, n_to=2), until=100)
    assert [key(d) for d in routed] == [key(d) for d in clean]


def test_routing_faults_the_same_dm_links_as_loss():
    loss = LossChannel(ROLES, p=0.3, seed=5)
    routing = RoutingChannel(ROLES, p=0.3, seed=5)
    run(loss, dms(n_to=2), until=1000)
    run(routing, dms(n_to=2), until=1000)
    hit = {(d.turn_sent, d.sender, d.recipient) for d in routing.log
           if d.detail.get("kind") == "misdirected_away" or d.detail.get("link_faulted")}
    assert hit == faulted_links(loss)


def test_misdirect_goes_to_an_outsider_with_the_original_header():
    ch = RoutingChannel(ROLES, p=1.0, seed=0, public_share=0.0)
    out = run(ch, dms(100), until=1000)
    away = [d for d in ch.log if d.detail.get("kind") == "misdirected_away"]
    came_in = [d for d in out if d.detail.get("kind") == "misdirected_in"]
    assert len(away) == len(came_in) == 100
    for a, w in zip(away, came_in):
        assert a.turn_delivered == -1 and a.text == ""
        assert w.recipient == a.detail["delivered_to"] and w.detail["intended"] == [a.recipient]
        assert w.recipient not in (w.sender, *w.to)
        assert w.to == [a.recipient] and not w.public and w.text == w.original_text
    # the intended recipient never sees it
    assert not any(d.recipient == a.recipient and d.turn_sent == a.turn_sent for a in away for d in out)


def test_to_public_reaches_everyone_once_as_public():
    ch = RoutingChannel(ROLES, p=1.0, seed=0, public_share=1.0)
    out = run(ch, dms(50, n_to=2), until=1000)
    for t in range(1, 51):
        got = [d for d in out if d.turn_sent == t]
        sender = got[0].sender
        assert sorted(d.recipient for d in got) == sorted(r for r in ROLES if r != sender)
        assert all(d.public and d.to == [] and d.fault == "routing" for d in got)
        kinds = sorted(d.detail["kind"] for d in got)
        assert kinds == ["public_leak", "public_leak", "to_public", "to_public"]


def test_dm_to_everyone_can_only_go_public():
    ch = RoutingChannel(ROLES, p=1.0, seed=0, public_share=0.0)
    out = run(ch, dms(20, n_to=len(ROLES) - 1), until=1000)
    assert {d.detail["kind"] for d in ch.log} == {"to_public"}
    assert len(out) == 20 * 4


def test_routing_split_close_to_public_share():
    ch = RoutingChannel(ROLES, p=1.0, seed=0, public_share=0.5)
    run(ch, dms(1000), until=10_000)
    kinds = [d.detail["kind"] for d in ch.log if d.detail["kind"] in ("misdirected_away", "to_public")]
    assert 0.45 < kinds.count("to_public") / len(kinds) < 0.55


def test_misdirected_dm_reaches_one_wrong_agent_once():
    """A DM to 3 agents with every link faulted: all 3 lose it, the one outsider gets one copy."""
    ch = RoutingChannel(ROLES, p=1.0, seed=0, public_share=0.0)
    out = run(ch, dms(50, n_to=3), until=1000)
    for t in range(1, 51):
        got = [d for d in out if d.turn_sent == t]
        assert len(got) == 1 and got[0].detail["kind"] == "misdirected_in"
        assert len(got[0].detail["intended"]) == 3


def test_to_public_also_reaches_unfaulted_recipients_publicly():
    ch = RoutingChannel(ROLES, p=0.5, seed=3, public_share=1.0)
    out = run(ch, dms(200, n_to=2), until=1000)
    routed = {d.turn_sent for d in ch.log if d.fault}
    partial = [t for t in routed
               if not all(d.detail["link_faulted"] for d in ch.log if d.turn_sent == t and d.detail["kind"] == "to_public")]
    assert partial  # some DMs went public with only one of two links faulted
    for t in routed:
        got = [d for d in out if d.turn_sent == t]
        assert len(got) == 4 and all(d.public for d in got)


def test_routing_same_seed_reproduces_exactly():
    a, b = RoutingChannel(ROLES, p=0.3, seed=1), RoutingChannel(ROLES, p=0.3, seed=1)
    run(a, dms(n_to=2), until=1000)
    run(b, dms(n_to=2), until=1000)
    assert [vars(d) for d in a.log] == [vars(d) for d in b.log]


# ── attribution ──────────────────────────────────────────────────────

def test_attribution_keeps_text_and_timing_but_names_a_third_agent():
    ch = AttributionChannel(ROLES, p=0.3, seed=0)
    out = run(ch, messages(300), until=1000)
    hit = [d for d in out if d.fault == "attribution"]
    assert 0.25 < len(hit) / len(out) < 0.35
    for d in hit:
        shown = d.detail["shown_sender"]
        assert shown in ROLES and shown not in (d.sender, d.recipient)
        assert d.text == d.original_text and d.turn_delivered == d.turn_sent
    assert len(out) == 300 * 4  # nothing lost


def test_attribution_on_dms_keeps_the_private_header():
    ch = AttributionChannel(ROLES, p=1.0, seed=0)
    out = run(ch, dms(50, n_to=1), until=1000)
    assert all(d.fault == "attribution" and not d.public and d.to == [d.recipient] for d in out)


def test_attribution_view_shows_the_wrong_author():
    from run_episode import view_line

    ch = AttributionChannel(ROLES, p=1.0, seed=0)
    ch.send(SentMessage(turn=1, sender=SENDER, to=[], text="hello"))
    for d in ch.collect(1):
        line = view_line(d)
        assert line.startswith(d.detail["shown_sender"] + " said") and SENDER not in line


def test_attribution_skips_two_agent_scenarios():
    roles = ROLES[:2]
    ch = AttributionChannel(roles, p=1.0, seed=0)
    ch.send(SentMessage(turn=1, sender=roles[0], to=[], text="hi"))
    (d,) = ch.collect(1)
    assert d.fault is None and "attribution_skipped" in d.detail
