"""Daily run: collect → filter → rank → build kits → write digest → notify.

Usage:
  python -m gig_radar.main              # full run
  python -m gig_radar.main --dry-run    # no AI, no Telegram, no state change
  python -m gig_radar.main --chat-id    # print your Telegram chat id (setup)
"""

import argparse
import json
import os
import sys
import time

from . import ai, filters, llm, report, sources, store, telegram

ROOT = os.path.join(os.path.dirname(__file__), "..")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--chat-id", action="store_true")
    ap.add_argument("--top", type=int, default=int(os.environ.get("GIG_TOP", 8)))
    ap.add_argument("--min-score", type=int, default=int(os.environ.get("GIG_MIN_SCORE", 55)))
    ap.add_argument("--rank-limit", type=int, default=60)
    ap.add_argument("--sources", help="comma list, e.g. freelancer,hn")
    args = ap.parse_args()

    if args.chat_id:
        for cid, name in telegram.chat_ids():
            print(cid, name)
        return

    with open(os.path.join(ROOT, "profile.json")) as f:
        profile = json.load(f)
    if os.environ.get("GITHUB_ACTIONS") and not args.dry_run:
        missing = [k for k in ("GEMINI_API_KEY", "TELEGRAM_BOT_TOKEN", "TELEGRAM_CHAT_ID") if not os.environ.get(k)]
        if missing:
            sys.exit(f"Missing secrets: {', '.join(missing)}. Add them under repo Settings → "
                     "Secrets and variables → Actions → Repository secrets.")

    seen = {} if args.dry_run else store.load()
    date = time.strftime("%Y-%m-%d")

    gigs, stats = sources.collect(profile, args.sources.split(",") if args.sources else None)
    shortlist, dropped = filters.prefilter(gigs, profile, seen)
    print(f"collected {len(gigs)} · shortlisted {len(shortlist)} · {stats}")

    use_ai = llm.enabled() and not args.dry_run
    ai_ok, ai_errors = False, []
    if use_ai:
        ranked, ai_errors = ai.rank(shortlist[: args.rank_limit], profile)
        ai_ok = any(g.get("ai") for g in ranked)
        picks = [g for g in ranked if g["score"] >= args.min_score][: args.top]
        for g in picks:
            try:
                g["kit"] = ai.kit(g, profile)
            except Exception as e:
                print(f"[warn] kit failed for {g['key']}: {e}", file=sys.stderr)
            time.sleep(4)
    else:
        if not args.dry_run:
            print("[info] GEMINI_API_KEY not set — sending rule-based picks without proposals")
        picks = shortlist[: args.top]

    md = report.markdown(date, picks, stats, dropped)
    out_dir = os.path.join(ROOT, "digests")
    os.makedirs(out_dir, exist_ok=True)
    path = os.path.join(out_dir, f"{date}.md")
    with open(path, "w") as f:
        f.write(md)
    print(f"digest → {os.path.relpath(path, ROOT)} ({len(picks)} picks)")

    if args.dry_run:
        return

    # Only mark gigs as seen once the AI has actually looked at them.
    if ai_ok:
        for g in shortlist[: args.rank_limit]:
            seen[g["key"]] = int(time.time())
        store.save(seen)

    if telegram.enabled():
        repo = os.environ.get("GITHUB_REPOSITORY")
        url = f"https://github.com/{repo}/blob/main/digests/{date}.md" if repo else ""
        if use_ai and not ai_ok:
            telegram.send(f"⚠️ Gig Radar {date}: the AI step failed ({ai_errors[0][:200] if ai_errors else 'unknown'}). "
                          "No gigs were marked as seen; they will come back on the next run.")
        else:
            failed = 0
            for m in report.telegram_messages(date, picks, url):
                try:
                    telegram.send(m)
                except Exception as e:  # one bad message must not lose the rest
                    failed += 1
                    print(f"[warn] Telegram message failed: {e}", file=sys.stderr)
            if failed:
                print(f"[warn] {failed} Telegram message(s) not delivered; full kits are in the digest")
        print("sent to Telegram")
    if use_ai and not ai_ok:
        sys.exit("AI ranking failed: " + "; ".join(ai_errors[:2]))


if __name__ == "__main__":
    main()
