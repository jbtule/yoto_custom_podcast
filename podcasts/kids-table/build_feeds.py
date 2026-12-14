#!/usr/bin/env python3
"""
Build custom Yoto-friendly RSS feeds for The Kids Table D&D: its three
main seasons (each one complete campaign; Season 3 still ongoing) plus
the three short "TKT Presents" mini-campaigns published as bonus
episodes in the same feed.

Why this exists
----------------
Yoto's "custom RSS" card only ever loads the most recent 25 items from a
feed, and plays them back newest-first. This show's real feed mixes
every season together with a trailer, cast interviews/wrap specials,
one-shots, a conference panel, and several guest mini-campaigns -- and
its itunes:season/itunes:episode tags can't be trusted to separate
them:
  - Several main-story episodes have no itunes:episode tag at all
    (S1E19, S2E03, S2E05, S2E15, S2E16), and those S2 ones are also
    tagged itunes:season 1.
  - Bonus content (cast interviews, mini-campaigns) is tagged into
    seasons 1-3 with episode numbers that collide with real episodes.

The episode *titles* are reliable, though: every main-story episode
carries "S<season>E<episode>" (sometimes "S1 E01", sometimes at the
end, e.g. "Lies Upon Lies | S3E11: ..."). The single exception is
Season 1 Episode 13, whose title reads "S2 E13: A Friend Attacks" -- a
typo (it aired in April 2024 between S1E12 and S1E14, and is tagged
season 1 / episode 13), corrected via TITLE_FIXES below.

So this script:
  1. Downloads the real feed.
  2. Picks each collection's episodes by title regex (one capture group
     = episode/part number), restricted to the right itunes:episodeType
     (main seasons are "full"; mini-campaigns are "bonus").
  3. Writes one feed per collection -- each has <=25 episodes, so no
     splitting into parts is needed (warns if an ongoing season ever
     outgrows that).
  4. Re-writes each item's <pubDate> so that, when Yoto sorts
     newest-first, playback order comes out as Episode 1 -> N. The
     *first* episode gets the newest fake date; later episodes get
     progressively older dates.

Excluded by construction: trailer, cast interviews/wrap celebrations,
one-shots ("One-Shot Wonders", "Master of Fables"), the SXSW panel.

The original enclosure URLs (actual audio files) and guids are preserved
unchanged -- only channel/item metadata needed for ordering is
rewritten.

Run:
    python3 podcasts/kids-table/build_feeds.py
"""
from __future__ import annotations

import datetime
import re
import urllib.request
import xml.etree.ElementTree as ET
from pathlib import Path

SOURCE_FEED_URL = "https://feeds.megaphone.fm/kidstable"
OUT_DIR = Path(__file__).resolve().parent / "feeds"
YOTO_LIMIT = 25

NS = {
    "itunes": "http://www.itunes.com/dtds/podcast-1.0.dtd",
    "atom": "http://www.w3.org/2005/Atom",
    "content": "http://purl.org/rss/1.0/modules/content/",
    "media": "http://search.yahoo.com/mrss/",
    "googleplay": "http://www.google.com/schemas/play-podcasts/1.0",
}
for prefix, uri in NS.items():
    ET.register_namespace(prefix, uri)

# Known title typos: title prefix -> corrected (season, episode).
TITLE_FIXES = {
    "S2 E13: A Friend Attacks": (1, 13),
}

SEASON_EP = re.compile(r"\bS(\d+)\s?E(\d+)\b")


def season_matcher(season: int):
    def match(title: str) -> int | None:
        for prefix, (s, e) in TITLE_FIXES.items():
            if title.startswith(prefix):
                return e if s == season else None
        m = SEASON_EP.search(title)
        if m and int(m.group(1)) == season:
            return int(m.group(2))
        return None
    return match


def regex_matcher(pattern: str):
    rx = re.compile(pattern)

    def match(title: str) -> int | None:
        m = rx.match(title)
        return int(m.group(1)) if m else None
    return match


# (filename, label, episodeType, matcher, expected count or None if ongoing)
COLLECTIONS = [
    ("season1.xml", "Season 1 (Episodes 1-23)", "full", season_matcher(1), 23),
    ("season2.xml", "Season 2 (Episodes 1-20)", "full", season_matcher(2), 20),
    ("season3.xml", "Season 3 (ongoing)", "full", season_matcher(3), None),
    ("dnd-adventure-club.xml", "TKT Presents: DnD Adventure Club (Episodes 1-6)", "bonus",
     regex_matcher(r"^TKT Presents: DnD Adventure Club \| Ep\. (\d+):"), 6),
    ("obojima.xml", "TKT Presents: Obojima (Parts 1-3)", "bonus",
     regex_matcher(r"^TKT Presents: Obojima: The Curious World Within \| Part (\d+)"), 3),
    ("secrets-of-enduril.xml", "TKT Presents: Secrets of Enduril (Parts 1-2)", "bonus",
     regex_matcher(r"^TKT Presents: Secrets of Enduril, Part (\d+)"), 2),
]

