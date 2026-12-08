#!/usr/bin/env python3
"""Step 1: refresh data/imdb_films.csv from the public IMDb datasets.

Keeps every movie with >= MIN_VOTES votes, refreshes rating/votes for films
already in the file and adds films that crossed the threshold since last run.
"""
import csv
import os
import time

import pandas as pd

from config import IMDB_BASICS_URL, IMDB_IDS_CSV, IMDB_RATINGS_URL, MIN_VOTES

COLS = ["id", "imdb_rating", "votes_count"]


def with_retries(fn, attempts=4):
    for n in range(attempts):
        try:
            return fn()
        except Exception as exc:  # network hiccups
            if n == attempts - 1:
                raise
            wait = 5 * (n + 1)
            print(f"  download failed ({type(exc).__name__}), retrying in {wait}s")
            time.sleep(wait)


def load_movie_ids():
    def read():
        ids = []
        chunks = pd.read_csv(
            IMDB_BASICS_URL, sep="\t", na_values="\\N", dtype=str,
            usecols=["tconst", "titleType"], chunksize=1_000_000, quoting=csv.QUOTE_NONE,
        )
        for chunk in chunks:
            ids.append(chunk.loc[chunk["titleType"] == "movie", "tconst"])
        return set(pd.concat(ids))
    return with_retries(read)


def main():
    print("Downloading IMDb datasets...")
    movie_ids = load_movie_ids()
    ratings = with_retries(
        lambda: pd.read_csv(IMDB_RATINGS_URL, sep="\t", na_values="\\N")
    )

    fresh = ratings[ratings["tconst"].isin(movie_ids) & (ratings["numVotes"] >= MIN_VOTES)]
    fresh = fresh.rename(columns={"tconst": "id", "averageRating": "imdb_rating", "numVotes": "votes_count"})[COLS]
    print("Films in IMDb with enough votes:", len(fresh))

    if IMDB_IDS_CSV.exists():
        old = pd.read_csv(IMDB_IDS_CSV, usecols=COLS, dtype={"id": str})
        print("Existing films in CSV:", len(old))
    else:
        old = pd.DataFrame(columns=COLS)
        print("Creating new CSV.")

    # fresh data wins; keep older rows that are not in the fresh data
    combined = pd.concat([fresh, old[~old["id"].isin(fresh["id"])]], ignore_index=True)
    combined = combined.drop_duplicates(subset="id", keep="first")
    combined = combined.sort_values(["votes_count", "id"], ascending=[False, True])

    IMDB_IDS_CSV.parent.mkdir(parents=True, exist_ok=True)
    tmp = str(IMDB_IDS_CSV) + ".tmp"
    combined.to_csv(tmp, index=False)
    os.replace(tmp, IMDB_IDS_CSV)

    print(f"Done. Total films: {len(combined)} (added {len(combined) - len(old)})")


if __name__ == "__main__":
    main()
