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
        who += ", ed." if len(names) == 1 else ", eds."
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
    skip = {"ENTRYTYPE", "ID", "keywords", "cover", "pdf"}
    lines = [f"@{entry['ENTRYTYPE']}{{{entry['ID']},"]
    for key, value in entry.items():
        if key in skip or not value:
            continue
        lines.append(f"  {key} = {{{value}}},")
    lines.append("}")
    return "\n".join(lines)


def links_for(entry: dict) -> str:
    items = []
    if entry.get("pdf"):
        items.append(f'<a href="{esc(entry["pdf"])}">PDF</a>')
    if entry.get("doi"):
        items.append(f'<a href="https://doi.org/{esc(entry["doi"])}">DOI</a>')
    elif entry.get("url"):
        items.append(f'<a href="{esc(entry["url"])}">Publisher</a>')
    if entry.get("url") and entry.get("doi"):
        items.append(f'<a href="{esc(entry["url"])}">Publisher</a>')
    if "oa" in keywords(entry):
        items.append('<span class="oa">Open access</span>')
    if "forthcoming" in keywords(entry):
        items.append('<span class="oa">Forthcoming</span>')
    items.append(f'<a href="/publications/{esc(entry["ID"])}/">Cite</a>')
    return '<span class="pub-links">' + '<span class="dot">·</span>'.join(items) + "</span>"


def pub_entry(entry: dict, show_year: bool = True) -> str:
    names = join_names(split_names(entry.get("author") or ""))
    if entry.get("editor") and not entry.get("author"):
        names = join_names(split_names(entry["editor"])) + " (ed.)"
    year = f'<span class="pub-year">{esc(entry.get("year", ""))}</span>' if show_year else ""
    pub_class = "pub" if show_year else "pub pub-flat"
    abstract = ""
    if entry.get("abstract"):
        abstract = (
            '<details class="abstract"><summary>Abstract</summary>'
            f'<p>{esc(entry["abstract"])}</p></details>'
        )
    return f"""
    <article class="{pub_class}">
      {year}
      <div class="pub-body">
        <h3><a href="/publications/{esc(entry['ID'])}/">{esc(entry.get('title', ''))}</a></h3>
        <p class="pub-meta">{esc(names)}</p>
        <p class="pub-venue">{esc(venue_line(entry))}</p>
        {links_for(entry)}
        {abstract}
      </div>
    </article>
    """


def layout(site: dict, title: str, body: str, path: str, extra_head: str = "") -> str:
    nav = []
    for item in site["nav"]:
        current = ' aria-current="page"' if path.rstrip("/") == item["href"].rstrip("/") else ""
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
  <meta property="og:image" content="{esc(site['url'])}/assets/img/covers/debating-industrial-policy.jpg">
  <meta name="twitter:card" content="summary">
  <link rel="icon" href="/assets/img/favicon.svg" type="image/svg+xml">
  <link rel="stylesheet" href="/assets/css/tokens.css">
  <link rel="stylesheet" href="/assets/css/site.css">
  {extra_head}
  <script>
    (function () {{
      var saved = localStorage.getItem("theme");
      if (saved) document.documentElement.setAttribute("data-theme", saved);
    }})();
  </script>
