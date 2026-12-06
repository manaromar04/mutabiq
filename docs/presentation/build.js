const pptxgen = require("pptxgenjs");
const React = require("react");
const RDS = require("react-dom/server");
const sharp = require("sharp");
const fi = require("react-icons/fi");
const { applyTheme } = require("/root/.claude/skills/synced/5a88c703-2d55-41df-bca7-73c9d7b6341a_bd73dfe3-7f7c-41a8-8a76-d3e85d99ea70/pptx/scripts/apply_theme.js");

const HEX = { forest: "0B3D2E", green: "0F6B4A", gold: "C9A227", ink: "15241E", mint: "E3EFE8", tint: "F3F7F4", grey: "B9C2BD", mute: "5B6B64", red: "B3261E", line: "D6DED9", white: "FFFFFF", goldl: "F6EDCC" };
const THEME = {
  name: "Mutabiq", headFontFace: "Cambria", bodyFontFace: "Calibri",
  colors: { dk1: HEX.ink, lt1: HEX.white, dk2: HEX.forest, lt2: HEX.tint, accent1: HEX.green, accent2: HEX.gold, accent3: HEX.grey, accent4: HEX.red, accent5: HEX.mute, accent6: HEX.mint, hlink: HEX.green, folHlink: HEX.mute },
};

async function icon(name, color, size = 256) {
  const svg = RDS.renderToStaticMarkup(React.createElement(fi[name], { color: "#" + color, size: String(size) }));
  const buf = await sharp(Buffer.from(svg)).png().toBuffer();
  return "image/png;base64," + buf.toString("base64");
}

