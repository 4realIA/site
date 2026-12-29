#!/usr/bin/env python3
"""Rebuild the generated part of news.html from CISA's KEV list and a few news feeds.

Standard library only. Feed content is untrusted: it is size-limited, parsed without
DTDs, stripped to plain text, escaped, and may only link to the feed's own site.
If CISA's data or most feeds are unavailable, nothing is written and the job fails,
so the previous day's page stays up.

  python3 tools/build_news.py            update news.html
  python3 tools/build_news.py --dry-run  fetch and print, change nothing
"""
import argparse
import html
import json
import re
import sys
import urllib.request
import xml.etree.ElementTree as ET
from collections import Counter
from datetime import date, datetime, timedelta, timezone
from email.utils import parsedate_to_datetime
from pathlib import Path
from urllib.parse import quote, urlsplit, urlunsplit
from zoneinfo import ZoneInfo

PAGE = Path(__file__).resolve().parent.parent / "news.html"
START, END = "<!-- news:start -->", "<!-- news:end -->"
CENTRAL = ZoneInfo("America/Chicago")
KEV_URL = "https://raw.githubusercontent.com/cisagov/kev-data/main/known_exploited_vulnerabilities.json"
# name, feed address, the only site its links may point to
FEEDS = [
    ("The Record", "https://therecord.media/feed", "therecord.media"),
    ("SecurityWeek", "https://www.securityweek.com/feed/", "securityweek.com"),
    ("CyberScoop", "https://cyberscoop.com/feed/", "cyberscoop.com"),
    ("Krebs on Security", "https://krebsonsecurity.com/feed/", "krebsonsecurity.com"),
]
MIN_FEEDS = 2
MIN_STORIES = 3
MAX_STORIES = 8
MAX_PER_SOURCE = 3
STORY_HOURS = 72
KEV_DAYS = 7
MAX_KEV = 6
MAX_BYTES = 10_000_000

SKIP = re.compile(r"\b(sponsored|webinar|podcast|in other news|virtual event|funding|raises \$|m&a)\b", re.I)
CVE = re.compile(r"CVE-\d{4}-\d{4,}", re.I)
# Words too common in security headlines to show that two stories are the same one
COMMON = set("""a an and are as at be by for from has have in into is it its new of on or over says that the their
to up was were will with after against amid how what why who more than about attack attacks attackers breach breaches
bug bugs critical cyber cyberattack cyberattacks cybersecurity data exploit exploited exploits flaw flaws hack hacked
hacker hackers hacking malware patch patched patches ransomware report researchers security software threat
vulnerabilities vulnerability warn warns us u.s zero day zero-day using used users company million government""".split())


def log(message):
    print(message, file=sys.stderr)


def on_site(url, site):
    parts = urlsplit(url)
    host = (parts.hostname or "").lower()
    return parts.scheme == "https" and (host == site or host.endswith("." + site))


class SameSiteRedirects(urllib.request.HTTPRedirectHandler):
    def __init__(self, site):
        self.site = site

    def redirect_request(self, req, fp, code, msg, headers, newurl):
        if not on_site(newurl, self.site):
            raise ValueError(f"refused redirect to {newurl}")
        return super().redirect_request(req, fp, code, msg, headers, newurl)


def fetch(url, site):
    opener = urllib.request.build_opener(SameSiteRedirects(site))
    request = urllib.request.Request(url, headers={
        "User-Agent": "dmd4life-news/1.0 (+https://dmd4life.tech/news.html)",
        "Accept": "application/rss+xml, application/atom+xml, application/xml, application/json;q=0.9, */*;q=0.5",
    })
    with opener.open(request, timeout=30) as response:
        body = response.read(MAX_BYTES + 1)
    if len(body) > MAX_BYTES:
        raise ValueError("response too large")
    return body


def plain(text, limit=220):
    text = html.unescape(re.sub(r"<[^>]*>", "", text or ""))
    text = " ".join("".join(c for c in text if c.isprintable() or c.isspace()).split())
    return text if len(text) <= limit else text[: limit - 1].rsplit(" ", 1)[0] + "…"


