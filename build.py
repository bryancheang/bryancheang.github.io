#!/usr/bin/env python3
"""Build the static site from bibliography/papers.bib and the files in data/."""

from __future__ import annotations

import html
import json
import re
import shutil
from pathlib import Path

ROOT = Path(__file__).resolve().parent
OUT = ROOT / "_site"

MONTHS = {
    "jan": "January", "feb": "February", "mar": "March", "apr": "April",
    "may": "May", "jun": "June", "jul": "July", "aug": "August",
    "sep": "September", "oct": "October", "nov": "November", "dec": "December",
}

GROUPS = [
    ("book", "Books"),
    ("article", "Articles"),
    ("incollection", "Chapters"),
    ("techreport", "Policy papers"),
]


def esc(value: str) -> str:
    return html.escape(value or "", quote=True)


def load_json(name: str):
    return json.loads((ROOT / "data" / name).read_text(encoding="utf-8"))


def parse_bib(text: str) -> list[dict]:
    entries = []
    i = 0
    while True:
        at = text.find("@", i)
        if at < 0:
            break
        match = re.match(r"@(\w+)\s*\{\s*([^,]+)\s*,", text[at:])
        if not match:
            i = at + 1
            continue
        kind, key = match.group(1).lower(), match.group(2).strip()
        pos = at + match.end()
        fields = {"ENTRYTYPE": kind, "ID": key}
        while pos < len(text):
            while pos < len(text) and text[pos] in " \t\r\n,":
                pos += 1
            if pos < len(text) and text[pos] == "}":
                pos += 1
                break
            fm = re.match(r"(\w+)\s*=\s*", text[pos:])
            if not fm:
                break
            pos += fm.end()
            value, pos = read_value(text, pos)
            fields[fm.group(1).lower()] = clean_tex(value)
        if kind != "comment":
            entries.append(fields)
        i = pos
    return entries


def read_value(text: str, pos: int) -> tuple[str, int]:
    if text[pos] == "{":
        depth = 0
        start = pos + 1
        while pos < len(text):
            if text[pos] == "{":
                depth += 1
            elif text[pos] == "}":
                depth -= 1
                if depth == 0:
                    return text[start:pos], pos + 1
            pos += 1
    if text[pos] == '"':
        pos += 1
        start = pos
        while pos < len(text) and text[pos] != '"':
            pos += 1
        return text[start:pos], pos + 1
    start = pos
    while pos < len(text) and text[pos] not in ",}":
        pos += 1
    return text[start:pos].strip(), pos


def clean_tex(value: str) -> str:
    value = value.replace("\\&", "&").replace("---", "—").replace("--", "–")
    value = value.replace("``", "“").replace("''", "”")
    value = value.replace("{\"o}", "ö").replace("{\\\"o}", "ö")
    value = re.sub(r"\s+", " ", value).strip()
    return value


def split_names(raw: str) -> list[str]:
    if not raw:
        return []
    parts = re.split(r"\s+and\s+", raw)
    names = []
    for part in parts:
        part = part.strip()
        if "," in part:
            last, first = [p.strip() for p in part.split(",", 1)]
            names.append(f"{first} {last}".strip())
        else:
            names.append(part)
    return names


def join_names(names: list[str]) -> str:
    if not names:
        return ""
    if len(names) == 1:
        return names[0]
    if len(names) == 2:
        return f"{names[0]} and {names[1]}"
    return ", ".join(names[:-1]) + f" and {names[-1]}"


def keywords(entry: dict) -> set[str]:
    return {k.strip().lower() for k in entry.get("keywords", "").split(",") if k.strip()}


def entry_tags(entry: dict) -> list[str]:
    return [t.strip() for t in entry.get("tags", "").split(",") if t.strip()]


