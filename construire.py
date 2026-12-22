#!/usr/bin/env python3
"""Fabrique docs/journal.epub à partir de edition.json (bibliothèque standard uniquement)."""
import datetime as dt, json, sys, zipfile
from html import escape as e
from pathlib import Path
from urllib.parse import urlparse
from xml.dom.minidom import parseString

ICI = Path(__file__).parent
JOURS = "lundi mardi mercredi jeudi vendredi samedi dimanche".split()
MOIS = "janvier février mars avril mai juin juillet août septembre octobre novembre décembre".split()
MAX_OCTETS = 1024 * 1024  # plafond CrossPoint pour un téléchargement par plugin

CSS = """body{margin:0;padding:0}
h1{font-size:1.3em;text-align:left;margin:0 0 .5em}
h2{font-size:1.1em;text-align:left;margin:1em 0 .3em}
p{margin:0 0 .6em;text-align:justify}
.titre{font-size:1.8em;font-weight:bold;text-align:center;margin:.6em 0 0}
.date{text-align:center;font-style:italic;margin:0 0 1em}
.rubrique{font-size:.8em;font-weight:bold;text-align:left;margin:0 0 .3em}
.source{font-size:.8em;font-style:italic;text-align:left;margin-top:.8em}
"""


def page(titre, corps):
    x = ('<?xml version="1.0" encoding="utf-8"?>\n<!DOCTYPE html>\n'
         '<html xmlns="http://www.w3.org/1999/xhtml" xmlns:epub="http://www.idpf.org/2007/ops" lang="fr" xml:lang="fr">'
         f'<head><title>{e(titre)}</title><link rel="stylesheet" type="text/css" href="style.css"/></head>'
         f"<body>{corps}</body></html>")
    parseString(x)  # échoue tout de suite si le XHTML est mal formé
    return x


def sources(liste):
    liens = " · ".join(f'<a href="{e(s["url"], quote=True)}">{e(s["nom"])}</a> ({e(urlparse(s["url"]).netloc.removeprefix("www."))})'
                       for s in liste)
    return f'<p class="source">Sources : {liens}</p>'


def reperes(liste):
    if not liste:
        return ""
    return "<h2>Repères</h2>" + "".join(f'<p><b>{e(r["terme"])}</b> : {e(r["definition"])}</p>' for r in liste)


