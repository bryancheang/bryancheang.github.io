# Bryan Cheang

Academic website for Bryan Cheang, published at [https://bryancheang.github.io](https://bryancheang.github.io).

The pages are generated from a single bibliography and a few small data files. There is no stock theme.

## Theme tokens

Colours, font families and weights live in `assets/css/tokens.css`. The present scheme is a neutral ivory and ink placeholder, held until a palette and font pairing are chosen. Layout, spacing and rules live in `assets/css/site.css` and read those tokens. To change the scheme, edit `assets/css/tokens.css` and, if the pairing changes, the matching `@font-face` files in `assets/fonts/`.

## Local preview

```bash
python3 build.py
python3 -m http.server --directory _site 4173
```

Open `http://127.0.0.1:4173`.

## Add a paper

1. Open `bibliography/papers.bib`.
2. Copy an existing entry of the same kind and give it a new key, for example `cheang2027example`.
3. Fill in the fields. Use `article` for a journal article, `book` for a book, `incollection` for a chapter, and `techreport` for a policy paper.
4. Optional fields:
   - `abstract` — shown behind an Abstract toggle
   - `pdf` — PDF link
   - `doi` — DOI link
   - `url` — publisher page
   - `keywords = {oa}` — marks the item as open access
   - `keywords = {selected}` — also lists it under Selected works on the home page
   - `cover = {filename.jpg}` — for a book, after placing the image in `assets/img/covers/`
5. Run `python3 build.py` and commit the bibliography change. The GitHub Actions workflow rebuilds the site.

## Add a news item

Open `data/news.json` and add an object at the top of the list:

```json
{
  "date": "2027-03-01",
  "text": "A short note, in British English."
}
```

Use `YYYY-MM-DD`, or `YYYY-MM` when only the month is known.

## Add a talk

Open `data/talks.json` and add the date, title, kind, host, and link.

## Deployment

Pushes to `main` run `.github/workflows/pages.yml`, which builds the site and publishes it with GitHub Pages.

In the repository settings, Pages must use **GitHub Actions** as the source. If the live site still shows the old README page, open **Settings → Pages → Build and deployment → Source** and choose **GitHub Actions**.

## Content notes

Roles, the biography, and the publication list follow [bryancheang.com](https://bryancheang.com). Google Scholar, ORCID and PhilPeople are omitted because that site does not link them. The Institute of Economic Affairs is not named on that site, so it is not listed here.
