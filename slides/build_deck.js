// Génère slides/Challenge_Airbnb_IA.pptx à partir des résultats réels du projet.
//
// Usage : cd slides && npm install && node build_deck.js   (ou : make slides)
//
// Sources : reports/metrics.json, reports/feature_importance.csv, reports/drift_report.json,
// reports/data_quality.csv, data/bronze/manifest.csv, data/gold/_lineage.json,
// reports/figures/*.png et report/figures/*.png (captures de l'application).
// Chaque slide porte des notes orateur : le fil du recording (expliquer, pas lire).

const fs = require("fs");
const path = require("path");
const pptxgen = require("pptxgenjs");

const ROOT = path.resolve(__dirname, "..");
const OUT = path.join(__dirname, "Challenge_Airbnb_IA.pptx");

// ------------------------------------------------------------------ données
const readJSON = (p, fallback) => {
  const f = path.join(ROOT, p);
  return fs.existsSync(f) ? JSON.parse(fs.readFileSync(f, "utf8")) : fallback;
};
const readCSV = (p) => {
  const f = path.join(ROOT, p);
  if (!fs.existsSync(f)) return [];
  const [head, ...rows] = fs.readFileSync(f, "utf8").trim().split(/\r?\n/);
  const cols = head.split(",");
  return rows.map((r) => Object.fromEntries(r.split(",").map((v, i) => [cols[i], v])));
};

const M = readJSON("reports/metrics.json");
const DRIFT = readJSON("reports/drift_report.json", {});
const LIN = readJSON("data/gold/_lineage.json", {
  bronze: { archives: 198 }, silver: { snapshots: 186, rows: 2086146 },
  gold: { listings_model: 1048574, stream_events: 64798 },
});
const MANIFEST = readCSV("data/bronze/manifest.csv");
const QUALITY = readCSV("reports/data_quality.csv");
const IMPORTANCE = readCSV("reports/feature_importance.csv")
  .map((r) => ({ name: r[""], gain: Number(r.gain) }));

const ENS = M.ensemble;
const FUT = M.temporal.future_all;
const NEW = M.temporal.future_new_listings;

const count = (rows, key, val) => rows.filter((r) => r[key] === val).length;
const nOk = count(QUALITY, "status", "ok") || 186;
const nNoPrice = count(QUALITY, "status", "sans_prix") || 12;

// Nombres au format français
const fr = (v, d = 1) => v.toFixed(d).replace(".", ",");
const int = (v) => Math.round(v).toString().replace(/\B(?=(\d{3})+(?!\d))/g, " ");
const eur = (v, d = 1) => `${fr(v, d)} €`;
const pct = (v, d = 1) => `${fr(v, d)} %`;

// ------------------------------------------------------------------ thème
const THEME = {
  name: "Challenge Airbnb",
  headFontFace: "Arial",
  bodyFontFace: "Arial",
  colors: {
    dk1: "1F2933", lt1: "FFFFFF", dk2: "6B7280", lt2: "F4F5F7",
    accent1: "D9485F", accent2: "257DE0", accent3: "F47230",
    accent4: "00B894", accent5: "F2A600", accent6: "3E4C59",
    hlink: "D9485F", folHlink: "A33A4C",
  },
};
const HEX = THEME.colors;
const GREY_BAR = "C9CED6";
const LINE = "E4E7EB";
const ON_DARK = "C9CED6";
const CITY = {
  paris: { label: "Paris", hex: HEX.accent2 },
  lyon: { label: "Lyon", hex: HEX.accent3 },
  bordeaux: { label: "Bordeaux", hex: HEX.accent4 },
  "pays-basque": { label: "Pays Basque", hex: HEX.accent5 },
};
const CITY_ORDER = ["paris", "lyon", "bordeaux", "pays-basque"];

const pres = new pptxgen();
pres.layout = "LAYOUT_WIDE"; // 13,33 × 7,5 in
pres.title = "Challenge Airbnb : prédire le prix d'une nuitée";
pres.author = "Groupe 13 : Antoine Blain, Evan Martin, Yan Langwana";
pres.subject = "IPSSI, Intelligence artificielle et Machine Learning";
pres.theme = { headFontFace: THEME.headFontFace, bodyFontFace: THEME.bodyFontFace };
const C = pres.SchemeColor;

const W = 13.333;
const X0 = 0.6;
const CW = W - 2 * X0; // largeur utile 12,13 in

