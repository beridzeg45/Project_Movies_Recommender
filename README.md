# Movie Recommendation System

Pick a movie, get the most similar films. Static website on **GitHub Pages**, data refreshed by **GitHub Actions**.

```
IMDb datasets ──► scripts/fetch_imdb_ids.py ──► data/imdb_films.csv      (films with ≥ 10,000 votes)
TMDB API      ──► scripts/fetch_tmdb.py     ──► data/movies_data.csv     (genres, keywords, director, poster…)
                  scripts/build_site_data.py ─► docs/data/movies.json    (top-20 similar films per film)
                                                docs/index.html + app.js (the website)
```

Similarity = TF-IDF + cosine similarity over weighted tags (genres, director, keywords, non-English
original language). Weights live in `scripts/config.py`. Only the top 20 neighbours per film are
stored, so the website is a few MB instead of a 12,000 × 12,000 matrix.

## One-time setup

1. **Push this folder to a new GitHub repository** (branch `main`).
2. **Add your TMDB key as a secret:** repo → *Settings → Secrets and variables → Actions → New repository secret*
   → name `TMDB_KEY`, value = your TMDB v3 API key. Never put the key in code or notebooks.
3. **Enable Pages:** *Settings → Pages → Build and deployment → Source: **GitHub Actions***.
4. **Run it:** *Actions → "Update data & site" → Run workflow*.
   The first run fetches the films that are still missing, so it takes a while
   (if it hits the time budget it saves progress and the next run continues).
5. Your site: `https://<your-username>.github.io/<repo-name>/`

After that it runs automatically every Monday (edit the `cron` line in `.github/workflows/update.yml`).
Pushing changes to `docs/` or the similarity code redeploys the site without scraping.

## Run locally

```bash
pip install -r requirements.txt
export TMDB_KEY=your_key            # Windows PowerShell: $env:TMDB_KEY="your_key"
python scripts/fetch_imdb_ids.py    # optional: refresh the film list
python scripts/fetch_tmdb.py        # optional: fetch missing movies (resumable)
python scripts/build_site_data.py   # builds docs/data/movies.json
python -m http.server -d docs 8000  # open http://localhost:8000
```

## Notes

- `data/tmdb_not_found.txt` lists IMDb ids TMDB doesn't know; they are skipped on later runs (delete the file to retry them).
- Change recommendation behaviour in `scripts/config.py` (`WEIGHTS`, `TOP_N`).
- Attribution: this product uses the TMDB API but is not endorsed or certified by TMDB (shown in the site footer).
  Ratings come from the IMDb non-commercial datasets, which are for personal/non-commercial use.
