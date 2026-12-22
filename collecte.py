#!/usr/bin/env python3
"""Relève les sources du journal. Sans argument : titres récents. Avec des URL : texte des articles."""
import datetime as dt, email.utils, html, json, re, subprocess, sys, time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ICI = Path(__file__).parent
CONF = json.loads((ICI / "config.json").read_text())


def lire(url):
    r = subprocess.run(["curl", "-sSL", "--compressed", "-m", "25", "-A", "Mozilla/5.0 (journal-epub)", url],
                       capture_output=True)
    if r.returncode or not r.stdout:
        raise RuntimeError(r.stderr.decode(errors="replace").strip() or "réponse vide")
    return r.stdout.decode("utf-8", "replace")


def propre(s):
    s = re.sub(r"<!\[CDATA\[(.*?)\]\]>", r"\1", s, flags=re.S)
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", html.unescape(s)))).strip()


def horodatage(s):
    try:
        return email.utils.parsedate_to_datetime(s).timestamp()
    except (ValueError, TypeError):
        try:
            return dt.datetime.fromisoformat(s.replace("Z", "+00:00")).timestamp()
        except ValueError:
            return None


def flux(source, depuis):
    out = []
    for item in re.findall(r"<(?:item|entry)[ >].*?</(?:item|entry)>", lire(source["url"]), re.S):
        def g(p):
            m = re.search(p, item, re.S)
            return m.group(1).strip() if m else ""
        t = horodatage(propre(g(r"<(?:pubDate|published|updated|dc:date)[^>]*>(.*?)<")))
        if t is None or t < depuis:
            continue
        lien = propre(g(r"<link>(.*?)</link>")) or html.unescape(g(r'<link[^>]*href="(.*?)"'))
        out.append((t, propre(g(r"<title[^>]*>(.*?)</title>")), lien))
    return out


def hacker_news(depuis):
    u = ("https://hn.algolia.com/api/v1/search_by_date?tags=story&hitsPerPage=80&numericFilters="
         f"points%3E{CONF['hacker_news_points_min']},created_at_i%3E{int(depuis)}")
    hits = sorted(json.loads(lire(u))["hits"], key=lambda h: -h["points"])
    return [(h["created_at_i"], f"[{h['points']} pts] {h['title']}",
             h.get("url") or f"https://news.ycombinator.com/item?id={h['objectID']}") for h in hits]


def titres():
    depuis = time.time() - CONF["fenetre_heures"] * 3600
    f = ICI / "deja-vu.json"
    vus = set(json.loads(f.read_text())) if f.exists() else set()
    taches = [("Hacker News", lambda: hacker_news(depuis))]
    taches += [(s["nom"], lambda s=s: flux(s, depuis)) for s in CONF["flux"]]

    def essai(t):
        try:
            return t[0], t[1](), None
        except Exception as e:  # une source en panne ne doit pas bloquer l'édition
            return t[0], [], str(e)
    with ThreadPoolExecutor(8) as ex:
        for nom, items, err in ex.map(essai, taches):
            print(f"\n## {nom}" + (f"  (ERREUR : {err})" if err else ""))
            for t, titre, lien in items:
                if lien not in vus:
                    print(f"{dt.datetime.fromtimestamp(t):%d/%m %H:%M} | {titre} | {lien}")


def article(url):
    try:
        d = lire(url)
    except Exception as e:
        return f"\n===== {url}\nERREUR : {e}"
    d = re.sub(r"<(script|style|nav|footer|header|svg|noscript|form)\b.*?</\1>", " ", d, flags=re.S | re.I)
    # Les cartes « à lire aussi » sont souvent des <article> : on garde le bloc le plus long.
    blocs = [propre(b) for b in re.findall(r"<(?:article|main)\b.*?</(?:article|main)>", d, re.S | re.I)]
    texte = max(blocs, key=len, default="")
    return f"\n===== {url}\n{(texte if len(texte) > 800 else propre(d))[:CONF['caracteres_par_article']]}"


if __name__ == "__main__":
    if len(sys.argv) > 1:
        with ThreadPoolExecutor(6) as ex:
            print("\n".join(ex.map(article, sys.argv[1:])))
    else:
        titres()