// ------------------------------------------------------------------ layouts
pres.defineSlideMaster({
  title: "CONTENU",
  background: { color: C.background1 },
  margin: [0.5, 0.6, 0.6, 0.6],
  objects: [
    { placeholder: { options: { name: "kicker", type: "body", x: X0, y: 0.42, w: CW, h: 0.32,
      fontSize: 13, bold: true, color: C.accent1, charSpacing: 1.5, margin: 0, valign: "top" },
      text: "" } },
    { placeholder: { options: { name: "title", type: "title", x: X0, y: 0.74, w: CW, h: 0.78,
      fontSize: 34, bold: true, color: C.text1, margin: 0, valign: "top", align: "left" }, text: "" } },
    { text: { text: "Challenge Airbnb · Groupe 13 · IPSSI", options: { x: X0, y: 7.02, w: 6,
      h: 0.28, fontSize: 10, color: C.text2, margin: 0 } } },
  ],
  slideNumber: { x: W - X0 - 0.8, y: 7.02, w: 0.8, h: 0.28, fontSize: 10, color: C.text2,
    align: "right", margin: 0 },
});
pres.defineSlideMaster({
  title: "SOMBRE",
  background: { color: C.text1 },
  objects: [
    { placeholder: { options: { name: "kicker", type: "body", x: X0, y: 0.6, w: CW, h: 0.35,
      fontSize: 14, bold: true, color: C.accent1, charSpacing: 1.5, margin: 0, valign: "top" },
      text: "" } },
    { placeholder: { options: { name: "title", type: "title", x: X0, y: 1.0, w: CW, h: 1.0,
      fontSize: 40, bold: true, color: C.background1, margin: 0, valign: "top", align: "left" }, text: "" } },
  ],
});

// ------------------------------------------------------------------ helpers
let section = "";
function contentSlide(kicker, title, notes) {
  const s = pres.addSlide({ masterName: "CONTENU", sectionTitle: section });
  s.addText(kicker.toUpperCase(), { placeholder: "kicker" });
  s.addText(title, { placeholder: "title" });
  if (notes) s.addNotes(notes);
  return s;
}

function text(s, t, o) {
  s.addText(t, { isTextBox: true, margin: 0, fontSize: 15, color: C.text1, valign: "top", ...o });
}

function card(s, x, y, w, h, fill = C.background2, name = "card") {
  s.addShape(pres.shapes.ROUNDED_RECTANGLE, { x, y, w, h, rectRadius: 0.08,
    fill: { color: fill }, line: { color: fill, width: 0 }, objectName: name });
}

function badge(s, x, y, label, fill = C.accent1, d = 0.5) {
  s.addShape(pres.shapes.OVAL, { x, y, w: d, h: d, fill: { color: fill },
    line: { color: fill, width: 0 }, objectName: `badge ${label}` });
  s.addText(String(label), { isTextBox: true, x, y, w: d, h: d, margin: 0, align: "center",
    valign: "middle", fontSize: d > 0.45 ? 16 : 13, bold: true, color: C.background1 });
}

function stat(s, x, y, w, value, label, color = C.accent1, size = 40) {
  text(s, value, { x, y, w, h: size / 60 + 0.05, fontSize: size, bold: true, color,
    valign: "bottom" });
  text(s, label, { x, y: y + size / 60 + 0.12, w, h: 0.6, fontSize: 14, color: C.text2 });
}

function arrow(s, x, y, w = 0.4, color = C.text2) {
  text(s, "→", { x, y, w, h: 0.5, fontSize: 22, color, align: "center", valign: "middle",
    bold: true });
}

function pngSize(file) {
  const b = fs.readFileSync(file);
  return { w: b.readUInt32BE(16), h: b.readUInt32BE(20) };
}

// Image ajustée dans une boîte (ratio conservé, centrée)
function image(s, rel, x, y, maxW, maxH, alt) {
  const file = path.join(ROOT, rel);
  if (!fs.existsSync(file)) return;
  const { w: pw, h: ph } = pngSize(file);
  const r = pw / ph;
  let w = maxW;
  let h = w / r;
  if (h > maxH) { h = maxH; w = h * r; }
  s.addImage({ path: file, x: x + (maxW - w) / 2, y: y + (maxH - h) / 2, w, h, altText: alt });
}

const AXIS = {
  catAxisLabelColor: HEX.dk2, valAxisLabelColor: HEX.dk2,
  catAxisLabelFontFace: "Arial", valAxisLabelFontFace: "Arial",
  catAxisLabelFontSize: 12, valAxisLabelFontSize: 11,
  dataLabelColor: HEX.dk1, dataLabelFontFace: "Arial", dataLabelFontSize: 12,
  catAxisLineShow: false, valAxisLineShow: false,
  valGridLine: { style: "none" }, catGridLine: { style: "none" },
  showLegend: false, titleColor: HEX.dk1, titleFontFace: "Arial", titleFontSize: 14,
};

