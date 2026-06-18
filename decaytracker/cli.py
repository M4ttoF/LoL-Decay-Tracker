import argparse
import time
from datetime import datetime, timedelta, timezone

from . import state as state_store
from .config import get_api_key, load_config
from .decay import TIER_DECAY_CONFIG, advance_banked_days, is_decay_eligible
from .riot_api import QUEUE_SOLO, QUEUE_FLEX, QUEUE_TYPE_BY_ID, RiotAPIError, RiotClient

QUEUE_CHOICES = {"solo": QUEUE_SOLO, "flex": QUEUE_FLEX}
QUEUE_ID_TO_KEY = {QUEUE_SOLO: "solo", QUEUE_FLEX: "flex"}


def parse_args(argv=None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Track LoL ranked decay countdown for Diamond+/Master+/GM/Challenger. "
        "Player/region defaults can be set in config.json (see config.example.json)."
    )
    parser.add_argument(
        "game_name", nargs="?", default=None, help="Riot ID name, e.g. 'Afreeca Matto'"
    )
    parser.add_argument(
        "tag_line", nargs="?", default=None, help="Riot ID tag, e.g. 'TUYU' (no #)"
    )
    parser.add_argument(
        "--region",
        default=None,
        choices=["americas", "asia", "europe", "sea"],
        help="Account/match regional routing value (default: americas)",
    )
    parser.add_argument(
        "--platform",
        default=None,
        help="Platform routing value for league data, e.g. na1, euw1, kr (default: na1)",
    )
    parser.add_argument(
        "--queue",
        choices=["solo", "flex", "both"],
        default=None,
        help="Which queue(s) to check (default: both)",
    )
    parser.add_argument(
        "--reset",
        action="store_true",
        help="Discard saved local state for this account before checking",
    )
    parser.add_argument(
        "--initial-banked-days",
        type=float,
        default=None,
        help=(
            "Banked days to assume on this profile's first run for any queue "
            "checked (instead of the tier's full initial countdown). Useful if "
            "you already know roughly how many banked days you had before "
            "tracking started. Ignored on subsequent runs. Can also be set "
            "per-queue via 'initial_banked_days' in config.json."
        ),
    )
    return parser.parse_args(argv)


def resolve_settings(args: argparse.Namespace) -> argparse.Namespace:
    """Fill in any unset CLI args from config.json, then built-in defaults."""
    cfg = load_config()
    args.game_name = args.game_name or cfg.get("game_name")
    args.tag_line = args.tag_line or cfg.get("tag_line")
    args.region = args.region or cfg.get("region") or "americas"
    args.platform = args.platform or cfg.get("platform") or "na1"
    args.queue = args.queue or cfg.get("queue") or "both"
    args.initial_banked_days_config = cfg.get("initial_banked_days")

    if not args.game_name or not args.tag_line:
        raise SystemExit(
            "Missing player name/tag. Pass them as arguments, or set "
            "'game_name'/'tag_line' in config.json (see config.example.json)."
        )
    return args


def resolve_initial_banked_days(args: argparse.Namespace, queue_id: int) -> float | None:
    """CLI --initial-banked-days wins, then config.json (per-queue or flat), else None."""
    if args.initial_banked_days is not None:
        return args.initial_banked_days
    cfg_value = args.initial_banked_days_config
    if cfg_value is None:
        return None
    if isinstance(cfg_value, dict):
        return cfg_value.get(QUEUE_ID_TO_KEY[queue_id])
    return float(cfg_value)


def format_timedelta(days: float) -> str:
    if days <= 0:
        return "0 days"
    whole = int(days)
    hours = int(round((days - whole) * 24))
    if hours == 24:
        whole += 1
        hours = 0
    if hours and whole:
        return f"{whole}d {hours}h"
    if whole:
        return f"{whole} days"
    return f"{hours} hours"


def check_queue(
    client: RiotClient,
    puuid: str,
    queue_id: int,
    entries: list,
    account_state: dict,
    initial_override: float | None = None,
) -> None:
    queue_type = QUEUE_TYPE_BY_ID[queue_id]
    entry = next((e for e in entries if e.get("queueType") == queue_type), None)
    label = "Solo/Duo" if queue_id == QUEUE_SOLO else "Flex"

    if entry is None:
        print(f"\n[{label}] No ranked entry found (unranked or no games this queue).")
        account_state["queues"].pop(queue_type, None)
        return

    tier = entry["tier"]
    rank = entry.get("rank", "")
    lp = entry.get("leaguePoints", 0)
    print(f"\n[{label}] {tier} {rank} - {lp} LP")

    if not is_decay_eligible(tier):
        print("  Decay does not apply at this tier.")
        account_state["queues"].pop(queue_type, None)
        return

    config = TIER_DECAY_CONFIG[tier]
    now = time.time()
    queue_state = account_state["queues"].get(queue_type)

    if queue_state is None:
        if initial_override is not None:
            banked_days = max(0.0, min(config.max_banked_days, initial_override))
            print(f"  No prior data - using configured initial banked days: "
                  f"{format_timedelta(banked_days)}.")
        else:
            banked_days = config.initial_days_before_decay
            print("  No prior data for this queue - starting fresh countdown.")
    else:
        elapsed_days = (now - queue_state["last_update"]) / 86400
        new_matches = client.count_matches_since(
            puuid, queue_id, int(queue_state["last_update"])
        )
        banked_days = advance_banked_days(
            queue_state["banked_days"], elapsed_days, new_matches, config
        )
        if new_matches:
            print(f"  Detected {new_matches} new ranked match(es) since last check.")

    account_state["queues"][queue_type] = {
        "tier": tier,
        "rank": rank,
        "lp": lp,
        "banked_days": banked_days,
        "last_update": now,
    }

    if banked_days > 0:
        decay_date = datetime.now(timezone.utc) + timedelta(days=banked_days)
        print(f"  Banked days remaining: {format_timedelta(banked_days)}")
        print(f"  Decay starts around: {decay_date.strftime('%Y-%m-%d %H:%M UTC')}")
    else:
        print(
            f"  DECAY ACTIVE - losing {config.lp_lost_per_day} LP/day until you "
            "play a ranked game in this queue."
        )


def main(argv=None) -> None:
    args = resolve_settings(parse_args(argv))
    api_key = get_api_key()

    if args.reset:
        state_store.save_state(args.game_name, args.tag_line, {"puuid": None, "queues": {}})
        print("Local state reset.")

    account_state = state_store.load_state(args.game_name, args.tag_line)
    client = RiotClient(api_key=api_key, region=args.region, platform=args.platform)

    try:
        if not account_state.get("puuid"):
            account = client.get_account_by_riot_id(args.game_name, args.tag_line)
            account_state["puuid"] = account["puuid"]
        puuid = account_state["puuid"]

        entries = client.get_league_entries_by_puuid(puuid)

        queue_ids = (
            [QUEUE_CHOICES[args.queue]]
            if args.queue != "both"
            else [QUEUE_SOLO, QUEUE_FLEX]
        )
        for queue_id in queue_ids:
            initial_override = resolve_initial_banked_days(args, queue_id)
            check_queue(client, puuid, queue_id, entries, account_state, initial_override)

    except RiotAPIError as exc:
        raise SystemExit(f"Riot API error: {exc}")
    finally:
        state_store.save_state(args.game_name, args.tag_line, account_state)


if __name__ == "__main__":
    main()
