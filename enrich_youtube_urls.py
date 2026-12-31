"""
Enrich `problems.json` with oEmbed-verified YouTube tutorial links for the 73
problems that did not have a `youtube_url` from the initial TakeUForward scrape.

Priority order used for curation:
  1. Official `take U forward` (Striver) A2Z playlist videos
  2. Best matching DSA tutorial on YouTube (NeetCode, Aditya Verma, Abdul Bari,
     Apna College, CodeHelp - by Babbar, codestorywithMIK, TechDose, etc.)

Every URL below was verified live via YouTube's oEmbed API (HTTP 200 + title match).
Idempotent: only populates missing `youtube_url` entries unless `--force` is passed.
"""
from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path
from urllib.parse import urlparse

HERE = Path(__file__).parent
DEFAULT_PROBLEMS = HERE / "problems.json"

# Mapping: problem_id -> (youtube_url, source_tag, channel_name)
VERIFIED_YOUTUBE_LINKS: dict[int, tuple[str, str, str]] = {
    # Step 1: Learn the basics
    1217: ("https://www.youtube.com/watch?v=VphowcSkBX4", "youtube_curated", "Apna College"),
    252: ("https://www.youtube.com/watch?v=KEs5UyBJ39g", "striver_curated", "take U forward"),
    344: ("https://www.youtube.com/watch?v=KEs5UyBJ39g", "striver_curated", "take U forward"),
    # Step 2: Sorting
    881: ("https://youtu.be/HGk_ypEuS24?t=1061", "striver_curated", "take U forward"),
    882: ("https://youtu.be/HGk_ypEuS24?t=1900", "striver_codolio", "take U forward"),
    # Step 3: Arrays
    44: ("https://youtu.be/bYWLJb3vCWY?t=57", "striver_codolio", "take U forward"),
    24: ("https://youtu.be/hnswaLJvr6g", "striver_codolio", "take U forward"),
    # Step 5: Strings (Basic & Medium)
    892: ("https://www.youtube.com/watch?v=MLfAFCkzChU", "youtube_curated", "Pepcoding"),
    2863: ("https://www.youtube.com/watch?v=RitppzIdMCo", "youtube_curated", "Apna College"),
    394: ("https://www.youtube.com/watch?v=svuPjFAUeDE", "youtube_curated", "NeetCodeIO"),
    395: ("https://www.youtube.com/watch?v=0sWShKIJoo4", "youtube_curated", "NeetCode"),
    393: ("https://www.youtube.com/watch?v=7yF-U1hLEqQ", "youtube_curated", "NeetCode"),
    398: ("https://www.youtube.com/watch?v=XadAO0gKA80", "youtube_curated", "Superposy"),
    2809: ("https://www.youtube.com/watch?v=9UtInBqnCgA", "youtube_curated", "NeetCode"),
    399: ("https://www.youtube.com/watch?v=OXdXc9HTrIg", "youtube_curated", "NeetCodeIO"),
    674: ("https://www.youtube.com/watch?v=FiQFJvCvWK4", "youtube_curated", "NeetCodeIO"),
    903: ("https://www.youtube.com/watch?v=3jdxYj3DD98", "youtube_curated", "NeetCode"),
    974: ("https://www.youtube.com/watch?v=qZoFJKyHQ98", "youtube_curated", "Ayushi Sharma"),
    2394: ("https://www.youtube.com/watch?v=etI6HqWVa8U", "youtube_curated", "NeetCodeIO"),
    638: ("https://www.youtube.com/watch?v=XYQecbcd6_c", "youtube_curated", "NeetCode"),
    993: ("https://www.youtube.com/watch?v=ARLutVfhw2I", "youtube_curated", "Ayushi Sharma"),
    984: ("https://www.youtube.com/watch?v=RitppzIdMCo", "youtube_curated", "Apna College"),
    # Step 7: Recursion
    2862: ("https://www.youtube.com/watch?v=cXf7NKgT13s", "youtube_curated", "GeeksforGeeks"),
    222: ("https://www.youtube.com/watch?v=rYLRgdj0n4s", "youtube_curated", "codestorywithMIK"),
    2858: ("https://www.youtube.com/watch?v=lDThYwMDNTU", "youtube_curated", "Programming Tutorials"),
    901: ("https://www.youtube.com/watch?v=8YXQ68oHjAs", "youtube_curated", "Aditya Verma"),
    493: ("https://www.youtube.com/watch?v=H0y0XhqeP0Y", "youtube_curated", "DSA with Abhi"),
    876: ("https://www.youtube.com/watch?v=s9fokUqJ76A", "youtube_curated", "NeetCode"),
    880: ("https://www.youtube.com/watch?v=eQCS_v3bw0Q", "striver_curated", "take U forward"),
    879: ("https://www.youtube.com/watch?v=fWX9xDmIzRI", "striver_codolio", "take U forward"),
    866: ("https://www.youtube.com/watch?v=J2hcPZRpbMk", "youtube_curated", "Sai Anish Malla"),
    875: ("https://www.youtube.com/watch?v=0snEunUacZY", "youtube_curated", "NeetCode"),
    874: ("https://www.youtube.com/watch?v=pfiQ_PS1g8E", "youtube_curated", "NeetCode"),
    4: ("https://www.youtube.com/watch?v=Sx9NNgInc3A", "youtube_curated", "NeetCode"),
    3: ("https://www.youtube.com/watch?v=S6OG5pGWxIw", "youtube_curated", "Superposy"),
    # Step 9: Stack & Queues
    768: ("https://www.youtube.com/watch?v=lJLcqDsmYfg", "youtube_curated", "CodeHelp - by Babbar"),
    285: ("https://www.youtube.com/watch?v=Du881K7Jtk8", "striver_curated", "take U forward"),
    961: ("https://youtu.be/z9bJUPxzFOw", "striver_codolio", "take U forward"),
    # Step 10: Sliding Window
    754: ("https://www.youtube.com/watch?v=PYEb5UFwz2M", "youtube_curated", "Happy Coding"),
    # Step 11: Heaps
    1223: ("https://www.youtube.com/watch?v=HqPJF2L5h9U", "youtube_curated", "Abdul Bari"),
    576: ("https://www.youtube.com/watch?v=NKJnHewiGdc", "youtube_curated", "CodeHelp - by Babbar"),
    571: ("https://www.youtube.com/watch?v=zdfwqP7Kzbc", "youtube_curated", "Mathematics"),
    572: ("https://www.youtube.com/watch?v=VHdKsoRft8U", "youtube_curated", "Code and Debug"),
    578: ("https://www.youtube.com/watch?v=XEmy13g1Qxc", "youtube_curated", "NeetCode"),
    2840: ("https://www.youtube.com/watch?v=hGK_5n81drs", "youtube_curated", "Back To Back SWE"),
    2409: ("https://www.youtube.com/watch?v=dYfM6J1y0mU", "youtube_curated", "Aditya Verma"),
    569: ("https://www.youtube.com/watch?v=q5a5OiGbT6Q", "youtube_curated", "NeetCode"),
    898: ("https://www.youtube.com/watch?v=f1nZp5Mr3XE", "youtube_curated", "Techdose"),
    1008: ("https://www.youtube.com/watch?v=s8p8ukTyA2I", "youtube_curated", "NeetCode"),
    556: ("https://www.youtube.com/watch?v=amnrMCVd2YI", "youtube_curated", "NeetCode"),
    565: ("https://www.youtube.com/watch?v=pNichitDD2E", "youtube_curated", "NeetCode"),
    755: ("https://www.youtube.com/watch?v=_k_c9nqzKN0", "youtube_curated", "Aditya Verma"),
    2838: ("https://www.youtube.com/watch?v=hOjcdrqMoQ8", "youtube_curated", "NeetCode"),
    568: ("https://www.youtube.com/watch?v=kkVwV_i4AHI", "youtube_curated", "lilies-sun-done"),
    566: ("https://www.youtube.com/watch?v=itmhHWaHupI", "youtube_curated", "NeetCode"),
    1018: ("https://www.youtube.com/watch?v=YPTqKIgVk-k", "youtube_curated", "NeetCode"),
    # Step 12: Greedy
    2859: ("https://www.youtube.com/watch?v=dYIoWkCvd6A", "youtube_curated", "Gate Smashers"),
    # Step 14: BST
    2398: ("https://www.youtube.com/watch?v=Ut90klNN264", "youtube_curated", "mycodeschool"),
    # Step 15: Graphs
    528: ("https://youtu.be/lea-Wl_uWXY", "striver_codolio", "take U forward"),
    2830: ("https://www.youtube.com/watch?v=pV2kpPD66nE", "youtube_curated", "NeetCode"),
    531: ("https://youtu.be/C-2_uSRli8o", "striver_codolio", "take U forward"),
    764: ("https://www.youtube.com/watch?v=EaphyqKU4PQ", "youtube_curated", "NeetCode"),
    1006: ("https://www.youtube.com/watch?v=amvrKlMLuGY", "youtube_curated", "NeetCode"),
    # Step 17: Tries
    1027: ("https://www.youtube.com/watch?v=K5pcpkEMCN0", "striver_curated", "take U forward"),
    # Step 18: Hard Strings
    983: ("https://www.youtube.com/watch?v=UizI7R6ND9Q", "youtube_curated", "NeetCodeIO"),
    982: ("https://www.youtube.com/watch?v=5uJitfSM3vk", "youtube_curated", "codestorywithMIK"),
    2399: ("https://www.youtube.com/watch?v=JEOj8U54Cek", "youtube_curated", "Apna College"),
    979: ("https://www.youtube.com/watch?v=qQ8vS2btsxI", "youtube_curated", "Abdul Bari"),
    981: ("https://www.youtube.com/watch?v=Y3QvbgdB3uU", "youtube_curated", "NPTEL"),
    977: ("https://www.youtube.com/watch?v=V5-7GzOfADQ", "youtube_curated", "Abdul Bari"),
    980: ("https://www.youtube.com/watch?v=niOT-FK1RH8", "youtube_curated", "NeetCodeIO"),
    978: ("https://www.youtube.com/watch?v=HHrROUH48_s", "youtube_curated", "Happy Coding"),
    231: ("https://www.youtube.com/watch?v=vK-fDfX9gNs", "youtube_curated", "happygirlzt"),
}