def parse_feed(body, source, site):
    if re.search(rb"<!(DOCTYPE|ENTITY)", body, re.I):
        raise ValueError("feed contains a DTD")
    stories = []
    for item in ET.fromstring(body).iter("item"):
        title = plain(item.findtext("title"))
        link = (item.findtext("link") or "").strip()
        try:
            when = parsedate_to_datetime(item.findtext("pubDate") or "")
        except (TypeError, ValueError):
            continue
        if when.tzinfo is None:
            when = when.replace(tzinfo=timezone.utc)
        if not title or not on_site(link, site) or SKIP.search(title):
            continue
        parts = urlsplit(link)
        link = urlunsplit(("https", parts.netloc, parts.path, "", ""))
        stories.append({"title": title, "link": link, "when": when, "source": source})
    return stories


def words(title):
    return {w for w in re.findall(r"[a-z0-9][a-z0-9.\-]+", title.lower().replace("’s", "").replace("'s", ""))
            if w not in COMMON}


def same_story(a, b):
    if {c.upper() for c in CVE.findall(a)} & {c.upper() for c in CVE.findall(b)}:
        return True
    one, two = words(a), words(b)
    shared = len(one & two)
    return shared >= 3 and shared / min(len(one), len(two)) >= 0.5


def rank(stories, now):
    """Group stories several outlets cover, then sort by number of outlets and recency."""
    fresh = [s for s in stories if now - timedelta(hours=STORY_HOURS) <= s["when"] <= now + timedelta(hours=1)]
    groups = []
    for story in sorted(fresh, key=lambda s: s["when"], reverse=True):
        for group in groups:
            if same_story(group[0]["title"], story["title"]):
                if story["source"] not in {s["source"] for s in group}:
                    group.append(story)
                break
        else:
            groups.append([story])
    groups.sort(key=lambda g: (len(g), g[0]["when"]), reverse=True)
    picked, used = [], Counter()
    for group in groups:
        if used[group[0]["source"]] < MAX_PER_SOURCE:
            used[group[0]["source"]] += 1
            picked.append(group)
    return picked[:MAX_STORIES]


def parse_kev(body):
    entries = []
    for v in json.loads(body)["vulnerabilities"]:
        if not CVE.fullmatch(v["cveID"]):
            continue
        entries.append({
            "cve": v["cveID"].upper(), "vendor": plain(v["vendorProject"], 80), "product": plain(v["product"], 100),
            "about": plain(re.split(r"(?<=[a-z)])\.\s", v["shortDescription"])[0].rstrip(".") + ".", 400), "added": date.fromisoformat(v["dateAdded"]),
            "due": date.fromisoformat(v["dueDate"]), "ransomware": v.get("knownRansomwareCampaignUse") == "Known",
        })
    if not entries:
        raise ValueError("no KEV entries")
    return entries


def group_kev(entries, today):
    """Recent additions, one group per product. Returns (groups, total products, whether any are recent)."""
    recent = [e for e in entries if e["added"] >= today - timedelta(days=KEV_DAYS)]
    chosen = recent or sorted(entries, key=lambda e: e["added"], reverse=True)[:3]
    groups = {}
    for e in sorted(chosen, key=lambda e: e["added"], reverse=True):
        groups.setdefault((e["vendor"], e["product"]), []).append(e)
    ordered = sorted(groups.values(), key=lambda g: (g[0]["added"], any(e["ransomware"] for e in g)), reverse=True)
    return ordered[:MAX_KEV], len(ordered), bool(recent)


def day(d):
    return f"{d:%b} {d.day}"


def link(url, text):
    return f'<a href="{html.escape(url, quote=True)}" rel="noopener">{html.escape(text)}</a>'