</head>
<body>
  <a class="skip" href="#content">Skip to content</a>
  <header class="mast">
    <div class="mast-inner">
      <a class="wordmark" href="/">Bryan Cheang</a>
      <nav class="nav" aria-label="Primary">{''.join(nav)}</nav>
      <button class="theme" type="button" data-theme-toggle aria-label="Switch colour theme">Theme</button>
    </div>
  </header>
  <main id="content">
    {body}
  </main>
  <footer class="foot">
    <div class="foot-inner">
      <p>Bryan Cheang</p>
      <p class="foot-links">
        <a href="https://x.com/bryancheang_">X</a>
        <a href="https://www.linkedin.com/in/bryancheang/">LinkedIn</a>
        <a href="mailto:{esc(site['email'])}">{esc(site['email'])}</a>
      </p>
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
    entries = parse_bib((ROOT / "bibliography" / "papers.bib").read_text(encoding="utf-8"))
    by_id = {e["ID"]: e for e in entries}
    entries_sorted = sorted(entries, key=lambda e: (-year_of(e), e.get("title", "")))

    featured = by_id[site["featured_book"]]
    selected = [by_id[k] for k in site["selected"] if k in by_id]

    news_html = "".join(
        f'<li><time datetime="{esc(item["date"])}">{esc(format_news_date(item["date"]))}</time><span>{esc(item["text"])}</span></li>'
        for item in news
    )
    selected_html = "".join(pub_entry(e) for e in selected)

    home = f"""
    <section class="hero">
      <div class="hero-copy">
        <p class="kicker">Political economy</p>
        <h1>Bryan Cheang</h1>
        <p class="positioning">{esc(site['positioning'])}</p>
        <div class="bio">
          <p>Bryan is the Director and Fellow of the LSE Hayek Program at STICERD. He is also a Teaching Fellow at the School of Public Policy and the Department of Philosophy, Logic and Scientific Method. He received his PhD in Political Economy from King’s College London, where he is also Senior Fellow at the Centre for the Study of Governance and Society.</p>
          <p>His research lies at the intersection of philosophy, politics and economics, with particular attention to comparative political economy, the ethics of market exchange, the role of the state in development, industrial policy, and Asian politics.</p>
          <p>He is the author of several books, including <em>Southeast Asia’s Development</em> (Oxford University Press, 2025), <em>Institutions and Economic Development</em> (Springer, 2023) and <em>Economic Liberalism and the Developmental State</em> (Palgrave Macmillan, 2022). He is working on a Cambridge Elements series on liberal political economy, and on a critique of mission-oriented industrial strategy.</p>
        </div>
        <p class="hero-links"><a href="/publications/">Publications</a><a href="/cv/">Curriculum vitae</a><a href="/contact/">Contact</a></p>
      </div>
      <figure class="portrait">
        <div class="portrait-frame" aria-hidden="true"><span>BC</span></div>
        <figcaption>Portrait to follow</figcaption>
      </figure>
    </section>

    <section class="feature">
      <p class="kicker">Forthcoming · Routledge · January 2027</p>
      <div class="feature-grid">
        <a class="cover" href="/books/#debating">
          <img src="/assets/img/covers/debating-industrial-policy.jpg" width="399" height="640" alt="Cover of Debating Industrial Policy: Knowledge, Democracy and Neoliberalism">
        </a>
        <div>
          <h2>Debating Industrial Policy</h2>
          <p class="subtitle">Knowledge, Democracy and Neoliberalism</p>
          <p class="byline">Bryan Cheang and Lukas Fuchs</p>
          <p>A structured exchange on the state, knowledge, democracy and climate change. Each position is tested against the other, so the disagreement can be seen clearly.</p>
          <p class="text-link"><a href="/books/#debating">About the book</a> <a href="{esc(featured['url'])}">Routledge</a></p>
        </div>
      </div>
    </section>

    <section class="block">
      <div class="section-head"><h2>Selected works</h2><a href="/publications/">All publications</a></div>
      <div class="pub-list">{selected_html}</div>
    </section>

    <section class="block">
      <div class="section-head"><h2>News</h2></div>
      <ol class="news">{news_html}</ol>
    </section>
    """
    write(OUT / "index.html", layout(site, "Home", home, "/"))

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
            year_html.append("".join(pub_entry(e, show_year=False) for e in items))
        sections.append(f'<section class="block"><h2>{label}</h2>{"".join(year_html)}</section>')

    pubs = f"""
    <header class="page-head">
      <p class="kicker">Research</p>
      <h1>Publications</h1>
      <p class="lede">Books, articles, chapters and policy papers. Open an abstract, or follow a citation to the publisher, a PDF, or a BibTeX record.</p>
    </header>
    {''.join(sections)}
    """
    write(OUT / "publications" / "index.html", layout(site, "Publications", pubs, "/publications/"))

    for entry in entries:
        abstract = f'<div class="abstract-full"><h2>Abstract</h2><p>{esc(entry["abstract"])}</p></div>' if entry.get("abstract") else ""
        note = f'<p class="note">{esc(entry["note"])}</p>' if entry.get("note") else ""
        page = f"""
        <article class="record">
          <p class="kicker">{esc(dict(GROUPS).get(entry['ENTRYTYPE'], 'Publication'))}</p>
          <h1>{esc(entry.get('title', ''))}</h1>
          <p class="pub-meta">{esc(join_names(split_names(entry.get('author') or entry.get('editor') or '')))}</p>
          <p class="pub-venue">{esc(venue_line(entry))} · {esc(entry.get('year', ''))}</p>
          {links_for(entry)}
          {note}
          {abstract}
          <h2>Citation</h2>
          <p class="citation">{esc(citation_text(entry))}</p>
          <h2>BibTeX</h2>
          <pre class="bibtex" id="bibtex">{esc(bibtex_block(entry))}</pre>
          <p><button class="text-button" type="button" data-copy="#bibtex">Copy BibTeX</button></p>
        </article>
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
        book_html.append(f"""
        <article class="book" id="{esc(anchor)}">
          <div class="cover">{cover}</div>
          <div>
            <p class="kicker">{esc(entry.get('year', ''))} · {esc(entry.get('publisher', ''))}</p>
            <h2>{esc(entry['title'].split(':')[0])}</h2>
            <p class="subtitle">{esc(entry['title'].split(':', 1)[1].strip()) if ':' in entry['title'] else ''}</p>
            <p class="byline">{esc(role)}</p>
            {abstract}
            {links_for(entry)}
          </div>
        </article>
        """)

    endorsements = """
    <section class="block endorsements">
      <h2>Advance praise</h2>
      <blockquote>
        <p>Too much of the debate on industrial policy involves protagonists who continually talk past one another. Here at last we have a work which engages seriously across political economic divides. Bryan Cheang and Lukas Fuchs have done a superb job in creating a format which should be a role model for others to follow.</p>
        <footer>Mark Pennington, Professor of Political Economy and Public Policy, King’s College London</footer>
      </blockquote>
      <blockquote>
        <p>Debate is at the heart of democracy, and as we retreat into our echo chambers, we risk losing the art of it. Debating Industrial Policy is a rare example of such a debate. Lukas Fuchs and Bryan Cheang disagree profoundly about the state, knowledge, democracy and climate, yet argue with rigour and good faith.</p>
        <footer>Rainer Kattel, Professor of Innovation and Public Governance, University College London</footer>
      </blockquote>
      <blockquote>
        <p>This book is impressive. By performing an academic debate between competing positions, Fuchs and Cheang identify how to understand key arguments on modern industrial policy and avoid the usual problem of talking at cross purposes.</p>
        <footer>Paul Cairney, Professor of Politics and Public Policy, University of Stirling</footer>
      </blockquote>
      <blockquote>
        <p>Industrial policy remains one of the most contested policy areas. This book gives an honest assessment of both sides of the argument, allowing the reader to form an educated view.</p>
        <footer>Tim Besley, School Professor of Economics and Political Science, LSE</footer>
      </blockquote>
    </section>
    """
    books_page = f"""
    <header class="page-head">
      <p class="kicker">Books</p>
      <h1>Books</h1>
      <p class="lede">Monographs and an edited volume, with the forthcoming debate from Routledge.</p>
    </header>
    {''.join(book_html)}
    {endorsements}
    """
    write(OUT / "books" / "index.html", layout(site, "Books", books_page, "/books/"))

    talk_items = []
    for talk in talks:
        talk_items.append(f"""
        <article class="talk">
          <time datetime="{esc(talk['date'])}">{esc(format_news_date(talk['date']))}</time>
          <div>
            <h2><a href="{esc(talk['href'])}">{esc(talk['title'])}</a></h2>
            <p>{esc(talk['kind'])} · {esc(talk['host'])}</p>
          </div>
        </article>
        """)
    talks_page = f"""
    <header class="page-head">
      <p class="kicker">Public work</p>
      <h1>Talks and media</h1>
      <p class="lede">Lectures, interviews and presentations listed on the current site.</p>
    </header>
    <div class="talk-list">{''.join(talk_items)}</div>
    """
    write(OUT / "talks" / "index.html", layout(site, "Talks and media", talks_page, "/talks/"))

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
    <header class="page-head">
      <p class="kicker">Curriculum vitae</p>
      <h1>Curriculum vitae</h1>
      <p class="lede">Drawn from the public record on bryancheang.com and the publications listed there. No separate CV file is published on that site.</p>
    </header>
    <section class="block">
      <h2>Appointments</h2>
      <ul class="plain">
        <li>Director and Fellow, LSE Hayek Program, STICERD, London School of Economics</li>
        <li>Teaching Fellow, School of Public Policy, London School of Economics</li>
        <li>Teaching Fellow, Department of Philosophy, Logic and Scientific Method, London School of Economics</li>
        <li>Senior Fellow, Centre for the Study of Governance and Society, King’s College London</li>
      </ul>
    </section>
    <section class="block">
      <h2>Education</h2>
      <ul class="plain">
        <li>PhD in Political Economy, King’s College London</li>
      </ul>
    </section>
    <section class="block"><h2>Books</h2>{cv_list('book')}</section>
    <section class="block"><h2>Articles</h2>{cv_list('article')}</section>
    <section class="block"><h2>Chapters</h2>{cv_list('incollection')}</section>
    <section class="block"><h2>Policy papers</h2>{cv_list('techreport')}</section>
    <section class="block">
      <h2>Talks and media</h2>
      <ol class="cv-pubs">
        {''.join(f'<li><span class="cv-year">{esc(t["date"][:4])}</span><span>{esc(t["title"])}. {esc(t["kind"])}, {esc(t["host"])}.</span></li>' for t in talks)}
      </ol>
    </section>
    """
    write(OUT / "cv" / "index.html", layout(site, "Curriculum vitae", cv, "/cv/"))

    contact = f"""
    <header class="page-head">
      <p class="kicker">Correspondence</p>
      <h1>Contact</h1>
      <p class="lede">For academic correspondence, the most direct address is the London School of Economics.</p>
    </header>
    <dl class="contact">
      <div><dt>Email</dt><dd><a href="mailto:{esc(site['email'])}">{esc(site['email'])}</a></dd></div>
      <div><dt>X</dt><dd><a href="https://x.com/bryancheang_">x.com/bryancheang_</a></dd></div>
      <div><dt>LinkedIn</dt><dd><a href="https://www.linkedin.com/in/bryancheang/">linkedin.com/in/bryancheang</a></dd></div>
    </dl>
    """
    write(OUT / "contact" / "index.html", layout(site, "Contact", contact, "/contact/"))

    missing = """
    <header class="page-head">
      <p class="kicker">404</p>
      <h1>Page not found</h1>
      <p class="lede">The page you asked for is not on this site.</p>
      <p class="text-link"><a href="/">Return home</a></p>
    </header>
    """
    write(OUT / "404.html", layout(site, "Page not found", missing, "/404.html"))

    urls = ["/", "/publications/", "/books/", "/talks/", "/cv/", "/contact/"]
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