// ================================================================== 1 · titre
section = "Introduction";
pres.addSection({ title: section });
{
  const s = pres.addSlide({ masterName: "SOMBRE", sectionTitle: section });
  s.addText("IPSSI · INTELLIGENCE ARTIFICIELLE ET MACHINE LEARNING", { placeholder: "kicker" });
  s.addText("Prédire le prix d'une nuitée Airbnb", { placeholder: "title" });
  text(s, "Bordeaux · Lyon · Paris · Pays Basque", { x: X0, y: 2.05, w: CW, h: 0.5,
    fontSize: 20, color: ON_DARK });

  const kpis = [
    [eur(ENS.mae), "erreur moyenne"],
    [pct(ENS.mdape), "erreur médiane"],
    [fr(ENS.r2, 2), "R² du modèle final"],
    [String(MANIFEST.length || 198), "snapshots collectés"],
  ];
  kpis.forEach(([v, l], i) => {
    const x = X0 + i * 3.08;
    text(s, v, { x, y: 3.35, w: 2.9, h: 0.8, fontSize: 40, bold: true, color: C.accent1,
      valign: "bottom" });
    text(s, l, { x, y: 4.25, w: 2.9, h: 0.4, fontSize: 15, color: ON_DARK });
  });

  s.addShape(pres.shapes.LINE, { x: X0, y: 5.6, w: CW, h: 0, line: { color: "3E4C59", width: 1 } });
  text(s, "GROUPE 13", { x: X0, y: 5.85, w: 4, h: 0.3, fontSize: 12, bold: true, color: ON_DARK,
    charSpacing: 1.5 });
  text(s, "Antoine Blain · Evan Martin · Yan Langwana", { x: X0, y: 6.17, w: 7, h: 0.4,
    fontSize: 18, color: C.background1 });
  text(s, "ENSEIGNANT", { x: 8.4, y: 5.85, w: 4, h: 0.3, fontSize: 12, bold: true,
    color: ON_DARK, charSpacing: 1.5 });
  text(s, "Sayf Bejaoui · décembre 2026", { x: 8.4, y: 6.17, w: 4.3, h: 0.4, fontSize: 18,
    color: C.background1 });
  s.addNotes(
    "Présenter l'équipe et l'objectif en une phrase : proposer le bon prix pour un logement, le "
    + "plus proche possible de celui affiché sur Airbnb, à Bordeaux, Lyon, Paris et au Pays Basque. "
    + `Donner tout de suite le résultat : ${eur(ENS.mae)} d'erreur moyenne et ${pct(ENS.mdape)} `
    + "d'erreur médiane, mesurées sur des annonces que le modèle n'a jamais vues. Annoncer le "
    + "plan : données, modèle, puis mise en production.");
}

// ================================================================== 2 · démarche
{
  const s = contentSlide("Démarche", "Le bon prix, sur des annonces jamais vues",
    "Le besoin : un hôte qui publie une annonce ne sait pas quel prix fixer. Trop cher, il ne loue "
    + "pas ; pas assez, il perd de l'argent. C'est une régression sur le prix par nuit. Métrique "
    + "principale : la MAE en euros ; on la complète par l'erreur relative médiane, car 20 € "
    + "d'erreur n'ont pas le même sens à 60 € et à 600 €. Puis le pipeline : chaque bloc est un "
    + "module de src/airbnb et une cible du Makefile ; tout se reproduit en une commande. Ouvrir "
    + "le Makefile et configs/config.yaml.");
  const steps = [
    ["Collecte", "198 snapshots"], ["Médaillon", "bronze → gold"],
    ["Variables", "voisinage, hôte"], ["Modèles", "9 modèles"],
    ["Serving", "API · App · Kafka"], ["MLOps", "MLflow · CI"],
  ];
  const gap = 0.3;
  const w = (CW - gap * 5) / 6;
  steps.forEach(([t, d], i) => {
    const x = X0 + i * (w + gap);
    const hl = i === 3;
    card(s, x, 1.95, w, 2.2, hl ? C.accent1 : C.background2, `étape ${t}`);
    badge(s, x + 0.25, 2.2, i + 1, hl ? C.text1 : C.accent1, 0.45);
    text(s, t, { x: x + 0.25, y: 2.95, w: w - 0.4, h: 0.4, fontSize: 18, bold: true,
      color: hl ? C.background1 : C.text1 });
    text(s, d, { x: x + 0.25, y: 3.4, w: w - 0.35, h: 0.4, fontSize: 14,
      color: hl ? C.background1 : C.text2 });
  });

  const kpi = [["MAE", "erreur moyenne en €"], ["Erreur médiane", "écart relatif, en %"],
    ["R²", "variance expliquée"]];
  const kw = (CW - 2 * 0.3) / 3;
  kpi.forEach(([t, d], i) => {
    const x = X0 + i * (kw + 0.3);
    text(s, t, { x, y: 4.5, w: kw, h: 0.45, fontSize: 20, bold: true, color: C.accent1 });
    text(s, d, { x, y: 4.95, w: kw, h: 0.4, fontSize: 15, color: C.text2 });
  });

  card(s, X0, 5.7, CW, 1.0, C.text1, "commandes");
  text(s, "make data  →  make build  →  make train  →  make app", { x: X0 + 0.4, y: 5.7,
    w: CW - 0.8, h: 1.0, fontSize: 17, bold: true, fontFace: "Courier New",
    color: C.background1, valign: "middle" });
}

