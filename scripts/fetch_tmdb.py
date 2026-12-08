#!/usr/bin/env python3
"""Step 2: enrich data/movies_data.csv with TMDB data (resumable).

Needs the TMDB API key in the TMDB_KEY environment variable
(a GitHub Actions secret in the workflow, or a local .env / shell variable).
"""
import argparse
import os
import sys
import threading
import time
from concurrent.futures import ThreadPoolExecutor

import pandas as pd
import requests

from config import IMDB_IDS_CSV, MOVIES_CSV, NOT_FOUND_TXT, POSTER_BASE, TMDB_URL

COLUMNS = [
    "imdb_id", "title", "original_title", "release_year", "original_language",
    "genres", "keywords", "director", "poster", "imdb_rating", "imdb_votes",
]

_local = threading.local()


class TMDBError(Exception):
    pass


class AuthError(TMDBError):
    pass


def _session():
    if not hasattr(_local, "s"):
        _local.s = requests.Session()
    return _local.s


def tmdb_get(path, params, key):
    """GET with retries. Error messages never contain the URL (it holds the key)."""
    params = {"api_key": key, **params}
    for attempt in range(6):
        try:
            r = _session().get(f"{TMDB_URL}{path}", params=params, timeout=30)
        except requests.RequestException:
            time.sleep(1 + attempt)
            continue
        if r.status_code == 429:
            time.sleep(int(r.headers.get("Retry-After", 5)) + 1)
            continue
        if r.status_code >= 500:
            time.sleep(1 + attempt)
            continue
        if r.status_code == 401:
            raise AuthError("TMDB rejected the API key (HTTP 401)")
        if r.status_code == 404:
            return None
        if not r.ok:
            raise TMDBError(f"HTTP {r.status_code} on {path}")
        return r.json()
    raise TMDBError(f"gave up on {path} after retries")


def get_movie(imdb_id, key):
    """Return a dict, or None if TMDB has no movie for this IMDb id."""
    found = tmdb_get(f"/find/{imdb_id}", {"external_source": "imdb_id"}, key)
    results = (found or {}).get("movie_results", [])
    if not results:
        return None

    m = tmdb_get(f"/movie/{results[0]['id']}", {"append_to_response": "credits,keywords"}, key)
    if not m:
        return None

    directors = [
        p["name"] for p in m.get("credits", {}).get("crew", []) if p.get("job") == "Director"
    ]
    release_date = m.get("release_date") or ""
    return {
        "imdb_id": imdb_id,
        "title": m.get("title"),
        "original_title": m.get("original_title"),
        "release_year": int(release_date[:4]) if release_date[:4].isdigit() else None,
        "original_language": m.get("original_language"),
        "genres": [g["name"] for g in m.get("genres", [])],
        "keywords": [k["name"] for k in m.get("keywords", {}).get("keywords", [])],
        "director": directors,
        "poster": POSTER_BASE + m["poster_path"] if m.get("poster_path") else None,
    }


def fetch_one(imdb_id, key):
    try:
        return imdb_id, get_movie(imdb_id, key), None
    except AuthError:
        raise
    except Exception as exc:
        return imdb_id, None, str(exc)


def save_atomic(df, path):
    tmp = str(path) + ".tmp"
    df.to_csv(tmp, index=False)
    os.replace(tmp, path)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--max-minutes", type=float, default=300, help="stop fetching after this long")
    ap.add_argument("--workers", type=int, default=5)
    ap.add_argument("--chunk", type=int, default=100)
    args = ap.parse_args()

    key = os.environ.get("TMDB_KEY", "").strip()
    if not key:
        sys.exit("TMDB_KEY is not set. Add it as a GitHub secret (or export it locally).")

    # ---- ids / ratings from step 1 ----
    films = pd.read_csv(IMDB_IDS_CSV, dtype={"id": str}).dropna(subset=["id"])
    films = films.drop_duplicates(subset="id").sort_values("id")
    rating_map = films.set_index("id")["imdb_rating"].to_dict()
    votes_map = films.set_index("id")["votes_count"].to_dict()
    imdb_ids = films["id"].tolist()
    print("IMDb IDs loaded:", len(imdb_ids))

    # ---- existing enriched data; refresh rating/votes ----
    MOVIES_CSV.parent.mkdir(parents=True, exist_ok=True)
    if MOVIES_CSV.exists():
        df = pd.read_csv(MOVIES_CSV, dtype={"imdb_id": str}).reindex(columns=COLUMNS)
    else:
        df = pd.DataFrame(columns=COLUMNS)
    df["imdb_rating"] = df["imdb_id"].map(rating_map).fillna(df["imdb_rating"])
    df["imdb_votes"] = df["imdb_id"].map(votes_map).fillna(df["imdb_votes"])
    save_atomic(df, MOVIES_CSV)

    existing = set(df["imdb_id"].dropna())
    not_found = set(NOT_FOUND_TXT.read_text().split()) if NOT_FOUND_TXT.exists() else set()
    todo = [i for i in imdb_ids if i not in existing and i not in not_found]
    print(f"Already have {len(existing)}, skipping {len(not_found)} not on TMDB, to fetch: {len(todo)}")

    deadline = time.monotonic() + args.max_minutes * 60
    done = 0
    failures = 0
    with ThreadPoolExecutor(max_workers=args.workers) as pool:
        for start in range(0, len(todo), args.chunk):
            if time.monotonic() > deadline:
                print("Time budget reached - stopping; the next run continues from here.")
                break
            batch = todo[start:start + args.chunk]
            try:
                results = list(pool.map(lambda i: fetch_one(i, key), batch))
            except AuthError as exc:
                sys.exit(str(exc))

            rows, missing = [], []
            for imdb_id, movie, err in results:
                if err:
                    failures += 1
                    print(f"  failed {imdb_id}: {err}")
                elif movie is None:
                    missing.append(imdb_id)
                else:
                    movie["imdb_rating"] = rating_map.get(imdb_id)
                    movie["imdb_votes"] = votes_map.get(imdb_id)
                    rows.append(movie)

            if rows:
                pd.DataFrame(rows, columns=COLUMNS).to_csv(MOVIES_CSV, mode="a", header=False, index=False)
            if missing:
                with open(NOT_FOUND_TXT, "a") as f:
                    f.write("\n".join(missing) + "\n")

            done += len(batch)
            print(f"Processed {done}/{len(todo)} (saved {len(rows)}, not on TMDB {len(missing)})", flush=True)

    print(f"Finished. Failed this run (will retry next time): {failures}")


if __name__ == "__main__":
    main()
