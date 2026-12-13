#!/usr/bin/env python3
"""Bouwt de Let's Share!-website naar de map _site.

Afleveringen komen uit de RSS-feed (feed_url in site.json, of de omgevingsvariabele
FEED_URL). Zonder feed toont de site "binnenkort". Lokaal testen met voorbeelden:
SAMPLE_EPISODES=1 python3 build.py. Alleen de Python-standaardbibliotheek is nodig.
"""
import datetime
import html
import json
import os
import re
import shutil
import urllib.request
import xml.etree.ElementTree as ET
from email.utils import parsedate_to_datetime
from html.parser import HTMLParser
from pathlib import Path

ROOT = Path(__file__).resolve().parent
OUT = ROOT / "_site"
ITUNES = "{http://www.itunes.com/dtds/podcast-1.0.dtd}"
CONTENT = "{http://purl.org/rss/1.0/modules/content/}"
MONTHS = ["januari", "februari", "maart", "april", "mei", "juni", "juli",
          "augustus", "september", "oktober", "november", "december"]

LOGO = ('<svg width="44" height="36" viewBox="0 0 112 92" aria-hidden="true">'
        '<path d="M14 4h52a10 10 0 0 1 10 10v28a10 10 0 0 1-10 10H34L18 66V52h-4A10 10 0 0 1 4 42V14A10 10 0 0 1 14 4z" fill="#3DDC97"/>'
        '<path d="M46 30h52a10 10 0 0 1 10 10v28a10 10 0 0 1-10 10h-4v14L78 78H46a10 10 0 0 1-10-10V40a10 10 0 0 1 10-10z" fill="#FF6B57" fill-opacity="0.92"/></svg>')

e = html.escape


# ---------- shownotes veilig maken ----------
class Sanitizer(HTMLParser):
    """Laat alleen eenvoudige opmaak en https-links door."""
    ALLOWED = {"p", "br", "strong", "b", "em", "i", "ul", "ol", "li", "a", "h2", "h3"}

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.out = []
        self.skip = 0

    def handle_starttag(self, tag, attrs):
        if tag in ("script", "style"):
            self.skip += 1
            return
        if tag not in self.ALLOWED:
            return
        if tag == "a":
            href = dict(attrs).get("href", "") or ""
            if href.startswith("https://") or href.startswith("mailto:"):
                self.out.append(f'<a href="{e(href)}" rel="noopener">')
            else:
                self.out.append("<a>")
        elif tag == "br":
            self.out.append("<br>")
        else:
            self.out.append(f"<{tag}>")

    def handle_endtag(self, tag):
        if tag in ("script", "style"):
            self.skip = max(0, self.skip - 1)
            return
        if tag in self.ALLOWED and tag != "br":
            self.out.append(f"</{tag}>")

    def handle_data(self, data):
        if not self.skip:
            self.out.append(e(data))


def clean_notes(raw):
    s = Sanitizer()
    s.feed(raw or "")
    s.close()
    text = "".join(s.out).strip()
    if text and not text.startswith("<"):
        text = "<p>" + text.replace("\n\n", "</p><p>").replace("\n", "<br>") + "</p>"
    return text


def plain(raw, limit=160):
    text = re.sub(r"<(script|style)[^>]*>.*?</\1>", " ", raw or "", flags=re.S | re.I)
    text = re.sub(r"<[^>]+>", " ", text)
    text = re.sub(r"\s+", " ", html.unescape(text)).strip()
    return text if len(text) <= limit else text[:limit].rsplit(" ", 1)[0] + "…"


def slugify(text):
    text = text.lower()
    text = re.sub(r"^let.?s share[.\s…]*", "", text)
    text = re.sub(r"[^a-z0-9]+", "-", text).strip("-")
    return text[:70].strip("-") or "aflevering"


def nl_date(value):
    try:
        d = parsedate_to_datetime(value)
        return f"{d.day} {MONTHS[d.month - 1]} {d.year}"
    except Exception:
        return value or ""


def duration(value):
    if not value:
        return ""
    if value.isdigit():
        total = int(value)
        return f"{total} sec" if total < 60 else f"{total // 60} min"
    parts = [int(p) for p in value.split(":") if p.isdigit()]
    if len(parts) not in (2, 3):
        return value
    total = sum(n * 60 ** i for i, n in enumerate(reversed(parts)))
    return f"{total} sec" if total < 60 else f"{total // 60} min"