// ================================================================== 3 · données
section = "Données";
pres.addSection({ title: section });
{
  const s = contentSlide("01 · Données", "198 snapshots, organisés en médaillon",
    "Collecte : la page Inside Airbnb ne liste que le dernier snapshot de chaque ville. L'URL suit "
    + "un motif région / ville / date : download.py sonde chaque jour depuis 2015 avec des requêtes "
    + "HEAD en parallèle et trouve 198 fichiers. Montrer discover(). Puis les trois couches. "
    + "Bronze : les archives telles que publiées, avec une empreinte SHA-256. Silver : silver.py "
    + `nettoie chaque snapshot et vérifie la qualité ; ${nNoPrice} snapshots n'ont aucun prix `
    + "(décembre 2025 à février 2026) et sont écartés. Gold : la table du modèle dédoublonnée, "
    + "les annonces du flux et les indicateurs du dashboard. Le modèle, l'API et l'application "
    + "ne lisent que Gold. Montrer reports/data_quality.csv et tests/test_medallion.py.");
  image(s, "reports/figures/01_snapshots.png", X0, 1.8, 8.3, 2.6,
    "Chronologie des 198 snapshots par ville");
  const x = 9.3;
  stat(s, x, 2.0, W - X0 - x, String(MANIFEST.length || 198), "snapshots trouvés,\n"
    + "au lieu d'un par ville", C.accent1, 60);

  const layers = [
    ["BRONZE", `${LIN.bronze.archives} archives`, "brutes, empreinte SHA-256", "FBF0E6", "A8693A"],
    ["SILVER", `${fr(LIN.silver.rows / 1e6, 2)} M lignes`, `${nOk} snapshots conformes`,
      "EEF1F5", "5E6B7C"],
    ["GOLD", `${fr(LIN.gold.listings_model / 1e6, 2)} M obs.`, "seule couche lue en aval",
      "FCF3D6", "A07D0E"],
  ];
  const gap = 0.55;
  const w = (CW - 2 * gap) / 3;
  layers.forEach(([k, big, d, fill, ink], i) => {
    const lx = X0 + i * (w + gap);
    card(s, lx, 4.65, w, 2.05, fill, `couche ${k}`);
    text(s, k, { x: lx + 0.35, y: 4.85, w: w - 0.7, h: 0.3, fontSize: 13, bold: true, color: ink,
      charSpacing: 1.5 });
    text(s, big, { x: lx + 0.35, y: 5.2, w: w - 0.7, h: 0.6, fontSize: 28, bold: true });
    text(s, d, { x: lx + 0.35, y: 5.9, w: w - 0.7, h: 0.4, fontSize: 14, color: C.text2 });
    if (i < 2) arrow(s, lx + w + 0.05, 5.45, gap - 0.1);
  });
}

// ================================================================== 4 · préparation et exploration
{
  const s = contentSlide("02 · Préparation", "Nettoyer, puis comprendre les prix",
    "Les étapes du sujet : sélection d'une cinquantaine de colonnes, suppression des doublons "
    + "(même annonce, même prix sur plusieurs mois), retrait des lignes sans prix, conversion des "
    + "types (\"$1,234\" devient 1234, les équipements deviennent 40 indicateurs). Les valeurs "
    + "aberrantes : règles métier puis quantiles par ville appris sur le train seulement. Montrer "
    + "clean_snapshot() et deduplicate(). Ensuite le graphique : les prix sont très asymétriques, "
    + "d'où la cible log(1 + prix) ; Paris est plus de deux fois plus cher que Lyon. On peut "
    + "montrer la page Données de l'application.");
  const funnel = [
    ["2,09 M", "lignes avec prix"], ["1,05 M", "sans doublons"], ["1,03 M", "sans aberrants"],
  ];
  const fw = 3.2;
  const fg = (CW - 3 * fw) / 2;
  funnel.forEach(([v, l], i) => {
    const x = X0 + i * (fw + fg);
    stat(s, x, 1.75, fw, v, l, i === 2 ? C.accent1 : C.text1, 36);
    if (i < 2) arrow(s, x + fw + (fg - 0.5) / 2, 1.95, 0.5);
  });
  image(s, "reports/figures/02_price_distribution.png", X0, 3.25, CW, 2.95,
    "Distribution des prix par ville, échelle logarithmique");
  text(s, [
    { text: "Prix très asymétrique  →  ", options: { color: C.text2 } },
    { text: "on modélise log(1 + prix)", options: { bold: true } },
  ], { x: X0, y: 6.3, w: CW, h: 0.4, fontSize: 16, align: "center" });
}