def render(kev, total, recent, stories, missing, now):
    e = html.escape
    local = now.astimezone(CENTRAL)
    clock = f"{local.hour % 12 or 12}:{local:%M} {'a.m.' if local.hour < 12 else 'p.m.'}"
    out = [f'      <p class="updated">Updated {local:%B} {local.day}, {local.year} at {clock} Central</p>', "",
           "      <h2>Exploited now</h2>"]
    if recent:
        out.append(f"      <p>Added in the last {KEV_DAYS} days to CISA's list of flaws that attackers are known to be using. "
                   "If you run one of these products, patch it first.</p>")
    else:
        out.append(f"      <p>CISA added nothing to its known-exploited list in the last {KEV_DAYS} days. "
                   "These are the most recent additions.</p>")
    out.append('      <ul class="news-list">')
    for group in kev:
        first = group[0]
        name = first["product"] if first["product"].lower().startswith(first["vendor"].lower()) \
            else f'{first["vendor"]} {first["product"]}'
        badge = ' <span class="badge badge-alert">Used in ransomware</span>' if any(x["ransomware"] for x in group) else ""
        cves = ", ".join(link("https://nvd.nist.gov/vuln/detail/" + quote(x["cve"]), x["cve"]) for x in group)
        out += ["        <li>", f"          <h3>{e(name)}{badge}</h3>"]
        if len(group) == 1:
            out.append(f'          <p>{e(first["about"])}</p>')
        else:
            out.append(f"          <p>{len(group)} separate flaws added.</p>")
        oldest, due = group[-1]["added"], min(x["due"] for x in group)
        added = day(first["added"]) if oldest == first["added"] else f'{day(oldest)} to {day(first["added"])}'
        deadline = "Federal agency deadline" if len({x["due"] for x in group}) == 1 else "First federal agency deadline"
        out += [f'          <p class="meta">{cves} · Added {added} · {deadline} {day(due)}</p>',
                "        </li>"]
    out.append("      </ul>")
    more = f"{total - len(kev)} more in this period. " if total > len(kev) else ""
    out.append(f'      <p class="meta">{more}{link("https://www.cisa.gov/known-exploited-vulnerabilities-catalog", "See the full CISA list")}</p>')
    out += ["", "      <h2>Top stories</h2>", '      <ul class="news-list">']
    for group in stories:
        s = group[0]
        also = ""
        if len(group) > 1:
            also = " · Also at " + ", ".join(link(x["link"], x["source"]) for x in group[1:])
        out += ["        <li>", f'          <h3>{link(s["link"], s["title"])}</h3>',
                f'          <p class="meta">{e(s["source"])} · {day(s["when"].astimezone(CENTRAL))}{also}</p>', "        </li>"]
    out.append("      </ul>")
    if missing:
        out.append(f'      <p class="meta">Not available for this update: {e(", ".join(missing))}.</p>')
    return "\n".join(out)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()
    now = datetime.now(timezone.utc)

    kev, total, recent = group_kev(parse_kev(fetch(KEV_URL, "raw.githubusercontent.com")), now.astimezone(CENTRAL).date())
    stories, missing = [], []
    for name, url, site in FEEDS:
        try:
            found = parse_feed(fetch(url, site), name, site)
            if not found:
                raise ValueError("no usable stories")
            stories += found
            log(f"{name}: {len(found)} stories")
        except Exception as error:  # one bad feed must not stop the others
            missing.append(name)
            log(f"::warning::{name} unavailable: {type(error).__name__}: {str(error)[:200]}")
    top = rank(stories, now)
    if len(FEEDS) - len(missing) < MIN_FEEDS or len(top) < MIN_STORIES:
        sys.exit("Too few feeds or stories; keeping the previous page.")

    block = render(kev, total, recent, top, missing, now)
    if args.dry_run:
        print(block)
        return
    page = PAGE.read_text(encoding="utf-8")
    if page.count(START) != 1 or page.count(END) != 1:
        sys.exit("news.html is missing its markers.")
    before, rest = page.split(START)
    PAGE.write_text(f"{before}{START}\n{block}\n      {END}{rest.split(END)[1]}", encoding="utf-8")


if __name__ == "__main__":
    main()
