# Mon journal

Une veille IA et développement, rédigée chaque matin par Claude et livrée en EPUB sur une liseuse Xteink sous CrossPoint.

- `config.json` : sujets, flux suivis, fenêtre de temps
- `collecte.py` : relève les titres récents, ou le texte des URL passées en argument
- `edition.json` : contenu de la dernière édition
- `construire.py` : fabrique `docs/journal.epub`
- `publier.sh` : fabrique, pousse et vérifie la mise en ligne
- `plugin/journal/` : dossier à copier dans `/plugins/` sur la carte SD (CrossPoint 2.1.0 ou plus récent)