// ================================================================== 5 · variables
section = "Modélisation";
pres.addSection({ title: section });
{
  const s = contentSlide("03 · Variables", "Le voisinage fait le prix",
    "Les variables les plus utiles ne sont pas dans les fichiers, on les construit. GeoKNNPrice : "
    + "arbre BallTree en distance haversine, médiane du log-prix des 25 voisins, toutes annonces "
    + "et même type de logement. HostPrice : prix moyen des autres annonces du même hôte. Le "
    + "piège : ce sont des encodages de la cible. On les calcule hors-fold, avec GroupKFold par "
    + "annonce, donc une annonce ne voit jamais son propre prix ; un test unitaire le vérifie. "
    + "Le graphique confirme : quartier et prix des voisins arrivent en tête.");
  const rows = [
    ["Prix des voisins", "25 annonces les plus proches"],
    ["Prix de l'hôte", "ses autres annonces"],
    ["Contexte", "centre, océan, saison"],
  ];
  const lw = 5.3;
  rows.forEach(([t, d], i) => {
    const y = 1.95 + i * 1.0;
    badge(s, X0, y, i + 1, C.accent1, 0.45);
    text(s, t, { x: X0 + 0.7, y: y - 0.04, w: lw - 0.7, h: 0.38, fontSize: 18, bold: true });
    text(s, d, { x: X0 + 0.7, y: y + 0.36, w: lw - 0.7, h: 0.35, fontSize: 15, color: C.text2 });
  });
  card(s, X0, 5.1, lw, 1.6, C.accent1, "anti-fuite");
  text(s, "Sans fuite de la cible", { x: X0 + 0.35, y: 5.3, w: lw - 0.7, h: 0.4, fontSize: 18,
    bold: true, color: C.background1 });
  text(s, "Calcul hors-fold : une annonce ne voit jamais son propre prix", { x: X0 + 0.35,
    y: 5.75, w: lw - 0.7, h: 0.75, fontSize: 15, color: C.background1 });

  const LABELS = {
    neighbourhood_cleansed: "Quartier", knn_room_logprice: "Voisins (même type)",
    bathrooms: "Salles de bain", accommodates: "Capacité", bedrooms: "Chambres",
    knn_logprice: "Voisins (tous)", beds: "Lits", host_logprice: "Prix de l'hôte",
    minimum_nights: "Nuits minimum", property_type: "Type de bien",
  };
  const tot = IMPORTANCE.reduce((a, r) => a + r.gain, 0);
  const top = IMPORTANCE.slice(0, 8);
  const cx = X0 + lw + 0.5;
  s.addChart(pres.charts.BAR, [{ name: "Part du gain (%)",
    labels: top.map((r) => LABELS[r.name] || r.name),
    values: top.map((r) => Math.round((r.gain / tot) * 1000) / 10) }], {
    x: cx, y: 1.8, w: W - X0 - cx + 0.1, h: 4.95, barDir: "bar", barGapWidthPct: 40,
    chartColors: top.map((r) => (/knn|host/.test(r.name) || r.name === "neighbourhood_cleansed"
      ? HEX.accent1 : GREY_BAR)),
    showValue: true, dataLabelPosition: "outEnd", dataLabelFormatCode: "0.0\" %\"",
    valAxisHidden: true, catAxisOrientation: "maxMin", showTitle: true,
    title: "Variables les plus importantes (part du gain)", ...AXIS,
  });
}

// ================================================================== 6 · évaluation
{
  const s = contentSlide("04 · Validation", "Une évaluation comme en production",
    "Le piège : une même annonce apparaît dans des dizaines de snapshots. Une séparation aléatoire "
    + "des lignes la mettrait dans le train et dans le test : le modèle la reconnaîtrait et le "
    + "score serait faux. On sépare donc par identifiant d'annonce avec GroupShuffleSplit. En plus, "
    + "décembre 2026 est entièrement mis de côté : c'est notre futur, et il alimente le flux "
    + "streaming. Montrer prepare() dans train.py.");
  const sets = [
    ["Entraînement", 696395, C.accent6], ["Validation", 78437, "8A94A3"],
    ["Test", 195093, C.accent1], ["Futur", 63852, C.accent5],
  ];
  const total = sets.reduce((a, r) => a + r[1], 0);
  let x = X0;
  const gapPx = 0.06;
  const usable = CW - gapPx * 3;
  sets.forEach(([n, v, col]) => {
    const w = (usable * v) / total;
    s.addShape(pres.shapes.RECTANGLE, { x, y: 2.0, w, h: 0.8, fill: { color: col },
      line: { color: col, width: 0 }, objectName: `segment ${n}` });
    if (w > 1.5) {
      text(s, n, { x: x + 0.25, y: 2.0, w: w - 0.35, h: 0.8, fontSize: 16, bold: true,
        color: C.background1, valign: "middle" });
    }
    x += w + gapPx;
  });
  const lw = (CW - 0.75) / 4;
  sets.forEach(([n, v, col], i) => {
    const lx = X0 + i * (lw + 0.25);
    s.addShape(pres.shapes.RECTANGLE, { x: lx, y: 3.08, w: 0.18, h: 0.18, fill: { color: col },
      line: { color: col, width: 0 } });
    text(s, `${n} · ${int(v)}`, { x: lx + 0.3, y: 3.0, w: lw - 0.3, h: 0.35, fontSize: 14,
      color: C.text2 });
  });

  const cards = [
    ["Séparation par annonce", "jamais la même annonce\ndans le train et le test"],
    ["Holdout temporel", "décembre 2026 jamais vu :\nle « test du futur »"],
  ];
  const gap = 0.3;
  const w = (CW - gap) / 2;
  cards.forEach(([t, d], i) => {
    const cx = X0 + i * (w + gap);
    card(s, cx, 4.0, w, 2.7, C.background2, t);
    badge(s, cx + 0.4, 4.35, i + 1);
    text(s, t, { x: cx + 1.1, y: 4.4, w: w - 1.4, h: 0.45, fontSize: 20, bold: true });
    text(s, d, { x: cx + 1.1, y: 5.05, w: w - 1.4, h: 1.2, fontSize: 17, color: C.text2 });
  });
}

