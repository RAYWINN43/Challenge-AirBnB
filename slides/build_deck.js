// Génère une base de travail (slides/Challenge_Airbnb_IA_genere.pptx) à partir des résultats réels.
// La présentation livrée, slides/Challenge_Airbnb_IA.pptx, est cette base retravaillée à la main :
// ce script ne l'écrase jamais.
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
const OUT = path.join(__dirname, "Challenge_Airbnb_IA_genere.pptx");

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
const CONF = readJSON("reports/price_band_confusion.json", { exact: 62.6, within_one: 97.7,
  under: 18.6, over: 18.8 });
// Même modèle, mêmes annonces de décembre 2026 : 198 snapshots contre les 16 CSV de dataset/
const CMP = readJSON("reports/model_comparison.json", {});
const CMP_REF = CMP["198 snapshots (models/model.joblib)"] || { mae: 42.9, mdape: 14.0 };
const CMP_16 = CMP["16 relevés (dataset/)"] || { mae: 55.5, mdape: 18.1 };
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

// ================================================================== 2 · architecture
{
  const s = contentSlide("Démarche", "Architecture du projet",
    "Le besoin : un hôte ne sait pas quel prix afficher ; c'est une régression sur le prix par "
    + "nuit, mesurée en euros (MAE) et en pourcentage (erreur médiane), toujours sur des annonces "
    + "jamais vues. L'architecture se lit en serpentin. Données : download.py découvre les 198 "
    + "snapshots d'Inside Airbnb, puis les couches Bronze, Silver et Gold. Modèle : les variables "
    + "de voisinage et d'hôte sont calculées hors-fold, neuf modèles sont entraînés et suivis "
    + "dans MLflow, et le tout est figé dans un seul objet PricePredictor. Production : ce même "
    + "objet sert l'API FastAPI, l'application Streamlit et le consumer Kafka ; Prometheus, "
    + "Grafana et le calcul de dérive surveillent le modèle. En bas, GitHub Actions teste chaque "
    + "modification et relance le pipeline chaque mois ; docker compose lance toute la pile. "
    + "Chaque bloc est un module de src/airbnb et une cible du Makefile.");
  const lanes = [
    ["DONNÉES", [["Inside Airbnb", "198 snapshots"], ["Bronze", "archives brutes"],
      ["Silver", "nettoyé, contrôlé"], ["Gold", "table du modèle"]], "→"],
    ["MODÈLE", [["PricePredictor", "model.joblib"], ["MLflow", "suivi · registre"],
      ["Entraînement", "9 modèles · Optuna"], ["Variables", "voisinage · hôte"]], "←"],
    ["PRODUCTION", [["API FastAPI", "/predict"], ["Web App", "Streamlit"],
      ["Kafka", "flux temps réel"], ["Monitoring", "Prometheus · dérive"]], "→"],
  ];
  const lx = X0 + 1.75;
  const gap = 0.45;
  const bw = (W - X0 - lx - 3 * gap) / 4;
  const bh = 1.0;
  const ys = [1.8, 3.2, 4.6];
  lanes.forEach(([name, boxes, dir], r) => {
    const y = ys[r];
    text(s, name, { x: X0, y, w: 1.6, h: bh, fontSize: 13, bold: true, color: C.accent1,
      charSpacing: 1.5, valign: "middle" });
    boxes.forEach(([t, d], i) => {
      const x = lx + i * (bw + gap);
      const hl = t === "PricePredictor";
      card(s, x, y, bw, bh, hl ? C.accent1 : C.background2, t);
      text(s, t, { x: x + 0.25, y: y + 0.14, w: bw - 0.4, h: 0.38, fontSize: 16, bold: true,
        color: hl ? C.background1 : C.text1 });
      text(s, d, { x: x + 0.25, y: y + 0.52, w: bw - 0.35, h: 0.36, fontSize: 14,
        color: hl ? C.background1 : C.text2 });
      if (i < 3 && !(r === 2 && i < 2)) {
        text(s, dir, { x: x + bw, y: y + 0.27, w: gap, h: 0.5, fontSize: 22, bold: true,
          color: C.text2, align: "center", valign: "middle" });
      }
    });
    if (r === 2) {
      [0, 1].forEach((i) => text(s, "·", { x: lx + i * (bw + gap) + bw, y: y + 0.27, w: gap,
        h: 0.5, fontSize: 22, color: C.text2, align: "center", valign: "middle" }));
    }
  });
  // passages entre les couloirs : Gold ↓ Variables (à droite), PricePredictor ↓ usages (à gauche)
  s.addText("↓", { isTextBox: true, x: lx + 3 * (bw + gap) + bw / 2 - 0.25, y: ys[0] + bh,
    w: 0.5, h: 0.4, margin: 0, fontSize: 20, bold: true, color: C.text2, align: "center",
    valign: "middle" });
  s.addText("↓", { isTextBox: true, x: lx + bw / 2 - 0.25, y: ys[1] + bh, w: 0.5, h: 0.4,
    margin: 0, fontSize: 20, bold: true, color: C.text2, align: "center", valign: "middle" });

  card(s, X0, 5.95, CW, 0.8, C.text1, "CI/CD");
  text(s, [
    { text: "GitHub Actions", options: { bold: true, color: C.background1 } },
    { text: "   CI : ruff, 19 tests, build Docker  ·  réentraînement mensuel  ·  ",
      options: { color: ON_DARK } },
    { text: "docker compose up", options: { bold: true, color: C.background1,
      fontFace: "Courier New" } },
    { text: " : toute la pile", options: { color: ON_DARK } },
  ], { x: X0 + 0.35, y: 5.95, w: CW - 0.7, h: 0.8, fontSize: 15, valign: "middle" });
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
    + "ne lisent que Gold. Montrer reports/data_quality.csv et tests/test_medallion.py. "
    + "Pourquoi toutes les dates : nous avons entraîné le même pipeline sur seulement 16 relevés "
    + "(4 par ville, dossier dataset). Sur les mêmes annonces de décembre 2026, jamais vues par "
    + `aucun des deux, l'erreur passe de ${eur(CMP_16.mae)} à ${eur(CMP_REF.mae)} et l'erreur `
    + `médiane de ${pct(CMP_16.mdape)} à ${pct(CMP_REF.mdape)}. Plus d'historique, meilleures `
    + "prédictions : c'est reports/model_comparison.json.");
  image(s, "reports/figures/01_snapshots.png", X0, 1.8, 8.3, 2.6,
    "Chronologie des 198 snapshots par ville");
  const x = 9.3;
  stat(s, x, 2.0, W - X0 - x, String(MANIFEST.length || 198), "snapshots trouvés,\n"
    + "au lieu d'un par ville", C.accent1, 60);
  text(s, `−${fr(CMP_16.mae - CMP_REF.mae, 1)} € d'erreur`, { x, y: 3.68, w: W - X0 - x, h: 0.4,
    fontSize: 20, bold: true });
  text(s, "qu'avec 16 relevés, sur les\nmêmes annonces de déc. 2026", { x, y: 4.03,
    w: W - X0 - x, h: 0.45, fontSize: 12, color: C.text2 });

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
  const s = contentSlide("05 · Modèles", "Quel modèle choisir ?",
    "La matrice compare les neuf modèles sur cinq critères ; plus la case est foncée, meilleur est "
    + "le modèle. La régression linéaire simple du sujet n'explique presque rien. La régression "
    + "multiple fait beaucoup mieux, les arbres encore mieux car ils captent les interactions entre "
    + "localisation, type et capacité. Optuna règle LightGBM. L'ensemble, CatBoost 0,52, LightGBM "
    + "0,34 et XGBoost 0,14, poids appris par moindres carrés non négatifs, est premier sur les "
    + "cinq critères. Le gain sur CatBoost seul est modeste, 0,4 €, mais gratuit en production. "
    + "Ouvrir MLflow pour montrer les runs.");
  image(s, "reports/figures/09_model_matrix.png", X0, 1.8, 8.6, 4.95,
    "Matrice de comparaison des modèles sur le jeu de test");
  const x = 9.55;
  const w = W - X0 - x;
  card(s, x, 1.85, w, 4.85, C.background2, "pourquoi l'ensemble");
  text(s, "Pourquoi l'ensemble", { x: x + 0.3, y: 2.05, w: w - 0.5, h: 0.4, fontSize: 17,
    bold: true });
  const why = [["1er", "sur les 5 critères"], [eur(M.linreg_simple.mae - ENS.mae, 1).replace("-", ""),
    "de moins que la régression simple"], ["< 1 ms", "par annonce en production"]];
  why.forEach(([v, l], i) => {
    const y = 2.65 + i * 1.3;
    text(s, v, { x: x + 0.3, y, w: w - 0.5, h: 0.6, fontSize: 30, bold: true,
      color: i === 0 ? C.accent1 : C.text1 });
    text(s, l, { x: x + 0.3, y: y + 0.6, w: w - 0.5, h: 0.4, fontSize: 14, color: C.text2 });
  });
}

