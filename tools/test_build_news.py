import unittest
from datetime import date, datetime, timedelta, timezone

import build_news as n

NOW = datetime(2026, 12, 29, 12, tzinfo=timezone.utc)


def rss(*items):
    body = "".join(f"<item><title>{t}</title><link>{l}</link><pubDate>{d}</pubDate></item>" for t, l, d in items)
    return f"<rss><channel>{body}</channel></rss>".encode()


D = "Tue, 29 Dec 2026 08:00:00 +0000"


def story(title, source, hours=1):
    return {"title": title, "source": source, "link": "https://x.test/a", "when": NOW - timedelta(hours=hours)}


class Tests(unittest.TestCase):
    def test_only_links_to_own_site(self):
        got = n.parse_feed(rss(("Good", "https://www.x.test/a?utm=1", D), ("Other", "https://evil.test/", D),
                               ("Lookalike", "https://notx.test/", D), ("Script", "javascript:alert(1)", D),
                               ("Plain", "http://x.test/", D)), "X", "x.test")
        self.assertEqual([(s["title"], s["link"]) for s in got], [("Good", "https://www.x.test/a")])

    def test_dtd_refused(self):
        with self.assertRaises(ValueError):
            n.parse_feed(b'<!DOCTYPE a [<!ENTITY b "c">]><rss/>', "X", "x.test")

    def test_markup_escaped(self):
        got = n.parse_feed(rss(("&lt;img src=x onerror=1&gt;A &amp;lt;script&amp;gt; \"q\"", "https://x.test/a", D)), "X", "x.test")
        kev = [[{"cve": "CVE-2026-0001", "vendor": "<b>", "product": "P", "about": "<script>", "added": date(2026, 12, 28),
                 "due": date(2026, 12, 31), "ransomware": True}]]
        page = n.render(kev, 1, True, [got], ["<i>"], NOW)
        for bad in ("<img", "<script", "<b>", "<i>"):
            self.assertNotIn(bad, page)

    def test_shared_story_ranks_first_and_merges(self):
        top = n.rank([story("Unrelated privacy law passes", "A", 1),
                      story("SonicWall SMA1000 appliances under attack", "A", 5),
                      story("Attackers target SonicWall SMA1000 appliances again", "B", 6)], NOW)
        self.assertEqual([len(g) for g in top], [2, 1])

    def test_common_words_do_not_merge(self):
        self.assertFalse(n.same_story("Hackers exploit critical flaw in Cisco software", "Hackers exploit critical flaw in Oracle software"))

    def test_old_and_promotional_dropped(self):
        self.assertEqual(n.rank([story("Old", "A", 100)], NOW), [])
        self.assertEqual(n.parse_feed(rss(("Webinar today: x", "https://x.test/a", D)), "X", "x.test"), [])

    def test_quiet_week_says_so(self):
        e = {"cve": "CVE-2026-0001", "vendor": "V", "product": "P", "about": "", "added": date(2026, 12, 1),
             "due": date(2026, 12, 5), "ransomware": False}
        groups, total, recent = n.group_kev([e], date(2026, 12, 29))
        self.assertFalse(recent)
        self.assertIn("added nothing", n.render(groups, total, recent, [[story("T", "A")]], [], NOW))


if __name__ == "__main__":
    unittest.main()