// ================================================================== 7 · modèles
{
  const s = contentSlide("05 · Modèles", "De la régression linéaire à l'ensemble",
    "La progression. La régression linéaire simple du sujet, prix selon la capacité, n'explique "
    + "presque rien : à peine mieux que la médiane. La régression multiple fait beaucoup mieux. "
    + "Les arbres captent les interactions entre localisation, type et capacité. Optuna règle "
    + "LightGBM ; l'ensemble combine CatBoost (0,52), LightGBM (0,34) et XGBoost (0,14), poids "
    + "appris par moindres carrés non négatifs sur la validation. Ouvrir MLflow pour montrer les "
    + "runs.");
  const models = [
    ["Médiane (réf.)", M.baseline_median.mae], ["Rég. linéaire simple", M.linreg_simple.mae],
    ["Rég. linéaire multiple", M.linreg_multiple.mae], ["Random Forest", M.random_forest.mae],
    ["XGBoost", M.xgboost.mae], ["LightGBM", M.lgbm_default.mae],
    ["LightGBM + Optuna", M.lightgbm.mae], ["CatBoost", M.catboost.mae], ["Ensemble", ENS.mae],
  ];
  s.addChart(pres.charts.BAR, [{ name: "MAE (€)", labels: models.map((m) => m[0]),
    values: models.map((m) => Math.round(m[1] * 10) / 10) }], {
    x: X0 - 0.1, y: 1.75, w: 8.3, h: 5.05, barDir: "bar", barGapWidthPct: 35,
    chartColors: models.map((m, i) => (i === models.length - 1 ? HEX.accent1 : GREY_BAR)),
    showValue: true, dataLabelPosition: "outEnd", dataLabelFormatCode: "0.0\" €\"",
    valAxisHidden: true, catAxisOrientation: "maxMin", showTitle: true,
    title: "Erreur moyenne (MAE) sur le test", ...AXIS,
  });
  const x = 8.95;
  const w = W - X0 - x;
  stat(s, x, 1.95, w, eur(M.linreg_simple.mae), "régression simple", C.text2, 40);
  stat(s, x, 3.55, w, eur(M.linreg_multiple.mae), "régression multiple", C.accent6, 40);
  stat(s, x, 5.15, w, eur(ENS.mae), "ensemble final", C.accent1, 40);
}

// ================================================================== 8 · résultats
{
  const s = contentSlide("06 · Résultats", "Résultats sur des annonces jamais vues",
    "Lire les chiffres : 16 % d'erreur médiane, 59 % des prédictions à moins de 20 % du prix "
    + "réel. Par ville, Paris a la plus grande erreur en euros parce que ses prix sont plus élevés, "
    + "mais en pourcentage les quatre villes sont proches. À droite, le test du futur : sur "
    + "décembre 2026, jamais vu, l'erreur médiane est de 14 %, et de 19 % pour les annonces "
    + "publiées après l'entraînement, le vrai cas d'usage de l'hôte qui publie son logement. "
    + "Montrer la page Performance de l'application.");
  const st = [
    [pct(ENS.mdape), "erreur médiane"], [pct(ENS.within_20pct, 0), "à ±20 % du prix réel"],
    [eur(ENS.mae), "erreur moyenne"], [fr(ENS.r2, 2), "R²"],
  ];
  const gap = 0.25;
  const w = (CW - 3 * gap) / 4;
  st.forEach(([v, l], i) => {
    const x = X0 + i * (w + gap);
    text(s, v, { x, y: 1.75, w, h: 0.7, fontSize: 36, bold: true,
      color: i === 0 ? C.accent1 : C.text1 });
    text(s, l, { x, y: 2.45, w, h: 0.35, fontSize: 14, color: C.text2 });
  });

  const by = ENS.by_city;
  s.addChart(pres.charts.BAR, [{ name: "Erreur médiane (%)",
    labels: CITY_ORDER.map((c) => CITY[c].label),
    values: CITY_ORDER.map((c) => Math.round(by[c].mdape * 10) / 10) }], {
    x: X0 - 0.1, y: 3.1, w: 6.6, h: 3.65, barDir: "col", barGapWidthPct: 55,
    chartColors: CITY_ORDER.map((c) => CITY[c].hex), showValue: true,
    dataLabelPosition: "outEnd", dataLabelFormatCode: "0.0\" %\"", valAxisHidden: true,
    valAxisMinVal: 0, valAxisMaxVal: 20, showTitle: true,
    title: "Erreur médiane par ville", ...AXIS,
  });

  const fx = 7.1;
  const fw = W - X0 - fx;
  text(s, "Test du futur : décembre 2026", { x: fx, y: 3.15, w: fw, h: 0.4, fontSize: 16,
    bold: true });
  const fut = [
    [pct(FUT.mdape), `toutes les annonces (${int(M.temporal.n_future)})`, C.text1, C.background1,
      ON_DARK],
    [pct(NEW.mdape), `annonces nouvelles (${int(M.temporal.n_future_new)})`, C.background2,
      C.text1, C.text2],
  ];
  fut.forEach(([v, l, fill, ink, sub], i) => {
    const y = 3.7 + i * 1.55;
    card(s, fx, y, fw, 1.4, fill, l);
    text(s, v, { x: fx + 0.4, y, w: 2.4, h: 1.4, fontSize: 34, bold: true, color: C.accent1,
      valign: "middle" });
    text(s, l, { x: fx + 2.8, y, w: fw - 3.1, h: 1.4, fontSize: 15, color: sub,
      valign: "middle" });
  });
}

