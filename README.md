# Veille IA & Finance

Page web de veille d'actualités **100 % automatique**, sans API d'IA payante, hébergée sur **GitHub Pages** et mise à jour par **GitHub Actions**.

## Contenu

- **3 catégories** : `IA`, `Bourse & ETF`, `Finance & Macro`
- **Onglet Articles (`FR` & `EN`)** : 22 flux RSS officiels gratuits et actifs, résumés enrichis (~420 caractères), limités aux 100 derniers articles
- **Onglet Vidéos & Podcasts (`FR`)** : 15 chaînes YouTube francophones (flux Atom officiels avec retries et conservation du cache en cas d'erreur transitoire) avec miniatures 16:9, limitées aux 75 dernières vidéos
- **Interface web sombre et responsive** (`index.html`, `style.css`, `app.js`) avec anti-cache sur `data.json`, filtres par catégorie/langue et recherche plein texte

## Mise à jour automatique

Le workflow `.github/workflows/update.yml` exécute `update_news.py` :
- automatiquement toutes les heures (`0 * * * *`),
- manuellement depuis l'onglet **Actions** (`workflow_dispatch`).

`data.json` n'est commité et poussé sur `main` que lorsqu'il contient des changements.

## Déploiement GitHub Pages

1. Aller dans **Settings → Pages** du dépôt GitHub.
2. Choisir **Deploy from a branch**.
3. Sélectionner la branche `main` et le dossier `/ (root)`, puis enregistrer.

## Exécution locale

```bash
python -m venv .venv
source .venv/bin/activate  # Windows : .\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
python update_news.py
```

Ouvrir ensuite la page via un petit serveur local (par exemple `python -m http.server`) afin que le navigateur puisse charger `data.json`.
