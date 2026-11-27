# Gig Radar

Finds freelance gigs that match my skills every morning, ranks them with AI, and sends each good one
to Telegram with a ready-to-send proposal, a quote, milestones, questions to ask and a follow-up.
I just pick and send.

```
sources ──► rule filter ──► AI ranking ──► acquisition kit ──► digest + Telegram
(7 feeds)   (skills, age,    (fit + win     (proposal, quote,   (digests/DATE.md,
             budget, bids,    chance, 0-100) timeline, questions, one message per gig)
             avoid list)                     follow-up, risks)
```

## Sources

| Source | What it reads | Notes |
|---|---|---|
| Freelancer.com | Public projects API, 8 skill searches | Skips projects with 60+ bids |
| Hacker News | Monthly "Who is hiring" contract/part-time posts + "Seeking freelancer" posts | Valid all month |
| Remotive, Jobicy, RemoteOK, Himalayas, We Work Remotely | Remote boards, contract/freelance roles only | |

Left out on purpose: Reddit (blocks automated reads from servers), Upwork (no free feed since
Aug 2024, scraping breaks its terms), LinkedIn (scraping breaks its terms).

## Setup

1. **Telegram bot:** message `@BotFather` → `/newbot` → copy the token. Send your bot any message.
2. **Gemini key:** create one at https://aistudio.google.com/apikey (free tier is enough).
3. **Find your chat id:** `TELEGRAM_BOT_TOKEN=... python3 -m gig_radar.main --chat-id`
4. **GitHub secrets** (repo → Settings → Secrets and variables → Actions):
   `GEMINI_API_KEY`, `TELEGRAM_BOT_TOKEN`, `TELEGRAM_CHAT_ID`.
   Optional variable `GEMINI_MODEL` (default `gemini-2.5-flash`).
5. Actions → **Daily gig radar** → *Run workflow* to test. After that it runs every day at 9:00 IST.

## Run locally

```bash
python3 -m gig_radar.main --dry-run          # no AI, no Telegram, writes digests/DATE.md
python3 -m gig_radar.main --sources hn,wwr   # only some sources
python3 -m unittest discover -s tests        # tests
```

## Tuning

Edit `profile.json`: offers and prices, skills to match, words to avoid, minimum budget, max bids,
max age. `GIG_TOP` (default 8) and `GIG_MIN_SCORE` (default 55) control how many gigs you get.

See [PLAYBOOK.md](PLAYBOOK.md) for the routine from proposal to payment.
