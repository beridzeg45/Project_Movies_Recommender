#!/usr/bin/env python3
"""Step 3: build the files the website uses.

Reads data/movies_data.csv, builds the weighted tags, computes TF-IDF cosine
similarity and keeps only the TOP_N most similar movies per film.
Output: docs/data/movies.json  (movies + neighbours + similar tags in one file,
so the page can never mix data from two different builds).
"""
import ast
import json
import re
import time
from collections import Counter
from datetime import datetime, timezone

import numpy as np
import pandas as pd
from sklearn.feature_extraction.text import TfidfVectorizer

from config import (
    MOVIES_CSV, POSTER_BASE, SIMILAR_TAGS_COUNT, SIMILAR_TAGS_FROM,
    SITE_DATA_DIR, TOP_N, WEIGHTS,
)

LANG_NAMES = {
    "ar": "Arabic", "bn": "Bengali", "cn": "Cantonese", "cs": "Czech", "da": "Danish",
    "de": "German", "el": "Greek", "en": "English", "es": "Spanish", "fa": "Persian",
    "fi": "Finnish", "fr": "French", "he": "Hebrew", "hi": "Hindi", "hu": "Hungarian",
    "id": "Indonesian", "is": "Icelandic", "it": "Italian", "ja": "Japanese", "ka": "Georgian",
    "ko": "Korean", "ml": "Malayalam", "nl": "Dutch", "no": "Norwegian", "pl": "Polish",
    "pt": "Portuguese", "ro": "Romanian", "ru": "Russian", "sv": "Swedish", "ta": "Tamil",
    "te": "Telugu", "th": "Thai", "tr": "Turkish", "uk": "Ukrainian", "vi": "Vietnamese",
    "zh": "Mandarin", "xx": "No spoken language",
}


def parse_list(value):
    """CSV cells hold Python-list strings like "['Drama', 'War']"."""
    if isinstance(value, (list, tuple)):
        items = value
    elif isinstance(value, str) and value.strip():
        try:
            items = ast.literal_eval(value)
        except (ValueError, SyntaxError):
            return []
        if not isinstance(items, (list, tuple)):
            return []
    else:
        return []
    out = []
    for item in items:
        text = re.sub(r"\s+", " ", str(item).replace("|", " ")).strip()
        if text:
            out.append(text)
    return out


def split_pipe(doc):
    return doc.split("|")


def tag_groups(row):
    lang = row["original_language"]
    lang_tags = [] if pd.isna(lang) or lang in ("en", "") else [LANG_NAMES.get(lang, str(lang))]
    return {
        "genres": row["genres"],
        "director": row["director"],
        "keywords": row["keywords"],
        "original_language": lang_tags,
    }


def build_tags(row):
    groups = tag_groups(row)
    parts = []
    for col, weight in WEIGHTS.items():
        parts.extend(groups[col] * weight)      # repeating a tag = giving it more weight
    return "|".join(parts)


def unique_tags(row):
    groups = tag_groups(row)
    seen = {}
    for col in WEIGHTS:
        for tag in groups[col]:
            seen.setdefault(tag, None)
    return list(seen)


def top_neighbours(X, votes, k, chunk=500):
    """Top-k most similar rows for every row (cosine; X is L2-normalised)."""
    n = X.shape[0]
    k = min(k, n - 1)
    if k <= 0:
        return np.zeros((n, 0), dtype=np.int32)
    pop = np.log1p(votes.astype(float))
    pop = pop / pop.max() if pop.max() > 0 else pop
    XT = X.T.tocsr()
    out = np.zeros((n, k), dtype=np.int32)
    for start in range(0, n, chunk):
        end = min(start + chunk, n)
        S = (X[start:end] @ XT).toarray()
        S[np.arange(end - start), np.arange(start, end)] = -1.0   # never recommend itself
        S += 1e-6 * pop[None, :]                                 # tie-break: more popular first
        idx = np.argpartition(-S, k - 1, axis=1)[:, :k]
        rows = np.arange(end - start)[:, None]
        order = np.argsort(-S[rows, idx], axis=1)
        out[start:end] = idx[rows, order]
    return out


def main():
    t0 = time.time()
    df = pd.read_csv(MOVIES_CSV, dtype={"imdb_id": str})
    df = df.dropna(subset=["imdb_id", "title"]).drop_duplicates(subset="imdb_id")
    df["imdb_votes"] = df["imdb_votes"].fillna(0)
    df = df.sort_values(["imdb_votes", "imdb_id"], ascending=[False, True]).reset_index(drop=True)
    print("Movies:", len(df))

    for col in ("genres", "keywords", "director"):
        df[col] = df[col].apply(parse_list)

    df["all_tags"] = df.apply(build_tags, axis=1)
    tags_per_movie = df.apply(unique_tags, axis=1).tolist()

    vectorizer = TfidfVectorizer(tokenizer=split_pipe, token_pattern=None)
    X = vectorizer.fit_transform(df["all_tags"])
    print("TF-IDF matrix:", X.shape)

    neighbours = top_neighbours(X, df["imdb_votes"].to_numpy(), TOP_N)

    movies, recs = [], []
    for i, row in df.iterrows():
        poster = row["poster"] if isinstance(row["poster"], str) else ""
        if poster.startswith(POSTER_BASE):
            poster = poster[len(POSTER_BASE):]
        year = int(row["release_year"]) if pd.notna(row["release_year"]) else 0
        rating = round(float(row["imdb_rating"]), 1) if pd.notna(row["imdb_rating"]) else 0
        original = row["original_title"] if isinstance(row["original_title"], str) else ""
        movies.append([
            row["imdb_id"], row["title"], year, poster, rating, int(row["imdb_votes"]),
            original if original != row["title"] else "",
        ])

        counts = Counter()
        for j in neighbours[i][:SIMILAR_TAGS_FROM]:
            counts.update(tags_per_movie[j])
        similar = [tag for tag, _ in counts.most_common(SIMILAR_TAGS_COUNT)]
        recs.append([neighbours[i].tolist(), similar])

    payload = {
        "generated": datetime.now(timezone.utc).strftime("%Y-%m-%d"),
        "movies": movies,
        "recs": recs,
    }
    SITE_DATA_DIR.mkdir(parents=True, exist_ok=True)
    out = SITE_DATA_DIR / "movies.json"
    out.write_text(json.dumps(payload, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    print(f"Wrote {out} ({out.stat().st_size / 1e6:.1f} MB) in {time.time() - t0:.0f}s")


if __name__ == "__main__":
    main()