(async () => {
  const pres = new pptxgen();
  pres.layout = "LAYOUT_WIDE"; // 13.333 x 7.5
  pres.title = "Mutabiq - Capstone presentation";
  pres.author = "Manar Nabeeh Yousef Omar";
  pres.theme = { headFontFace: "Cambria", bodyFontFace: "Calibri" };
  const C = pres.SchemeColor;
  const W = 13.333;

  // ---------- layouts ----------
  pres.defineSlideMaster({
    title: "CONTENT", background: { color: C.background1 },
    objects: [
      { placeholder: { options: { name: "title", type: "title", x: 0.6, y: 0.4, w: 12.1, h: 0.8, fontSize: 34, bold: true, color: C.text2, fontFace: "Cambria", valign: "middle", margin: 0 }, text: "" } },
      { text: { text: "Mutabiq  |  Capstone Project 2026", options: { x: 0.6, y: 7.0, w: 6, h: 0.3, fontSize: 10, color: C.accent5, margin: 0 } } },
    ],
    slideNumber: { x: 12.2, y: 7.0, w: 0.5, h: 0.3, fontSize: 10, color: C.accent5, align: "right" },
  });
  pres.defineSlideMaster({
    title: "DARK", background: { color: C.text2 },
    objects: [
      { placeholder: { options: { name: "title", type: "title", x: 0.6, y: 0.4, w: 12.1, h: 0.8, fontSize: 34, bold: true, color: C.background1, fontFace: "Cambria", valign: "middle", margin: 0 }, text: "" } },
    ],
    slideNumber: { x: 12.2, y: 7.0, w: 0.5, h: 0.3, fontSize: 10, color: C.accent3, align: "right" },
  });
  pres.defineSlideMaster({ title: "COVER", background: { color: C.text2 }, objects: [] });

  const T = (s, text, o) => s.addText(text, Object.assign({ isTextBox: true, margin: 0, fontFace: "Calibri", color: C.text1 }, o));
  const card = (s, x, y, w, h, fill = C.background2, name) => s.addShape(pres.shapes.ROUNDED_RECTANGLE, { x, y, w, h, rectRadius: 0.12, fill: { color: fill }, line: { color: fill }, objectName: name });
  const circleIcon = async (s, x, y, d, name, bg, fg) => {
    s.addShape(pres.shapes.OVAL, { x, y, w: d, h: d, fill: { color: bg }, line: { color: bg } });
    const p = d * 0.26; s.addImage({ data: await icon(name, fg), x: x + p, y: y + p, w: d - 2 * p, h: d - 2 * p });
  };
  const chartText = { catAxisLabelFontFace: "+mn-lt", valAxisLabelFontFace: "+mn-lt", dataLabelFontFace: "+mn-lt", legendFontFace: "+mn-lt", catAxisLabelColor: HEX.ink, valAxisLabelColor: HEX.mute, dataLabelColor: HEX.ink };

  // ================= 1. COVER =================
  pres.addSection({ title: "Introduction" });
  let s = pres.addSlide({ masterName: "COVER", sectionTitle: "Introduction" });
  s.addShape(pres.shapes.ROUNDED_RECTANGLE, { x: 0.6, y: 0.55, w: 1.45, h: 1.45, rectRadius: 0.12, fill: { color: C.background1 }, line: { color: C.background1 } });
  s.addImage({ path: "logo_ajman.png", x: 0.72, y: 0.64, w: 1.21, h: 1.18, altText: "Ajman University logo" });
  T(s, "CAPSTONE PROJECT  ·  2026", { x: 0.6, y: 2.45, w: 8, h: 0.35, fontSize: 14, bold: true, color: C.accent2, charSpacing: 4 });
  T(s, [{ text: "Mutabiq  ", options: { fontFace: "Cambria", color: C.background1 } }, { text: "مطابق", options: { fontFace: "Arial", color: C.accent2 } }], { x: 0.6, y: 2.85, w: 10, h: 1.4, fontSize: 66, bold: true });
  T(s, "AI-assisted PINT AE e-invoicing compliance for UAE SMEs", { x: 0.6, y: 4.25, w: 10.5, h: 0.6, fontSize: 24, italic: true, fontFace: "Cambria", color: C.background1 });
  const ppl = [["STUDENT", "Manar Nabeeh Yousef Omar", "ID 202311439"], ["SUPERVISOR", "Dr. Elfadil Abdalla Mohamed Abdalla", "Ajman University"], ["PROGRAMME", "Information Systems", "E-Business Management"]];
  ppl.forEach((p, i) => {
    const x = 0.6 + i * 4.1;
    T(s, p[0], { x, y: 5.55, w: 3.9, h: 0.3, fontSize: 11, bold: true, color: C.accent2, charSpacing: 3 });
    T(s, p[1], { x, y: 5.85, w: 3.9, h: 0.4, fontSize: 16, bold: true, color: C.background1 });
    T(s, p[2], { x, y: 6.25, w: 3.9, h: 0.35, fontSize: 14, color: C.accent3 });
  });
  s.addImage({ path: "qr_demo.png", x: 11.25, y: 0.55, w: 1.45, h: 1.45, altText: "QR code for the live demo" });
  T(s, "Live demo", { x: 11.05, y: 2.05, w: 1.85, h: 0.3, fontSize: 12, color: C.accent3, align: "center" });
  s.addNotes("Good morning everyone. My name is Manar Omar, and my capstone project is Mutabiq, which means 'compliant' in Arabic. It is a web system that helps small and medium businesses in the UAE turn the invoices they already make into compliant PINT AE e-invoices. My supervisor is Dr. Elfadil Abdalla Mohamed Abdalla.");

  // ================= 2. PROBLEM =================
  s = pres.addSlide({ masterName: "CONTENT", sectionTitle: "Introduction" });
  s.addText("The UAE e-invoicing mandate leaves SMEs little time", { placeholder: "title" });
  card(s, 0.6, 1.55, 3.6, 4.9, C.text2, "deadline");
  T(s, "FROM", { x: 0.6, y: 2.2, w: 3.6, h: 0.4, fontSize: 18, bold: true, color: C.background1, align: "center", charSpacing: 4 });
  T(s, "1 July", { x: 0.6, y: 2.65, w: 3.6, h: 1.1, fontSize: 60, bold: true, fontFace: "Cambria", color: C.accent2, align: "center" });
  T(s, "2027", { x: 0.6, y: 3.75, w: 3.6, h: 0.6, fontSize: 30, bold: true, color: C.background1, align: "center" });
  T(s, "Second phase of the UAE mandate", { x: 0.9, y: 4.75, w: 3.0, h: 0.9, fontSize: 15, color: C.accent3, align: "center" });
  const facts = [
    ["FiUsers", "< AED 50 million", "Businesses below this revenue must send B2B invoices in a structured electronic format"],
    ["FiFileText", "PINT AE (UBL 2.1 XML)", "Sent through an Accredited Service Provider, checked against the official rules"],
    ["FiLayers", "≈ 557,000 SMEs", "Most still invoice in Word, Excel or on paper, in Arabic and English"],
  ];
  for (let i = 0; i < 3; i++) {
    const y = 1.55 + i * 1.7;
    card(s, 4.6, y, 8.1, 1.45, C.background2, "fact" + i);
    await circleIcon(s, 4.85, y + 0.3, 0.85, facts[i][0], HEX.green, HEX.white);
    T(s, facts[i][1], { x: 6.0, y: y + 0.22, w: 6.5, h: 0.5, fontSize: 22, bold: true, fontFace: "Cambria", color: C.accent1 });
    T(s, facts[i][2], { x: 6.0, y: y + 0.72, w: 6.5, h: 0.5, fontSize: 15 });
  }
  T(s, "The gap: service providers expect clean structured data, while SMEs have documents.", { x: 0.6, y: 6.55, w: 12.1, h: 0.35, fontSize: 15, italic: true, color: C.accent5 });
  s.addNotes("From the first of July 2027, businesses in the UAE with revenue below 50 million dirhams have to send their B2B invoices as structured e-invoices in the PINT AE format, through an Accredited Service Provider.\n\nThe problem is that most SMEs still make invoices in Word, Excel or on paper, in Arabic and English. The service providers expect clean structured data, and the official rules report errors in very technical language. So there is a gap between the documents SMEs have and the data the mandate needs, and this is the gap Mutabiq tries to close.");

  // ================= 3. AIM & OBJECTIVES =================
  s = pres.addSlide({ masterName: "CONTENT", sectionTitle: "Introduction" });
  s.addText("Aim and objectives", { placeholder: "title" });
  T(s, "Design, build and evaluate a web system that converts existing SME invoices into validated PINT AE e-invoices, with anomaly detection and human review before release.", { x: 0.6, y: 1.4, w: 12.1, h: 0.75, fontSize: 17, color: C.accent5 });
  const objs = [
    ["O1", "Analyse PINT AE and UAE rules", "Document mandatory elements and rules"],
    ["O2", "Build a synthetic dataset", "300+ bilingual invoices with ground truth"],
    ["O3", "Extract invoice fields", "90% accuracy digital, 80% scanned"],
    ["O4", "Validate compliance", "Detect 95% of rule errors"],
    ["O5", "Detect anomalies", "Recall 85%, precision 80%"],
    ["O6", "Save processing time", "50% less than manual re-keying"],
  ];
  objs.forEach((o, i) => {
    const x = 0.6 + (i % 3) * 4.1, y = 2.45 + Math.floor(i / 3) * 2.1;
    card(s, x, y, 3.85, 1.85, C.background2, "obj" + i);
    T(s, o[0], { x: x + 0.3, y: y + 0.25, w: 1.2, h: 0.55, fontSize: 26, bold: true, fontFace: "Calibri", color: C.accent2 });
    T(s, o[1], { x: x + 0.3, y: y + 0.82, w: 3.3, h: 0.45, fontSize: 18, bold: true });
    T(s, o[2], { x: x + 0.3, y: y + 1.25, w: 3.3, h: 0.4, fontSize: 14, color: C.accent5 });
  });
  s.addNotes("The aim of the project was to design, build and evaluate a web system that turns existing SME invoices into validated PINT AE e-invoices, with anomaly detection and a human review before anything is released.\n\nI set six objectives, each one with a measurable target: analysing the rules, building a synthetic dataset, extracting fields from invoices, validating compliance, detecting anomalies, and saving processing time. I will come back to each target in the results.");

  // ================= 4. METHODOLOGY =================
  pres.addSection({ title: "Approach" });
  s = pres.addSlide({ masterName: "CONTENT", sectionTitle: "Approach" });
  s.addText("Methodology: Design Science Research", { placeholder: "title" });
  const dsr = ["Identify the problem", "Define objectives", "Design and build", "Demonstrate", "Evaluate", "Communicate"];
  dsr.forEach((d, i) => {
    const x = 0.6 + i * 2.05;
    s.addShape(pres.shapes.OVAL, { x: x + 0.55, y: 1.6, w: 0.8, h: 0.8, fill: { color: i === 2 || i === 4 ? C.accent2 : C.accent1 }, line: { color: C.background1 } });
    T(s, String(i + 1), { x: x + 0.55, y: 1.6, w: 0.8, h: 0.8, fontSize: 22, bold: true, color: C.background1, align: "center", valign: "middle" });
    if (i < 5) s.addShape(pres.shapes.LINE, { x: x + 1.42, y: 2.0, w: 1.2, h: 0, line: { color: HEX.grey, width: 1.5, endArrowType: "triangle" } });
    T(s, d, { x, y: 2.55, w: 1.9, h: 0.65, fontSize: 15, bold: true, align: "center" });
  });
  T(s, "Built in two-week sprints, each ending with a working version", { x: 0.6, y: 3.3, w: 12.1, h: 0.4, fontSize: 15, italic: true, color: C.accent5, align: "center" });
  T(s, "Evaluation dataset", { x: 0.6, y: 4.0, w: 6, h: 0.45, fontSize: 20, bold: true, fontFace: "Cambria", color: C.text2 });
  const ds = [["312", "synthetic invoices and credit notes"], ["83", "planted errors"], ["120", "scans and phone photos"], ["8 + Excel", "PDF layouts in Arabic, English and both"]];
  ds.forEach((d, i) => {
    const x = 0.6 + i * 3.05;
    card(s, x, 4.6, 2.85, 1.9, C.background2, "ds" + i);
    T(s, d[0], { x: x + 0.25, y: 4.8, w: 2.4, h: 0.75, fontSize: 36, bold: true, fontFace: "Cambria", color: C.accent1 });
    T(s, d[1], { x: x + 0.25, y: 5.6, w: 2.4, h: 0.75, fontSize: 14, color: C.accent5 });
  });
  s.addNotes("I followed Design Science Research, which fits projects where the result is an artefact, here a working system. I moved through the six steps from identifying the problem to communicating the results, and the build itself was done in two-week sprints.\n\nBecause real invoices are confidential, I generated a synthetic dataset of 312 invoices and credit notes. It includes Arabic, English and bilingual layouts, 120 scans and phone photos, and 83 errors that I planted on purpose, so I always knew the correct answer when measuring the system.");

  // ================= 5. HOW IT WORKS =================
  s = pres.addSlide({ masterName: "DARK", sectionTitle: "Approach" });
  s.addText("How Mutabiq works", { placeholder: "title" });
  const steps = [
    ["FiUploadCloud", "Upload", "PDF, scan, photo or Excel files"],
    ["FiFileText", "Extract", "AI reads Arabic and English invoice fields"],
    ["FiUser", "Enrich", "Business profile supplies missing details"],
    ["FiShield", "Validate", "PINT AE 1.0.4 rules and 20 UAE checks"],
    ["FiSearch", "Detect", "Duplicate and unusual invoices flagged"],
    ["FiCheckCircle", "Approve", "Reviewer approval before XML export"],
  ];
  for (let i = 0; i < 6; i++) {
    const x = 0.6 + i * 2.05;
    s.addShape(pres.shapes.OVAL, { x: x + 0.3, y: 1.75, w: 1.25, h: 1.25, fill: { color: C.text2 }, line: { color: C.accent2, width: 2 } });
    s.addImage({ data: await icon(steps[i][0], HEX.gold), x: x + 0.63, y: 2.08, w: 0.6, h: 0.6 });
    if (i < 5) s.addShape(pres.shapes.LINE, { x: x + 1.68, y: 2.375, w: 0.55, h: 0, line: { color: HEX.gold, width: 2, endArrowType: "triangle" } });
    T(s, "STEP " + (i + 1), { x: x + 0.05, y: 3.25, w: 1.9, h: 0.3, fontSize: 11, bold: true, color: C.accent2, charSpacing: 3 });
    T(s, steps[i][1], { x: x + 0.05, y: 3.55, w: 1.9, h: 0.5, fontSize: 22, bold: true, fontFace: "Cambria", color: C.background1 });
    T(s, steps[i][2], { x: x + 0.05, y: 4.1, w: 1.85, h: 1.0, fontSize: 15, color: C.accent6 });
  }
  card(s, 0.6, 5.55, 12.1, 0.95, C.accent2, "principle");
  T(s, "Design principle: nothing is released without a person approving it", { x: 0.9, y: 5.55, w: 11.5, h: 0.95, fontSize: 20, bold: true, color: C.text2, valign: "middle" });
  s.addNotes("This is the flow of one invoice through Mutabiq.\n\nFirst, the user uploads a PDF, a scan, a phone photo or an Excel file. Then the AI model, Gemini, extracts the fields in Arabic or English. Mutabiq fills in details the invoice does not show, like the address, trade licence and HS codes, from the business profile.\n\nThe invoice is then validated with the official PINT AE 1.0.4 rules plus 20 UAE checks I wrote, and checked for duplicates and unusual amounts. Finally a person reviews it and approves it, and only then is the XML released. That last point is the main design principle of the system.");

  // ================= 6. ARCHITECTURE =================
  s = pres.addSlide({ masterName: "CONTENT", sectionTitle: "Approach" });
  s.addText("System architecture", { placeholder: "title" });
  const box = (x, y, w, h, title, sub, fill, fg, subfg, name) => {
    card(s, x, y, w, h, fill, name);
    T(s, title, { x: x + 0.2, y: y + 0.15, w: w - 0.4, h: 0.4, fontSize: 16, bold: true, color: fg });
    if (sub) T(s, sub, { x: x + 0.2, y: y + 0.55, w: w - 0.4, h: h - 0.65, fontSize: 13, color: subfg, valign: "top" });
  };
  const arrow = (x, y, w, h) => s.addShape(pres.shapes.LINE, { x, y, w, h, line: { color: HEX.mute, width: 1.5, endArrowType: "triangle" } });
  box(0.6, 2.9, 2.3, 1.5, "Owner / reviewer", "Web browser, English or Arabic", C.background2, C.text1, C.accent5, "user");
  arrow(2.95, 3.65, 0.7, 0);
  s.addShape(pres.shapes.ROUNDED_RECTANGLE, { x: 3.7, y: 1.5, w: 5.6, h: 5.0, rectRadius: 0.12, fill: { color: C.background1 }, line: { color: C.accent1, width: 1.5, dashType: "dash" } });
  T(s, "Render web service (Docker)", { x: 3.9, y: 1.6, w: 5.2, h: 0.35, fontSize: 13, bold: true, color: C.accent1 });
  box(3.95, 2.1, 5.1, 1.2, "FastAPI application", "Pages, logins and roles, background processing", C.text2, C.background1, C.accent6, "fastapi");
  box(3.95, 3.5, 5.1, 1.35, "Processing pipeline", "Extract → normalise → profile → UBL XML → rules → UAE checks → anomalies", C.accent1, C.background1, C.accent6, "pipeline");
  box(3.95, 5.05, 5.1, 1.25, "PINT AE 1.0.4 rule files", "Official Schematron rules run with Saxon; swappable for new versions", C.background2, C.text1, C.accent5, "rules");
  arrow(9.35, 2.5, 0.7, 0); arrow(9.35, 4.15, 0.7, 0); arrow(9.35, 5.75, 0.7, 0);
  box(10.1, 1.75, 2.6, 1.45, "Gemini API", "Reads PDFs and images into JSON", C.goldl, C.text1, C.accent5, "gemini");
  box(10.1, 3.45, 2.6, 1.45, "Tesseract OCR", "Fallback if the AI is unavailable", C.background2, C.text1, C.accent5, "ocr");
  box(10.1, 5.1, 2.6, 1.4, "Neon PostgreSQL", "Invoices, results, audit log, encrypted files", C.background2, C.text1, C.accent5, "db");
  s.addNotes("This is the deployed architecture. The user works in a web browser, in English or Arabic. The application is written in Python with FastAPI and runs as a Docker container on Render.\n\nInside it, the pipeline extracts the invoice, normalises the values, applies the business profile, builds the UBL XML and runs the official PINT AE rules with Saxon. The rule files are kept in a folder, so a new PINT AE version can be adopted by replacing them.\n\nOutside the container, Gemini reads PDFs and images, Tesseract OCR is the fallback if the AI is not available, and Neon PostgreSQL stores invoices, results, the audit log and the uploaded files, which are encrypted.");

  // ================= 7. VALIDATION =================
  s = pres.addSlide({ masterName: "CONTENT", sectionTitle: "Approach" });
  s.addText("Two layers of validation", { placeholder: "title" });
  card(s, 0.6, 1.55, 4.6, 4.95, C.text2, "official");
  T(s, "30 / 30", { x: 0.9, y: 5.25, w: 4.0, h: 0.8, fontSize: 40, bold: true, fontFace: "Cambria", color: C.accent2 });
  T(s, "official examples pass", { x: 0.9, y: 5.95, w: 4.0, h: 0.35, fontSize: 14, color: C.accent3 });
  await circleIcon(s, 0.9, 1.85, 0.9, "FiShield", HEX.gold, HEX.forest);
  T(s, "Official PINT AE 1.0.4 rules", { x: 0.9, y: 2.95, w: 4.0, h: 0.5, fontSize: 20, bold: true, fontFace: "Cambria", color: C.background1 });
  T(s, [
    { text: "The same rules service providers use, run on every invoice", options: { bullet: true, breakLine: true } },
        { text: "6.7 ms on average per invoice", options: { bullet: true } },
  ], { x: 0.9, y: 3.6, w: 4.0, h: 2.6, fontSize: 15, color: C.accent6, paraSpaceAfter: 8, valign: "top" });
  T(s, "20 UAE checks in plain language", { x: 5.6, y: 1.55, w: 7.1, h: 0.5, fontSize: 20, bold: true, fontFace: "Cambria", color: C.text2 });
  const groups = [
    ["Parties", "Seller and customer TRN format, customer TRN present, seller matches the profile, trade licence"],
    ["Dates", "Issue date not in the future, after VAT began, due date not before issue date"],
    ["Amounts", "Line total = quantity × price, VAT is 5%, totals add up, positive values"],
    ["Document", "Credit note references its invoice, HS and service codes, IBAN, currency"],
  ];
  groups.forEach((g, i) => {
    const y = 2.15 + i * 1.1;
    card(s, 5.6, y, 7.1, 0.95, C.background2, "grp" + i);
    T(s, g[0], { x: 5.85, y, w: 1.4, h: 0.95, fontSize: 16, bold: true, color: C.accent1, valign: "middle" });
    T(s, g[1], { x: 7.3, y, w: 5.2, h: 0.95, fontSize: 14, valign: "middle" });
  });
  T(s, "Example: “Total should be 1678.24 + 83.91 = 1762.15, but the invoice shows 1752.15.”", { x: 5.6, y: 6.6, w: 7.1, h: 0.35, fontSize: 13, italic: true, color: C.accent5 });
  s.addNotes("Validation has two layers. The first is the official PINT AE 1.0.4 rule set, the same rules the service providers use. All 30 official example files pass, and checking one invoice takes about 7 milliseconds.\n\nThe official rules only check the XML, so I added 20 UAE checks for things the rules cannot know, grouped into parties, dates, amounts and the document itself. Each check explains the problem in one sentence, like this example, so an accountant knows exactly what to fix.");

  // ================= 8. DEMO =================
  pres.addSection({ title: "Demonstration" });
  s = pres.addSlide({ masterName: "DARK", sectionTitle: "Demonstration" });
  s.addText("Live demonstration", { placeholder: "title" });
  T(s, "Demo business: Silver Dune Building Materials Trading", { x: 0.6, y: 1.25, w: 9, h: 0.4, fontSize: 16, color: C.accent3 });
  const demo = [
    ["Approved automatically", HEX.green, ["Bilingual PDF", "Phone photo", "Arabic invoice", "Excel file", "Tax credit note"]],
    ["Compliance errors", HEX.red, ["VAT not 5%", "Line total wrong", "Customer TRN missing", "Customer TRN invalid", "Total does not add up", "Due date before issue date"]],
    ["Anomalies", HEX.gold, ["Unusually large quantity", "Duplicate of an earlier invoice"]],
  ];
  demo.forEach((d, i) => {
    const x = 0.6 + i * 3.45;
    card(s, x, 1.95, 3.2, 3.75, C.background1, "demo" + i);
    s.addShape(pres.shapes.OVAL, { x: x + 0.3, y: 2.25, w: 0.3, h: 0.3, fill: { color: d[1] }, line: { color: d[1] } });
    T(s, d[0], { x: x + 0.75, y: 2.15, w: 2.3, h: 0.5, fontSize: 17, bold: true, valign: "middle" });
    T(s, d[2].map((t, k) => ({ text: t, options: { bullet: true, breakLine: k < d[2].length - 1 } })), { x: x + 0.3, y: 2.85, w: 2.75, h: 2.7, fontSize: 15, paraSpaceAfter: 8, valign: "top" });
  });
  T(s, "Tip: open the site a few minutes early and click Reset demo data before starting.", { x: 0.6, y: 6.05, w: 12.1, h: 0.4, fontSize: 14, italic: true, color: C.accent3 });
  card(s, 11.05, 1.95, 1.65, 3.75, C.background1, "demoqr");
  s.addImage({ path: "qr_demo.png", x: 11.15, y: 2.2, w: 1.45, h: 1.45, altText: "QR code for the live demo" });
  T(s, "Scan to try it", { x: 11.1, y: 3.75, w: 1.55, h: 0.4, fontSize: 13, bold: true, align: "center" });
  s.addNotes("Now I will show the system live. The demo business is Silver Dune Building Materials Trading.\n\n[Demo order] Upload the four clean files first: the bilingual PDF, the phone photo, the Arabic invoice and the Excel file. They are approved automatically. Then the error files: VAT, line total, the TRN cases, the scanned total, and the due date, which I fix live and approve. Then the large quantity and the duplicate for the anomaly detection. Finish with the credit note and show the XML download and the readiness report.\n\nBefore presenting: open the site a few minutes early so the server wakes up, and click Reset demo data.");

  // ================= 9. REVIEW SCREEN =================
  s = pres.addSlide({ masterName: "CONTENT", sectionTitle: "Demonstration" });
  s.addText("The review screen", { placeholder: "title" });
  s.addShape(pres.shapes.RECTANGLE, { x: 0.6, y: 1.5, w: 8.3, h: 4.19, fill: { color: C.background2 }, line: { color: HEX.line, width: 1 }, shadow: { type: "outer", color: "0B3D2E", opacity: 0.15, blur: 8, offset: 3, angle: 90 } });
  s.addImage({ path: "crop_review.png", x: 0.6, y: 1.5, w: 8.3, h: 4.19, altText: "Mutabiq review screen showing a scanned invoice with two issues" });
  const pins = [[0.45, 1.45], [4.35, 1.45], [4.35, 5.25]];
  pins.forEach((p, i) => {
    s.addShape(pres.shapes.OVAL, { x: p[0], y: p[1], w: 0.42, h: 0.42, fill: { color: C.accent2 }, line: { color: C.background1, width: 1.5 } });
    T(s, String(i + 1), { x: p[0], y: p[1], w: 0.42, h: 0.42, fontSize: 14, bold: true, color: C.text2, align: "center", valign: "middle" });
  });
  const leg = [["Original document", "shown alongside the extracted data"], ["Each issue stated", "with its rule reference and the required fix"], ["Incorrect values highlighted", "with the expected figure"]];
  leg.forEach((l, i) => {
    const y = 1.6 + i * 1.35;
    s.addShape(pres.shapes.OVAL, { x: 9.35, y, w: 0.5, h: 0.5, fill: { color: C.accent2 }, line: { color: C.accent2 } });
    T(s, String(i + 1), { x: 9.35, y, w: 0.5, h: 0.5, fontSize: 16, bold: true, color: C.text2, align: "center", valign: "middle" });
    T(s, l[0], { x: 10.05, y: y - 0.02, w: 2.65, h: 0.4, fontSize: 17, bold: true });
    T(s, l[1], { x: 10.05, y: y + 0.38, w: 2.65, h: 0.7, fontSize: 14, color: C.accent5 });
  });
  T(s, "Also available: Arabic interface, readiness score, customer list, audit trail and XML export.", { x: 0.6, y: 6.0, w: 12.1, h: 0.4, fontSize: 15, color: C.accent5 });
  s.addNotes("If the live demo has any problem, this slide shows the main screen. On the left is the original document, here a scanned invoice, next to the fields the AI extracted. At the top are the issues: the official rule ID and a plain sentence. The wrong field is highlighted with the correct total, so the reviewer can fix it, re-check and approve.\n\nThe interface is also fully available in Arabic.");

  // ================= 10. RESULTS O3 =================
  pres.addSection({ title: "Results" });
  s = pres.addSlide({ masterName: "CONTENT", sectionTitle: "Results" });
  s.addText("Results: AI extraction met both targets (O3)", { placeholder: "title" });
  s.addChart(pres.charts.BAR, [
    { name: "Tesseract OCR (baseline)", labels: ["Digital invoices", "Scanned and photographed"], values: [29.5, 27.4] },
    { name: "Mutabiq (Gemini)", labels: ["Digital invoices", "Scanned and photographed"], values: [94.6, 91.2] },
  ], Object.assign({ x: 0.6, y: 1.5, w: 7.6, h: 5.0, barDir: "col", barGapWidthPct: 60, chartColors: [HEX.grey, HEX.green], showValue: true, dataLabelPosition: "outEnd", dataLabelFormatCode: '0.0"%"', dataLabelFontSize: 14, dataLabelFontBold: true, valAxisMaxVal: 100, valAxisMinVal: 0, valAxisLabelFormatCode: '0"%"', valGridLine: { color: HEX.line, size: 0.5 }, catGridLine: { style: "none" }, catAxisLabelFontSize: 14, valAxisLabelFontSize: 12, showLegend: true, legendPos: "b", legendFontSize: 13, showTitle: true, title: "Share of invoice fields extracted correctly (275 PDFs and images)", titleFontSize: 14, titleColor: HEX.ink, titleFontFace: "+mn-lt" }, chartText));
  const o3 = [["94.6%", "digital invoices", "target 90%"], ["91.2%", "scans and photos", "target 80%"], ["100% / 96.0%", "after the VAT-inclusive line total rule", "same dataset"]];
  o3.forEach((o, i) => {
    const y = 1.6 + i * 1.65;
    card(s, 8.6, y, 4.1, 1.45, i < 2 ? C.background2 : C.goldl, "o3" + i);
    T(s, o[0], { x: 8.85, y: y + 0.15, w: 3.7, h: 0.6, fontSize: i < 2 ? 30 : 24, bold: true, fontFace: "Cambria", color: C.accent1 });
    T(s, o[1], { x: 8.85, y: y + 0.75, w: 3.7, h: 0.35, fontSize: 14 });
    T(s, o[2], { x: 8.85, y: y + 1.07, w: 3.7, h: 0.3, fontSize: 12, color: C.accent5 });
  });
  s.addNotes("For extraction, I compared Gemini with a traditional OCR baseline, Tesseract. OCR only got about 30% of the fields right, because it reads text but does not understand the invoice layout.\n\nGemini got 94.6% on digital invoices and 91.2% on scans and photos, above the targets of 90 and 80 percent. Most remaining mistakes were line totals that included VAT. After adding a rule for that, accuracy reached 100% on digital and 96% on scanned invoices.");

  // ================= 11. RESULTS O4/O5 =================
  s = pres.addSlide({ masterName: "CONTENT", sectionTitle: "Results" });
  s.addText("Results: every rule error was caught (O4, O5)", { placeholder: "title" });
  const types = ["Customer TRN missing", "Customer TRN too short", "Customer TRN wrong format", "VAT miscalculated", "Line total wrong", "Total does not add up", "Due date before issue date", "Duplicate invoice", "Unusually large amount"];
  const rec = [100, 100, 100, 100, 100, 100, 100, 100, 66.7];
  s.addChart(pres.charts.BAR, [{ name: "Detected", labels: types.slice().reverse(), values: rec.slice().reverse() }], Object.assign({ x: 0.6, y: 1.5, w: 7.4, h: 5.1, barDir: "bar", barGapWidthPct: 45, chartColors: [HEX.gold, HEX.green, HEX.green, HEX.green, HEX.green, HEX.green, HEX.green, HEX.green, HEX.green], showValue: true, dataLabelPosition: "outEnd", dataLabelFormatCode: '0"%"', dataLabelFontSize: 12, dataLabelFontBold: true, valAxisMaxVal: 115, valAxisMinVal: 0, valAxisHidden: true, valGridLine: { style: "none" }, catGridLine: { style: "none" }, catAxisLabelFontSize: 13, showLegend: false, showTitle: true, title: "Planted errors detected, by type", titleFontSize: 14, titleColor: HEX.ink, titleFontFace: "+mn-lt" }, chartText));
  const st = [["62 / 62", "rule errors caught (O4)", "Official rules alone: 54. Zero false alarms"], ["0.90", "anomaly precision (O5)", "Recall 0.857. Targets 0.80 and 0.85"], ["12 / 12", "duplicate invoices found", "Including duplicates with a misread invoice number"]];
  st.forEach((o, i) => {
    const y = 1.6 + i * 1.65;
    card(s, 8.4, y, 4.3, 1.45, C.background2, "o4" + i);
    T(s, o[0], { x: 8.65, y: y + 0.15, w: 3.9, h: 0.6, fontSize: 30, bold: true, fontFace: "Cambria", color: C.accent1 });
    T(s, o[1], { x: 8.65, y: y + 0.75, w: 3.9, h: 0.35, fontSize: 14, bold: true });
    T(s, o[2], { x: 8.65, y: y + 1.07, w: 3.9, h: 0.3, fontSize: 12, color: C.accent5 });
  });
  s.addNotes("For validation, all 62 planted rule errors were caught. The official rules alone caught 54, and the UAE checks caught the remaining 8, such as a due date before the issue date, with no false alarms.\n\nFor anomalies, precision was 0.90 and recall 0.857, above both targets. All 12 duplicates were found. The hardest case was unusually large amounts: 6 of 9 were caught, because some were only slightly larger than normal.");

  // ================= 12. RESULTS O6 =================
  s = pres.addSlide({ masterName: "CONTENT", sectionTitle: "Results" });
  s.addText("Results: 84% less time per invoice (O6)", { placeholder: "title" });
  s.addChart(pres.charts.BAR, [
    { name: "Manual re-keying", labels: ["Digital invoices", "Scanned and photographed", "All invoices"], values: [163.2, 169.2, 165.6] },
    { name: "Mutabiq", labels: ["Digital invoices", "Scanned and photographed", "All invoices"], values: [24.5, 30.6, 27.0] },
  ], Object.assign({ x: 0.6, y: 1.5, w: 7.6, h: 5.0, barDir: "col", barGapWidthPct: 60, chartColors: [HEX.grey, HEX.green], showValue: true, dataLabelPosition: "outEnd", dataLabelFormatCode: '0" s"', dataLabelFontSize: 14, dataLabelFontBold: true, valAxisMinVal: 0, valAxisMaxVal: 200, valAxisLabelFormatCode: '0" s"', valGridLine: { color: HEX.line, size: 0.5 }, catGridLine: { style: "none" }, catAxisLabelFontSize: 14, valAxisLabelFontSize: 12, showLegend: true, legendPos: "b", legendFontSize: 13, showTitle: true, title: "Estimated seconds per invoice", titleFontSize: 14, titleColor: HEX.ink, titleFontFace: "+mn-lt" }, chartText));
  card(s, 8.6, 1.6, 4.1, 2.2, C.text2, "o6big");
  T(s, "84%", { x: 8.85, y: 1.75, w: 3.7, h: 1.1, fontSize: 60, bold: true, fontFace: "Cambria", color: C.accent2 });
  T(s, "less time than typing invoices by hand (target 50%)", { x: 8.85, y: 2.85, w: 3.7, h: 0.8, fontSize: 15, color: C.background1 });
  card(s, 8.6, 4.05, 4.1, 2.45, C.background2, "klm");
  T(s, "How it was measured", { x: 8.85, y: 4.2, w: 3.7, h: 0.4, fontSize: 16, bold: true });
  T(s, "Keystroke-Level Model estimate (Card, Moran and Newell): standard times for each keystroke, click and decision, applied to every invoice in the dataset. Not yet measured with real users.", { x: 8.85, y: 4.6, w: 3.7, h: 1.8, fontSize: 13, color: C.accent5, valign: "top" });
  s.addNotes("For time saved, I used the Keystroke-Level Model, a standard way to estimate how long a task takes from the number of keystrokes, clicks and decisions. Typing an invoice by hand takes about 166 seconds; with Mutabiq the user uploads, checks and fixes on average 0.35 fields, which takes about 27 seconds. That is 84% less time, against a target of 50%.\n\nTo be honest about it, this is an estimate, not a study with real users, and that is one of the limitations.");

  // ================= 13. OBJECTIVES TABLE =================
  s = pres.addSlide({ masterName: "CONTENT", sectionTitle: "Results" });
  s.addText("All six objectives were achieved", { placeholder: "title" });
  const hdr = (t) => ({ text: t, options: { bold: true, color: HEX.white, fill: { color: HEX.forest }, fontSize: 14 } });
  const ok = { text: "Achieved", options: { bold: true, color: HEX.green, fontSize: 14 } };
  const rows = [
    [hdr("Objective"), hdr("Target"), hdr("Result"), hdr("Status")],
    ["O1  Analyse PINT AE and UAE rules", "Rules for invoices and credit notes", "Implemented; 30 of 30 official examples pass", ok],
    ["O2  Synthetic dataset", "300+ bilingual invoices", "312 documents, 8 layouts + Excel, full ground truth", ok],
    ["O3  Extraction", "90% digital, 80% scanned", "94.6% digital, 91.2% scanned", ok],
    ["O4  Validation", "95% of rule errors", "62 of 62 (100%)", ok],
    ["O5  Anomaly detection", "Recall 85%, precision 80%", "Recall 85.7%, precision 90%", ok],
    ["O6  Time saved", "50% less than manual", "84% less (estimated)", ok],
  ];
  s.addTable(rows, { x: 0.6, y: 1.55, w: 12.1, colW: [3.6, 3.1, 4.0, 1.4], fontFace: "Calibri", fontSize: 14, color: HEX.ink, border: { type: "solid", pt: 0.75, color: HEX.line }, rowH: 0.62, valign: "middle", margin: [0.06, 0.12, 0.06, 0.12], fill: { color: HEX.white } });
  s.addNotes("To summarise the results, all six objectives met their targets. The rule analysis and the dataset were completed, extraction, validation and anomaly detection were above target, and the estimated time saving was 84%.");

  // ================= 14. LIMITATIONS & FUTURE =================
  pres.addSection({ title: "Conclusion" });
  s = pres.addSlide({ masterName: "CONTENT", sectionTitle: "Conclusion" });
  s.addText("Limitations and future work", { placeholder: "title" });
  const lim = ["Synthetic data only, no real SME invoices", "Time saving estimated, not measured with users", "Relies on an external AI provider and its free-tier limits", "Runs on a single free server instance", "No direct connection to a service provider yet"];
  const fut = ["Pilot with real SMEs and accountants", "Send approved invoices directly to a service provider", "Process incoming supplier invoices", "Evaluate a locally hosted AI model for privacy", "Detect supplier bank account changes (fraud)"];
  [0, 1].forEach(i => card(s, 0.6 + i * 6.2, 1.55, 5.9, 4.75, C.background2, "col" + i));
  for (let i = 0; i < 2; i++) {
    const c = [[lim, "Limitations", "FiAlertTriangle", HEX.gold], [fut, "Future work", "FiTrendingUp", HEX.green]][i];
    const x = 0.6 + i * 6.2;
    await circleIcon(s, x + 0.3, 1.8, 0.7, c[2], c[3], HEX.white);
    T(s, c[1], { x: x + 1.2, y: 1.8, w: 4.4, h: 0.7, fontSize: 22, bold: true, fontFace: "Cambria", color: C.text2, valign: "middle" });
    T(s, c[0].map((t, k) => ({ text: t, options: { bullet: true, breakLine: k < c[0].length - 1 } })), { x: x + 0.35, y: 2.8, w: 5.3, h: 3.4, fontSize: 18, paraSpaceAfter: 14, valign: "top" });
  }
  s.addNotes("The project has limitations. The data is synthetic, so real layouts and handwriting are not represented. The time saving is an estimate. Extraction depends on an external AI provider and its free-tier limits, the system runs on a single free server, and it does not yet connect to a service provider.\n\nThe next steps follow from these: a pilot with real SMEs and accountants, a direct connection to a service provider, processing incoming supplier invoices, testing a locally hosted model for privacy, and new anomaly types like a supplier's bank account changing.");

  // ================= 15. CONCLUSION =================
  s = pres.addSlide({ masterName: "DARK", sectionTitle: "Conclusion" });
  s.addText("Conclusion", { placeholder: "title" });
  T(s, "Combining official rule validation with AI extraction and a brief human review gives SMEs a practical route to compliance ahead of the 2027 mandate.", { x: 0.6, y: 1.55, w: 12.1, h: 1.5, fontSize: 26, italic: true, fontFace: "Cambria", color: C.background1 });
  const take = [["FiFileText", "AI reads the invoice", "94.6% of fields extracted correctly"], ["FiShield", "Official rules decide", "62 of 62 rule errors caught"], ["FiUser", "A person approves", "84% less time than re-keying"]];
  for (let i = 0; i < 3; i++) {
    const x = 0.6 + i * 4.1;
    card(s, x, 3.6, 3.85, 2.6, C.background1, "take" + i);
    await circleIcon(s, x + 0.3, 3.85, 0.8, take[i][0], HEX.green, HEX.white);
    T(s, take[i][1], { x: x + 0.3, y: 4.85, w: 3.3, h: 0.5, fontSize: 20, bold: true, fontFace: "Cambria", color: C.text2 });
    T(s, take[i][2], { x: x + 0.3, y: 5.4, w: 3.3, h: 0.5, fontSize: 15, color: C.accent5 });
  }
  s.addNotes("To conclude: Mutabiq shows that SMEs can meet the 2027 mandate with tools available today. The AI reads the invoice, the official rules decide whether it is compliant, the UAE checks and anomaly detection catch what the rules cannot see, and a person approves the final invoice.");

  // ================= 16. THANK YOU =================
  s = pres.addSlide({ masterName: "COVER", sectionTitle: "Conclusion" });
  T(s, "Thank you", { x: 0.6, y: 1.9, w: 8, h: 1.3, fontSize: 64, bold: true, fontFace: "Cambria", color: C.background1 });
  T(s, "Questions are welcome", { x: 0.6, y: 3.2, w: 8, h: 0.6, fontSize: 26, italic: true, fontFace: "Cambria", color: C.accent2 });
  T(s, "Manar Nabeeh Yousef Omar  ·  202311439", { x: 0.6, y: 4.6, w: 8, h: 0.4, fontSize: 16, bold: true, color: C.background1 });
  T(s, "Supervisor: Dr. Elfadil Abdalla Mohamed Abdalla", { x: 0.6, y: 5.0, w: 8, h: 0.4, fontSize: 15, color: C.accent3 });
  [["qr_demo.png", "Live demo"], ["qr_github.png", "Source code"]].forEach((q, i) => {
    const x = 8.9 + i * 2.0;
    card(s, x, 2.0, 1.8, 2.25, C.background1, "qr" + i);
    s.addImage({ path: q[0], x: x + 0.15, y: 2.15, w: 1.5, h: 1.5, altText: q[1] + " QR code" });
    T(s, q[1], { x, y: 3.72, w: 1.8, h: 0.4, fontSize: 13, bold: true, align: "center" });
  });
  s.addNotes("Thank you for listening. I am happy to answer any questions.");

  await pres.writeFile({ fileName: "Mutabiq_Presentation_202311439.pptx" });
  await applyTheme("Mutabiq_Presentation_202311439.pptx", THEME);
  console.log("done");
})().catch(e => { console.error(e); process.exit(1); });