EMPTY = '<p class="lead">De eerste aflevering komt binnenkort. Volg ons op Spotify, dan mis je niets.</p>'


# ---------- afleveringen laden ----------
def load_feed(url):
    req = urllib.request.Request(url, headers={"User-Agent": "letsshare-site-builder"})
    with urllib.request.urlopen(req, timeout=30) as r:
        root = ET.fromstring(r.read())
    items = root.findall("./channel/item")
    episodes = []
    for i, it in enumerate(items):
        title = (it.findtext("title") or "").strip()
        notes = it.findtext(CONTENT + "encoded") or it.findtext("description") or ""
        enc = it.find("enclosure")
        nr = it.findtext(ITUNES + "episode")
        trailer = (it.findtext(ITUNES + "episodeType") or "").strip().lower() == "trailer"
        episodes.append({
            "trailer": trailer,
            "number": 0 if trailer else (int(nr) if nr and nr.isdigit() else len(items) - i),
            "title": title,
            "summary": plain(it.findtext(ITUNES + "summary") or notes),
            "date": nl_date(it.findtext("pubDate")),
            "duration": duration(it.findtext(ITUNES + "duration") or ""),
            "audio": enc.get("url") if enc is not None else "",
            "link": it.findtext("link") or "",
            "notes": notes,
        })
    return episodes


def load_episodes(cfg):
    url = os.environ.get("FEED_URL") or cfg.get("feed_url")
    if url:
        print(f"Feed ophalen: {url}")
        eps = load_feed(url)
    elif os.environ.get("SAMPLE_EPISODES"):
        print("Geen feed: voorbeeldafleveringen gebruikt (alleen voor testen).")
        eps = json.loads((ROOT / "data" / "sample-episodes.json").read_text(encoding="utf-8"))
    else:
        print("Geen feed ingesteld: nog geen afleveringen.")
        eps = []
    eps.sort(key=lambda x: x["number"], reverse=True)
    for ep in eps:
        ep["label"] = "Trailer" if ep.get("trailer") else f'#{ep["number"]:02d}'
    used = set()
    for ep in eps:
        slug = slugify(ep["title"])
        while slug in used:
            slug += "-2"
        used.add(slug)
        ep["slug"] = "trailer" if ep.get("trailer") else f'{ep["number"]:02d}-{slug}'
        ep["notes"] = clean_notes(ep.get("notes", ""))
    return eps


# ---------- HTML-delen ----------
def page(cfg, title, body, prefix="", description=""):
    desc = description or cfg["tagline"]
    full_title = f"{title} | {cfg['title']}" if title != cfg["title"] else f"{cfg['title']} | {cfg['tagline']}"
    canon = cfg.get("base_url", "").rstrip("/")
    og_img = f'<meta property="og:image" content="{e(canon)}/assets/cover.jpg">' if canon else ""
    return f"""<!doctype html>
<html lang="nl">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{e(full_title)}</title>
<meta name="description" content="{e(desc)}">
<meta property="og:title" content="{e(full_title)}">
<meta property="og:description" content="{e(desc)}">
{og_img}
<link rel="icon" href="{prefix}assets/cover.jpg">
<link rel="stylesheet" href="{prefix}assets/style.css">
</head>
<body>
<a class="skip" href="#inhoud">Naar de inhoud</a>
{header(cfg, prefix)}
<main id="inhoud">
{body}
</main>
{footer(cfg, prefix)}
</body>
</html>
"""


def header(cfg, prefix):
    return f"""<header class="site-header">
  <div class="wrap nav">
    <a class="brand" href="{prefix}index.html">{LOGO}<span>{e(cfg['title'])}</span></a>
    <nav class="menu" aria-label="Hoofdmenu">
      <a href="{prefix}afleveringen/index.html">Afleveringen</a>
      <a href="{prefix}index.html#agenda">Agenda</a>
      <a href="{prefix}index.html#over">Over ons</a>
      <a class="btn btn-mint" href="{prefix}index.html#vraag">Stel je vraag</a>
    </nav>
  </div>
</header>"""


