"""Decay math for Diamond+ ranked tiers.

Riot's API does not expose banked-decay-days directly, so we approximate it
locally: each tracked queue gets a banked-days balance that drains by one day
per real day elapsed, and is topped up (capped at a max) every time a new
ranked match is detected in that queue.
"""

from dataclasses import dataclass


@dataclass(frozen=True)
class DecayConfig:
    banked_days_per_match: float
    max_banked_days: float
    initial_days_before_decay: float
    lp_lost_per_day: int


TIER_DECAY_CONFIG: dict[str, DecayConfig] = {
    "DIAMOND": DecayConfig(
        banked_days_per_match=7,
        max_banked_days=28,
        initial_days_before_decay=28,
        lp_lost_per_day=50,
    ),
    "MASTER": DecayConfig(
        banked_days_per_match=1,
        max_banked_days=14,
        initial_days_before_decay=14,
        lp_lost_per_day=75,
    ),
    "GRANDMASTER": DecayConfig(
        banked_days_per_match=1,
        max_banked_days=14,
        initial_days_before_decay=14,
        lp_lost_per_day=75,
    ),
    "CHALLENGER": DecayConfig(
        banked_days_per_match=1,
        max_banked_days=14,
        initial_days_before_decay=14,
        lp_lost_per_day=75,
    ),
}


def is_decay_eligible(tier: str) -> bool:
    return tier.upper() in TIER_DECAY_CONFIG


def advance_banked_days(
    banked_days: float, elapsed_days: float, new_matches: int, config: DecayConfig
) -> float:
    """Drain banked days by elapsed time, then top up for new matches played."""
    remaining = max(0.0, banked_days - elapsed_days)
    topped_up = remaining + new_matches * config.banked_days_per_match
    return min(config.max_banked_days, topped_up)
