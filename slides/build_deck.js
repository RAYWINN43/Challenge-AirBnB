// Génère slides/Challenge_Airbnb_IA.pptx à partir des résultats réels du projet.
//
// Usage : cd slides && npm install && node build_deck.js   (ou : make slides)
//
// Sources : reports/metrics.json, reports/feature_importance.csv, reports/drift_report.json,
// reports/data_quality.csv, reports/dataset_manifest.csv, data/gold/_lineage.json,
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
const DRIFT = readJSON("reports/drift_report.json");
const LIN = readJSON("data/gold/_lineage.json");
const MANIFEST = readCSV("reports/dataset_manifest.csv");
const QUALITY = readCSV("reports/data_quality.csv");
const CONF = readJSON("reports/price_band_confusion.json");
const IMPORTANCE = readCSV("reports/feature_importance.csv")
  .map((r) => ({ name: r[""], gain: Number(r.gain) }));

const ENS = M.ensemble;
const FUT = M.temporal.future_all;
const NEW = M.temporal.future_new_listings;

const count = (rows, key, val) => rows.filter((r) => r[key] === val).length;
const nOk = count(QUALITY, "status", "ok");
const nNoPrice = count(QUALITY, "status", "sans_prix");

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
    [String(MANIFEST.length), "relevés collectés"],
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
    `Si je propose mon appartement sur Airbnb, à quel prix puis-je le louer par nuit ? L’estimation tient compte du logement, de l’emplacement et de la période choisie.`);
}