// ================================================================== 8 · résultats
{
  const s = contentSlide("06 · Résultats", "Les résultats, dans l'application",
    "Montrer la page Performance de l'application en direct. Sur les annonces du test, jamais "
    + `vues, l'erreur médiane est de ${pct(ENS.mdape)}. La matrice de confusion découpe les prix `
    + "en six tranches et compare la tranche réelle à la tranche prédite ; chaque ligne se lit : "
    + "parmi les annonces réellement dans cette tranche, où le modèle les place. "
    + `${pct(CONF.exact)} sont dans la bonne tranche et ${pct(CONF.within_one)} à une tranche `
    + "près : les grosses erreurs sont rares. Test du futur : sur décembre 2026, jamais vu, 14 % "
    + "d'erreur médiane, et 19 % pour les annonces publiées après l'entraînement, le vrai cas de "
    + "l'hôte qui publie son logement. Par ville, Paris a la plus grande erreur en euros mais les "
    + "quatre villes sont proches en pourcentage. Enfin, la régression déséquilibrée : le "
    + "déséquilibre existe aussi en régression, quand certaines valeurs de la cible sont rares. "
    + "Les deux tiers des annonces coûtent entre 50 et 200 €, seules 4,8 % dépassent 500 € ; le "
    + "biais médian passe de +20 % sous 50 € à -20 % au-delà de 500 €. Ce qu'on a fait : cible en "
    + "log, erreur suivie par tranche. Pistes : pondérer les prix rares, stratifier le split, "
    + "SMOGN, prédire des quantiles. Une partie du biais vient aussi des photos et du standing, "
    + "absents des données.");
  image(s, "report/figures/app_confusion.png", X0, 1.75, 4.1, 5.0,
    "Matrice de confusion par tranche de prix, page Performance de l'application");
  const x = X0 + 4.45;
  const w = W - X0 - x;
  const sts = [
    [pct(ENS.mdape), "erreur médiane (test)", C.accent1],
    [pct(CONF.exact), "dans la bonne tranche", C.text1],
    [pct(CONF.within_one), "à une tranche près", C.text1],
  ];
  const sw = (w - 0.5) / 3;
  sts.forEach(([v, l, col], i) => stat(s, x + i * (sw + 0.25), 1.75, sw, v, l, col, 32));
  image(s, "report/figures/app_futur.png", x, 3.0, w, 2.8,
    "Test du futur et erreur par ville, page Performance de l'application");
  card(s, x, 5.95, w, 0.8, C.background2, "régression déséquilibrée");
  text(s, [{ text: "Régression déséquilibrée : ", options: { bold: true } },
    { text: "+20 % sous 50 €, −20 % au-delà de 500 €", options: { color: C.text2 } }],
  { x: x + 0.3, y: 5.95, w: w - 0.5, h: 0.8, fontSize: 15, valign: "middle" });
}