// ================================================================== 9 · production
section = "Production";
pres.addSection({ title: section });
{
  const s = contentSlide("07 · Mise en production", "Un modèle, trois usages, en temps réel",
    "PricePredictor contient la préparation, les encodeurs et les modèles : l'API, l'application "
    + "et le consumer Kafka appellent le même predict, donc aucun écart entre entraînement et "
    + "production. Démo : Swagger sur /docs, puis l'application : estimer un T2 à Paris, changer "
    + "le quartier, lire l'explication et les comparables. Puis le streaming : make stream-local. "
    + "Le producer rejoue les annonces de décembre, le consumer les score par micro-lots, publie "
    + "sur Kafka, stocke en SQLite et expose ses métriques à Prometheus. L'erreur du flux, "
    + `${eur(DRIFT.current_mae || 43.5)}, est cohérente avec le test du futur.`);
  const lw = 5.0;
  card(s, X0, 1.85, lw, 1.05, C.accent1, "PricePredictor");
  text(s, "PricePredictor", { x: X0 + 0.35, y: 1.85, w: lw - 0.7, h: 1.05, fontSize: 20,
    bold: true, color: C.background1, valign: "middle" });
  const uses = [["API FastAPI", "/predict"], ["Web App", "Streamlit"], ["Streaming", "Kafka"]];
  uses.forEach(([t, d], i) => {
    const y = 3.1 + i * 0.95;
    text(s, "↳", { x: X0, y, w: 0.45, h: 0.8, fontSize: 22, color: C.accent1, bold: true,
      valign: "middle", align: "center" });
    card(s, X0 + 0.5, y, lw - 0.5, 0.8, C.background2, t);
    text(s, [{ text: t, options: { bold: true } },
      { text: `   ${d}`, options: { color: C.text2 } }],
    { x: X0 + 0.8, y, w: lw - 1.0, h: 0.8, fontSize: 16, valign: "middle" });
  });
  const sts = [[eur(DRIFT.current_mae || 43.5), "erreur du flux"], ["0,4 ms", "par annonce"]];
  sts.forEach(([v, l], i) => stat(s, X0 + i * 2.6, 5.95 - 0.1, 2.4, v, l,
    i === 0 ? C.accent1 : C.text1, 26));
  const ix = X0 + lw + 0.45;
  image(s, "report/figures/app_estimation.png", ix, 1.85, W - X0 - ix, 4.9,
    "Page Estimer un prix de l'application");
}

// ================================================================== 10 · MLOps
{
  const s = contentSlide("08 · MLOps", "Suivre, tester, surveiller, réentraîner",
    "MLflow : chaque modèle est un run avec ses paramètres et ses métriques par ville ; le modèle "
    + "final est enregistré dans le registre. CI GitHub Actions : ruff, 14 tests et build Docker à "
    + "chaque push. Dérive : PSI par variable, et erreur du flux comparée à celle du test ; "
    + "aujourd'hui seule la dérive du prix est modérée et aucun réentraînement n'est requis. Le "
    + "workflow mensuel télécharge les nouveaux snapshots, met à jour les couches et réentraîne. "
    + "Montrer .github/workflows et monitoring/drift.py.");
  const steps = [
    ["Suivi", "MLflow"], ["Registre", "modèle versionné"], ["CI", "14 tests · Docker"],
    ["Monitoring", "Prometheus · Grafana"], ["Réentraînement", "mensuel"],
  ];
  const gap = 0.3;
  const w = (CW - 4 * gap) / 5;
  steps.forEach(([t, d], i) => {
    const x = X0 + i * (w + gap);
    card(s, x, 1.9, w, 1.9, C.background2, t);
    badge(s, x + 0.25, 2.12, i + 1, C.accent1, 0.42);
    text(s, t, { x: x + 0.25, y: 2.72, w: w - 0.35, h: 0.4, fontSize: 15, bold: true });
    text(s, d, { x: x + 0.25, y: 3.15, w: w - 0.35, h: 0.4, fontSize: 14, color: C.text2 });
  });
  const psi = DRIFT.psi ? DRIFT.psi.price : 0.17;
  const sts = [
    [fr(psi, 2), "dérive du prix (PSI) : modérée", C.accent5],
    [eur(DRIFT.current_mae || 43.5), `erreur du flux (test : ${eur(ENS.mae)})`, C.text1],
    [DRIFT.retrain ? "Oui" : "Non", "réentraînement requis", C.accent4],
  ];
  const sw = (CW - 2 * 0.3) / 3;
  sts.forEach(([v, l, col], i) => {
    const x = X0 + i * (sw + 0.3);
    card(s, x, 4.3, sw, 2.4, C.background2, `état ${i + 1}`);
    text(s, v, { x: x + 0.4, y: 4.6, w: sw - 0.7, h: 0.9, fontSize: 40, bold: true, color: col,
      valign: "middle" });
    text(s, l, { x: x + 0.4, y: 5.6, w: sw - 0.7, h: 0.6, fontSize: 15, color: C.text2 });
  });
}

