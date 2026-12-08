"""Shared settings for the whole pipeline. Edit the values here."""
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = ROOT / "data"
SITE_DATA_DIR = ROOT / "docs" / "data"

IMDB_IDS_CSV = DATA_DIR / "imdb_films.csv"          # id, imdb_rating, votes_count
MOVIES_CSV = DATA_DIR / "movies_data.csv"           # enriched with TMDB data
NOT_FOUND_TXT = DATA_DIR / "tmdb_not_found.txt"     # IMDb ids TMDB doesn't know (skipped on later runs)

# ---- IMDb datasets ----
IMDB_BASICS_URL = "https://datasets.imdbws.com/title.basics.tsv.gz"
IMDB_RATINGS_URL = "https://datasets.imdbws.com/title.ratings.tsv.gz"
MIN_VOTES = 10_000
ADD_FROM_YEAR = 2025
ADD_TO_YEAR = 2030

# ---- TMDB ----
TMDB_URL = "https://api.themoviedb.org/3"
POSTER_BASE = "https://image.tmdb.org/t/p/w500"

# ---- Similarity ----
# How many times each group of tags is repeated before TF-IDF (higher = matters more).
WEIGHTS = {
    "genres": 10,
    "director": 5,
    "keywords": 3,
    "original_language": 10,   # only non-English languages are used as a tag
}
TOP_N = 20                 # neighbours stored per movie
SIMILAR_TAGS_FROM = 10     # "Similar tags" are counted over this many top recommendations
SIMILAR_TAGS_COUNT = 16