// ================================================================== 9 · architecture de l'application
section = "Production";
pres.addSection({ title: section });
{
  const s = contentSlide("07 · Mise en production", "Architecture de l'application",
    "Un seul objet, PricePredictor, contient la préparation, les encodeurs et les modèles : l'API "
    + "et le consumer Kafka appellent le même predict, donc aucun écart entre entraînement et "
    + "production. Interface : l'utilisateur ouvre l'application Streamlit, qui appelle l'API "
    + "FastAPI sur /predict ; démo avec Swagger sur /docs puis l'estimation d'un T2 à Paris. "
    + "On choisit aussi la date du séjour : le même logement est estimé en mars, en été et aux "
    + "fêtes, puis comparé aux annonces voisines du même mois (app/seasons.py, /predict/batch). "
    + "Streaming : le producer rejoue les annonces de décembre 2026 sur Redpanda, compatible "
    + "Kafka ; le consumer les score par micro-lots, publie sur le topic price-predictions et "
    + "stocke en SQLite, que la page Streaming affiche en direct ; démo avec make stream-local. "
    + `L'erreur du flux, ${eur(DRIFT.current_mae || 43.5)}, est cohérente avec le test du futur, `
    + "pour moins d'une milliseconde par annonce. Supervision : Prometheus collecte les métriques "
    + "de l'API et du consumer, Grafana les affiche, MLflow garde l'historique des modèles. Tout "
    + "se lance avec docker compose up.");
  const lanes = [
    ["INTERFACE", [["Navigateur", "utilisateur"], ["Web App", "Streamlit :8501"],
      ["API FastAPI", ":8000 · /predict"]]],
    ["STREAMING", [["Producer", "annonces déc. 2026"], ["Redpanda", "Kafka :9092"],
      ["Consumer", "micro-lots → SQLite"]]],
  ];
  const lx = X0 + 1.75;
  const gap = 0.45;
  const bw = (W - X0 - lx - 3 * gap) / 4;
  const bh = 1.0;
  const ys = [1.8, 3.2, 4.6];
  lanes.forEach(([name, boxes], r) => {
    const y = ys[r];
    text(s, name, { x: X0, y, w: 1.6, h: bh, fontSize: 13, bold: true, color: C.accent1,
      charSpacing: 1.5, valign: "middle" });
    boxes.forEach(([t, d], i) => {
      const x = lx + i * (bw + gap);
      card(s, x, y, bw, bh, C.background2, t);
      text(s, t, { x: x + 0.25, y: y + 0.14, w: bw - 0.4, h: 0.38, fontSize: 16, bold: true });
      text(s, d, { x: x + 0.25, y: y + 0.52, w: bw - 0.35, h: 0.36, fontSize: 14,
        color: C.text2 });
      arrow(s, x + bw, y + 0.27, gap, C.text2);
    });
  });
  // le modèle, partagé par l'API et le consumer
  const px = lx + 3 * (bw + gap);
  card(s, px, ys[0], bw, ys[1] + bh - ys[0], C.accent1, "PricePredictor");
  text(s, "PricePredictor", { x: px + 0.25, y: ys[0] + 0.75, w: bw - 0.4, h: 0.4, fontSize: 17,
    bold: true, color: C.background1 });
  text(s, "model.joblib\nmême modèle pour\nl'API et le flux", { x: px + 0.25, y: ys[0] + 1.2,
    w: bw - 0.35, h: 1.0, fontSize: 14, color: C.background1 });

  const sup = [["Prometheus", ":9090 · métriques"], ["Grafana", ":3000 · tableaux"],
    ["MLflow", ":5001 · registre"], ["Dérive", "PSI · drift.py"]];
  const y = ys[2];
  text(s, "SUPERVISION", { x: X0, y, w: 1.6, h: bh, fontSize: 13, bold: true, color: C.accent1,
    charSpacing: 1.5, valign: "middle" });
  sup.forEach(([t, d], i) => {
    const x = lx + i * (bw + gap);
    card(s, x, y, bw, bh, C.background2, t);
    text(s, t, { x: x + 0.25, y: y + 0.14, w: bw - 0.4, h: 0.38, fontSize: 16, bold: true });
    text(s, d, { x: x + 0.25, y: y + 0.52, w: bw - 0.35, h: 0.36, fontSize: 14, color: C.text2 });
    if (i === 0) arrow(s, x + bw, y + 0.27, gap, C.text2);
  });

  card(s, X0, 5.95, CW, 0.8, C.text1, "docker compose");
  text(s, [
    { text: "docker compose up", options: { bold: true, color: C.background1,
      fontFace: "Courier New" } },
    { text: "   api · webapp · redpanda · producer · consumer · mlflow · prometheus · grafana",
      options: { color: ON_DARK } },
  ], { x: X0 + 0.35, y: 5.95, w: CW - 0.7, h: 0.8, fontSize: 15, valign: "middle" });
}

// ================================================================== 10 · MLOps
{
  const s = contentSlide("08 · MLOps", "Suivre, tester, surveiller, réentraîner",
    "MLflow : chaque modèle est un run avec ses paramètres et ses métriques par ville ; le modèle "
    + "final est enregistré dans le registre. CI GitHub Actions : ruff, 19 tests et build Docker à "
    + "chaque push. Dérive : PSI par variable, et erreur du flux comparée à celle du test ; "
    + "aujourd'hui seule la dérive du prix est modérée et aucun réentraînement n'est requis. Le "
    + "workflow mensuel télécharge les nouveaux snapshots, met à jour les couches et réentraîne. "
    + "Montrer .github/workflows et monitoring/drift.py.");
  const steps = [
    ["Suivi", "MLflow"], ["Registre", "modèle versionné"], ["CI", "19 tests · Docker"],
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
  text(s, "Démo en ligne : 167.172.165.129:8501", { x: 7.2, y: 5.92, w: W - X0 - 7.2, h: 0.4,
    fontSize: 16, bold: true, color: C.accent1, align: "right",
    hyperlink: { url: "http://167.172.165.129:8501" } });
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
