#!/usr/bin/env python3
"""
Rename already-created MYO cards in place so their card numbers are
zero-padded ("... Card 1 (...)" -> "... Card 01 (...)").

Why: the Yoto app lists playlists alphabetically, so unpadded titles sort
Card 1, Card 10, Card 11, ..., Card 2. build_cards.py zero-pads new cards;
this fixes the ones made before that change.

Title-only and non-destructive: for each card in the .state/*-manifest.json
files, it GETs the card's *live* content from the Yoto API, changes nothing
but `title`, and POSTs it back with the same cardId -- no audio, icons,
covers or chapters are re-uploaded or rebuilt, and the card's ID (and so
any physical card linked to it) stays the same. The manifest's stored
title is updated to match.

Dry run by default; pass --apply to actually rename.

    python3 retitle_cards.py                         # show planned renames
    python3 retitle_cards.py --apply                 # rename everything
    python3 retitle_cards.py --apply --manifest sneak-attack-s1
"""
from __future__ import annotations

import argparse
import glob
import json
import os
import re

from yoto_auth import get_access_token
from yoto_client import API_BASE, YotoClient

HERE = os.path.dirname(os.path.abspath(__file__))
STATE_DIR = os.path.join(HERE, ".state")

CARD_NUM = re.compile(r"\bCard (\d+)\b")
# Server-managed fields returned by GET /content/{id} that aren't part of
# the create/update payload.
READ_ONLY_FIELDS = ("createdAt", "updatedAt", "userId")


def padded(title: str) -> str:
    return CARD_NUM.sub(lambda m: f"Card {int(m.group(1)):02d}", title, count=1)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--apply", action="store_true", help="Actually rename (default: dry run).")
    ap.add_argument("--manifest", action="append",
                    help="Only this manifest, by name without '-manifest.json' (e.g. sneak-attack-s1). Repeatable.")
    args = ap.parse_args()

    paths = sorted(glob.glob(os.path.join(STATE_DIR, "*-manifest.json")))
    if args.manifest:
        wanted = {f"{m}-manifest.json" for m in args.manifest}
        paths = [p for p in paths if os.path.basename(p) in wanted]

    client = YotoClient(get_access_token()) if args.apply else None
    renamed = 0
    for path in paths:
        with open(path) as f:
            manifest = json.load(f)
        for key, card in sorted(manifest.get("cards", {}).items(), key=lambda kv: kv[0]):
            old_title, card_id = card.get("title", ""), card.get("cardId")
            if not card_id:
                continue
            new_title = padded(old_title)
            if not args.apply:
                if new_title != old_title:
                    print(f"[dry run] {card_id}: {old_title!r} -> {new_title!r}")
                    renamed += 1
                continue

            resp = client.session.get(f"{API_BASE}/content/{card_id}")
            resp.raise_for_status()
            live = resp.json()["card"]
            live_title = live.get("title", "")
            new_title = padded(live_title)
            if new_title != live_title:
                payload = {k: v for k, v in live.items() if k not in READ_ONLY_FIELDS}
                payload["title"] = new_title
                payload["cardId"] = card_id
                client.create_or_update_content(payload)
                print(f"Renamed {card_id}: {live_title!r} -> {new_title!r}")
                renamed += 1
            if card.get("title") != new_title:
                card["title"] = new_title
                with open(path, "w") as f:
                    json.dump(manifest, f, indent=2)

    verb = "renamed" if args.apply else "would be renamed"
    print(f"\n{renamed} card(s) {verb}.")


if __name__ == "__main__":
    main()