def tag_slug(name: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")


def youtube_id(url: str) -> str:
    match = re.search(r"(?:v=|youtu\.be/|embed/)([A-Za-z0-9_-]{11})", url or "")
    return match.group(1) if match else ""


def year_of(entry: dict) -> int:
    try:
        return int(entry.get("year", "0"))
    except ValueError:
        return 0


def venue_line(entry: dict) -> str:
    kind = entry["ENTRYTYPE"]
    if kind == "article":
        bits = [entry.get("journal", "")]
        if entry.get("volume"):
            vol = entry["volume"]
            if entry.get("number"):
                vol += f"({entry['number']})"
            bits.append(vol)
        if entry.get("pages"):
            bits.append(entry["pages"])
        return ", ".join(b for b in bits if b)
    if kind == "book":
        bits = [entry.get("publisher", "")]
        if entry.get("note") and "forthcoming" in entry.get("note", "").lower():
            bits.append("Forthcoming")
        return " · ".join(b for b in bits if b)
    if kind == "incollection":
        bits = [f"In {entry.get('booktitle', '')}".strip()]
        if entry.get("publisher"):
            bits.append(entry["publisher"])
        if entry.get("pages"):
            bits.append(entry["pages"])
        return ", ".join(b for b in bits if b)
    bits = [entry.get("institution", "")]
    if entry.get("type"):
        bits.append(entry["type"])
    return " · ".join(b for b in bits if b)


def citation_text(entry: dict) -> str:
    names = split_names(entry.get("author") or entry.get("editor") or "")
    who = join_names(names)
    if entry.get("editor") and not entry.get("author"):
        who += ", ed" if len(names) == 1 else ", eds"
    year = entry.get("year", "")
    title = entry.get("title", "")
    kind = entry["ENTRYTYPE"]
    if kind == "article":
        cite = f"{who}. {year}. “{title}.” {entry.get('journal', '')}"
        if entry.get("volume"):
            cite += f" {entry['volume']}"
            if entry.get("number"):
                cite += f"({entry['number']})"
        if entry.get("pages"):
            cite += f": {entry['pages']}"
        cite += "."
    elif kind == "book":
        cite = f"{who}. {year}. {title}. {entry.get('publisher', '')}."
    elif kind == "incollection":
        cite = f"{who}. {year}. “{title}.” In {entry.get('booktitle', '')}"
        if entry.get("editor"):
            cite += f", edited by {join_names(split_names(entry['editor']))}"
        cite += f". {entry.get('publisher', '')}"
        if entry.get("pages"):
            cite += f", {entry['pages']}"
        cite += "."
    else:
        cite = f"{who}. {year}. {title}. {entry.get('institution', '')}."
    if entry.get("doi"):
        cite += f" https://doi.org/{entry['doi']}"
    return cite


def bibtex_block(entry: dict) -> str:
    skip = {"ENTRYTYPE", "ID", "keywords", "tags", "cover", "pdf"}
    lines = [f"@{entry['ENTRYTYPE']}{{{entry['ID']},"]
    for key, value in entry.items():
        if key in skip or not value:
            continue
        lines.append(f"  {key} = {{{value}}},")
    lines.append("}")
    return "\n".join(lines)


def venue_html(entry: dict) -> str:
    kind = entry["ENTRYTYPE"]
    if kind == "article":
        bits = [f"<i>{esc(entry.get('journal', ''))}</i>"]
        if entry.get("volume"):
            vol = esc(entry["volume"])
            if entry.get("number"):
                vol += f"({esc(entry['number'])})"
            bits.append(vol)
        if entry.get("pages"):
            bits.append(esc(entry["pages"]))
        return ", ".join(bits)
    if kind == "incollection":
        bits = [f"In <i>{esc(entry.get('booktitle', ''))}</i>"]
        if entry.get("volume"):
            bits.append(f"vol. {esc(entry['volume'])}")
        if entry.get("publisher"):
            bits.append(esc(entry["publisher"]))
        if entry.get("pages"):
            bits.append(f"pp. {esc(entry['pages'])}")
        return ", ".join(bits)
    if kind == "book":
        label = esc(entry.get("publisher", ""))
        if "forthcoming" in keywords(entry):
            label += ", forthcoming"
        return f"<i>{label}</i>"
    return esc(entry.get("institution", ""))


def links_for(entry: dict) -> str:
    items = []
    if entry.get("pdf"):
        items.append(f'<a href="{esc(entry["pdf"])}">PDF</a>')
    if entry.get("doi"):
        items.append(f'<a href="https://doi.org/{esc(entry["doi"])}">DOI</a>')
    items.append(f'<a href="/publications/{esc(entry["ID"])}/">Cite</a>')
    return '<span class="pub-links">' + '<span class="sep">·</span>'.join(items) + "</span>"


def tags_html(entry: dict) -> str:
    tags = entry_tags(entry)
    if not tags:
        return ""
    buttons = "".join(
        f'<button class="pub-tag" type="button" data-filter-tag="{esc(tag_slug(tag))}">{esc(tag)}</button>'
        for tag in tags
    )
    return f'<p class="pub-tags">{buttons}</p>'


def pub_entry(entry: dict, show_year: bool = True, compact: bool = False, show_tags: bool = False) -> str:
    names = join_names(split_names(entry.get("author") or ""))
    if entry.get("editor") and not entry.get("author"):
        names = join_names(split_names(entry["editor"])) + " (ed.)"
    year = f'<span class="yr">{esc(entry.get("year", ""))}</span>' if show_year else ""
    classes = []
    if not show_year:
        classes.append("flat")
    if show_tags:
        classes.append("pub-item")
    item_class = f' class="{" ".join(classes)}"' if classes else ""
    abstract = ""
    if entry.get("abstract") and not compact:
        abstract = (
            '<details class="abstract"><summary>Abstract</summary>'
            f'<p>{esc(entry["abstract"])}</p></details>'
        )
    attrs = ""
    tags_block = ""
    if show_tags:
        search = " ".join(
            part for part in (
                entry.get("title", ""),
                names,
                venue_line(entry),
                entry.get("year", ""),
                " ".join(entry_tags(entry)),
            ) if part
        )
        attrs = (
            f' data-type="{esc(entry["ENTRYTYPE"])}"'
            f' data-tags="{esc(" ".join(tag_slug(tag) for tag in entry_tags(entry)))}"'
            f' data-search="{esc(search.lower())}"'
        )
        tags_block = tags_html(entry)
    return f"""
    <li{item_class}{attrs}>
      {year}
      <div class="pt">
        <a class="ttl" href="/publications/{esc(entry['ID'])}/">{esc(entry.get('title', ''))}</a>
        <span class="authors">{esc(names)}</span>
        <span class="meta">{venue_html(entry)}</span>
        {tags_block}
        {links_for(entry)}
        {abstract}
      </div>
    </li>
    """


def layout(site: dict, title: str, body: str, path: str, extra_head: str = "", og_image: str = "") -> str:
    nav = []
    for item in site["nav"]:
        current = ' aria-current="page"' if path.rstrip("/") == item["href"].rstrip("/") or (path == "/" and item["href"] == "/") else ""
        nav.append(f'<a href="{item["href"]}"{current}>{esc(item["label"])}</a>')
    full_title = site["name"] if path == "/" else f"{title} · {site['name']}"
    canonical = site["url"].rstrip("/") + path
    return f"""<!DOCTYPE html>
<html lang="en-GB">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>{esc(full_title)}</title>
  <meta name="description" content="{esc(site['description'])}">
  <link rel="canonical" href="{esc(canonical)}">
  <meta property="og:title" content="{esc(full_title)}">
  <meta property="og:description" content="{esc(site['description'])}">
  <meta property="og:type" content="website">
  <meta property="og:url" content="{esc(canonical)}">
  <meta property="og:locale" content="en_GB">
  <meta property="og:image" content="{esc(site['url'])}{esc(og_image or '/assets/img/covers/debating-industrial-policy.jpg')}">
  <meta name="twitter:card" content="summary">
  <link rel="icon" href="/assets/img/favicon.svg" type="image/svg+xml">
  <link rel="stylesheet" href="/assets/css/tokens.css">
  <link rel="stylesheet" href="/assets/css/site.css">
  {extra_head}
</head>
<body>
  <a class="skip" href="#content">Skip to content</a>
  <header class="mast">
    <div class="wrap">
      <div class="in">
        <a class="brand" href="/" aria-label="Bryan Cheang, home">B.C.</a>
        <nav class="nav" aria-label="Primary">{''.join(nav)}</nav>
        <button class="burger" type="button" data-menu aria-expanded="false" aria-label="Menu"><i></i><i></i></button>
      </div>
    </div>
  </header>
  <main id="content">
    {body}
  </main>
  <footer class="foot">
    <div class="wrap">
      <div class="in">
        <span>© 2027 Bryan Cheang</span>
        <span><a href="https://www.linkedin.com/in/bryancheang/">LinkedIn</a><span class="dot">·</span><a href="https://x.com/bryancheang_">X</a></span>
      </div>
    </div>
  </footer>
  <script src="/assets/js/site.js"></script>
</body>
</html>
"""


def write(path: Path, content: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content, encoding="utf-8")


def scholar_meta(entry: dict) -> str:
    tags = [
        f'<meta name="citation_title" content="{esc(entry.get("title", ""))}">',
        f'<meta name="citation_publication_date" content="{esc(entry.get("year", ""))}">',
    ]
    for name in split_names(entry.get("author") or entry.get("editor") or ""):
        tags.append(f'<meta name="citation_author" content="{esc(name)}">')
    if entry.get("journal"):
        tags.append(f'<meta name="citation_journal_title" content="{esc(entry["journal"])}">')
    if entry.get("booktitle"):
        tags.append(f'<meta name="citation_inbook_title" content="{esc(entry["booktitle"])}">')
    if entry.get("publisher") or entry.get("institution"):
        tags.append(f'<meta name="citation_publisher" content="{esc(entry.get("publisher") or entry.get("institution"))}">')
    if entry.get("volume"):
        tags.append(f'<meta name="citation_volume" content="{esc(entry["volume"])}">')
    if entry.get("number"):
        tags.append(f'<meta name="citation_issue" content="{esc(entry["number"])}">')
    if entry.get("pages"):
        first = entry["pages"].split("--")[0].split("–")[0]
        tags.append(f'<meta name="citation_firstpage" content="{esc(first)}">')
    if entry.get("doi"):
        tags.append(f'<meta name="citation_doi" content="{esc(entry["doi"])}">')
    if entry.get("pdf"):
        tags.append(f'<meta name="citation_pdf_url" content="{esc(entry["pdf"])}">')
    if entry.get("abstract"):
        tags.append(f'<meta name="citation_abstract" content="{esc(entry["abstract"])}">')
    return "\n  ".join(tags)


def format_news_date(value: str) -> str:
    parts = value.split("-")
    if len(parts) == 2:
        return f"{MONTHS.get({'01':'jan','02':'feb','03':'mar','04':'apr','05':'may','06':'jun','07':'jul','08':'aug','09':'sep','10':'oct','11':'nov','12':'dec'}[parts[1]], parts[1])} {parts[0]}"
    year, month, day = parts
    month_name = MONTHS[{
        "01": "jan", "02": "feb", "03": "mar", "04": "apr", "05": "may", "06": "jun",
        "07": "jul", "08": "aug", "09": "sep", "10": "oct", "11": "nov", "12": "dec",
    }[month]]
    return f"{int(day)} {month_name} {year}"


def build() -> None:
    if OUT.exists():
        shutil.rmtree(OUT)
    OUT.mkdir()
    shutil.copytree(ROOT / "assets", OUT / "assets")

    site = load_json("site.json")
    news = load_json("news.json")
    talks = load_json("talks.json")
    endorsements = load_json("endorsements.json")
    entries = parse_bib((ROOT / "bibliography" / "papers.bib").read_text(encoding="utf-8"))
    interests = site["research_interests"]
    publication_tags = site["publication_tags"]
    allowed_tags = set(publication_tags)
    for entry in entries:
        tags = entry_tags(entry)
        if not tags:
            raise SystemExit(f"{entry['ID']} has no tags")
        unknown = [tag for tag in tags if tag not in allowed_tags]
        if unknown:
            raise SystemExit(f"{entry['ID']} has unknown tags: {', '.join(unknown)}")
    by_id = {e["ID"]: e for e in entries}
    entries_sorted = sorted(entries, key=lambda e: (-year_of(e), e.get("title", "")))

    featured = by_id[site["featured_book"]]
    selected = [by_id[k] for k in site["selected"] if k in by_id]

    news_html = "".join(
        f'<li><time datetime="{esc(item["date"])}">{esc(format_news_date(item["date"]))}</time><span>{esc(item["text"])}</span></li>'
        for item in news
    )
    selected_html = "".join(pub_entry(e, compact=True) for e in selected)
    interest_items = " ".join(
        (
            f'<span class="interest">{esc(item)}</span>'
            if index == len(interests) - 1
            else f'<span class="interest">{esc(item)} <span class="interest-sep" aria-hidden="true">·</span></span>'
        )
        for index, item in enumerate(interests)
    )
    slides = []
    dots = []
    for index, slide in enumerate(endorsements):
        subtitle = f'<p class="endorse-sub">{esc(slide["subtitle"])}</p>' if slide.get("subtitle") else ""
        quote = ""
        if slide.get("quote"):
            quote = (
                f'<blockquote class="endorse-quote"><p>{esc(slide["quote"])}</p>'
                f'<footer><span class="endorse-name">{esc(slide["name"])}</span>'
                f'<span class="endorse-role">{esc(slide["role"])}</span></footer></blockquote>'
            )
        hidden = "false" if index == 0 else "true"
        slides.append(f"""
        <article class="endorse-slide{' is-active' if index == 0 else ''}" aria-hidden="{hidden}" aria-roledescription="slide" aria-label="{index + 1} of {len(endorsements)}">
          <a class="endorse-cover" href="{esc(slide['href'])}"><img src="/assets/img/covers/{esc(slide['cover'])}" alt="Cover of {esc(slide['title'])}"></a>
          <div class="endorse-copy">
            <p class="endorse-meta">{esc(slide['publisher'])}</p>
            <h2 class="endorse-title">{esc(slide['title'])}</h2>
            {subtitle}
            {quote}
            <a class="endorse-link" href="{esc(slide['href'])}">View book</a>
          </div>
        </article>
        """)
        active = " is-active" if index == 0 else ""
        current = "true" if index == 0 else "false"
        dots.append(
            f'<button class="endorse-dot{active}" type="button" aria-label="Show endorsement {index + 1}" aria-current="{current}"></button>'
        )

    home = f"""
    <div class="wrap">
      <section class="hero">
        <div>
          <h1>Bryan Cheang</h1>
          <p class="pos">Academic political economist, London School of Economics</p>
          <div class="bio">
            <p>Bryan is the Director and Fellow of the LSE Hayek Programme at STICERD. He is also a Teaching Fellow at the School of Public Policy and the Department of Philosophy, Logic and Scientific Method. He received his PhD in Political Economy from King’s College London, where he is also Senior Fellow at the Centre for the Study of Governance and Society.</p>
            <p>He is currently also the Academic and Research Director at the Institute of Economic Affairs, one of the UK’s oldest think tanks.</p>
          </div>
        </div>
        <aside class="hero-side">
          <picture class="portrait">
            <source type="image/webp" srcset="/assets/img/bryan-cheang-334.webp 1x, /assets/img/bryan-cheang-668.webp 2x">
            <img src="/assets/img/bryan-cheang-334.jpg" srcset="/assets/img/bryan-cheang-668.jpg 2x" width="334" height="418" alt="Bryan Cheang">
          </picture>
        </aside>
      </section>
      <p class="interests">
        <span class="ilabel">Research interests</span>
        <span class="interest-list">{interest_items}</span>
      </p>
    </div>

    <section class="books-banner endorse" data-carousel aria-roledescription="carousel" aria-label="Book endorsements" tabindex="0">
      <div class="wrap">
        <div class="endorse-stage">{''.join(slides)}</div>
        <div class="endorse-controls">
          <button class="endorse-arrow" type="button" data-prev aria-label="Previous endorsement">Previous</button>
          <div class="endorse-dots">{''.join(dots)}</div>
          <button class="endorse-arrow" type="button" data-next aria-label="Next endorsement">Next</button>
        </div>
      </div>
    </section>

    <div class="wrap">
      <section class="section">
        <div class="shead"><p class="slabel">Forthcoming book</p><a class="smore" href="/books/">All books</a></div>
        <div class="book">
          <div><a href="/publications/cheang2027debating/"><img class="cover" src="/assets/img/covers/debating-industrial-policy.jpg" width="399" height="640" alt="Cover of Debating Industrial Policy: Knowledge, Democracy and Neoliberalism"></a></div>
          <div class="booktext">
            <h2 class="btitle">Debating Industrial Policy</h2>
            <p class="bsub">Knowledge, Democracy and Neoliberalism</p>
            <p class="bpub">Routledge, 2027</p>
            <p class="blink"><a href="{esc(featured['url'])}">View on Routledge</a></p>
          </div>
        </div>
      </section>
    </div>

    <div class="wrap">
      <section class="section pubs-sec">
        <div class="shead"><p class="slabel">Selected works</p><a class="smore" href="/publications/">All publications</a></div>
        <ol class="pubs">{selected_html}</ol>
      </section>
    </div>
    """
    write(OUT / "index.html", layout(site, "Home", home, "/", og_image="/assets/img/bryan-cheang-668.jpg"))

    # Publications
    sections = []
    for kind, label in GROUPS:
        group = [e for e in entries_sorted if e["ENTRYTYPE"] == kind]
        if not group:
            continue
        years = []
        current = None
        bucket = []
        for entry in group:
            if entry.get("year") != current:
                if bucket:
                    years.append((current, bucket))
                current = entry.get("year")
                bucket = [entry]
            else:
                bucket.append(entry)
        if bucket:
            years.append((current, bucket))
        year_html = []
        for year, items in years:
            year_html.append(f'<h3 class="year-label">{esc(year)}</h3>')
            year_html.append(
                '<ol class="pubs">'
                + "".join(pub_entry(e, show_year=False, show_tags=True) for e in items)
                + "</ol>"
            )
        sections.append(
            f'<section class="group" data-group="{esc(kind)}"><h2>{label}</h2>{"".join(year_html)}</section>'
        )

    type_filters = [("all", "All")] + [(kind, label) for kind, label in GROUPS]
    type_buttons = "".join(
        f'<button class="filter-chip" type="button" data-type-filter="{esc(kind)}" aria-pressed="{"true" if kind == "all" else "false"}">{esc(label)}</button>'
        for kind, label in type_filters
    )
    tag_buttons = "".join(
        f'<button class="filter-chip" type="button" data-tag-filter="{esc(tag_slug(tag))}" aria-pressed="false">{esc(tag)}</button>'
        for tag in publication_tags
    )
    pubs = f"""
    <div class="wrap page">
    <header>
      <p class="eyebrow">Research</p>
      <h1>Publications</h1>
      <p class="lede">Books, articles, chapters and policy papers. Open an abstract, or follow a PDF, a DOI, or a citation record.</p>
    </header>
    <div class="filters" data-filters>
      <div class="filter-row" role="group" aria-label="Publication type">{type_buttons}</div>
      <div class="filter-row" role="group" aria-label="Topic">{tag_buttons}</div>
      <label class="filter-search">Search
        <input type="search" data-search-filter placeholder="Title, author or venue" autocomplete="off">
      </label>
      <p class="filter-status" data-filter-status aria-live="polite"></p>
    </div>
    <div data-pub-list>
    {''.join(sections)}
    </div>
    <p class="filter-empty" data-filter-empty hidden>No publications match these filters.</p>
    </div>
    """
    write(OUT / "publications" / "index.html", layout(site, "Publications", pubs, "/publications/"))

    for entry in entries:
        abstract = f'<div class="abstract-full"><h2>Abstract</h2><p>{esc(entry["abstract"])}</p></div>' if entry.get("abstract") else ""
        note = f'<p class="note">{esc(entry["note"])}</p>' if entry.get("note") else ""
        page = f"""
        <div class="wrap page">
        <article class="record">
          <p class="eyebrow">{esc(dict(GROUPS).get(entry['ENTRYTYPE'], 'Publication'))}</p>
          <h1 class="ttl-page">{esc(entry.get('title', ''))}</h1>
          <p class="authors">{esc(join_names(split_names(entry.get('author') or entry.get('editor') or '')))}</p>
          <p class="meta">{venue_html(entry)} · {esc(entry.get('year', ''))}</p>
          {links_for(entry)}
          {note}
          {abstract}
          <h2>Citation</h2>
          <p class="citation">{esc(citation_text(entry))}</p>
          <h2>BibTeX</h2>
          <pre class="bibtex" id="bibtex">{esc(bibtex_block(entry))}</pre>
          <p><button class="text-button" type="button" data-copy="#bibtex">Copy BibTeX</button></p>
        </article>
        </div>
        """
        write(
            OUT / "publications" / entry["ID"] / "index.html",
            layout(site, entry.get("title", "Publication"), page, f"/publications/{entry['ID']}/", scholar_meta(entry)),
        )

    books = [e for e in entries_sorted if e["ENTRYTYPE"] == "book"]
    book_html = []
    for entry in books:
        anchor = "debating" if entry["ID"] == "cheang2027debating" else entry["ID"]
        cover = ""
        if entry.get("cover"):
            cover = f'<img src="/assets/img/covers/{esc(entry["cover"])}" alt="Cover of {esc(entry["title"])}">'
        else:
            cover = f'<div class="cover-fallback"><span>{esc(entry["title"])}</span></div>'
        role = "Edited by Bryan Cheang" if entry.get("editor") and not entry.get("author") else join_names(split_names(entry.get("author", "")))
        abstract = f'<p>{esc(entry["abstract"])}</p>' if entry.get("abstract") else ""
        praise = []
        for slide in endorsements:
            if slide["book"] != entry["ID"] or not slide.get("quote"):
                continue
            praise.append(
                f'<blockquote class="book-praise"><p>{esc(slide["quote"])}</p>'
                f'<footer><span class="endorse-name">{esc(slide["name"])}</span>'
                f'<span class="endorse-role">{esc(slide["role"])}</span></footer></blockquote>'
            )
        book_html.append(f"""
        <article class="book-detail" id="{esc(anchor)}">
          <a href="/publications/{esc(entry['ID'])}/">{cover}</a>
          <div>
            <p class="eyebrow">{esc(entry.get('year', ''))} · {esc(entry.get('publisher', ''))}</p>
            <h2>{esc(entry['title'].split(':')[0])}</h2>
            <p class="bsub">{esc(entry['title'].split(':', 1)[1].strip()) if ':' in entry['title'] else ''}</p>
            <p class="bauth">{esc(role)}</p>
            {abstract}
            {links_for(entry)}
            {''.join(praise)}
          </div>
        </article>
        """)

    books_page = f"""
    <div class="wrap page">
    <header>
      <p class="eyebrow">Books</p>
      <h1>Books</h1>
      <p class="lede">Monographs and an edited volume, with the forthcoming debate from Routledge.</p>
    </header>
    {''.join(book_html)}
    </div>
    """
    write(OUT / "books" / "index.html", layout(site, "Books", books_page, "/books/"))

    def media_card(item: dict, extra: bool = False) -> str:
        video = youtube_id(item.get("href", ""))
        when = f'<time datetime="{esc(item["date"])}">{esc(format_news_date(item["date"]))}</time>'
        speakers = f'<p class="talk-speakers">{esc(item["speakers"])}</p>' if item.get("speakers") else ""
        detail = f'<p>{esc(item["detail"])}</p>' if item.get("detail") else ""
        extra_class = " is-extra" if extra else ""
        if video:
            media = f"""
              <button class="talk-media" type="button" data-embed="{esc(video)}" aria-label="Play {esc(item['title'])}">
                <img src="https://i.ytimg.com/vi/{esc(video)}/hqdefault.jpg" alt="" width="480" height="360">
                <span class="talk-play" aria-hidden="true"></span>
              </button>
            """
        else:
            media = ""
        heading = (
            f'<h2><a href="{esc(item["href"])}" target="_blank" rel="noopener">'
            f'{esc(item["title"])}</a></h2>'
        )
        return f"""
            <article class="talk-card{extra_class}">
              {media}
              {when}
              {heading}
              {speakers}
              {detail}
            </article>
        """

    def media_grid(items: list, preview: int | None) -> str:
        ordered = sorted(items, key=lambda item: (item["date"], item["title"]), reverse=True)
        cards = [
            media_card(item, extra=bool(preview and index >= preview))
            for index, item in enumerate(ordered)
        ]
        toggle = ""
        if preview and len(ordered) > preview:
            toggle = (
                '<p class="talk-more"><button class="text-button" type="button" data-show-all '
                'aria-expanded="false">Show all</button></p>'
            )
        return f'<div class="talk-grid">{"".join(cards)}</div>{toggle}'

    media_sections = []
    for section in talks["sections"]:
        if section.get("groups"):
            groups = []
            for group in section["groups"]:
                groups.append(
                    f'<div class="media-group" data-media-section>'
                    f'<h3>{esc(group["heading"])}</h3>'
                    f'{media_grid(group["items"], group.get("preview"))}'
                    f"</div>"
                )
            body = "".join(groups)
        else:
            body = f'<div data-media-section>{media_grid(section["items"], section.get("preview"))}</div>'
        media_sections.append(
            f'<section class="media-section">'
            f'<h2>{esc(section["heading"])}</h2>'
            f"{body}</section>"
        )
    media_page = f"""
    <div class="wrap page">
    <header>
      <p class="eyebrow">Public work</p>
      <h1>Media</h1>
    </header>
    {''.join(media_sections)}
    </div>
    """
    write(OUT / "media" / "index.html", layout(site, "Media", media_page, "/media/"))
    write(
        OUT / "talks" / "index.html",
        """<!DOCTYPE html>
<html lang="en-GB">
<head>
  <meta charset="utf-8">
  <meta http-equiv="refresh" content="0; url=/media/">
  <link rel="canonical" href="https://bryancheang.github.io/media/">
  <title>Media · Bryan Cheang</title>
</head>
<body>
  <p><a href="/media/">Media</a></p>
</body>
</html>
""",
    )

    def cv_list(kind: str) -> str:
        items = []
        for entry in entries_sorted:
            if entry["ENTRYTYPE"] != kind:
                continue
            items.append(
                f'<li><span class="cv-year">{esc(entry.get("year", ""))}</span>'
                f'<span>{esc(citation_text(entry))}</span></li>'
            )
        return "<ol class='cv-pubs'>" + "".join(items) + "</ol>"

    cv = f"""
    <div class="wrap page">
    <header>
      <p class="eyebrow">Curriculum vitae</p>
      <h1>Curriculum vitae</h1>
      <p class="lede">Drawn from the public record on bryancheang.com and the publications listed there. No separate CV file is published on that site.</p>
    </header>
    <section class="group">
      <h2>Appointments</h2>
      <ul class="plain">
        <li>Director and Fellow, LSE Hayek Programme, STICERD, London School of Economics</li>
        <li>Teaching Fellow, School of Public Policy, London School of Economics</li>
        <li>Teaching Fellow, Department of Philosophy, Logic and Scientific Method, London School of Economics</li>
        <li>Senior Fellow, Centre for the Study of Governance and Society, King’s College London</li>
      </ul>
    </section>
    <section class="group">
      <h2>Education</h2>
      <ul class="plain">
        <li>PhD in Political Economy, King’s College London</li>
      </ul>
    </section>
    <section class="group"><h2>Books</h2>{cv_list('book')}</section>
    <section class="group"><h2>Articles</h2>{cv_list('article')}</section>
    <section class="group"><h2>Chapters</h2>{cv_list('incollection')}</section>
    <section class="group"><h2>Policy papers</h2>{cv_list('techreport')}</section>
    <section class="group">
      <h2>Talks and media</h2>
      <ol class="cv-pubs">
        {''.join(f'<li><span class="cv-year">{esc(item["date"][:4])}</span><span>{esc(item["title"])}.</span></li>' for section in talks["sections"] for item in (section.get("items") or [entry for group in section.get("groups", []) for entry in group["items"]]))}
      </ol>
      <p class="links"><a href="/media/">Media</a></p>
    </section>
    </div>
    """
    if site.get("cv_published"):
        write(OUT / "cv" / "index.html", layout(site, "Curriculum vitae", cv, "/cv/"))

    writing_items = "".join(
        pub_entry(e) for e in entries_sorted if e["ENTRYTYPE"] == "techreport"
    )
    writing = f"""
    <div class="wrap page">
      <header>
        <p class="eyebrow">Writing</p>
        <h1>Writing</h1>
        <p class="lede">Policy papers and public reports. Academic articles are listed under Research.</p>
      </header>
      <ol class="pubs">{writing_items}</ol>
      <p class="links"><a href="/media/">Media</a></p>
    </div>
    """
    if site.get("writing_published"):
        write(OUT / "writing" / "index.html", layout(site, "Writing", writing, "/writing/"))

    contact_cards = "".join(
        f'<a class="contact-card" href="{esc(item["href"])}"><span class="contact-label">{esc(item["label"])}</span>'
        f'<span class="contact-value">{esc(item["value"])}</span></a>'
        for item in site["contact"]
    )
    contact = f"""
    <div class="wrap page">
    <header>
      <p class="eyebrow">Correspondence</p>
      <h1>Contact</h1>
    </header>
    <div class="contact-grid">{contact_cards}</div>
    </div>
    """
    write(OUT / "contact" / "index.html", layout(site, "Contact", contact, "/contact/"))

    missing = """
    <div class="wrap page">
    <header>
      <p class="eyebrow">404</p>
      <h1>Page not found</h1>
      <p class="lede">The page you asked for is not on this site.</p>
      <p class="links"><a href="/">Return home</a></p>
    </header>
    </div>
    """
    write(OUT / "404.html", layout(site, "Page not found", missing, "/404.html"))

    urls = ["/", "/publications/", "/books/", "/media/", "/contact/"]
    if site.get("writing_published"):
        urls.append("/writing/")
    if site.get("cv_published"):
        urls.append("/cv/")
    urls += [f"/publications/{e['ID']}/" for e in entries]
    sitemap = ['<?xml version="1.0" encoding="UTF-8"?>', '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">']
    for url in urls:
        sitemap.append(f"  <url><loc>{site['url']}{url}</loc></url>")
    sitemap.append("</urlset>")
    write(OUT / "sitemap.xml", "\n".join(sitemap))
    write(OUT / "robots.txt", f"User-agent: *\nAllow: /\nSitemap: {site['url']}/sitemap.xml\n")
    write(OUT / ".nojekyll", "")
    print(f"Built {len(entries)} publications into {OUT}")


if __name__ == "__main__":
    build()
