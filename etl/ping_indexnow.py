#!/usr/bin/env python3
from __future__ import annotations
"""
Notify IndexNow (Bing / ChatGPT Search / Yandex / Seznam) of fresh Kartesyo URLs
immediately after each Cloudflare Workers deployment.
"""

import json
import urllib.request

HOST = "kartesyo.com"
KEY = "krt2026indexnow8f4a9c2e7b1d6a3f"
KEY_LOCATION = f"https://{HOST}/{KEY}.txt"

CORE_URLS = [
    f"https://{HOST}/",
    f"https://{HOST}/mortgages/",
    f"https://{HOST}/insurance/",
    f"https://{HOST}/recalls/",
    f"https://{HOST}/blog/",
    f"https://{HOST}/llms.txt",
    f"https://{HOST}/llms-full.txt",
]


def main():
    payload = {
        "host": HOST,
        "key": KEY,
        "keyLocation": KEY_LOCATION,
        "urlList": CORE_URLS,
    }
    req = urllib.request.Request(
        "https://api.indexnow.org/indexnow",
        data=json.dumps(payload).encode("utf-8"),
        headers={
            "Content-Type": "application/json; charset=utf-8",
            "User-Agent": "KartesyoIndexNow/1.0",
        },
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=15) as resp:
            print(f"[indexnow] Submitted {len(CORE_URLS)} URLs -> HTTP {resp.status}")
    except Exception as e:
        # Never fail the daily publish pipeline if IndexNow has a transient blip
        print(f"[indexnow] Non-fatal warning: {e}")


if __name__ == "__main__":
    main()
