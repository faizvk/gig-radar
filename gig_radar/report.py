"""Turn the day's picks into a Markdown digest (kept in the repo as history)
and short Telegram messages."""

import html
import time


def _age(ts):
    h = max(0, int((time.time() - ts) / 3600))
    return f"{h}h ago" if h < 48 else f"{h // 24}d ago"


def _lines(items):
    return "\n".join(f"- {x}" for x in items or [])


def markdown(date, picks, stats, dropped):
    out = [f"# Gig Radar — {date}", ""]
    out.append("Sources: " + ", ".join(f"{k} {v}" for k, v in stats.items()))
    out.append("Filtered out: " + (", ".join(f"{k} {v}" for k, v in dropped.items()) or "none"))
    out.append("")
    if not picks:
        out.append("No strong matches today.")
    for n, g in enumerate(picks, 1):
        ai, k = g.get("ai") or {}, g.get("kit") or {}
        out += [
            f"## {n}. {g['title']}",
            "",
            f"**Score {g.get('score', '–')}** (fit {ai.get('fit', '–')}, win {ai.get('win', '–')}) · "
            f"{g['source']} · {g['budget'] or 'budget not stated'} · {_age(g['posted_ts'])}"
            + (f" · {g['extra']['bids']} bids" if g["extra"].get("bids") is not None else ""),
            "",
            f"Link: {g['url']}",
            "",
            f"**Why:** {ai.get('why', '')}  ",
            f"**Matched skills:** {', '.join(g.get('skill_hits', []))}",
        ]
        flags = (ai.get("red_flags") or []) + (["scam-like wording"] if g.get("scam_flags") else [])
        if flags:
            out.append(f"**Watch out:** {'; '.join(flags)}")
        if k:
            out += [
                "", f"**What they want:** {k.get('summary', '')}", "",
                "### Proposal (copy this)", "", "```", k.get("proposal", ""), "```", "",
                f"**Quote:** {k.get('price', '')}  ", f"**Timeline:** {k.get('timeline', '')}", "",
                "**Milestones**", _lines(k.get("milestones")), "",
                "**Questions to ask**", _lines(k.get("questions")), "",
                "**Before you apply**", _lines(k.get("prep")), "",
                "**Day-3 follow-up**", "", "```", k.get("follow_up", ""), "```",
            ]
            if k.get("risks"):
                out += ["", f"**Risks:** {k['risks']}"]
        out.append("")
    return "\n".join(out)


def telegram_messages(date, picks, digest_url):
    e = html.escape
    head = f"<b>Gig Radar — {e(date)}</b>\n{len(picks)} picks today."
    if digest_url:
        head += f'\nFull kits: <a href="{e(digest_url)}">today\'s digest</a>'
    msgs = [head]
    for n, g in enumerate(picks, 1):
        ai, k = g.get("ai") or {}, g.get("kit") or {}
        m = [
            f"<b>{n}. {e(g['title'])}</b>",
            f"Score {g.get('score', '–')} · {e(g['source'])} · {e(g['budget'] or 'budget not stated')} · {_age(g['posted_ts'])}",
            f'<a href="{e(g["url"])}">Open gig</a>',
            f"Why: {e(ai.get('why', ''))}",
        ]
        if k:
            m += [f"Quote: {e(k.get('price', ''))}", "", "<b>Proposal</b>", f"<pre>{e(k.get('proposal', ''))}</pre>"]
        msgs.append("\n".join(m))
    return msgs