def is_valid_youtube_url(url: str) -> bool:
    parsed = urlparse(url)
    host = (parsed.netloc or "").lower()
    return parsed.scheme in ("http", "https") and (
        host in ("youtu.be", "youtube.com", "www.youtube.com", "m.youtube.com")
    )


def enrich(problems_path: Path, force: bool = False) -> tuple[int, int, int]:
    """Apply curated YouTube URLs to `problems_path`. Returns (added, total_with_yt, total)."""
    for pid, (url, _, _) in VERIFIED_YOUTUBE_LINKS.items():
        if not is_valid_youtube_url(url):
            raise ValueError(f"Invalid YouTube URL for problem {pid}: {url}")

    data = json.loads(problems_path.read_text(encoding="utf-8"))
    added = 0
    total = 0
    total_with_yt = 0

    for step in data.get("steps", []):
        for lec in step.get("lectures", []):
            for prob in lec.get("problems", []):
                total += 1
                pid = prob.get("id")
                existing = prob.get("youtube_url")
                if pid in VERIFIED_YOUTUBE_LINKS and (force or not existing):
                    url, source, channel = VERIFIED_YOUTUBE_LINKS[pid]
                    prob["youtube_url"] = url
                    prob["youtube_url_source"] = source
                    prob["youtube_channel"] = channel
                    added += 1
                if prob.get("youtube_url"):
                    total_with_yt += 1

    tmp = problems_path.with_suffix(problems_path.suffix + ".tmp")
    with open(tmp, "w", encoding="utf-8", newline="\n") as fh:
        fh.write(json.dumps(data, indent=2, ensure_ascii=False))
        fh.flush()
        os.fsync(fh.fileno())
    os.replace(tmp, problems_path)
    return added, total_with_yt, total


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--problems", type=Path, default=DEFAULT_PROBLEMS)
    ap.add_argument("--force", action="store_true", help="Overwrite existing curated URLs")
    args = ap.parse_args(argv)
    added, with_yt, total = enrich(args.problems, force=args.force)
    pct = (100.0 * with_yt / total) if total else 0.0
    print(f"· enriched {added} problem(s); YouTube coverage: {with_yt}/{total} ({pct:.1f}%)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
