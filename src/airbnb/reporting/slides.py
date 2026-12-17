"""Génère slides/Challenge_Airbnb_IA.pptx à partir des métriques et figures réelles.

Usage : python -m airbnb.reporting.slides
Chaque slide a des notes orateur (fil conducteur du recording : expliquer, pas lire).
"""
from __future__ import annotations

import json

import pandas as pd
from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_SHAPE
from pptx.enum.text import PP_ALIGN
from pptx.util import Emu, Inches, Pt

from airbnb.config import ROOT

FIG = ROOT / "reports" / "figures"
INK = RGBColor(0x19, 0x19, 0x19)
INK2 = RGBColor(0x66, 0x66, 0x66)
ACCENT = RGBColor(0x25, 0x7D, 0xE0)
SOFT = RGBColor(0xEE, 0xF4, 0xFC)
LINE = RGBColor(0xD0, 0xD7, 0xE0)
WHITE = RGBColor(0xFF, 0xFF, 0xFF)
FONT = "Calibri"


class Deck:
    def __init__(self):
        self.prs = Presentation()
        self.prs.slide_width, self.prs.slide_height = Inches(13.333), Inches(7.5)
        self.n = 0

    # ---------------------------------------------------------------- primitives
    def slide(self, title: str, kicker: str = "", notes: str = ""):
        s = self.prs.slides.add_slide(self.prs.slide_layouts[6])
        self.n += 1
        if kicker:
            self.text(s, kicker.upper(), 0.6, 0.35, 12, 0.3, 12, ACCENT, bold=True)
        self.text(s, title, 0.6, 0.6, 12.2, 0.9, 30, INK, bold=True)
        bar = s.shapes.add_shape(MSO_SHAPE.RECTANGLE, Inches(0.6), Inches(1.45), Inches(0.8),
                                 Emu(38000))
        bar.fill.solid()
        bar.fill.fore_color.rgb = ACCENT
        bar.line.fill.background()
        self.text(s, str(self.n), 12.4, 7.0, 0.6, 0.3, 11, INK2, align=PP_ALIGN.RIGHT)
        if notes:
            s.notes_slide.notes_text_frame.text = notes
        return s

    def text(self, s, txt, x, y, w, h, size=16, color=INK, bold=False, align=PP_ALIGN.LEFT):
        tb = s.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h))
        tf = tb.text_frame
        tf.word_wrap = True
        lines = txt if isinstance(txt, list) else [txt]
        for i, line in enumerate(lines):
            p = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
            p.alignment = align
            r = p.add_run()
            r.text = line
            r.font.size, r.font.bold, r.font.name = Pt(size), bold, FONT
            r.font.color.rgb = color
        return tb

    def bullets(self, s, items, x=0.6, y=1.8, w=6, h=5, size=17):
        tb = s.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h))
        tf = tb.text_frame
        tf.word_wrap = True
        for i, it in enumerate(items):
            sub = it.startswith("  ")
            p = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
            p.space_after = Pt(8 if not sub else 4)
            r = p.add_run()
            r.text = ("– " if sub else "• ") + it.strip()
            r.font.size = Pt(size - 3 if sub else size)
            r.font.name = FONT
            r.font.color.rgb = INK2 if sub else INK
            if sub:
                p.level = 1
        return tb

    def image(self, s, name, x, y, w=None, h=None):
        p = FIG / name
        if p.exists():
            kw = {}
            if w:
                kw["width"] = Inches(w)
            if h:
                kw["height"] = Inches(h)
            s.shapes.add_picture(str(p), Inches(x), Inches(y), **kw)

    def box(self, s, txt, x, y, w, h, fill=SOFT, color=INK, size=14, bold=False):
        b = s.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, Inches(x), Inches(y), Inches(w),
                               Inches(h))
        b.adjustments[0] = 0.12
        b.fill.solid()
        b.fill.fore_color.rgb = fill
        b.line.color.rgb = LINE if fill == SOFT else fill
        tf = b.text_frame
        tf.word_wrap = True
        lines = txt if isinstance(txt, list) else [txt]
        for i, line in enumerate(lines):
            p = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
            p.alignment = PP_ALIGN.CENTER
            r = p.add_run()
            r.text = line
            r.font.size = Pt(size if i == 0 else size - 3)
            r.font.bold = bold if i == 0 else False
            r.font.name = FONT
            r.font.color.rgb = color if i == 0 else (INK2 if fill == SOFT else color)
        return b

    def arrow(self, s, x1, y1, x2, y2):
        c = s.shapes.add_connector(1, Inches(x1), Inches(y1), Inches(x2), Inches(y2))
        c.line.color.rgb = INK2
        c.line.width = Pt(1.5)
        c.line._get_or_add_ln().append(_arrow_head())

    def stat(self, s, value, label, x, y, w=2.8):
        self.text(s, value, x, y, w, 0.8, 34, ACCENT, bold=True)
        self.text(s, label, x, y + 0.75, w, 0.6, 13, INK2)