// ================================================================== 11 · conclusion
section = "Conclusion";
pres.addSection({ title: section });
{
  const s = pres.addSlide({ masterName: "SOMBRE", sectionTitle: section });
  s.addText("CONCLUSION", { placeholder: "kicker" });
  s.addText("Limites et pistes", { placeholder: "title" });
  const cols = [
    ["Limites", ["Prix extrêmes : photos absentes", "Paris : peu d'historique",
      "Annonces nouvelles : 19 %"]],
    ["Pistes", ["Prix par date (calendar.csv)", "Texte et photos (NLP, vision)",
      "A/B test du prix conseillé"]],
  ];
  const w = (CW - 0.6) / 2;
  cols.forEach(([t, items], i) => {
    const x = X0 + i * (w + 0.6);
    card(s, x, 2.25, w, 3.0, "2A3642", t);
    text(s, t, { x: x + 0.45, y: 2.5, w: w - 0.9, h: 0.45, fontSize: 22, bold: true,
      color: C.accent1 });
    text(s, items.map((it, k) => ({ text: it, options: { bullet: true,
      breakLine: k < items.length - 1 } })), { x: x + 0.45, y: 3.15, w: w - 0.9, h: 1.9,
      fontSize: 18, color: C.background1, paraSpaceAfter: 14 });
  });
  text(s, "Merci. Des questions ?", { x: X0, y: 5.8, w: 7, h: 0.6, fontSize: 28, bold: true,
    color: C.background1 });
  text(s, "github.com/RAYWINN43/Challenge-AirBnB", { x: X0, y: 6.45, w: 7, h: 0.35, fontSize: 14,
    color: ON_DARK });
  text(s, "Groupe 13 · Antoine Blain · Evan Martin · Yan Langwana", { x: 7.2, y: 6.45,
    w: W - X0 - 7.2, h: 0.35, fontSize: 14, color: ON_DARK, align: "right" });
  s.addNotes(
    "Être honnête sur les limites : les prix extrêmes restent difficiles car les photos et le "
    + "standing réel ne sont pas dans les données, Paris n'a que 14 snapshots, et l'erreur monte à "
    + "19 % sur les annonces nouvelles. Pistes : prix par date avec calendar.csv, NLP sur les "
    + "descriptions, vision sur les photos, et en production un A/B test du prix conseillé. "
    + "Conclure : une chaîne complète, de la collecte au modèle surveillé en production, avec 16 % "
    + "d'erreur médiane contre 42 % pour la régression du sujet.");
}

// ------------------------------------------------------------------ écriture
(async () => {
  await pres.writeFile({ fileName: OUT });
  const skill = process.env.PPTX_SKILL_DIR;
  if (skill) {
    const { applyTheme } = require(path.join(skill, "scripts", "apply_theme.js"));
    await applyTheme(OUT, THEME);
  } else {
    await applyThemeLocal(OUT, THEME);
  }
  console.log(`${pres.slides.length} slides -> ${path.relative(ROOT, OUT)}`);
})();

// Écrit les couleurs et polices du thème dans ppt/theme/theme1.xml (pptxgenjs ne le fait pas).
async function applyThemeLocal(file, theme) {
  const JSZip = require(require.resolve("jszip", { paths: [require.resolve("pptxgenjs")] }));
  const zip = await JSZip.loadAsync(fs.readFileSync(file));
  const parts = Object.keys(zip.files).filter((f) => /^ppt\/theme\/theme\d+\.xml$/.test(f));
  for (const p of parts) {
    let xml = await zip.file(p).async("string");
    for (const [k, v] of Object.entries(theme.colors)) {
      const re = new RegExp(`(<a:${k}>)[\\s\\S]*?(</a:${k}>)`);
      xml = xml.replace(re, `$1<a:srgbClr val="${v}"/>$2`);
    }
    xml = xml.replace(/<a:clrScheme name="[^"]*"/, `<a:clrScheme name="${theme.name}"`);
    zip.file(p, xml);
  }
  // Archive réécrite sans entrées de dossier : certains services cloud refusent ces fichiers
  const out = new JSZip();
  for (const f of Object.values(zip.files)) {
    if (!f.dir) out.file(f.name, await f.async("uint8array"), { createFolders: false });
  }
  fs.writeFileSync(file, await out.generateAsync({ type: "nodebuffer", compression: "DEFLATE" }));
}
