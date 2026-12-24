# x-radar

A lightweight radar that tracks 100 public X accounts daily and distills hot topics, breakout posts from small accounts, and monetization signals into a structured brief for a small content-commerce team.

## How it works

- Fetches recent posts via the public FxTwitter API (`api.fxtwitter.com`), low concurrency with retries and a media-endpoint fallback.
- Filters replies, ads, and duplicates; ranks by views, bookmarks, and views/followers ratio.
- Outputs JSON (`latest.json`) for downstream brief generation: hot topics, small-account breakouts, monetization signals, deals, and open-source tech.

## Usage

```bash
python3 fetch_radar.py --hours 24 --accounts accounts.json --out latest.json
python3 validate_accounts.py   # verify handles in accounts.json
```

No API key required. Python 3 standard library only.

## Roadmap / Exa integration

Extend coverage beyond X with [Exa](https://exa.ai) web search: verify claims in trending posts, discover primary sources, and enrich daily briefs. Exa would become the default web-search provider for the brief pipeline.

## License

MIT
