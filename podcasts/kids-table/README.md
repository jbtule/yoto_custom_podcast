# The Kids Table D&D — Seasons 1–3 & mini-campaigns

Custom RSS feeds for loading *The Kids Table D&D* (D&D for kids and
families) onto a [Yoto Player](https://yotoplay.com/) via a custom RSS
card: its three main seasons (each one campaign) plus the three short
"TKT Presents" guest mini-campaigns from the same feed.

## Why this exists

- Yoto's custom RSS card only loads the **latest 25 items** from a feed
  and plays them **newest → oldest**.
- The show's real feed mixes all three seasons together with a trailer,
  cast interviews/wrap celebrations, one-shots, a conference panel, and
  several guest mini-campaigns.
- **The feed's `itunes:season`/`itunes:episode` tags can't be trusted**
  to separate them:
  - Several main-story episodes have no `itunes:episode` tag at all
    (S1E19, S2E03, S2E05, S2E15, S2E16), and those Season 2 ones are
    tagged `itunes:season` 1.
  - Bonus content (cast interviews, mini-campaigns) is tagged into
    seasons 1–3 with episode numbers that collide with real episodes.

The episode **titles** are reliable, though: every main-story episode
carries `S<season>E<episode>` (sometimes `S1 E01`, sometimes at the end,
e.g. `Lies Upon Lies | S3E11: ...`). The one exception is Season 1
Episode 13, titled `S2 E13: A Friend Attacks`. That's a typo: it aired
in April 2024 between S1E12 and S1E14 and is tagged season 1 / episode
13. `build_feeds.py` corrects it via `TITLE_FIXES`. The mini-campaigns
are matched by their own title patterns.

Excluded: trailer, cast interviews/wrap celebrations, one-shots
("One-Shot Wonders", "Master of Fables"), and the SXSW EDU panel.

Every collection fits under 25 episodes, so each is a single feed:

| Feed | Episodes | File |
|---|---|---|
| Season 1 | 1–23 (complete) | [`feeds/season1.xml`](feeds/season1.xml) |
| Season 2 | 1–20 (complete) | [`feeds/season2.xml`](feeds/season2.xml) |
| Season 3 | 1–17 (ongoing) | [`feeds/season3.xml`](feeds/season3.xml) |
| TKT Presents: DnD Adventure Club | 1–6 | [`feeds/dnd-adventure-club.xml`](feeds/dnd-adventure-club.xml) |
| TKT Presents: Obojima | Parts 1–3 | [`feeds/obojima.xml`](feeds/obojima.xml) |
| TKT Presents: Secrets of Enduril | Parts 1–2 | [`feeds/secrets-of-enduril.xml`](feeds/secrets-of-enduril.xml) |

Each feed has fake, evenly spaced `pubDate`s assigned in *reverse*
order. When Yoto sorts newest-first, playback therefore comes out in
correct episode order. The audio files, titles, and descriptions are
untouched, pulled straight from the source feed.

Season 3 is still airing. Re-run `build_feeds.py` to pick up new
episodes. It warns if Season 3 ever passes 25 episodes and needs
splitting into parts.

## ⚠️ Ads

These feeds only filter and reorder which *episodes* play. They don't
touch the audio itself. The source audio (served through Megaphone)
has real ads baked in: pre-roll and post-roll spots, confirmed via
Megaphone's own `x-megaphone-payload-2` response header. A custom-RSS
card built from these feeds will play those ads unedited.

If that matters to you, use
[`tools/yoto-uploader/`](../../tools/yoto-uploader/) instead. Its
`podcasts.yaml` entry for this show is already configured with
`strip_ads: megaphone-header` for Seasons 1–3. That tool only handles
`full` episodes, so the bonus-tagged mini-campaigns aren't wired up
there.

## Use with Yoto

Add one custom RSS card per feed in the Yoto app/console, using its raw URL:

Season 1 (Episodes 1–23):
```
https://raw.githubusercontent.com/jbtule/yoto_custom_podcast/main/podcasts/kids-table/feeds/season1.xml
```

Season 2 (Episodes 1–20):
```
https://raw.githubusercontent.com/jbtule/yoto_custom_podcast/main/podcasts/kids-table/feeds/season2.xml
```

Season 3 (Episodes 1–17, ongoing):
```
https://raw.githubusercontent.com/jbtule/yoto_custom_podcast/main/podcasts/kids-table/feeds/season3.xml
```

TKT Presents: DnD Adventure Club (Episodes 1–6):
```
https://raw.githubusercontent.com/jbtule/yoto_custom_podcast/main/podcasts/kids-table/feeds/dnd-adventure-club.xml
```

TKT Presents: Obojima (Parts 1–3):
```
https://raw.githubusercontent.com/jbtule/yoto_custom_podcast/main/podcasts/kids-table/feeds/obojima.xml
```

TKT Presents: Secrets of Enduril (Parts 1–2):
```
https://raw.githubusercontent.com/jbtule/yoto_custom_podcast/main/podcasts/kids-table/feeds/secrets-of-enduril.xml
```

## Rebuilding the feeds

The feeds are generated from the live source feed
(`https://feeds.megaphone.fm/kidstable`) by `build_feeds.py`:

```
python3 podcasts/kids-table/build_feeds.py
```

Re-run it when new Season 3 episodes come out, or if the source feed
changes.

## Source

Podcast: [The Kids Table D&D](https://www.thekidstablednd.com/).
This is an unofficial, personal listening aid and redistributes no audio.
Feed items link to the original hosted audio files.