def listen_buttons(cfg, ghost=True):
    links = cfg.get("links", {})
    out = []
    for key, label, cls in [("spotify", "Luister op Spotify", "btn-mint"),
                            ("youtube", "Kijk op YouTube", "btn-coral"),
                            ("apple", "Apple Podcasts", "btn-ghost" if ghost else "btn-mint")]:
        if links.get(key):
            out.append(f'<a class="btn {cls}" href="{e(links[key])}" rel="noopener">{label}</a>')
    return f'<div class="buttons">{"".join(out)}</div>' if out else ""


def footer(cfg, prefix):
    links = cfg.get("links", {})
    names = {"spotify": "Spotify", "youtube": "YouTube", "apple": "Apple Podcasts", "linkedin": "LinkedIn"}
    items = " · ".join(f'<a href="{e(u)}" rel="noopener">{names[k]}</a>' for k, u in links.items() if u and k in names)
    return f"""<footer class="site-footer">
  <div class="wrap">
    <a class="brand" href="{prefix}index.html">{e(cfg['title'])}</a>
    <span>{items}</span>
  </div>
</footer>"""


def card(ep, prefix):
    return (f'<a class="card" href="{prefix}afleveringen/{ep["slug"]}/index.html">'
            f'<span class="nr">{ep["label"]}</span>'
            f'<span class="t">{e(ep["title"])}</span>'
            f'<span class="s">{e(ep["summary"])}</span></a>')


def player(ep):
    if ep.get("audio"):
        return f'<audio controls preload="none" src="{e(ep["audio"])}">Je browser kan deze audio niet afspelen.</audio>'
    return ""


def question_block(cfg):
    url = (cfg.get("question_form_url") or "").replace("&embed=true", "").replace("?embed=true", "")
    if url:
        action = (f'<a class="btn btn-coral btn-big" href="{e(url)}" target="_blank" rel="noopener">'
                  f'Stel je vraag <span aria-hidden="true">&rarr;</span>'
                  f'<span class="sr-only"> (opent in een nieuw tabblad)</span></a>'
                  f'<p class="small">Het formulier opent in Microsoft Forms. Invullen kost een minuut.</p>')
    elif cfg.get("question_email"):
        action = (f'<a class="btn btn-coral btn-big" href="mailto:{e(cfg["question_email"])}">'
                  f'Mail je vraag</a>')
    else:
        action = "<p>[HIER KOMT HET MICROSOFT FORMS-FORMULIER]</p>"
    return f"""<section id="vraag" class="wrap">
  <div class="panel dark ask">
    <div>
      <h2>Heb jij een vraag? Let's share!</h2>
      <p>Stel je vraag over Microsoft 365. De beste vragen beantwoorden we in een aflevering.</p>
    </div>
    <div class="ask-side">
      <ul class="ask-points">
        <li>Elke vraag telt, ook de simpele.</li>
        <li>Anoniem mag. Jij kiest of we je naam noemen.</li>
        <li>Laat je e-mailadres achter, dan laten we het weten als je vraag in een aflevering komt.</li>
      </ul>
      {action}
    </div>
  </div>
</section>"""