RFC2822 = "%a, %d %b %Y %H:%M:%S +0000"


def fetch_source() -> ET.Element:
    with urllib.request.urlopen(SOURCE_FEED_URL) as resp:
        data = resp.read()
    return ET.fromstring(data)


def collect(root: ET.Element, ep_type: str, matcher) -> list[tuple[int, ET.Element]]:
    items = []
    for item in root.find("channel").findall("item"):
        if item.findtext("itunes:episodeType", namespaces=NS) != ep_type:
            continue
        n = matcher((item.findtext("title") or "").strip())
        if n is not None:
            items.append((n, item))
    items.sort(key=lambda pair: pair[0])
    return items


def build_channel(source_channel: ET.Element, title_suffix: str) -> ET.Element:
    channel = ET.Element("channel")

    def copy_tag(tag: str, ns_key: str | None = None):
        full_tag = f"{{{NS[ns_key]}}}{tag}" if ns_key else tag
        el = source_channel.find(full_tag)
        if el is not None:
            channel.append(el)

    title = ET.SubElement(channel, "title")
    title.text = f"The Kids Table D&D — {title_suffix}"

    link = ET.SubElement(channel, "link")
    link.text = "https://www.thekidstablednd.com/"

    description = ET.SubElement(channel, "description")
    description.text = (
        f"Custom fan-made feed: story episodes only, in episode order, "
        f"trimmed for Yoto's 25-track limit. {title_suffix}. "
        f"Original show: The Kids Table D&D."
    )

    lang = ET.SubElement(channel, "language")
    lang.text = "en"

    copy_tag("image")
    copy_tag("author", "itunes")
    copy_tag("category", "itunes")
    copy_tag("explicit", "itunes")

    img = source_channel.find("image")
    if img is not None:
        itunes_image = ET.SubElement(channel, "{%s}image" % NS["itunes"])
        url_el = img.find("url")
        if url_el is not None and url_el.text:
            itunes_image.set("href", url_el.text)

    now = datetime.datetime.now(datetime.timezone.utc)
    pub = ET.SubElement(channel, "pubDate")
    pub.text = now.strftime(RFC2822)
    last_build = ET.SubElement(channel, "lastBuildDate")
    last_build.text = now.strftime(RFC2822)

    return channel


def main() -> None:
    root = fetch_source()
    source_channel = root.find("channel")

    OUT_DIR.mkdir(parents=True, exist_ok=True)

    for filename, label, ep_type, matcher, expected in COLLECTIONS:
        eps = collect(root, ep_type, matcher)
        nums = [n for n, _ in eps]
        hi = expected if expected is not None else (max(nums) if nums else 0)
        missing = sorted(set(range(1, hi + 1)) - set(nums))
        dupes = sorted({n for n in nums if nums.count(n) > 1})
        extra = sorted(n for n in set(nums) if n > hi)
        if missing:
            print(f"WARNING: missing episodes in source feed for {filename}: {missing}")
        if dupes:
            print(f"WARNING: duplicate episode numbers for {filename}: {dupes}")
        if extra:
            print(f"WARNING: unexpected extra episodes for {filename}: {extra} "
                  f"(collection grew? update COLLECTIONS)")
        if len(eps) > YOTO_LIMIT:
            print(f"WARNING: {filename} has {len(eps)} episodes, over Yoto's "
                  f"{YOTO_LIMIT}-item limit -- split it into parts")

        if expected is None:
            label = f"{label.replace(' (ongoing)', '')} (Episodes 1-{hi}, ongoing)"
        channel = build_channel(source_channel, label)

        # Newest fake pubDate first (Episode 1), stepping 1 hour older per
        # subsequent episode, so Yoto's newest-first playback yields
        # correct episode order.
        base = datetime.datetime.now(datetime.timezone.utc).replace(
            minute=0, second=0, microsecond=0
        )
        for offset, (_, item) in enumerate(eps):
            fake_date = base - datetime.timedelta(hours=offset)
            pubdate_el = item.find("pubDate")
            if pubdate_el is None:
                pubdate_el = ET.SubElement(item, "pubDate")
            pubdate_el.text = fake_date.strftime(RFC2822)
            channel.append(item)

        rss = ET.Element("rss", {"version": "2.0"})
        rss.append(channel)

        tree = ET.ElementTree(rss)
        ET.indent(tree, space="  ")
        out_path = OUT_DIR / filename
        tree.write(out_path, encoding="UTF-8", xml_declaration=True)
        print(f"Wrote {out_path} ({len(eps)} episodes, {label})")


if __name__ == "__main__":
    main()