def construire(ed, conf, sortie):
    d = dt.date.fromisoformat(ed["date"])
    date = f"{JOURS[d.weekday()]} {'1er' if d.day == 1 else d.day} {MOIS[d.month - 1]} {d.year}"
    pages = []  # (fichier, titre du sommaire, xhtml)

    def article(rubrique, a):
        if not a["sources"] or not a["paragraphes"]:
            raise SystemExit(f"Article sans texte ou sans source : {a['titre']}")
        corps = (f'<p class="rubrique">{e(rubrique)}</p><h1>{e(a["titre"])}</h1>'
                 + "".join(f"<p>{e(p)}</p>" for p in a["paragraphes"]) + reperes(a.get("reperes")) + sources(a["sources"]))
        n = f"a{len(pages) + 1:02}.xhtml"
        pages.append((n, a["titre"], page(a["titre"], corps)))

    article("À la une", ed["une"])
    for r in ed["rubriques"]:
        for a in r["articles"]:
            article(r["nom"], a)
    if ed.get("breves"):
        corps = "<h1>En bref</h1>" + "".join(
            f'<h2>{e(b["titre"])}</h2><p>{e(b["texte"])}</p>{sources(b["sources"])}' for b in ed["breves"])
        pages.append(("breves.xhtml", "En bref", page("En bref", corps)))

    sommaire = "".join(f'<li><a href="{n}">{e(t)}</a></li>' for n, t, _ in pages)
    if len(ed["a_retenir"]) != 3:
        raise SystemExit("« a_retenir » doit contenir exactement trois points.")
    retenir = "".join(f"<li>{e(p)}</li>" for p in ed["a_retenir"])
    une = page(conf["titre"], f'<p class="titre">{e(conf["titre"])}</p><p class="date">{date}</p>'
               f'<p>{e(ed["chapo"])}</p><h2>À retenir</h2><ul>{retenir}</ul><h2>Au sommaire</h2><ul>{sommaire}</ul>'
               '<p class="source">Rédigé automatiquement par Claude, un modèle d’Anthropic, à partir des sources citées.</p>')
    pages.insert(0, ("une.xhtml", "Sommaire", une))

    titre = f"{conf['titre']} – {date}"
    uid = f"urn:journal:{ed['date']}"
    nav = page("Sommaire", '<nav epub:type="toc" id="toc"><h1>Sommaire</h1><ol>'
               + "".join(f'<li><a href="{n}">{e(t)}</a></li>' for n, t, _ in pages) + "</ol></nav>")
    ncx = ('<?xml version="1.0" encoding="utf-8"?><ncx xmlns="http://www.daisy.org/z3986/2005/ncx/" version="2005-1">'
           f'<head><meta name="dtb:uid" content="{uid}"/></head><docTitle><text>{e(titre)}</text></docTitle><navMap>'
           + "".join(f'<navPoint id="n{i}" playOrder="{i}"><navLabel><text>{e(t)}</text></navLabel><content src="{n}"/></navPoint>'
                     for i, (n, t, _) in enumerate(pages, 1)) + "</navMap></ncx>")
    opf = ('<?xml version="1.0" encoding="utf-8"?><package xmlns="http://www.idpf.org/2007/opf" version="3.0" unique-identifier="id">'
           f'<metadata xmlns:dc="http://purl.org/dc/elements/1.1/"><dc:identifier id="id">{uid}</dc:identifier>'
           f"<dc:title>{e(titre)}</dc:title><dc:language>fr</dc:language><dc:creator>{e(conf['titre'])}</dc:creator>"
           f'<dc:date>{ed["date"]}</dc:date><meta property="dcterms:modified">{ed["date"]}T06:00:00Z</meta></metadata><manifest>'
           '<item id="nav" href="nav.xhtml" media-type="application/xhtml+xml" properties="nav"/>'
           '<item id="ncx" href="toc.ncx" media-type="application/x-dtbncx+xml"/><item id="css" href="style.css" media-type="text/css"/>'
           + "".join(f'<item id="p{i}" href="{n}" media-type="application/xhtml+xml"/>' for i, (n, _, _) in enumerate(pages))
           + '</manifest><spine toc="ncx">' + "".join(f'<itemref idref="p{i}"/>' for i in range(len(pages))) + "</spine></package>")
    parseString(ncx), parseString(opf)
    conteneur = ('<?xml version="1.0"?><container version="1.0" xmlns="urn:oasis:names:tc:opendocument:xmlns:container"><rootfiles>'
                 '<rootfile full-path="OEBPS/content.opf" media-type="application/oebps-package+xml"/></rootfiles></container>')
    sortie.parent.mkdir(exist_ok=True)
    with zipfile.ZipFile(sortie, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("mimetype", "application/epub+zip", zipfile.ZIP_STORED)
        z.writestr("META-INF/container.xml", conteneur)
        for n, c in [("content.opf", opf), ("toc.ncx", ncx), ("nav.xhtml", nav), ("style.css", CSS)] + [(n, x) for n, _, x in pages]:
            z.writestr(f"OEBPS/{n}", c)
    if sortie.stat().st_size > MAX_OCTETS:
        raise SystemExit("EPUB au-delà de 1 Mo : la liseuse le refuserait.")
    textes = [ed["chapo"], *ed["a_retenir"], *ed["une"]["paragraphes"], *(p for r in ed["rubriques"] for a in r["articles"] for p in a["paragraphes"]),
              *(r["definition"] for x in [ed["une"], *(a for y in ed["rubriques"] for a in y["articles"])] for r in x.get("reperes", [])),
              *(b["texte"] for b in ed.get("breves", []))]
    mots = sum(len(t.split()) for t in textes)
    print(f"{titre} : {len(pages)} pages, {mots} mots (~{round(mots / 220)} min), {sortie.stat().st_size // 1024} Ko")


if __name__ == "__main__":
    ed = json.loads((ICI / "edition.json").read_text())
    if ed["date"] != dt.date.today().isoformat() and "--force" not in sys.argv:
        raise SystemExit(f"edition.json est daté du {ed['date']}, pas d'aujourd'hui.")
    construire(ed, json.loads((ICI / "config.json").read_text()), ICI / "docs" / "journal.epub")
    manquantes = {"Grandes voix", "Outil du jour", "Concept du jour", "Vu sur Hacker News"} - {r["nom"] for r in ed["rubriques"]}
    if manquantes:
        print("Attention, rubriques absentes :", ", ".join(sorted(manquantes)))
    # Outils et concepts déjà présentés, pour ne pas les reprendre.
    h = ICI / "historique.json"
    passe = json.loads(h.read_text()) if h.exists() else {}
    for r in ed["rubriques"]:
        if r["nom"] in ("Grandes voix", "Outil du jour", "Concept du jour"):
            passe.setdefault(r["nom"], {})[ed["date"]] = [a["titre"] for a in r["articles"]]
    h.write_text(json.dumps(passe, indent=2, ensure_ascii=False))
    f = ICI / "deja-vu.json"
    vus = json.loads(f.read_text()) if f.exists() else []
    blocs = [ed["une"], *(a for r in ed["rubriques"] for a in r["articles"]), *ed.get("breves", [])]
    vus += [s["url"] for b in blocs for s in b["sources"] if s["url"] not in vus]
    f.write_text(json.dumps(vus[-600:], indent=0, ensure_ascii=False))