// ================================================================== 2 · architecture
{
  const s = contentSlide("Démarche", "Architecture du projet",
    `Nous traitons les CSV locaux, comparons plusieurs modèles et utilisons le même prédicteur dans l’API et le flux. Le propriétaire peut situer le tarif conseillé parmi les logements voisins comparables.`);
  const lanes = [
    ["DONNÉES", [["Inside Airbnb", `${MANIFEST.length} relevés`], ["Bronze", "archives brutes"],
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
    { text: " pour les services", options: { color: ON_DARK } },
  ], { x: X0 + 0.35, y: 5.95, w: CW - 0.7, h: 0.8, fontSize: 15, valign: "middle" });
}

// ================================================================== 3 · données
section = "Données";
pres.addSection({ title: section });
{
  const s = contentSlide("01 · Données", `${MANIFEST.length} relevés, organisés en médaillon`,
    `Quatre campagnes par zone, de décembre 2025 à septembre 2026. Décembre ne contient aucun prix, mais renseigne le nombre d’annonces et leurs disponibilités. Le fichier dataset_manifest.csv enregistre la date de campagne et l’empreinte de chaque CSV.`);
  image(s, "reports/figures/01_snapshots.png", X0, 1.8, 8.3, 2.6,
    "Chronologie des relevés par ville");
  const x = 9.3;
  stat(s, x, 2.0, W - X0 - x, String(MANIFEST.length), "relevés,\n"
    + "quatre par zone", C.accent1, 60);

  const layers = [
    ["BRONZE", `${LIN.bronze.archives} archives`, "brutes, empreinte SHA-256", "FBF0E6", "A8693A"],
    ["SILVER", `${int(LIN.silver.rows)} lignes`, `${nOk} relevés avec prix`,
      "EEF1F5", "5E6B7C"],
    ["GOLD", `${int(LIN.gold.listings_model)} obs.`, "modèle, flux et indicateurs",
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
    `Les devis sont exprimés en euros par nuit. On retire les lignes sans prix de l’apprentissage et on conserve les différentes dates de séjour. Les limites de prix sont calculées sur les données d’entraînement.`);
  const funnel = [
    [int(LIN.silver.rows), "lignes avec prix"], [int(LIN.gold.listings_model), "sans doublons"],
    [int(Object.values(M.split).reduce((a, b) => a + b, 0)), "après filtrage"],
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
    `On utilise les informations du logement, les équipements, le quartier et la date du séjour. L’été et décembre sont classés en haute saison, mars en basse saison. Le modèle apprend l’effet sur le tarif sans majoration imposée.`);
  const rows = [
    ["Prix des voisins", "25 annonces les plus proches"],
    ["Prix de l'hôte", "ses autres annonces"],
    ["Contexte", "lieu et saison du séjour"],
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
    snap_month: "Mois du séjour", snap_year: "Date du séjour", room_type: "Type de location",
    number_of_reviews: "Nombre d’avis", n_amenities: "Équipements", dist_center_km: "Distance au centre",
    luxury_words: "Standing", availability_365: "Disponibilité", season_priority: "Saison",
    number_of_reviews_ltm: "Avis sur un an", host_since_days: "Ancienneté de l’hôte",
    occupancy_proxy: "Indisponibilité", month_cos: "Cycle annuel", month_sin: "Cycle annuel",
    neighbourhood_cleansed: "Quartier", knn_room_logprice: "Voisins (même type)",
    bathrooms: "Salles de bain", accommodates: "Capacité", bedrooms: "Chambres",
    knn_logprice: "Voisins (tous)", beds: "Lits", host_logprice: "Prix de l'hôte",
    minimum_nights: "Nuits minimum", availability_90: "Disponibilité sur 90 j", property_type: "Type de bien",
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
    `Pour les relevés de mars et de juin, les annonces sont séparées par identifiant. Le lot complet de septembre est réservé au test temporel et au streaming. Le test des nouvelles annonces porte sur les identifiants absents des relevés tarifés précédents.`);
  const sets = [
    ["Entraînement", M.split.train, C.accent6], ["Validation", M.split.valid, "8A94A3"],
    ["Test", M.split.test, C.accent1], ["Futur", M.split.future, C.accent5],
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
    ["Holdout temporel", "septembre 2026 à part :\nle « test du futur »"],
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
    `Les lignes présentent les résultats sur un même jeu de test. L’ensemble pondère les modèles à partir de la validation, sans sélectionner ses poids sur le test. MLflow conserve les mesures de chaque essai.`);
  image(s, "reports/figures/09_model_matrix.png", X0, 1.8, 8.6, 4.95,
    "Matrice de comparaison des modèles sur le jeu de test");
  const x = 9.55;
  const w = W - X0 - x;
  card(s, x, 1.85, w, 4.85, C.background2, "pourquoi l'ensemble");
  text(s, "Pourquoi l'ensemble", { x: x + 0.3, y: 2.05, w: w - 0.5, h: 0.4, fontSize: 17,
    bold: true });
  const why = [[eur(ENS.mae), "d’erreur moyenne"], [eur(M.linreg_simple.mae - ENS.mae, 1),
    "de moins que la régression simple"], [pct(ENS.within_20pct, 0), "à ±20 % du prix affiché"]];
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
    `Sur le test, l’erreur médiane atteint ${pct(ENS.mdape)}. Pour les relevés de septembre, elle est de ${pct(FUT.mdape)} et de ${pct(NEW.mdape)} pour les annonces nouvelles. Les deux populations ont des niveaux de difficulté différents.`);
  image(s, "reports/figures/10_confusion_matrix.png", X0, 1.75, 4.1, 5.0,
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
  image(s, "reports/figures/06_by_city.png", x, 3.0, w, 2.8,
    "Erreur par ville sur le test");
  card(s, x, 5.95, w, 0.8, C.background2, "régression déséquilibrée");
  text(s, [{ text: "Septembre 2026   ", options: { bold: true } },
    { text: `${pct(FUT.mdape)} d’erreur médiane, ${pct(NEW.mdape)} sur les nouvelles annonces`, options: { color: C.text2 } }],
  { x: x + 0.3, y: 5.95, w: w - 0.5, h: 0.8, fontSize: 15, valign: "middle" });
}

// ================================================================== 9 · architecture de l'application
section = "Production";
pres.addSection({ title: section });
{
  const s = contentSlide("07 · Mise en production", "Architecture de l'application",
    `Le propriétaire saisit son logement dans Streamlit. FastAPI renvoie le prix proposé. Le producteur rejoue septembre, Redpanda transmet les messages et le consommateur calcule les prix par petits groupes. Les résultats sont stockés dans SQLite. Prometheus, Grafana et MLflow servent au suivi.`);
  const lanes = [
    ["INTERFACE", [["Navigateur", "utilisateur"], ["Web App", "Streamlit :8501"],
      ["API FastAPI", ":8000 · /predict"]]],
    ["STREAMING", [["Producer", "relevés sept. 2026"], ["Redpanda", "Kafka :9092"],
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
    { text: "docker compose --profile stream up", options: { bold: true, color: C.background1,
      fontFace: "Courier New" } },
    { text: "   API · site · flux de 20 000 annonces · supervision",
      options: { color: ON_DARK } },
  ], { x: X0 + 0.35, y: 5.95, w: CW - 0.7, h: 0.8, fontSize: 15, valign: "middle" });
}

// ================================================================== 10 · MLOps
{
  const s = contentSlide("08 · MLOps", "Suivre, tester, surveiller, réentraîner",
    `Les tests sont automatisés. L’erreur sur les ${int(DRIFT.n_stream)} annonces du flux est de ${eur(DRIFT.current_mae)}. Le PSI du prix est de ${fr(DRIFT.psi.price,4)}. La décision de réentraînement dépend aussi des autres variables et de l’évolution de l’erreur.`);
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
  const psi = DRIFT.psi.price;
  const sts = [
    [fr(psi, 4), `dérive du prix (PSI) · ${DRIFT.level.price}`, C.accent5],
    [eur(DRIFT.current_mae), `erreur du flux (test : ${eur(ENS.mae)})`, C.text1],
    [DRIFT.retrain ? "Oui" : "Non", "réentraînement requis", DRIFT.retrain ? C.accent1 : C.accent4],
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
    ["Limites", ["Prix extrêmes : photos absentes", "Déc. 2025 sans prix affichés",
      `Nouvelles annonces · ${pct(NEW.mdape)}`]],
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
  text(s, "Démonstration", { x: X0, y: 5.8, w: 7, h: 0.6, fontSize: 28, bold: true,
    color: C.background1 });
  text(s, "Démo locale · localhost:8501", { x: 7.2, y: 5.92, w: W - X0 - 7.2, h: 0.4,
    fontSize: 16, bold: true, color: C.accent1, align: "right",
    hyperlink: { url: "http://localhost:8501" } });
  text(s, "github.com/RAYWINN43/Challenge-AirBnB", { x: X0, y: 6.45, w: 7, h: 0.35, fontSize: 14,
    color: ON_DARK });
  text(s, "Groupe 13 · Antoine Blain · Evan Martin · Yan Langwana", { x: 7.2, y: 6.45,
    w: W - X0 - 7.2, h: 0.35, fontSize: 14, color: ON_DARK, align: "right" });
  s.addNotes(
    `Les photos manquent et les relevés de décembre 2025 ne contiennent aucun prix. L’erreur médiane sur les nouvelles annonces est de ${pct(NEW.mdape)}. Pistes possibles pour la suite, les tarifs quotidiens, les photos et le test A/B. Passer au navigateur après la conclusion.`);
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
