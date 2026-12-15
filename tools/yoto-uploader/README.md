# yoto-uploader

Alternative to the `podcasts/` custom-RSS approach: instead of pointing a
Yoto custom RSS card at a feed on GitHub, this uploads audio directly into
Yoto's own "Make Your Own" (MYO) system via the [Yoto API](https://yoto.dev/),
creating real cards in your library. **No audio or tokens are ever
committed to git** — everything downloaded/uploaded lives in `.state/`,
which is gitignored.

Generic across podcasts/seasons -- add an entry to `podcasts.yaml` and
run `build_cards.py --podcast <name> --season <N>`. See
[`PODCASTS.md`](PODCASTS.md) for what's currently configured (7
podcast+season combos, ~557 hours, ~86 planned cards total).

## Why this exists / how it differs from the RSS approach

The custom-RSS cards in `podcasts/` work around Yoto's 25-track feed
limit. MYO cards have different limits instead:

- **1 hour max per track** — episodes over ~55 min get split into two
  tracks, cut near a quiet moment closest to the midpoint (via `ffmpeg`
  silence detection), not a hard time cut.
- **6 hours / 500MB max per card** — episodes are greedily packed in
  season order into as few cards as those caps allow. (For Titans Season
  1's 36 episodes that's 7 cards — an even 6-episodes-per-card split
  doesn't fit, since two of those groups run over 6 hours.)

Card boundaries are recomputed from the live feed each run, so the exact
card count/grouping can shift if episode lengths in the source feed ever
change.

## Adding a podcast

Add an entry to `podcasts.yaml`:

```yaml
my-show:
  title: "My Show"
  feed_url: "https://example.com/feed.rss"
  icon_palette: original
```

`icon_palette` names one palette from `icon_gen.py` (`original`, `cmyk`,
`cmyk_bright`, `warm`, `cool`, `pastel`, `neon`, `rainbow`) used for this
show's cards. The season number indexes into that palette's color list
(season 1 -> its first color, season 2 -> its second, ...), so different
seasons of the same show still read as visually distinct at a glance,
while different shows are distinct via their own palette. Defaults to
`original` if omitted. Nothing in `build_cards.py` is podcast-specific —
see `python3 build_cards.py --list-podcasts` to check your entry parses.

### Pointing at our own `podcasts/` RSS feeds instead of the original

If this show already has custom RSS feeds under `podcasts/<slug>/feeds/`
(see `.claude/skills/add-rss-feed`), point this tool at those instead of
the original host feed via `local_feed_paths` — repo-relative paths to
every part for a season, merged at fetch time:

```yaml
  local_feed_paths:
    1:
      - "podcasts/my-show/feeds/season1-part1.xml"
      - "podcasts/my-show/feeds/season1-part2.xml"
```

Those feeds are already filtered to just the right episodes (no bonus/
interlude/side-content — whatever filtering the RSS side needed, title
regex or otherwise) and reordered, so there's no need to re-derive any of
that here. It's also more robust: zero dependency on the original host
feed staying up or unchanged, and zero network calls to it (verified —
`episodes`, `durations`, and `cover_url` all come from the local files).
`title_patterns`/season-tag matching still applies on top, since our
generated feeds preserve each item's original tags/title unchanged —
only which *episodes are present* was decided at RSS-build time, not how
to read an episode number back out of one.

## Card titles and sort order

Cards are titled `<Podcast> — S<season> Card NN (Episodes a-b)` with the
card number zero-padded, because the Yoto app lists playlists
alphabetically (unpadded, Card 10 sorts before Card 2). Cards created
before padding was added can be renamed in place with
`retitle_cards.py` (dry run by default, `--apply` to rename). It's
title-only: it fetches each card's live content, changes just the title,
and posts it back under the same cardId, so audio, chapters, icons,
covers, and any linked physical card are untouched.

## Why M4A/AAC, not MP3

Local audio is converted to M4A/AAC, not MP3. This isn't a style choice --
MP3 uploads were unreliable through Yoto's own pipeline for reasons that
took a while to pin down: episodes played a few seconds of silence then
cut off/crashed, reproducibly, even when uploaded standalone through the
*official* Yoto app (nothing to do with this tool's API code at all).
Ruled out along the way: embedded cover-art video streams (stripped
either way), missing Xing/VBR headers (fixed by re-encoding instead of
stream-copying, which helped but didn't fully solve it), and stale
per-card device caching (reproduced on brand-new cards too). A direct
A/B test of the same audio re-encoded as M4A/AAC instead of MP3 uploaded
and played correctly, so the whole pipeline converts to M4A now instead
of MP3.

Encoding uses `aac_at` (ffmpeg's wrapper around macOS's AudioToolbox,
hardware-accelerated on Apple Silicon) when available -- measured ~2.2x
faster than ffmpeg's software `aac` encoder for the same output, verified
for correct duration and audio. Falls back to plain `aac` automatically
on platforms without it (`require_ffmpeg()` detects this once at
startup).

## Ad removal

Set `strip_ads` on a podcast in `podcasts.yaml` to `megaphone-header`,
`dynamic`, or `leading` depending on how that show's ads are delivered
-- all three are implemented in `ad_strip.py`, which has the full story
on how each one works and its real limitations; short version:

- **`megaphone-header`** -- for shows served through Megaphone. Every
  download's response includes an `x-megaphone-payload-2` header with
  the *exact byte-offset range of every pre/mid/post-roll ad segment* in
  that file -- ground truth from the ad server itself, not inferred.
  One download per episode, byte-precise. Prefer this over the two modes
  below for any show confirmed to send the header (check with a
  HEAD/GET on an episode URL). Discovered after `dynamic` mode was found
  to miss real ads on Stinky Dragon whenever two downloads happened to
  land the same ad (confirmed: a byte-identical pair with ~5 minutes of
  real ad content sitting in the audio, undetected by diffing).
- **`dynamic`** -- for shows with server-side dynamic ad insertion and
  *no* `megaphone-header` support: every download gets a different ad
  stitched in. Each episode is downloaded *twice* and the two copies are
  diffed to find and cut whatever audio is unique to one copy -- real
  show content is identical between downloads, so anything that isn't is
  presumed to be an ad. Only catches mid-roll-style ads confidently
  bounded on both sides; misses an ad if both downloads happen to get
  the same one (the failure mode that led to `megaphone-header`);
  roughly doubles download time per episode.
- **`leading`** -- for shows whose audio is static per URL (two
  downloads are byte-identical -- no dynamic insertion to diff against,
  and no `megaphone-header` support either) but which open with a
  consistent intro jingle in front of a pre-roll ad slot that varies
  episode to episode. The jingle is derived once per run from two
  reference episodes, then every episode is checked for where that
  jingle starts and everything before it is cut. One download per
  episode. Only handles ads strictly before the jingle -- a mid-roll or
  post-jingle ad isn't touched.

All three modes fall back to the full, unedited audio rather than
guessing when they can't find something to trust a cut on.

## Icons

Each track gets a custom 16×16 pixel icon, generated by `icon_gen.py` and
uploaded alongside the audio. Layout (ported from the bitmap font/palettes
in [bettin/yoto-podcast-icons](https://github.com/bettin/yoto-podcast-icons),
MIT licensed, credit to its author — adapted here since our tracks are
grouped by *card* rather than by season, and some episodes split into two
tracks):

```
S1.3    <- season number . card number, colored per the podcast's configured palette
E18     <- episode number, white
```

A split episode's second-half track gets an amber half-width line along
the bottom row; the first half looks the same as an unsplit episode
(blank). Icons are transparent-background PNGs (Yoto's own recommendation
— pure black doesn't show on the player's screen).

## Cover art

Each card's cover (`metadata.cover.imageL`) is the podcast's own artwork
(fetched from the source feed's `<itunes:image>` URL, downloaded once and
cached locally) with that card's "S\<season>.\<card>" badge composited onto
a copy of it -- same look as the track icons, so cards are identifiable
from the cover alone in the Yoto app's card list, not just once you're
browsing chapters. Each card's badged cover is a separate upload (via
`POST /media/coverImage/user/me/upload`, raw file bytes this time rather
than a shared URL), cached per-card in the manifest.

The badge is placed horizontally centered, near the bottom: the app is
known to crop covers to a narrower portrait shape for display (trimming
left/right, keeping full height), so a centered-low badge stays inside
the visible area regardless of exactly how wide that crop ends up -- see
`icon_gen.apply_cover_badge`.

## Setup

1. **ffmpeg**: `brew install ffmpeg` (needs `ffmpeg` and `ffprobe` on PATH).
2. **Python deps**: `pip install -r requirements.txt`
3. **Yoto developer app**: register a free public app at
   [dashboard.yoto.dev](https://dashboard.yoto.dev/) with redirect URI:
   ```
   http://127.0.0.1:8787/callback
   ```
   Copy its client ID, then either:
   ```
   export YOTO_CLIENT_ID=<your client id>
   ```
   or write it to `secrets/config.json` (gitignored, never committed):
   ```json
   { "client_id": "<your client id>" }
   ```

## Usage

```
# List configured podcasts
python3 build_cards.py --list-podcasts

# Show the card plan (episode groupings, sizes) without downloading/uploading anything
python3 build_cards.py --podcast titans --season 1 --dry-run

# Do it for real -- opens a browser once to log into Yoto, then downloads,
# splits oversized episodes, uploads, and creates each card
python3 build_cards.py --podcast titans --season 1

# Safe to re-run any time -- already-uploaded tracks/icons and already-created
# cards are skipped automatically via .state/<podcast>-s<season>-manifest.json
python3 build_cards.py --podcast titans --season 1

# Only (re)do one card, e.g. after fixing something
python3 build_cards.py --podcast titans --season 1 --only-card 3

# Update an already-created card in place (e.g. it was made before cover
# art was added) instead of skipping it or creating a duplicate
python3 build_cards.py --podcast titans --season 1 --only-card 3 --force-recreate

# Force a genuine new card (new cardId) even if this card number was
# already created before -- useful for isolating whether a problem is
# specific to an existing card's update history
python3 build_cards.py --podcast titans --season 1 --only-card 3 --as-new-card
```

Cards appear under **My Cards** in the Yoto app once created; you still
need to link a physical MYO card icon to each one in the app to play it on
a Yoto Player.

## Credits

The Yoto API isn't fully documented publicly, so `yoto_client.py`'s exact
request/response shapes (the required `sha256` query param on the
upload-URL request, the nested `transcodedInfo` fields in the transcode
poll response, the icon-upload endpoint/params, and the scopes each call
needs) were ground-truthed against
[xkjq/yoto-up](https://github.com/xkjq/yoto-up) (MIT licensed), a working
open-source Yoto client — thank you to its author. `icon_gen.py`'s bitmap
font, color palettes, and two-line layout are ported from
[bettin/yoto-podcast-icons](https://github.com/bettin/yoto-podcast-icons)
(MIT licensed), credit to its author.

## State

`.state/` (gitignored) holds, per podcast+season:
- `work/<podcast>-s<season>/` — downloaded and split m4a files, plus
  `icons/` for the generated icon PNGs
- `<podcast>-s<season>-manifest.json` — which tracks/icons are uploaded
  and which cards are created, so re-running the script doesn't redo work

Shared across all podcasts:
- `credentials.json` — your cached Yoto login token