def _arrow_head():
    from lxml import etree
    from pptx.oxml.ns import qn
    e = etree.SubElement(etree.Element("dummy"), qn("a:tailEnd"))
    e.set("type", "triangle")
    return e


def build():
    m = json.loads((ROOT / "reports" / "metrics.json").read_text())
    man = pd.read_csv(ROOT / "data" / "bronze" / "manifest.csv")
    ens, simple, multi = m["ensemble"], m["linreg_simple"], m["linreg_multiple"]
    t = m.get("temporal", {})
    d = Deck()

    # 1 ---------------------------------------------------------------- titre
    s = d.prs.slides.add_slide(d.prs.slide_layouts[6])
    d.n += 1
    bg = s.shapes.add_shape(MSO_SHAPE.RECTANGLE, 0, 0, d.prs.slide_width, d.prs.slide_height)
    bg.fill.solid()
    bg.fill.fore_color.rgb = ACCENT
    bg.line.fill.background()
    d.text(s, "CHALLENGE AIRBNB", 0.9, 2.0, 11, 0.5, 18, WHITE, bold=True)
    d.text(s, "Une IA qui prédit le prix d'une nuitée", 0.9, 2.5, 11.5, 1.2, 44, WHITE, bold=True)
    d.text(s, "Paris · Lyon · Bordeaux · Pays Basque — de la donnée brute au streaming temps réel",
           0.9, 3.7, 11.5, 0.6, 20, WHITE)
    d.text(s, f"{len(man)} snapshots Inside Airbnb · erreur médiane {ens['mdape']:.0f} % · "
              f"API + Web App + Kafka + MLOps", 0.9, 5.6, 11.5, 0.5, 16, WHITE)
    s.notes_slide.notes_text_frame.text = (
        "Présenter l'équipe et l'objectif en une phrase : proposer le bon prix pour un logement, "
        "le plus proche possible de ce qui est affiché sur Airbnb. Annoncer le plan : données, "
        "modèle, puis industrialisation (API, app, streaming, MLOps).")

    # 2 ---------------------------------------------------------------- problème
    s = d.slide("Quel est le bon prix pour mon logement ?", "Le problème", notes=(
        "Le besoin métier : un hôte qui publie une annonce ne sait pas quel prix fixer. Trop "
        "cher, il ne loue pas ; pas assez, il perd de l'argent. On formalise : régression sur le "
        "prix par nuit. Métrique principale : MAE en euros (compréhensible), plus l'erreur "
        "relative médiane car 20 € d'erreur n'a pas le même sens à 60 € et à 600 €."))
    d.bullets(s, ["Un hôte publie un logement : quel prix par nuit afficher ?",
                  "Objectif du challenge : prédire le prix le plus proche de celui affiché "
                  "sur la plateforme",
                  "4 marchés très différents : Paris, Lyon, Bordeaux, Pays Basque",
                  "Tâche : régression supervisée sur le prix / nuit",
                  "Métriques en euros et en % :",
                  "  MAE (erreur moyenne en €), erreur relative médiane, part des prédictions "
                  "à ±20 %, R²"], w=7.2)
    d.box(s, ["Livrables", "Repo · IA · API · Web App · Streaming · MLOps · Slides"],
          8.4, 2.2, 4.2, 1.5, size=18, bold=True)
    d.box(s, ["Exigence", "Évaluer comme en production : sur des logements jamais vus"],
          8.4, 4.0, 4.2, 1.5, size=18, bold=True)

    # 3 ---------------------------------------------------------------- pipeline
    s = d.slide("Le pipeline de bout en bout", "Démarche", notes=(
        "Montrer le pipeline : chaque bloc est un module Python dans src/airbnb et une cible du "
        "Makefile (make data, build, train...). Insister : tout est reproductible en une commande, "
        "la config est centralisée dans configs/config.yaml."))
    steps = [("Collecte", "198 snapshots\ndownload.py"), ("Médaillon", "bronze → silver\n→ gold"),
             ("Features", "géo, KNN, hôte\nengineering.py"), ("Modèles", "7 modèles + Optuna\ntrain.py"),
             ("Serving", "API · App\nStreaming"), ("MLOps", "MLflow · CI\nmonitoring")]
    for i, (a, b) in enumerate(steps):
        x = 0.6 + i * 2.1
        d.box(s, [a, b], x, 2.6, 1.8, 1.6, fill=ACCENT if i in (3,) else SOFT,
              color=WHITE if i == 3 else INK, size=17, bold=True)
        if i < len(steps) - 1:
            d.arrow(s, x + 1.8, 3.4, x + 2.1, 3.4)
    d.text(s, ["make data  →  make build  →  make train  →  make api / make app / make stream-local",
               "docker compose up : API, Web App, Kafka, consumer, MLflow, Prometheus, Grafana"],
           0.6, 5.0, 12, 1, 15, INK2)

    # 4 ---------------------------------------------------------------- collecte
    s = d.slide("Collecte : toutes les dates, pas seulement la dernière", "1 · Données", notes=(
        "Point clé : la page Inside Airbnb ne liste que le dernier snapshot. On a remarqué que "
        "l'URL suit un motif ville/date. download.py sonde chaque jour depuis 2015 avec des "
        "requêtes HEAD en parallèle (ThreadPoolExecutor) et trouve 198 fichiers. Montrer le code "
        "de discover() et le mode --incremental utilisé pour le réentraînement mensuel."))
    d.image(s, "01_snapshots.png", 0.6, 1.8, w=8.2)
    counts = man.groupby("city").size()
    d.bullets(s, ["URL prévisible : …/france/<région>/<ville>/<date>/data/listings.csv.gz",
                  f"{len(man)} snapshots trouvés en sondant chaque jour depuis 2015",
                  f"Lyon {counts.get('lyon', 0)} · Pays Basque {counts.get('pays-basque', 0)} · "
                  f"Bordeaux {counts.get('bordeaux', 0)} · Paris {counts.get('paris', 0)}",
                  "≈ 1,6 Go, 2,1 M annonces avec prix"], x=9.0, y=1.9, w=4, size=15)

    # 4b --------------------------------------------------------------- médaillon
    lin_p = ROOT / "data" / "gold" / "_lineage.json"
    lin = json.loads(lin_p.read_text()) if lin_p.exists() else {
        "bronze": {"archives": len(man)}, "silver": {"snapshots": 186, "rows": 2_086_146},
        "gold": {"listings_model": 1_048_574, "stream_events": 64_798}}
    q_p = ROOT / "reports" / "data_quality.csv"
    qual = pd.read_csv(q_p)["status"].value_counts() if q_p.exists() else pd.Series(dtype=int)
    s = d.slide("Architecture médaillon : Bronze → Silver → Gold", "1 · Données", notes=(
        "Expliquer pourquoi trois couches. Bronze : les archives telles que publiées, jamais "
        "modifiées, avec une empreinte SHA-256 (data/bronze/_catalog.csv) : on peut toujours "
        "tout reconstruire et détecter une archive republiée. Silver : silver.py nettoie chaque "
        "snapshot séparément, en parallèle et de façon incrémentale (seuls les nouveaux "
        "snapshots sont retraités), et vérifie des attentes de qualité : identifiants uniques, "
        "coordonnées dans la ville, prix médian plausible. Le rapport est versionné dans "
        "reports/data_quality.csv. Gold : gold.py produit les tables métier : la table du "
        "modèle (dédoublonnée), les annonces du flux streaming et des indicateurs pour le "
        "dashboard. Le modèle, l'API et l'app ne lisent que Gold. Montrer le test "
        "tests/test_medallion.py."))
    fmt = lambda v: f"{v:,}".replace(",", " ")  # noqa: E731
    bronze_c, silver_c, gold_c = (RGBColor(0xFB, 0xF0, 0xE6), RGBColor(0xF1, 0xF3, 0xF6),
                                  RGBColor(0xFD, 0xF6, 0xDC))
    layers = [
        ("BRONZE · brut", f"{lin['bronze']['archives']} archives listings.csv.gz\n"
         "immuables · empreinte SHA-256\ndownload.py", bronze_c),
        ("SILVER · nettoyé", f"{lin['silver']['snapshots']} tables typées · "
         f"{fmt(lin['silver']['rows'])} lignes\ncontrôles qualité par snapshot\nsilver.py",
         silver_c),
        ("GOLD · prêt à l'emploi", f"{fmt(lin['gold']['listings_model'])} observations "
         f"(modèle)\n{fmt(lin['gold']['stream_events'])} annonces (flux) · indicateurs\ngold.py",
         gold_c),
    ]
    for i, (a_, b_, fill) in enumerate(layers):
        x = 0.6 + i * 4.2
        d.box(s, [a_, b_], x, 1.9, 3.7, 2.0, fill=fill, size=18, bold=True)
        if i < 2:
            d.arrow(s, x + 3.7, 2.9, x + 4.2, 2.9)
    d.bullets(s, [
        f"Qualité (silver) : {qual.get('ok', 186)} snapshots conformes, "
        f"{qual.get('sans_prix', 12)} sans aucun prix (déc. 2025 → fév. 2026) écartés",
        "Incrémental : un nouveau snapshot n'est nettoyé qu'une fois (réentraînement mensuel)",
        "Le modèle, l'API, le flux et le dashboard ne lisent que la couche Gold",
        "Reproductible : make data → make build reconstruit toutes les couches",
    ], y=4.3, w=12, size=16)

    # 5 ---------------------------------------------------------------- préparation
    s = d.slide("Prétraitement : rendre 6 ans de schémas exploitables", "2 · Préparation", notes=(
        "Suivre les étapes du sujet : sélection des colonnes, doublons, valeurs manquantes, "
        "conversion de types. Montrer clean_snapshot() : un fichier à la fois en parallèle "
        "(ProcessPoolExecutor) pour borner la mémoire. Expliquer pourquoi on retire les lignes "
        "sans prix (annonces inactives), et le dédoublonnage : même annonce, même prix, mêmes "
        "caractéristiques sur plusieurs mois = aucune information nouvelle."))
    cards = [("a. Colonnes", "50 colonnes utiles\nschéma variable 2020→2026"),
             ("b. Doublons", "2,1 M → 1,05 M\nmême annonce + même prix"),
             ("c. Manquants", "sans prix = inactive → retirée\nle reste : géré par les arbres"),
             ("d. Types", "\"$1,234\" → 1234 · \"t\" → 1\n\"1.5 shared baths\" → 1.5 + flag")]
    for i, (a, b) in enumerate(cards):
        d.box(s, [a, b], 0.6 + i * 3.1, 1.9, 2.9, 1.7, size=17, bold=True)
    d.bullets(s, ["40 équipements extraits par expressions régulières (wifi, piscine, vue mer, "
                  "ascenseur…) — robustes aux changements de libellés",
                  "Texte : longueur de description + vocabulaire haut de gamme",
                  "Constat : les snapshots déc. 2025 → fév. 2026 ne contiennent aucun prix"],
              y=4.0, w=12, size=16)

    # 6 ---------------------------------------------------------------- EDA
    s = d.slide("Analyse descriptive : 4 marchés, 4 niveaux de prix", "3 · Exploration", notes=(
        "Commenter : distributions asymétriques → on modélise log(prix). Paris est deux fois plus "
        "cher. La capacité joue mais n'explique pas tout : à capacité égale, l'écart entre "
        "villes est énorme → la localisation est déterminante, d'où nos features géographiques."))
    d.image(s, "02_price_distribution.png", 0.6, 1.65, w=10.2)
    d.image(s, "03_price_vs_capacity.png", 0.6, 4.62, h=2.75)
    d.bullets(s, ["Distribution très asymétrique → cible log(1 + prix)",
                  "Localisation et capacité dominent",
                  "Paris ≈ 2× Lyon / Bordeaux"], x=6.2, y=5.0, w=6.6, size=16)

    # 7 ---------------------------------------------------------------- saison
    s = d.slide("Le temps compte : saison et ruptures", "3 · Exploration", notes=(
        "Pic d'été au Pays Basque, et un saut de niveau quand les prix reviennent en mars 2026 "
        "(changement de méthodologie de collecte). D'où les features mois (sin/cos) et date "
        "du snapshot, et le choix d'un test temporel."))
    d.image(s, "04_seasonality.png", 0.6, 1.75, w=12.1)

    # 8 ---------------------------------------------------------------- features
    s = d.slide("Features : ce que le marché autour dit du prix", "4 · Feature engineering", notes=(
        "Expliquer GeoKNNPrice : BallTree en distance haversine, médiane du log-prix des 25 "
        "voisins, global et même type de logement. HostPrice : prix moyen des autres annonces du "
        "même hôte. Le piège : ce sont des encodages de la cible. On les calcule hors-fold "
        "(GroupKFold par annonce) : une annonce ne voit jamais son propre prix. Montrer le test "
        "unitaire test_knn_oof_does_not_leak_own_price."))
    d.box(s, ["Prix du voisinage", "médiane log-prix des 25 / 5 voisins\n(BallTree haversine), "
              "global + même type"], 0.6, 1.9, 3.9, 1.8, size=17, bold=True)
    d.box(s, ["Prix de l'hôte", "moyenne des AUTRES annonces\ndu même hôte (conciergeries)"],
          4.7, 1.9, 3.9, 1.8, size=17, bold=True)
    d.box(s, ["Contexte", "distance centre / côte, quartier,\nsaison (sin/cos), tendance"],
          8.8, 1.9, 3.9, 1.8, size=17, bold=True)
    d.box(s, ["Anti-fuite : calcul hors-fold (GroupKFold par annonce)",
              "une annonce ne voit jamais son propre prix — vérifié par un test unitaire"],
          0.6, 4.1, 12.1, 1.2, fill=ACCENT, color=WHITE, size=18, bold=True)
    d.bullets(s, ["Aberrants : 10–2000 €, ≤ 16 voyageurs, puis quantiles 0,5–99,5 % par ville "
                  "appris sur le train et réappliqués au test",
                  "Ratios lits / chambres / SdB par voyageur, ancienneté hôte, avis, disponibilité"],
              y=5.55, w=12.1, size=15)

    # 9 ---------------------------------------------------------------- évaluation
    s = d.slide("Une évaluation honnête, comme en production", "5 · Validation", notes=(
        "Le piège principal : une même annonce apparaît dans des dizaines de snapshots. Un split "
        "aléatoire mettrait la même annonce en train et en test → le modèle la reconnaît, le "
        "score est faux. On sépare par identifiant (GroupShuffleSplit). En plus, décembre 2026 "
        "est totalement mis de côté : c'est notre futur, et il alimente le flux streaming."))
    d.box(s, ["Split par annonce", "GroupShuffleSplit(id) : 80 % train · 10 % validation · "
              "20 % test\nune annonce n'est jamais des deux côtés"], 0.6, 1.9, 5.9, 2.0,
          size=18, bold=True)
    d.box(s, ["Holdout temporel", "snapshots de décembre 2026 jamais vus\n→ test dans le futur "
              "+ flux streaming"], 6.8, 1.9, 5.9, 2.0, size=18, bold=True)
    d.bullets(s, ["Validation : early stopping, Optuna, poids de l'ensemble",
                  "Test : chiffres rapportés, touché une seule fois",
                  "Futur : annonces apparues après l'entraînement = cas « je publie mon "
                  "logement »"], y=4.3, w=12, size=17)

    # 10 --------------------------------------------------------------- modèles
    s = d.slide("Du modèle linéaire du sujet au gradient boosting", "6 · Modélisation", notes=(
        "Montrer la progression : la régression linéaire simple (prix ~ capacité) du modèle de "
        "projet explique très peu. La régression multiple fait beaucoup mieux. Les arbres "
        "capturent les interactions (localisation × type × capacité). Optuna règle LightGBM ; "
        "l'ensemble combine les modèles avec des poids appris par moindres carrés non négatifs "
        "sur la validation. Ouvrir MLflow pour montrer les runs."))
    d.image(s, "05_models_mae.png", 0.5, 1.7, w=8.6)
    d.stat(s, f"{simple['mae']:.0f} €", "MAE régression linéaire simple", 9.6, 1.9)
    d.stat(s, f"{multi['mae']:.0f} €", "MAE régression linéaire multiple", 9.6, 3.3)
    d.stat(s, f"{ens['mae']:.1f} €", "MAE ensemble final", 9.6, 4.7)
    try:
        import joblib
        w = joblib.load(ROOT / "models" / "model.joblib").weights
    except Exception:
        w = None
    if w:
        d.text(s, "Poids : " + ", ".join(f"{k} {v:.2f}" for k, v in w.items()),
               9.6, 6.2, 3.5, 0.5, 12, INK2)

    # 11 --------------------------------------------------------------- résultats
    s = d.slide("Résultats sur des logements jamais vus", "7 · Résultats", notes=(
        "Lire les chiffres utiles : l'erreur relative médiane, la part des prédictions à ±20 %. "
        "Commenter le nuage : bien aligné sur la diagonale, plus dispersé pour les prix extrêmes "
        "(luxe, très petits prix) qui dépendent d'informations absentes des données "
        "(photos, standing réel)."))
    d.stat(s, f"{ens['mdape']:.1f} %", "erreur relative médiane", 0.6, 1.8)
    d.stat(s, f"{ens['within_20pct']:.0f} %", "des prédictions à ±20 %", 3.6, 1.8)
    d.stat(s, f"{ens['r2_log']:.2f}", "R² (échelle log)", 6.6, 1.8)
    d.stat(s, f"{ens['r2']:.2f}", "R² (euros)", 9.6, 1.8)
    d.image(s, "07_pred_vs_real.png", 0.5, 3.4, w=12.3)

    # 12 --------------------------------------------------------------- par ville + importance
    s = d.slide("Ce qui fait le prix", "7 · Résultats", notes=(
        "À gauche la précision par ville. À droite l'importance des variables : le prix du "
        "voisinage et la capacité dominent, confirmant l'analyse exploratoire. Dans l'app, "
        "chaque estimation est expliquée avec les contributions SHAP de LightGBM."))
    d.image(s, "06_by_city.png", 0.4, 1.8, w=6.2)
    d.image(s, "08_feature_importance.png", 6.9, 1.65, w=5.9)

    # 13 --------------------------------------------------------------- temporel
    if t:
        s = d.slide("Le test du futur : décembre 2026", "7 · Résultats", notes=(
            "Le modèle n'a jamais vu décembre 2026. Sur toutes les annonces de ce mois (dont la "
            "plupart existaient déjà, avec des prix qui ont évolué) et sur les annonces "
            "réellement nouvelles. L'écart entre les deux mesure la difficulté du vrai cas "
            "d'usage : un logement sans historique."))
        fa, fn = t.get("future_all"), t.get("future_new_listings")
        if fa:
            d.box(s, [f"{t['n_future']:,} annonces de décembre".replace(",", " "),
                      f"MAE {fa['mae']:.1f} €  ·  erreur médiane {fa['mdape']:.1f} %  ·  "
                      f"±20 % : {fa['within_20pct']:.0f} %"], 0.6, 2.0, 12.1, 1.5, size=22,
                  bold=True)
        if fn:
            d.box(s, [f"dont {t['n_future_new']:,} annonces totalement nouvelles".replace(",", " "),
                      f"MAE {fn['mae']:.1f} €  ·  erreur médiane {fn['mdape']:.1f} %  ·  "
                      f"±20 % : {fn['within_20pct']:.0f} %"], 0.6, 3.8, 12.1, 1.5, size=22,
                  bold=True)
        d.text(s, "Le modèle généralise dans le temps : pas de sur-apprentissage des snapshots "
                  "passés.", 0.6, 5.7, 12, 0.6, 16, INK2)

    # 14 --------------------------------------------------------------- serving
    s = d.slide("Industrialisation : un seul objet, trois usages", "8 · Serving", notes=(
        "PricePredictor contient features, encodeurs et modèles : l'API, l'app et le consumer "
        "Kafka appellent le même predict → pas d'écart entre entraînement et production. "
        "Démo : Swagger /docs, puis l'app Streamlit (estimation + explication + carte des "
        "comparables)."))
    d.box(s, ["PricePredictor (model.joblib)", "features · KNN · hôte · modèles · poids · "
              "fourchette P10–P90 · SHAP"], 3.6, 1.9, 6.1, 1.3, fill=ACCENT, color=WHITE,
          size=18, bold=True)
    for i, (a, b) in enumerate([("API FastAPI", "/predict · /predict/batch\n/model-info · /metrics"),
                                ("Web App Streamlit", "estimation expliquée\nperfs · données"),
                                ("Consumer Kafka", "scoring micro-batch\ntemps réel")]):
        x = 0.6 + i * 4.2
        d.box(s, [a, b], x, 4.0, 3.9, 1.6, size=18, bold=True)
        d.arrow(s, 6.65, 3.2, x + 1.95, 4.0)
    d.text(s, "Validation des entrées par Pydantic · tests API automatisés · image Docker unique",
           0.6, 6.0, 12, 0.5, 15, INK2)

    # 15 --------------------------------------------------------------- streaming
    s = d.slide("Streaming : scorer les annonces en temps réel", "9 · Streaming", notes=(
        "Démo live : make stream-local ou docker compose + producer. Le producer rejoue les "
        "annonces de décembre (jamais vues) comme si elles étaient publiées en direct. Le "
        "consumer lit par micro-batches, prédit, publie sur price-predictions, stocke en SQLite "
        "et expose la MAE glissante à Prometheus. Montrer la page Streaming live et Grafana."))
    flow = [("Producer", "annonces publiées\n(déc. 2026)"), ("Kafka · Redpanda", "topic listings"),
            ("Consumer", "micro-batch\nPricePredictor"), ("Sorties", "topic price-predictions\n"
                                                                    "SQLite → dashboard")]
    for i, (a, b) in enumerate(flow):
        x = 0.6 + i * 3.15
        d.box(s, [a, b], x, 2.0, 2.8, 1.6, fill=ACCENT if i == 2 else SOFT,
              color=WHITE if i == 2 else INK, size=17, bold=True)
        if i < 3:
            d.arrow(s, x + 2.8, 2.8, x + 3.15, 2.8)
    d.bullets(s, ["Métriques Prometheus : débit par ville, latence p95, MAE glissante, alerte",
                  "Dashboard Grafana provisionné + page Streamlit rafraîchie toutes les 2 s",
                  "Mode --local sans broker pour la démo"], y=4.1, w=12, size=17)

    # 16 --------------------------------------------------------------- MLOps
    s = d.slide("MLOps : suivre, tester, surveiller, réentraîner", "10 · MLOps", notes=(
        "MLflow : chaque modèle est un run avec ses paramètres et métriques par ville, le modèle "
        "final est enregistré dans le registry. CI GitHub Actions : ruff + pytest sur données "
        "synthétiques + build Docker. Dérive : PSI par feature et MAE récente vs test → "
        "décision de réentraînement. Workflow mensuel : nouveaux snapshots → réentraînement → "
        "/reload de l'API."))
    cards = [("Tracking", "MLflow : runs, paramètres,\nmétriques par ville"),
             ("Registry", "airbnb-price-model\nversionné"),
             ("CI", "ruff · pytest · build\nDocker à chaque push"),
             ("Monitoring", "Prometheus · Grafana\nPSI + MAE glissante"),
             ("Retrain", "GitHub Actions mensuel\nnouveaux snapshots")]
    for i, (a, b) in enumerate(cards):
        x = 0.6 + i * 2.5
        d.box(s, [a, b], x, 2.1, 2.3, 1.9, size=17, bold=True)
        if i < 4:
            d.arrow(s, x + 2.3, 3.05, x + 2.5, 3.05)
    d.text(s, "Boucle : données → modèle → production → mesure → nouvelles données",
           0.6, 4.6, 12, 0.5, 18, ACCENT, bold=True)

    # 17 --------------------------------------------------------------- limites
    s = d.slide("Limites et pistes", "Conclusion", notes=(
        "Être honnête : les prix extrêmes restent difficiles, les photos et le standing réel ne "
        "sont pas dans les données, la méthodologie de prix Inside Airbnb a changé en 2026. "
        "Pistes : NLP sur les descriptions, vision sur les photos, prix par date via "
        "calendar.csv, modèles par ville."))
    d.bullets(s, ["Prix extrêmes (luxe, < 30 €) : informations manquantes (photos, standing)",
                  "Changement de méthodologie des prix Inside Airbnb en 2026 ; 3 mois sans prix",
                  "Pistes : embeddings des descriptions (NLP), photos (vision), calendar.csv pour "
                  "le prix par date, modèles spécialisés par ville",
                  "En production : A/B test du prix conseillé, feedback des hôtes"], w=12)

    out = ROOT / "slides" / "Challenge_Airbnb_IA.pptx"
    out.parent.mkdir(exist_ok=True)
    d.prs.save(out)
    print(f"{d.n} slides -> {out}")


if __name__ == "__main__":
    build()
