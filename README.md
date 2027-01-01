# Bryan Cheang

Academic website for Bryan Cheang, published at [https://bryancheang.github.io](https://bryancheang.github.io).

The pages are generated from a single bibliography and a few small data files. There is no stock theme.

## Theme tokens

Colours, font families and weights live in `assets/css/tokens.css`. The chosen scheme is pearl grey, claret and charcoal, with Spectral and Hanken Grotesk. Layout lives in `assets/css/site.css` and reads those tokens. The font files are in `assets/fonts/`.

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
   - `tags = {Development, Political Economy}` — one or more of `Development`, `Political Economy`, and `Liberalism and Political Theory`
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

## Add a media item

Open `data/talks.json` and add the item to the relevant section, with the date, title, and link. Optional fields are `speakers` and `detail`. A YouTube link is shown as a click-to-load video. Any other link stays a plain link. The Hayek Programme section is split into Public lectures, Webinars, and Conferences and workshops. The IEA section currently shows one video. Earlier IEA items are kept in `hidden_items` in the same file and are not published. Move an item back into `items` to restore it. The old `/talks/` address redirects to `/media/`.

## Contact details

The four contact cards are listed in `data/site.json` under `contact`. Change a label, the visible text, or the URL there, then rebuild.

## Curriculum vitae

The CV page is kept in `build.py` but is not published. To restore it:

1. Set `"cv_published": true` in `data/site.json`.
2. Add `{"href": "/cv/", "label": "CV"}` to the `nav` list in the same file.
3. Run `python3 build.py`.

The page is then written to `_site/cv/` and included in the sitemap.

## Writing

The Writing page is kept in `build.py` but is not published. Policy papers remain on the Research page. To restore Writing:

1. Set `"writing_published": true` in `data/site.json`.
2. Add `{"href": "/writing/", "label": "Writing"}` to the `nav` list in the same file.
3. Run `python3 build.py`.

## Deployment

Pushes to `main` run `.github/workflows/pages.yml`, which builds the site and publishes it with GitHub Pages.

In the repository settings, Pages must use **GitHub Actions** as the source. If the live site still shows the old README page, open **Settings → Pages → Build and deployment → Source** and choose **GitHub Actions**.

## Content notes

Roles, the biography, and the publication list follow [bryancheang.com](https://bryancheang.com). Google Scholar, ORCID and PhilPeople are omitted because that site does not link them. The Institute of Economic Affairs is not named on that site, so it is not listed here.