# ---------- pagina's ----------
def build_home(cfg, eps, agenda):
    latest = eps[0] if eps else None
    latest_html = ""
    if latest:
        latest_html = f"""<div class="latest">
        <span class="badge">Nieuw · {latest['label']}</span>
        <h2><a href="afleveringen/{latest['slug']}/index.html">{e(latest['title'])}</a></h2>
        <p>{e(latest['summary'])}</p>
        {player(latest)}
      </div>"""
    agenda_items = "".join(
        f'<li><span class="d">{e(a["date"])}</span><span class="n">'
        + (f'<a href="{e(a["url"])}" rel="noopener">{e(a["name"])}</a>' if a.get("url") else e(a["name"]))
        + f'</span><span class="p">{e(a["place"])}</span></li>' for a in agenda["events"])
    if not agenda["events"]:
        agenda_items = '<li><span class="n">Nieuwe events volgen binnenkort.</span></li>'
    follow = ""
    if agenda.get("communities"):
        follow = ('<p class="follow">Communities die we volgen: '
                  + ", ".join(f'<a href="{e(c["url"])}" rel="noopener">{e(c["name"])}</a>' for c in agenda["communities"])
                  + "</p>")
    def bio_html(h):
        out = e(h["bio"])
        for text, url in (h.get("links") or {}).items():
            if url.startswith("https://"):
                out = out.replace(e(text), f'<a href="{e(url)}" rel="noopener">{e(text)}</a>', 1)
        return out

    hosts = "".join(
        f'<div class="host"><div class="ring {e(h["color"])}"><img src="{e(h["photo"])}" alt="{e(h["name"])}" width="108" height="108"></div>'
        f'<div><h3>{e(h["name"])}</h3><p>{bio_html(h)}</p>'
        + (f'<p><a href="{e(h["linkedin"])}" rel="noopener">LinkedIn</a></p>' if h.get("linkedin") else "")
        + "</div></div>" for h in cfg["hosts"])
    body = f"""<div class="site-header">
  <div class="wrap hero">
    <div class="hero-text">
      <p class="eyebrow">De podcast over Microsoft 365</p>
      <h1>{e(cfg['tagline'])}</h1>
      <p class="lead">{e(cfg['intro'])}</p>
      {listen_buttons(cfg)}
    </div>
    {latest_html}
  </div>
</div>

<section class="wrap first" id="afleveringen">
  <div class="section-head"><h2>Afleveringen</h2><a href="afleveringen/index.html">Alle afleveringen</a></div>
  {('<div class="grid">' + ''.join(card(x, '') for x in eps[:6]) + '</div>') if eps else EMPTY}
</section>

<section class="wrap" id="agenda">
  <div class="panel">
    <div><h2>Let's Share... de agenda</h2><p>Meetups en events waar je andere Microsoft 365-gebruikers ontmoet.</p></div>
    <div class="agenda-wrap"><ul class="agenda">{agenda_items}</ul>{follow}</div>
  </div>
</section>

{question_block(cfg)}

<section class="wrap" id="over">
  <div class="section-head"><h2>Over ons</h2></div>
  <div class="hosts">{hosts}</div>
</section>"""
    write("index.html", page(cfg, cfg["title"], body))


def build_list(cfg, eps):
    body = f"""<section class="wrap first">
  <div class="section-head"><h1 class="page-title">Alle afleveringen</h1></div>
  {('<div class="grid">' + ''.join(card(x, '../') for x in eps) + '</div>') if eps else EMPTY}
</section>"""
    write("afleveringen/index.html", page(cfg, "Alle afleveringen", body, prefix="../"))


def build_episode(cfg, ep):
    meta = " · ".join(x for x in [ep.get("date"), ep.get("duration")] if x)
    link = f'<p><a class="btn btn-mint" href="{e(ep["link"])}" rel="noopener">Open in je podcastapp</a></p>' if ep.get("link") else ""
    body = f"""<section class="wrap first">
  <article class="episode">
    <span class="badge">{'Trailer' if ep.get('trailer') else 'Aflevering ' + ep['label']}</span>
    <h1>{e(ep['title'])}</h1>
    <p class="meta">{e(meta)}</p>
    {player(ep)}
    {link}
    <div class="notes"><h2>Shownotes</h2>{ep['notes']}</div>
    <a class="back" href="../index.html">Alle afleveringen</a>
  </article>
</section>"""
    write(f"afleveringen/{ep['slug']}/index.html",
          page(cfg, ep["title"], body, prefix="../../", description=ep["summary"]))


def write(rel, content):
    path = OUT / rel
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content, encoding="utf-8")


def main():
    cfg = json.loads((ROOT / "site.json").read_text(encoding="utf-8"))
    agenda = json.loads((ROOT / "data" / "agenda.json").read_text(encoding="utf-8"))
    if isinstance(agenda, list):
        agenda = {"events": agenda, "communities": []}
    today = datetime.date.today().isoformat()
    agenda["events"] = [a for a in agenda["events"] if not a.get("end") or a["end"] >= today]
    eps = load_episodes(cfg)
    if OUT.exists():
        shutil.rmtree(OUT)
    shutil.copytree(ROOT / "assets", OUT / "assets")
    build_home(cfg, eps, agenda)
    build_list(cfg, eps)
    for ep in eps:
        build_episode(cfg, ep)
    if cfg.get("domain"):
        (OUT / "CNAME").write_text(cfg["domain"].strip() + "\n", encoding="utf-8")
    (OUT / ".nojekyll").write_text("", encoding="utf-8")
    print(f"Klaar: {len(eps)} afleveringen in {OUT}")


if __name__ == "__main__":
    main()
