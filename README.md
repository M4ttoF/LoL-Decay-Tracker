# LoL Decay Tracker

Tracks how close your Diamond+/Master/Grandmaster/Challenger ranked queues
are to LP decay.

Riot's API does not expose banked decay days directly, so this tool keeps a
small local state file (`.state/`) per account and approximates the banked
days by:

- decrementing the balance by elapsed real time between runs
- topping it up whenever it detects new ranked matches played since the
  last run (via the match-v5 `startTime` filter, no need to fetch every
  match)

Decay rules used (per Riot's documented system):

| Tier | Banked days / match | Max banked days | Initial days before decay | LP lost / day once decaying |
|---|---|---|---|---|
| Diamond | 7 | 28 | 28 | 50 |
| Master / GM / Challenger | 1 | 14 | 14 | 75 |

## Setup

```
uv sync
cp .env.example .env          # then put your Riot API key in .env
cp config.example.json config.json   # then fill in your player/region defaults
```

Riot developer keys expire every 24 hours - regenerate at
https://developer.riotgames.com/ and update `.env` when needed.

## Usage

With defaults set in `config.json`:

```
uv run python main.py
```

Or pass/override anything on the command line:

```
uv run python main.py "Afreeca Matto" "TUYU" --region americas --platform na1
```

CLI args always take priority over `config.json`, which takes priority over
built-in defaults (`region=americas`, `platform=na1`, `queue=both`).

- `--region` is the account/match routing value: `americas`, `asia`,
  `europe`, or `sea`.
- `--platform` is the platform routing value for league data, e.g. `na1`,
  `euw1`, `eun1`, `kr`, `jp1`, `br1`, `la1`, `la2`, `oc1`, `tr1`, `ru`.
- `--queue solo|flex|both` limits which queue(s) are checked (default `both`).
- `--reset` clears saved local state for this account before checking.
- `--initial-banked-days N` sets the banked-days balance to assume on this
  profile's *first* run for whichever queue(s) are checked, instead of the
  tier's full initial countdown (28 for Diamond, 14 for Master+). Useful if
  you already know roughly how many banked days you had before you started
  using this tool. Ignored on every run after the first (the saved state
  takes over). Per-queue defaults can also be set in `config.json`:

  ```json
  "initial_banked_days": { "solo": 28, "flex": 14 }
  ```

  (or a single number there to apply the same value to both queues). The
  CLI flag always wins over the config value.

Run it periodically (e.g. once a day via Task Scheduler/cron) to keep the
banked-days estimate accurate - the longer you go between runs, the more
matches it has to retroactively account for in one jump, which is still
correct but less granular.

## Notes / limitations

- Because this approximates Riot's internal decay bookkeeping rather than
  reading it directly, the first run for an account always assumes a fresh
  full countdown (`Initial days before decay`), even if you were already
  partway into a decay timer before you started using this tool.
- State files live in `.state/` and are gitignored, as are `.env` and
  `config.json` - never commit your API key or personal config.
