"""Text of Chapters Five to Eight, the new abstract and the appendices.

Block types: ("chapter", title), ("h2", text), ("h3", text), ("p", text), ("bullets", [(label, text), ...]),
("fig", file, width_inches, caption), ("table", caption, [headers], [[cells]...], [column widths in inches]).
In text, **x** is bold and [[x]] is a highlighted placeholder the student still has to fill in.
Figure and table numbers continue from Phase One (Figures 1-12, Tables 1-11).
"""

F = "docs/report/figures/"
PROGRAMME = "Information Systems: E-Business Management"
SUPERVISOR = "Dr. Elfadil Abdalla Mohamed Abdalla"

ABSTRACT = (
    "From 1 July 2027, UAE businesses with an annual revenue below AED 50 million have to issue their business-to-business "
    "invoices as structured PINT AE e-invoices through an Accredited Service Provider, and the majority of small and medium "
    "enterprises (SMEs) still invoice from Word, Excel or paper, in Arabic and English. This project designed, built and "
    "evaluated Mutabiq, a web-based system that reads invoices from PDFs, images and spreadsheets and maps them to the PINT AE "
    "data model; the invoices are then validated with the official PINT AE 1.0.4 Schematron rules and 20 UAE-specific checks, "
    "duplicates and unusually large amounts are flagged, and anything uncertain is sent to a reviewer before the UBL XML is "
    "released. Design Science Research with two-week sprints was followed and the system was deployed online with FastAPI, "
    "PostgreSQL and Docker. Mutabiq was evaluated on a synthetic bilingual dataset of 312 invoices and credit notes with 83 "
    "planted errors. All 62 planted rule errors were caught (the official rules alone caught 54), anomaly detection reached "
    "0.90 precision and 0.857 recall, and validating one invoice took 6.7 ms on average. A Tesseract OCR baseline only reached "
    "28.6% field accuracy on PDFs and images, while the Gemini-based extractor reached {g_pdf} on digital and {g_scan} on "
    "scanned invoices. Using a Keystroke-Level Model estimate, processing an invoice with Mutabiq takes {o6_red} less time than "
    "re-keying it by hand. Hence, official validation combined with LLM extraction and a short human review is a workable "
    "route for SMEs to meet the mandate."
)

ACK_AI = (
    "Disclosure of generative AI use: Generative AI (Claude, by Anthropic, and ChatGPT, by OpenAI) was used in this project, "
    "as declared in detail in Appendix C. ChatGPT was used to explore project ideas and search for and summarise sources. "
    "Claude was used to explore project ideas, find and summarise sources, write the source code and tests "
    "of the system, generate the synthetic dataset, run the evaluations, produce the diagrams and charts, and draft the text "
    "of all eight chapters, which was then rewritten to read in a more natural voice. All content was reviewed, checked "
    "against the cited sources and the evaluation results, and edited by the student, who takes full responsibility for "
    "the accuracy, originality and integrity of this report."
)

CH4_ARCH_NOTE = (
    "This is the architecture as it was designed in Phase One. A few parts were simplified when the system was built, "
    "mainly the front end, the task queue and the file storage, and each change is explained with its reason in Section 5.2."
)

CH5 = [
    ("chapter", "Chapter Five: Implementation and Development"),
    ("p", "This chapter explains how the design in Chapter Four was turned into a working system. The tools and environment "
          "are described first, then what changed from the design during the sprints and why, how each component was "
          "configured and how the components were put together, and the problems that came up along the way."),

    ("h2", "5.1 Implementation Environment"),
    ("p", "Mutabiq was developed on a laptop and in a cloud Linux workspace and every change was kept in a GitHub "
          "repository (Appendix A). A GPU wasn't needed at any stage; reading PDFs and images is done by an external model "
          "and the rest of the pipeline is light enough to run on 1 CPU. The deployed system runs on 2 free managed cloud "
          "services, Render for the application and Neon for the database, so there was no server or network equipment to "
          "configure, and the traffic between the user, the application and the database is encrypted with TLS. The "
          "environment is listed in {tab:env}."),
    ("table:env", "Implementation environment", ["Category", "Used in Mutabiq", "Purpose"], [
        ["Hardware", "Laptop with 16 GB RAM; cloud Linux container", "Development, testing, dataset generation and evaluation"],
        ["Operating system", "Debian-based Linux in the Docker image", "Same environment for development, tests and deployment"],
        ["Programming language", "Python 3.12", "Application, pipeline, dataset generator and evaluation scripts"],
        ["Web framework", "FastAPI with Jinja2 templates, Uvicorn server [24]", "Web pages, forms, file upload and background tasks"],
        ["Database", "PostgreSQL on Neon [31]; SQLite locally; SQLAlchemy 2", "Invoices, results, corrections, audit log and stored files"],
        ["Validation", "PINT AE 1.0.4 Schematron as XSLT 2.0, run with SaxonC (saxonche) [25]; lxml", "Running the official rules on the generated XML"],
        ["Extraction", "Gemini API with JSON schema output [26]; Tesseract OCR (Arabic and English) [17]; openpyxl", "Reading PDFs, images and Excel files"],
        ["Machine learning", "scikit-learn Isolation Forest [27]", "Detecting unusually large invoices"],
        ["Security", "PBKDF2-HMAC-SHA256 password hashing [28]; Fernet file encryption [29]; signed session cookies", "Protecting accounts and stored documents"],
        ["Synthetic data", "Faker, ReportLab, arabic-reshaper, python-bidi, OpenCV", "Generating bilingual invoices, scans and photos"],
        ["Cloud and deployment", "Docker; Render web service, Frankfurt region [30]", "Hosting the live demo and running the extraction evaluation"],
        ["Testing", "pytest; Playwright", "Automated tests and screenshots of the interface"],
        ["Version control", "Git and GitHub", "Source code history"],
    ], [1.3, 2.9, 2.3]),

    ("h2", "5.2 Implementation Approach"),
    ("p", "The sprint plan in Section 3.7 was followed, and each sprint delivered one stage of the pipeline that was tested "
          "on the dataset before the next stage was started. The order was changed slightly. Running the official PINT AE "
          "rules was done first, before extraction, since it was the risk rated most likely in Table 8; if the Schematron "
          "files couldn't run from Python the whole validation design would have had to change. When the rules were running, "
          "the synthetic dataset was generated, the UAE checks and anomaly detection were added and measured, and only after "
          "that were extraction, the web application and the deployment built. This order is recorded in the commit history "
          "of the repository. Since validation was working early, every later stage could be tested on whether it produced "
          "an invoice that actually \"passes\" the official rules."),
    ("p", "Some parts of the Chapter Four design were simplified or changed while they were being built and each change is "
          "listed in {tab:changes} with its reason. There are two facts behind the majority of these changes: the system is "
          "built and maintained by one person, and the live demo has to run on free hosting with a single instance and no "
          "permanent disk."),
    ("table:changes", "Changes between the design and the implementation", ["Part", "Design (Chapter 4)", "Implemented", "Reason"], [
        ["Front end", "React single-page application", "Server-rendered pages with FastAPI and Jinja2",
         "The screens are mainly forms and tables, so one Python codebase is simpler to build and maintain alone; Arabic right-to-left layout is set with one attribute on the page"],
        ["Background processing", "Redis queue with RQ workers", "FastAPI background tasks in the same process",
         "One invoice is processed in seconds, and a separate Redis service would add cost and another part that can fail on free hosting"],
        ["Database", "PostgreSQL 16 in Docker Compose", "Managed PostgreSQL on Neon; SQLite for local work and tests",
         "No database server to maintain, and the same SQLAlchemy code runs on both"],
        ["File storage", "Local encrypted storage or S3", "Encrypted file bytes stored in the database",
         "The free Render instance has no permanent disk, so files saved on it would be lost on every deploy"],
        ["Deployment", "Docker Compose", "Docker image built and run by Render from the GitHub repository",
         "Gives a public HTTPS link for the demo with no server administration"],
        ["Extraction", "One multimodal LLM API", "Gemini by default, Claude as an alternative, Tesseract as fallback; Excel read directly",
         "Keeps the extractor replaceable as designed in Section 4.3, and spreadsheets need no model at all"],
        ["Seller data", "Taken from the invoice", "Business profile fills trade licence, IBAN, address and due date when missing",
         "Clean SME invoices often don't print these details, and the official rules reject an invoice without them"],
        ["Learning from corrections (FR12)", "Pre-fill fields from previous corrections", "Customer TRNs saved from approved invoices are suggested when missing or checked when different",
         "A field that is changed automatically could hide a real error, and the business is responsible for what it issues"],
    ], [1.1, 1.4, 1.8, 2.2]),

    ("h2", "5.3 Configuration and Development"),
    ("p", "The main components are described below in the order an invoice passes through them, and the way the code is "
          "organised is shown in {tab:code}. Only short descriptions are given here; the full source code is in the repository."),
    ("table:code", "Structure of the source code", ["Folder", "Responsibility", "Lines of Python"], [
        ["app (models, mapping, profile, anomaly, pipeline)", "Internal invoice model, PINT AE XML mapping, business profile, anomaly detection, pipeline", "{core}"],
        ["app/extraction", "Spreadsheet, Gemini, Claude and Tesseract extractors; normalisation of digits, dates and amounts", "{extraction}"],
        ["app/validation", "Official Schematron rules and the 20 UAE checks", "{validation}"],
        ["app/web", "Web application: pages, roles, upload, review, export, readiness report, audit, database tables", "{web}"],
        ["data_generator", "Synthetic invoice dataset with ground truth and planted errors", "{generator}"],
        ["evaluation", "Scripts that measure objectives O3, O4, O5 and performance", "{evaluation}"],
        ["tests", "61 automated tests", "{tests}"],
    ], [1.9, 3.6, 1.0]),

    ("h3", "5.3.1 Synthetic dataset"),
    ("p", "The dataset is not used to train a model. It is needed because accuracy can only be measured on documents whose "
          "correct values are known in advance, and real SME invoices can't be used since they hold confidential business and "
          "personal data (Section 1.6). The generator creates 12 invented seller SMEs and 40 customers, with 25 documents for "
          "each seller plus 12 duplicate uploads, which gives 312 documents. Each document is drawn with one of 8 PDF layouts "
          "in English, Arabic or both, or written as an Excel invoice, and part of the PDFs are turned into simulated scans "
          "and phone photos with OpenCV by adding blur, noise, rotation and perspective. Since ReportLab doesn't join Arabic "
          "letters on its own, Arabic text is shaped and ordered with arabic-reshaper and python-bidi first, and some of the "
          "layouts print amounts in Eastern Arabic digits."),
    ("p", "A JSON file is kept for every document with each field exactly as it is printed, together with a list of the 83 "
          "errors that were planted on purpose: wrong VAT, totals that don't add up, wrong line totals, missing or malformed "
          "buyer TRNs, due dates before the issue date, unusually large amounts and duplicates. The errors are printed on the "
          "document itself, so if the VAT amount is wrong the extractor should copy it as it is and validation will catch it. "
          "A fixed random seed is used, which means anyone can rebuild the same dataset from the repository. In the end the "
          "dataset has 180 English, 52 Arabic and 80 bilingual documents; 167 digital PDFs, 76 scans, 44 phone photos and 25 "
          "Excel files; and 295 tax invoices with 17 tax credit notes."),

    ("h3", "5.3.2 Extraction and normalisation"),
    ("p", "Excel invoices are already structured, so they are read cell by cell with openpyxl and no model is involved. A PDF "
          "or an image is sent to the Gemini API with a prompt and a JSON schema of 20 header fields and the line items, and "
          "the model has to return only that JSON with a confidence value for each field [26]. The prompt asks the model to "
          "copy values exactly as they are printed, mistakes included, and the temperature is set to 0 so the same document "
          "gives the same answer. Any field with a confidence below 0.85 goes to the reviewer. Answers are saved under the "
          "SHA-256 hash of the file, in the database as well as on disk, in order to not pay for the same call twice, and when "
          "the free tier's rate limit is reached the call is retried after a growing wait. If Gemini can't be reached, "
          "Tesseract with the Arabic and English language data is used instead and the invoice goes to review; Tesseract is "
          "also the baseline that Gemini is compared with in Chapter Six."),
    ("p", "The raw values are then normalised. Eastern Arabic digits are converted to Western digits, dates in different "
          "formats become ISO dates, amounts with thousands separators become decimals, TRNs are reduced to their digits and "
          "the city in an address is mapped to the emirate code that PINT AE requires. The result is one internal Invoice "
          "object, defined with Pydantic, and it is the same whichever extractor was used."),

    ("h3", "5.3.3 Business profile"),
    ("p", "When the dataset was being validated, a clean invoice from a small business was often rejected by the official "
          "rules for details it simply doesn't print, such as the trade licence number, the bank account for payment, the "
          "seller's street address and a due date. If the user had to type these on every invoice it would defeat the purpose "
          "of the system, so a business profile was added. The owner enters the details once and they are filled in only when "
          "the document doesn't have them; each filled value is recorded, so the reviewer will be able to see what came from "
          "the profile and what came from the document. The profile also holds a product list, where the HS code of each "
          "product or the service code of each service is saved once; when an invoice line matches a product name in English "
          "or Arabic the code is taken from this list, and the match ignores digits since Arabic text read from a PDF often "
          "comes back with its numbers in a different order."),

    ("h3", "5.3.4 Mapping to PINT AE"),
    ("p", "The Invoice object is written as UBL 2.1 XML, an Invoice for type code 380 or a CreditNote for type code 381, with "
          "the PINT AE customisation identifier urn:peppol:pint:billing-1@ae-1. Parties, the tax breakdown, totals and lines "
          "are mapped to the business terms of the specification [6] and the electronic addresses of the seller and buyer are "
          "built from their TRNs. PINT AE also needs an HS code for goods and a service code for services on every line. SME "
          "invoices almost never show these, so the code is taken from the product list in the business profile, and only when "
          "a line matches no product is a placeholder used with a warning that asks the user to add the real code. Part of a "
          "generated file is shown in {fig:xml}."),
    ("fig", F + "06_xml.png", 6.0, "Part of a PINT AE UBL invoice generated by Mutabiq", "xml"),

    ("h3", "5.3.5 Validation"),
    ("p", "The official rules come from the PINT AE 1.0.4 release as Schematron files [6]. Schematron rules for UBL are "
          "written in XSLT 2.0, which the standard Python XML library can't run, so the files were compiled to XSLT once and "
          "are run with SaxonC through the saxonche package [25]. The report that comes back is read and each failed rule "
          "becomes a validation result with its rule identifier, severity and message; the rule prefix is removed from the "
          "message so it reads as a sentence. The rule files are loaded from a folder, hence a new version of PINT AE can be "
          "adopted by replacing that folder (NFR8)."),
    ("p", "The official rules check the XML, but they can't know whether a TRN belongs to the business using the system or "
          "whether a due date before the issue date makes sense. For this Mutabiq adds 20 UAE checks, listed in {tab:checks}. "
          "A check either blocks the export (fatal) or asks the user to look (warning), and it names the field and explains "
          "the problem in plain language, for example \"Line 1: 21 × 15.38 = 322.98, but the invoice shows 307.60.\""),
    ("table:checks", "UAE-specific checks", ["Group", "Checks"], [
        ["Parties", "UAE-01 seller TRN format; UAE-02 buyer TRN present; UAE-03 buyer TRN format (15 digits, starts with 1, ends with 03); UAE-04 seller and buyer differ; UAE-05 seller matches the business profile; UAE-06 buyer TRN matches the saved customer; UAE-07 seller trade licence present"],
        ["Dates", "UAE-08 issue date not in the future; UAE-09 issue date after VAT started in 2018; UAE-10 due date not before issue date"],
        ["Amounts", "UAE-11 line total equals quantity × price; UAE-12 VAT is 5% of the taxable amount; UAE-13 total equals taxable amount plus VAT; UAE-14 standard rate is 5%; UAE-15 quantities and prices are positive; UAE-16 at least one line"],
        ["Document", "UAE-17 credit note refers to the invoice it corrects; UAE-18 goods have HS codes and services have service codes; UAE-19 IBAN format; UAE-20 currency code"],
    ], [1.1, 5.4]),

    ("h3", "5.3.6 Anomaly detection"),
    ("p", "There are 2 detectors for invoices that are valid in format but wrong in business terms. The duplicate detector is "
          "rule-based. An invoice is a duplicate when the same seller TRN and invoice number were seen before, or, in case the "
          "number was misread, when the seller, buyer, date and total all match an earlier invoice. The second detector uses "
          "Isolation Forest [20], [27], an unsupervised machine learning method that isolates records which are easy to "
          "separate from the rest, in order to find unusually large invoices. Each invoice is described by 3 numbers taken "
          "from the business's own history: how far its total is from the seller's usual total, how far its largest quantity "
          "is from the usual quantity of that item, and its number of lines. A model with 200 trees is trained on the history "
          "and scores the new invoice, and the invoice is flagged when the score is below -0.6. Isolation Forest also flags "
          "unusually small invoices, which aren't a risk for the business, so the total or a quantity also has to be clearly "
          "above normal. The detector waits until at least 15 invoices are in the history since below that there is no "
          "\"normal\" to compare with."),

    ("h3", "5.3.7 Review and the web application"),
    ("p", "An invoice is only approved automatically when it has no fatal error, no anomaly and no field below the confidence "
          "threshold, and every other invoice goes to the review queue. The invoice list in {fig:dashboard} is where the user "
          "uploads files and sees the status of each invoice. On the review screen in {fig:review} the original document sits "
          "next to the extracted fields; a field that failed a rule is outlined in red with the explanation under it and the "
          "Approve button stays disabled while a fatal error is left. When the reviewer corrects a value and saves, the "
          "invoice is validated again with the same code, and {fig:fixed} shows the same invoice after the due date was "
          "corrected. Every correction is saved with its old and new value and each upload, correction, approval and "
          "rejection is written to the audit log."),
    ("fig", F + "02_dashboard.png", 6.2, "Invoice list with upload, status filters, search and export", "dashboard"),
    ("fig", F + "03_review_errors.png", 5.4, "Review screen of an invoice with a missing customer TRN", "review"),
    ("fig", F + "05_review_after_fix.png", 5.4, "The same review screen after a correction, with no errors left", "fixed"),
    ("p", "The interface can be switched to Arabic at any time and the whole page is then mirrored from right to left, as in "
          "{fig:arabic}. The messages of the official rules stay in English since they come from the specification files. "
          "The readiness report in {fig:readiness} gives the share of invoices that are valid and approved, the errors that "
          "happen most often, any unusual activity and what to do next before the deadline. The other pages are the customer "
          "list, the business profile and the audit trail, and approved invoices can be downloaded as XML one at a time or "
          "together in a ZIP file. For presentations, an owner can also reset the demo data to the state it started in."),
    ("fig", F + "12_review_ar.png", 5.4, "Review screen in Arabic with right-to-left layout", "arabic"),
    ("fig", F + "07_readiness.png", 6.2, "Readiness report for the demo business", "readiness"),

    ("h3", "5.3.8 Security configuration"),
    ("bullets", [
        ("Passwords: ", "stored as PBKDF2-HMAC-SHA256 hashes with a random salt and 200,000 iterations, following the OWASP "
                        "password storage guidance [28]."),
        ("Sessions: ", "signed session cookie that expires after 8 hours and is marked Secure when the site is served over "
                       "HTTPS; after 5 wrong passwords the account is locked for 5 minutes."),
        ("Roles and data separation: ", "every page checks the user's role (owner, reviewer or administrator) and an "
                                         "invoice is always looked up together with the user's business, so a user from "
                                         "another business gets \"not found\" (NFR1)."),
        ("Files: ", "only PDF, JPG, PNG and XLSX files up to 10 MB are accepted and they are encrypted with Fernet [29] "
                    "before they are stored (NFR2)."),
        ("Secrets: ", "the database password, session key, file encryption key and Gemini API key are kept as environment "
                      "variables on Render; none of them is in the source code."),
        ("Export: ", "XML can only be downloaded for an approved invoice and an invoice can only be approved when no fatal rule "
                     "fails (NFR3)."),
    ]),

    ("h3", "5.3.9 Deployment"),
    ("p", "The Dockerfile builds one image on a slim Python 3.12 base with Tesseract, its Arabic language data and Poppler, "
          "and starts the application with Uvicorn. Render builds this image from the GitHub repository and runs it as a web "
          "service with an HTTPS address [30], and the application connects to the Neon PostgreSQL database over TLS [31]. "
          "When it starts in demo mode the tables are created with a demo business, its profile, 2 demo accounts (owner and "
          "reviewer) and a history of earlier invoices, so the anomaly detector and the readiness report have something to "
          "work with from the first visit. The sample invoices of the demo are read by Gemini once in the background and the "
          "answers are kept, so clicking a sample later is instant and doesn't use the API quota. The extraction evaluation "
          "was also run on this server, as Section 5.5 explains."),

    ("h2", "5.4 Integration"),
    ("p", "The way the components were put together in the deployed system is shown in {fig:arch}. When a file is uploaded "
          "the web application encrypts and stores it, writes an audit entry and hands the document to a background task, so "
          "the page returns straight away. The background task runs the pipeline; the extractor is picked from the file type, "
          "the Invoice object is built and the business profile is applied, the UBL XML is written, the official rules and the "
          "UAE checks are run, and anomaly detection compares the invoice with the business's earlier invoices from the "
          "database. The extracted fields with their confidence, the validation results, the anomalies and the XML are then "
          "saved and the invoice gets its status."),
    ("fig", F + "fig_deployed_architecture.png", 6.5, "Deployed architecture of Mutabiq", "arch"),
    ("p", "Three decisions kept the integration simple. The Invoice object is the only thing passed between stages, so an "
          "extractor can be replaced without touching validation, and this is how Gemini, Claude, Tesseract and the "
          "spreadsheet reader all sit behind the same interface. The web application, the re-check after a correction and "
          "the evaluation scripts all call the same check_invoice function, which means the results in Chapter Six measure "
          "the exact code that users run. Lastly, the system stops at a validated XML file. Sending it to an Accredited "
          "Service Provider is outside the scope (Section 1.6), so the ZIP export is where Mutabiq hands over to the ASP."),

    ("h2", "5.5 Implementation Challenges"),
    ("p", "**Running the official rules.** The Schematron files need an XSLT 2.0 processor and lxml only supports XSLT 1.0. "
          "This was solved in the first sprint by compiling the rules and running them with SaxonC, and all 30 example files "
          "published with PINT AE 1.0.4 are run in the test suite to confirm each one of them passes."),
    ("p", "**Clean invoices failing validation.** When the real rules were run on realistic documents they showed requirements "
          "that were missed when the specification was read. Clean invoices failed because they didn't print a trade licence "
          "or IBAN, which led to the business profile in Section 5.3.3. Later, while the demo was being tested, a clean Excel "
          "invoice still failed rules ibr-143-ae and ibr-144-ae, which require an address line, a city and an emirate for "
          "both parties, so address extraction and a city-to-emirate mapping were added. Since then all 229 clean documents "
          "produce valid PINT AE."),
    ("p", "**Arabic in generated documents.** ReportLab draws Arabic letters unjoined and from left to right, so the first "
          "Arabic invoices couldn't be read. Text is now shaped and reordered before it is drawn, and Eastern Arabic digits, "
          "which some layouts use on purpose, are converted in the normalisation step."),
    ("p", "**Tuning anomaly detection.** The first version of the Isolation Forest flagged small invoices as well as large "
          "ones, which gave too many false alarms. A version with one-sided features was tried and it made precision worse, "
          "so it was reverted and the gate in Section 5.3.6 was kept instead. One false positive on a credit note turned out "
          "to come from the generator, which had copied a printed error from the original invoice onto its credit note, and "
          "it was fixed there."),
    ("p", "**A bug found while testing the interface.** If an invoice with a quantity of 20 was saved from the review screen, "
          "the quantity came back as 21; the number was written internally as 2E+1 and read back without the letter. This "
          "was found while the screenshots for this chapter were taken, and after the fix a test was added so it can't come "
          "back."),
    ("p", "**Free API limits.** The development container couldn't reach the Gemini API, so the extraction evaluation was run "
          "on the deployed server and every answer was saved in the database as soon as it arrived. The first model that was "
          "tried, Gemini 3.8 Flash, only allows 20 free requests a day. Hence, the evaluation was changed to work through the "
          "free models in turn and to read the invoices in an order balanced across formats and languages, so even a partial "
          "run would still be a fair sample. Gemini 3.5 Flash-Lite completed all 275 PDF and image invoices and the live demo "
          "uses the same model."),
    ("p", "**Two kinds of line total.** The Gemini results showed that 4 of the 8 layouts print both the amount before VAT and "
          "a total including VAT on each line, and the model often returned the second one. On the demo business this made "
          "every line look \"wrong\". A rule now recognises a line total that equals the net amount plus 5% and uses the net "
          "amount, the prompt says which column is wanted, and a test checks that a real line mistake is still reported."),
    ("p", "**A warning on every invoice.** When the presentation invoices were tested, every goods invoice showed the HS code "
          "warning, and since it was shown in red under the line it looked like an error. The product list in Section 5.3.3 "
          "was added so codes are filled for known products, and warnings are now shown in amber so only errors that block "
          "approval are red."),
    ("p", "**Free hosting.** The free Render instance has no permanent disk and is stopped after a period without traffic, so "
          "files are stored encrypted in the database and the first visit after a quiet period takes longer while the service "
          "starts again [30]. The service also didn't always rebuild after a push to GitHub, so deployments were checked and "
          "started manually when needed."),

    ("h2", "5.6 Summary"),
    ("p", "Mutabiq was implemented in Python as a FastAPI web application with a seven-stage pipeline and is deployed online "
          "on Render with a Neon PostgreSQL database. The official PINT AE 1.0.4 rules run unchanged through SaxonC, with 20 "
          "UAE checks and 2 anomaly detectors on top, and extraction uses Gemini, Tesseract or a direct spreadsheet reader "
          "behind one interface. Parts of the design were simplified to suit one developer and free hosting, and the business "
          "profile was added once validation showed what clean SME invoices are missing. This implementation is tested against "
          "the requirements and objectives in Chapter Six."),
]

CH6 = [
    ("chapter", "Chapter Six: System Testing and Evaluation"),
    ("p", "This chapter explains how Mutabiq was tested and what the results show. The testing strategy and test cases come "
          "first, then the functional requirements, performance, security and usability, and lastly the results are compared "
          "with objectives O1 to O6 from Chapter One."),

    ("h2", "6.1 Testing Strategy"),
    ("p", "Testing was done at 3 levels. The first level is a suite of 61 automated tests written with pytest and run after "
          "each change: unit tests of the checks and detectors, integration tests that run the official rules on generated "
          "XML and on the whole dataset, and web tests that use the application the way a user would (login, upload, review, "
          "approval and export) on a temporary database. The second level is the evaluation on the synthetic dataset; the "
          "scripts in the evaluation folder measure extraction accuracy (O3), rule detection (O4), anomaly detection (O5) "
          "and the time of each stage. The third level is a manual check of every screen in English and Arabic, a heuristic "
          "usability review and an estimate of the time saved for O6."),
    ("p", "Validation and extraction were measured separately on purpose. The detection evaluation runs on the ground-truth "
          "values of each document, so if an error is missed it can only be blamed on validation or anomaly detection and "
          "not on a misread field, and the extraction evaluation compares the extracted fields with the same ground truth. "
          "Documents are processed in upload order, the way the system would see them, so the anomaly detector only knows the "
          "invoices uploaded before the one it is checking."),

    ("h2", "6.2 Test Cases"),
    ("p", "The automated tests are summarised by file in {tab:suites} and the main test cases are listed in {tab:cases} with "
          "their objective, input, expected result and actual result. The complete list of tests with their results is in "
          "Appendix B."),
    ("table:suites", "Automated test suites", ["Test file", "Tests", "What is tested"], [
        ["test_validation.py", "35", "All 30 official PINT AE example files pass; generated invoices and credit notes pass; wrong VAT, short TRN and missing buyer name are caught"],
        ["test_dataset.py", "2", "All 229 clean dataset documents give valid PINT AE; every error meant for the official rules is caught"],
        ["test_checks_anomaly.py", "11", "At least 15 UAE checks exist; clean invoice passes; due date, VAT and TRN errors; duplicates; unusual amounts; quantity round trip; customer TRN suggestion; VAT-inclusive line totals; item codes from the product list"],
        ["test_web.py", "13", "Login, lockout, password hashing, roles, separation between businesses, upload filtering and encryption, approval, export, correction, audit, duplicates, search, demo reset"],
        ["Total", "61", "61 passed, 0 failed"],
    ], [1.6, 0.6, 4.3]),
    ("table:cases", "Main test cases", ["ID", "Objective", "Input / conditions", "Expected result", "Actual result", "Status"], [
        ["TC-01", "Official rules run correctly", "30 official PINT AE 1.0.4 example files", "All valid", "All 30 valid", "Pass"],
        ["TC-02", "Generated XML is valid", "Clean invoice and credit note built by Mutabiq", "No failed rule", "No failed rule", "Pass"],
        ["TC-03", "Clean documents pass", "229 clean dataset documents", "All valid after profile is applied", "229 of 229 valid", "Pass"],
        ["TC-04", "VAT error is caught", "Invoice with VAT not equal to 5%", "Fatal error with expected and printed VAT", "UAE-12 and official rule fail", "Pass"],
        ["TC-05", "Plain-language TRN message", "Buyer TRN with 14 digits", "Message says 14 digits were found", "As expected", "Pass"],
        ["TC-06", "Date logic", "Due date before issue date", "Fatal error UAE-10", "UAE-10 raised", "Pass"],
        ["TC-07", "Duplicate detection", "Same invoice uploaded twice", "Second upload flagged and sent to review", "Flagged, status needs review", "Pass"],
        ["TC-08", "Unusual amount", "Invoice far larger than a varied 120-invoice history", "Unusual amount anomaly", "Flagged", "Pass"],
        ["TC-09", "Clean upload end to end", "Clean Excel invoice uploaded through the web app", "Approved and XML downloadable", "Approved; XML has the PINT AE identifier", "Pass"],
        ["TC-10", "Errors block export (NFR3)", "Invoice with a fatal error; Approve and XML requested", "Stays in review; XML refused", "Status unchanged; HTTP 409", "Pass"],
        ["TC-11", "Correction and re-check", "Due date corrected on the review screen", "Invoice becomes valid; correction in audit log", "Valid, approved, logged", "Pass"],
        ["TC-12", "Separation between businesses (NFR1)", "User of another business opens an invoice", "Not found", "HTTP 404 for page and XML", "Pass"],
        ["TC-13", "Role restriction", "Reviewer opens audit log and edits profile", "Refused", "HTTP 403 for both", "Pass"],
        ["TC-14", "File type and encryption", "Upload of an .xlsx and an .exe file", "Only .xlsx stored, encrypted", ".exe ignored; stored bytes differ from file", "Pass"],
    ], [0.55, 1.1, 1.4, 1.25, 1.3, 0.65]),

    ("h2", "6.3 Functional Testing"),
    ("p", "Each functional requirement from Table 5 was checked against the running system with the tests above and a manual "
          "walkthrough of the screens, and the result is in {tab:fr}. 11 requirements are fully met and 4 are partly met. "
          "None of the partly met ones stops the main workflow, but they are still listed as partly met since each one leaves "
          "out something that Table 5 asked for."),
    ("table:fr", "Functional requirements results", ["ID", "How it was verified", "Result"], [
        ["FR1", "Web tests TC-12, TC-13; three roles enforced on every page. Accounts are created by the system (demo seed); there is no self-registration page", "Partly met"],
        ["FR2", "Profile page with legal name, TRN, address, trade licence, IBAN, terms and a product list with HS and service codes; customer list built from approved invoices; electronic address derived from TRN", "Met"],
        ["FR3", "PDF, JPG, PNG and XLSX accepted, several files at once (TC-14). CSV is not accepted", "Partly met"],
        ["FR4", "Arabic, English and bilingual documents read by Gemini and Tesseract (Section 6.7)", "Met"],
        ["FR5", "20 header fields and line items with a confidence for each field", "Met"],
        ["FR6", "Tax invoices (380) and credit notes (381) mapped and valid (TC-01 to TC-03)", "Met"],
        ["FR7", "Official rules and 20 UAE checks (TC-04 to TC-06)", "Met"],
        ["FR8", "Duplicates, VAT errors, party mismatches (UAE-05, UAE-06) and unusual amounts (TC-07, TC-08)", "Met"],
        ["FR9", "Review queue with the document next to the fields ({fig:review})", "Met"],
        ["FR10", "XML for each approved invoice and ZIP export of all approved invoices (TC-09)", "Met"],
        ["FR11", "Corrections, approvals and uploads in the audit log with user and time (TC-11)", "Met"],
        ["FR12", "Saved customer TRNs are suggested or compared; other fields are not pre-filled from corrections", "Partly met"],
        ["FR13", "Readiness report with score, frequent errors and pending invoices ({fig:readiness})", "Met"],
        ["FR14", "Filter by status and search by invoice number, customer and date; no filter by amount", "Partly met"],
        ["FR15", "Full interface in Arabic with right-to-left layout ({fig:arabic}); official rule messages stay in English", "Met"],
    ], [0.6, 4.9, 1.0]),
    ("p", "The non-functional requirements were checked in the same way. NFR1, NFR2 and NFR3 are covered by the security "
          "tests in Section 6.5, NFR4 by the performance results in Section 6.4, NFR7 by the official example files and the "
          "valid output, and NFR8 by loading the rules from files. NFR9 is only partly met; documents are processed in the "
          "background so the interface doesn't wait, but the background tasks run inside the web process and adding more "
          "workers would need the separate queue from the original design. NFR5 depends on the extraction results and NFR6 "
          "on the usability review, which are both discussed below."),

    ("h2", "6.4 Performance Evaluation"),
    ("p", "The time of each stage was measured on all 312 documents in the cloud development container with 1 CPU and the "
          "results are in {tab:perf}. Validating one invoice with the official rules takes 6.7 ms on average and 8.6 ms for 95% "
          "of invoices, which is far below the 2 second limit of NFR4. The slowest stage without extraction is anomaly "
          "detection at about 146 ms, since the Isolation Forest is trained again on the business's history for every "
          "invoice. For the hundreds of invoices an SME issues this is fine, but if the history becomes very large the model "
          "would need to be trained once and reused. Without extraction, one process can check roughly 6 invoices a second."),
    ("table:perf", "Time per stage", ["Stage", "Documents", "Mean (ms)", "95th percentile (ms)", "Max (ms)"], [
        ["Reading an Excel invoice", "25", "{xlsx_mean}", "{xlsx_p95}", "{xlsx_max}"],
        ["Mapping to UBL XML", "312", "{map_mean}", "{map_p95}", "{map_max}"],
        ["Official PINT AE rules", "312", "{val_mean}", "{val_p95}", "{val_max}"],
        ["UAE checks", "312", "{uae_mean}", "{uae_p95}", "{uae_max}"],
        ["Anomaly detection", "312", "{an_mean}", "{an_p95}", "{an_max}"],
        ["Tesseract OCR extraction", "300", "{ocr_ms}", "-", "-"],
        ["Gemini extraction (PDF and images)", "{g_docs}", "{g_ms}", "-", "-"],
    ], [2.2, 0.9, 0.9, 1.4, 0.9]),
    ("p", "Extraction is the slowest part of the pipeline. Tesseract takes about 1 second a page and a call to Gemini takes "
          "{g_sec} seconds on average, which is within the 60 second limit of NFR4 for a one-page invoice. On the free Render "
          "instance the first request after a quiet period also includes the time to start the service again, but that comes "
          "from the free hosting and not from the system."),

    ("h2", "6.5 Security Testing"),
    ("p", "Security tests were only run against the project's own deployment and local copies, and they focus on NFR1 to "
          "NFR3 and the most relevant risks from the OWASP Top 10 [32]: broken access control, authentication failures, "
          "injection and data exposure. The tests are listed in {tab:sec}. While these tests were being prepared 2 weaknesses "
          "were found and fixed before the results were recorded; the session cookie wasn't marked Secure and there was no "
          "limit on wrong password attempts."),
    ("table:sec", "Security tests", ["Area", "Test", "Result"], [
        ["Authentication", "Every page without a session redirects to the login page", "Pass"],
        ["Authentication", "Wrong password is refused with a general message that doesn't say which part was wrong", "Pass"],
        ["Authentication", "After 5 wrong passwords even the right password is refused for 5 minutes", "Pass"],
        ["Authentication", "Stored password is a salted PBKDF2 hash, not the password", "Pass"],
        ["Authorisation", "Reviewer can't open the audit log or change the business profile (HTTP 403)", "Pass"],
        ["Authorisation", "User of another business can't open an invoice or its XML (HTTP 404)", "Pass"],
        ["Injection", "Search with an SQL injection string returns no extra rows and no error", "Pass"],
        ["Input validation", "Executable and unsupported files are ignored on upload", "Pass"],
        ["Data protection", "Stored file bytes are encrypted and differ from the uploaded file", "Pass"],
        ["Data protection", "Live site only served over HTTPS; session cookie marked Secure", "Pass"],
        ["Integrity", "An invoice with a fatal error can't be approved or exported", "Pass"],
    ], [1.3, 4.4, 0.8]),
    ("p", "These tests show the controls work as designed, but they are not a penetration test. No scanning tools were run "
          "against the live site, the dependencies weren't scanned for known vulnerabilities, and the login lockout is kept in "
          "memory, so it resets when the service restarts. These are listed as limitations in Section 8.4."),

    ("h2", "6.6 Usability Evaluation"),
    ("p", "No user study was carried out since the project was declared as not involving human participants (Ethics "
          "Compliance Declaration). Instead, usability was reviewed with Nielsen's 10 heuristics [33] by going through the "
          "upload, review, correction and approval of an invoice in both languages, and the main findings are in {tab:heur}."),
    ("table:heur", "Heuristic usability review", ["Heuristic", "How Mutabiq meets it", "Problem found"], [
        ["Visibility of system status", "Status of every invoice and of documents still processing is shown with text and colour", "-"],
        ["Match with the real world", "Fields use invoice terms (Customer TRN, VAT 5%); the original document is shown next to the fields", "Official rule messages use specification terms such as ibt-112"],
        ["User control", "Corrections can be saved and changed again before approval; invoices can be rejected", "No undo after approval"],
        ["Consistency", "Same layout and labels on every invoice; same colours for errors and warnings", "-"],
        ["Error prevention", "Approve is disabled while a fatal error remains; XML only for approved invoices", "-"],
        ["Recognition rather than recall", "Each error is shown next to the field it concerns, with the expected value", "-"],
        ["Flexibility", "Several files per upload, search, filters and a ZIP export", "No keyboard shortcuts for the review queue"],
        ["Minimalist design", "Review screen shows only the fields that matter for PINT AE; warnings are amber and only blocking errors are red", "Found and fixed: the HS code warning appeared on almost every goods invoice until the product list was added"],
        ["Help users with errors", "UAE checks explain the problem and the fix in a sentence", "Official messages are long and technical, and stay in English in Arabic mode"],
        ["Help and documentation", "The readiness report says what to do next", "No help page"],
    ], [1.6, 2.7, 2.2]),
    ("p", "From this review, a reviewer should be able to correct and approve an invoice without help when the error comes from "
          "a UAE check, which meets NFR6 for those errors. The weakest point is the official rule messages; they are accurate "
          "but written for developers, so translating the most common ones into plain English and Arabic would be the most "
          "useful improvement. Testing with real accountants is still needed in order to confirm these findings."),

    ("h2", "6.7 Results and Discussion"),
    ("p", "In this section the results are compared with each objective."),
    ("p", "**O1, PINT AE analysis.** The mandatory data elements and rules for tax invoices and credit notes were documented "
          "in Chapters Two to Four and then implemented, and all 30 official example files pass, which confirms the "
          "specification was applied correctly. The objective was achieved."),
    ("p", "**O2, dataset.** There are 312 documents in the dataset, more than the 300 required, with 8 PDF layouts plus the "
          "Excel format, 120 scanned or photographed documents and ground truth for every field. The objective was achieved."),
    ("p", "**O3, extraction accuracy.** Field-level accuracy is shown in {fig:extraction} and {tab:extr}; a field only counts "
          "as correct when the normalised value is exactly the one printed on the document. The Tesseract baseline reached "
          "29.5% on digital PDFs and 27.4% on scans and photos and only 12.0% on Arabic documents, so OCR with patterns is not "
          "sufficient for these invoices. The majority of the fields it got right are TRNs, dates and totals, which have a "
          "fixed format, while names and line items depend on the layout and are almost never right. Excel files reach 100% "
          "since they are read directly. Gemini reached {g_pdf} on digital PDFs and {g_scan} on scanned documents against "
          "targets of 90% and 80%, so the objective was {o3_verdict}. {g_note}"),
    ("fig", F + "fig_extraction.png", 6.0, "Field-level extraction accuracy by format and language", "extraction"),
    ("table:extr", "Extraction results (objective O3)", ["Measure", "Tesseract baseline", "Gemini", "Target"], [
        ["Digital PDF field accuracy", "29.5%", "{g_pdf}", "90%"],
        ["Scanned and photo field accuracy", "27.4%", "{g_scan}", "80%"],
        ["English / bilingual / Arabic (PDF and images)", "37.2% / 23.0% / 12.0%", "{g_en} / {g_bi} / {g_ar}", "-"],
        ["Documents with every field correct", "8.3%", "{g_full}", "-"],
        ["With the line-total rule: digital / scanned / every field correct", "-", "{a_pdf} / {a_scan} / {a_full}", "-"],
        ["Mean time per document", "1.0 s", "{g_sec} s", "< 60 s"],
    ], [2.6, 1.6, 1.2, 1.1]),
    ("p", "**O4, validation.** The dataset contains 62 planted errors that break a rule and {tab:det} shows that Mutabiq caught "
          "all 62, against a target of 95%, without flagging a clean invoice for a rule error. The official rules alone caught "
          "54 of them (87.1%). The 8 they missed are all due dates before the issue date, which isn't an official rule but is "
          "caught by UAE-10, and this shows why the UAE checks were needed on top of the official rules. The result should be "
          "read with care since the planted errors are of the types the checks were designed for, and real invoices will "
          "have mistakes that weren't anticipated. The objective was achieved on this dataset."),
    ("table:det", "Detection results (objectives O4 and O5)", ["Component", "Caught", "False alarms", "Precision", "Recall", "Target"], [
        ["Official PINT AE rules only", "54 of 62", "0", "1.00", "0.871", "-"],
        ["Official rules + UAE checks (O4)", "62 of 62", "0", "1.00", "1.00", "Recall 0.95"],
        ["Duplicate detector", "12 of 12", "0", "1.00", "1.00", "-"],
        ["Unusual amount detector", "6 of 9", "2", "0.75", "0.667", "-"],
        ["Anomaly detection combined (O5)", "18 of 21", "2", "0.90", "0.857", "P 0.80, R 0.85"],
        ["All components, all 83 errors", "80 of 83", "1 clean document", "0.988", "0.964", "-"],
    ], [2.2, 0.9, 1.0, 0.8, 0.7, 0.9]),
    ("p", "**O5, anomaly detection.** Combined anomaly detection reached 0.90 precision and 0.857 recall, which meets both "
          "targets, although recall is only just above 0.85. As {fig:detection} shows, all duplicates were caught, including "
          "ones uploaded as a scan of an earlier PDF, while the unusual amount detector caught 6 of 9 and gave 2 false alarms. "
          "This is the expected trade-off of an unsupervised detector; a lower threshold would catch more large invoices but "
          "flag more normal ones. A false alarm only costs the reviewer a look and a missed one could mean a wrong invoice is "
          "issued, so the threshold could reasonably be relaxed when real data is available. The objective was achieved."),
    ("fig", F + "fig_detection_by_type.png", 6.0, "Planted errors caught, by type of error", "detection"),
    ("p", "**O6, time saved.** The objective planned a timed comparison by the project team. Instead of timing one person with "
          "a stopwatch on a few invoices, the time was estimated for every PDF and image invoice in the dataset with the "
          "Keystroke-Level Model [35]. The Keystroke-Level Model is a method that allows the time a skilled user needs for a "
          "task to be predicted from the keystrokes, mouse movements, clicks and moments of thinking the task involves. For "
          "manual re-keying, each field is found on the invoice, the matching spreadsheet cell is clicked and the value is "
          "typed, counting the real characters of every field of every invoice. For Mutabiq, the invoice is uploaded, the "
          "measured Gemini processing time is added, the reviewer checks the header and each line, corrects every field Gemini "
          "actually got wrong in the extraction evaluation above (after the line-total rule) and approves. Typing is taken at "
          "0.28 seconds a keystroke, the value the model gives for an average typist, and the other operator times are the "
          "standard ones from the same paper. The result is in {tab:o6}."),
    ("table:o6", "Estimated time per invoice (objective O6)", ["Invoices", "Manual re-keying", "Mutabiq", "Reduction"], [
        ["All PDF and image invoices ({o6_n})", "{o6_man} s", "{o6_mut} s", "{o6_red}"],
        ["Digital PDF ({o6_pdf_n})", "{o6_pdf_man} s", "{o6_pdf_mut} s", "{o6_pdf_red}"],
        ["Scanned and photographed ({o6_scan_n})", "{o6_scan_man} s", "{o6_scan_mut} s", "{o6_scan_red}"],
        ["Arabic ({o6_ar_n})", "{o6_ar_man} s", "{o6_ar_mut} s", "{o6_ar_red}"],
        ["Same estimate with Tesseract instead of Gemini", "{o6t_man} s", "{o6t_mut} s", "{o6t_red}"],
    ], [2.6, 1.3, 1.3, 1.3]),
    ("p", "An invoice has on average {o6_fields} fields and {o6_chars} characters to type, which takes about {o6_man_min} "
          "minutes by hand, while with Mutabiq only {o6_fix} corrections are needed per invoice on average. The estimated "
          "reduction of {o6_red} {o6_vs_target} the 50% target, so the objective was {o6_verdict}. The last row shows why the "
          "extractor matters; with Tesseract so many fields have to be retyped that the saving drops to {o6t_red}. The "
          "estimate assumes an experienced user who makes no typing mistakes, and since manual re-keying produces errors that "
          "Mutabiq's checks would catch, the real saving is likely larger. It still has to be confirmed by timing real "
          "accountants."),

    ("h2", "6.8 Summary"),
    ("p", "All 61 automated tests pass, 11 functional requirements are fully met and 4 are partly met, and the security and "
          "performance requirements are met for a demo of this size. On the synthetic dataset every planted rule error was "
          "caught and anomaly detection met its precision and recall targets. Tesseract alone was far from the extraction "
          "targets, which supports using an LLM to read documents, and the Gemini results {o3_verb} objective O3. The primary "
          "gaps are a user study with real accountants and testing on real invoices, and both are discussed in Chapter Eight."),
]

CH7 = [
    ("chapter", "Chapter Seven: Entrepreneurship and Innovation"),
    ("p", "This chapter looks at Mutabiq as a possible product: what is new about it, the problem and the opportunity, who "
          "would use it and pay for it, and how it could become a business after the project."),

    ("h2", "7.1 Project Innovation"),
    ("p", "The individual techniques in Mutabiq aren't new; LLMs are already used to read invoices [12], [18] and ASPs already "
          "validate PINT AE. What is new is putting them in one path that starts from the documents an SME actually has and "
          "ends with a file the regulator's rules accept. There are 4 parts of the solution that are innovative for its "
          "market. Extraction is judged by whether the invoice passes the official rules and not only by how many fields were "
          "read correctly, which is the question a business actually cares about. The system works on Arabic, English and "
          "mixed invoices, which are rare in invoice extraction research. The business profile fills in the details that small "
          "businesses don't print but the standard requires, so a clean invoice can pass without being retyped. Lastly, the "
          "readiness report turns validation results into a picture of how far the business is from the deadline, which "
          "neither ASPs nor document AI services give."),

    ("h2", "7.2 Problem and Opportunity"),
    ("p", "The problem is a fixed deadline that the majority of small businesses aren't ready for. From 1 July 2027, "
          "businesses below AED 50 million in revenue must issue structured e-invoices through an ASP [2], [3], and there were "
          "about 557,000 SMEs in the UAE at the end of 2022 [8]. ASPs expect structured data while most of these businesses "
          "keep their invoices and customer records as documents, and the opportunity is in this gap; a business needs a way to "
          "get from its current invoices to clean data, and it needs it within months. Saudi Arabia's phased e-invoicing showed "
          "that a mandate like this creates demand for tools aimed at businesses without large ERP systems [10]."),

    ("h2", "7.3 Target Users and Customers"),
    ("bullets", [
        ("Small trading and service SMEs: ", "businesses below the AED 50 million threshold that invoice from Word, Excel or "
                                              "paper, especially those with Arabic or bilingual invoices. They are the "
                                              "primary users and the ones who would pay."),
        ("Accounting and bookkeeping firms: ", "firms that keep the books for many small clients and would use one account to "
                                               "prepare all of them for the mandate."),
        ("Accredited Service Providers: ", "not users but possible partners, since a client that arrives with clean, valid "
                                            "data is less costly to onboard and causes fewer rejected submissions."),
    ]),

    ("h2", "7.4 Value Proposition"),
    ("p", "For the owner, Mutabiq shows which invoices would fail under the new rules and why, before the deadline and without "
          "changing the accounting software. For the accountant it removes most of the retyping and leaves only the flagged "
          "fields to check, with the reason next to each one. For an ASP it means customers who arrive with valid PINT AE "
          "data. In each case the value comes from applying the official rules early, when the business can still fix its "
          "data, and not at submission."),

    ("h2", "7.5 Entrepreneurial Potential"),
    ("p", "Mutabiq could be offered as a web subscription service (software as a service), since it is already a web "
          "application with separate data for each business, and a revenue model is proposed in {tab:revenue}. Prices aren't "
          "set here because they should be tested with real SMEs first, but the structure follows the costs; the primary "
          "variable cost is the LLM call for each PDF or image page, while spreadsheets cost almost nothing to process."),
    ("table:revenue", "Proposed revenue model", ["Offer", "Customer", "How it earns"], [
        ["Free readiness check", "Any SME", "Upload a sample of invoices and receive the readiness report; brings in customers"],
        ["Monthly subscription by invoice volume", "SMEs", "Covers the extraction cost per page plus a margin; spreadsheet invoices make the low tiers cheap to serve"],
        ["Multi-client plan", "Accounting firms", "One account for many client businesses, priced per client"],
        ["Referral partnership", "ASPs", "Fee or revenue share for each client sent to the ASP with clean data"],
    ], [2.0, 1.3, 3.2]),

    ("h2", "7.6 Market Potential"),
    ("p", "Every VAT-registered SME that sells to other businesses falls under the second phase of the mandate, and both the "
          "issuer and the recipient of an e-invoice need an ASP [3], so the demand covers incoming supplier invoices as well "
          "as outgoing ones. Demand will be highest before July 2027, when businesses have to convert and clean their data. "
          "After the deadline the need moves towards checking invoices before they are sent and reading supplier invoices "
          "that still arrive as PDFs, and Mutabiq already has both functions. Other GCC countries are also moving towards "
          "e-invoicing, which could extend the market once the system supports their standards."),

    ("h2", "7.7 Sustainability and Scalability"),
    ("p", "The system was designed to be maintained with little effort. The official rules are loaded from files, so a new "
          "version of PINT AE means replacing those files and running the tests again. The extractor sits behind one "
          "interface, so if prices or privacy rules change a cheaper or locally hosted model can replace Gemini. In order to "
          "scale beyond a demo, processing will move from background tasks to a separate queue with several workers, which is "
          "the design in Section 4.3, and the anomaly model will be trained once per business and not for every invoice. Data "
          "is already separated by business in every query, so the same database can serve many businesses."),

    ("h2", "7.8 Future Commercialisation"),
    ("p", "Becoming an ASP is a regulated route that needs accreditation, so the realistic path is to partner with ASPs and "
          "not compete with them. The next steps would be a pilot with a few SMEs using their real invoices, under a data "
          "processing agreement and in line with the UAE personal data protection law [34], integrations with the accounting "
          "software SMEs already use, and an Arabic-first version of the official rule messages. Funding for the pilot could "
          "come from university entrepreneurship programmes, since the product can already be shown working online."),
]

CH8 = [
    ("chapter", "Chapter Eight: Conclusion and Future Work"),
    ("p", "This chapter summarises the project and evaluates each objective, then sets out the contributions, the limitations "
          "and the work that would come next."),

    ("h2", "8.1 Summary of the Project"),
    ("p", "The UAE e-invoicing mandate requires SMEs to issue structured PINT AE invoices from 1 July 2027, while most of them "
          "invoice from documents in Arabic and English. Design Science Research was followed in order to build and evaluate "
          "Mutabiq, a web system that reads invoices from PDFs, images and spreadsheets and maps them to PINT AE; the invoices "
          "are validated with the official rules and 20 UAE checks, duplicates and unusual amounts are detected, and anything "
          "uncertain goes to a reviewer before the XML is released. The system is deployed online and was evaluated on a "
          "synthetic bilingual dataset of 312 documents. Every planted rule error was caught, anomaly detection met its "
          "targets, and LLM extraction {o3_reach} the accuracy targets where OCR alone was far below them."),

    ("h2", "8.2 Achievement of Objectives"),
    ("table:objectives", "Achievement of objectives", ["Objective", "Target", "Result", "Status"], [
        ["O1 Analyse PINT AE and UAE rules", "Mandatory elements and rules for 380 and 381 documented", "Documented and implemented; 30 of 30 official examples pass", "Achieved"],
        ["O2 Synthetic dataset", "300+ bilingual invoices, 8+ layouts, scans, ground truth", "312 documents, 8 PDF layouts plus Excel, 120 scans and photos, full ground truth", "Achieved"],
        ["O3 Extraction", "90% digital, 80% scanned", "Gemini {g_pdf} digital, {g_scan} scanned (OCR baseline 29.5% and 27.4%)", "{o3_status}"],
        ["O4 Validation", "Official rules + 15 UAE checks; 95% of rule errors", "20 UAE checks; 62 of 62 (100%) rule errors caught", "Achieved"],
        ["O5 Anomaly detection", "Recall 85%, precision 80%", "Recall 85.7%, precision 90%", "Achieved"],
        ["O6 Time saved", "50% less than manual re-keying", "Estimated {o6_red} less ({o6_man} s vs {o6_mut} s per invoice)", "{o6_status}"],
    ], [1.6, 1.6, 2.4, 0.9]),

    ("h2", "8.3 Main Contributions"),
    ("bullets", [
        ("A working system: ", "Mutabiq, deployed online, which takes SME invoices in the formats they already use and turns "
                               "them into validated PINT AE files, with a human review step and an audit trail."),
        ("A reusable dataset and generator: ", "312 bilingual Arabic and English invoices and credit notes with ground "
                                                "truth and 83 labelled errors, which can be rebuilt from a fixed seed."),
        ("An evaluation under a real national standard: ", "extraction, validation and anomaly detection measured against "
                                                            "PINT AE 1.0.4, including how much the UAE checks add to the "
                                                            "official rules."),
        ("Practical findings for SMEs: ", "the details that printed SME invoices usually lack (trade licence, bank details, "
                                          "address, item codes) and how a business profile can supply them."),
    ]),

    ("h2", "8.4 Limitations"),
    ("bullets", [
        ("Synthetic data only: ", "no real SME invoices were used, so real layouts, handwriting on printed invoices and "
                                  "unexpected mistakes are not represented."),
        ("Validation measured on known error types: ", "the 100% detection result is for errors the checks were designed "
                                                        "for, measured on ground-truth values rather than extracted ones."),
        ("No user study: ", "usability was reviewed by the student with heuristics, and the time saved was estimated with "
                            "the Keystroke-Level Model rather than measured with users."),
        ("Dependence on an external model: ", "extraction quality, cost and data privacy depend on the LLM provider; only "
                                               "synthetic data was sent to it, and the free tier limits how many invoices "
                                               "can be read per day."),
        ("Scalability: ", "processing runs inside the web process on a single free instance, the anomaly model is retrained "
                          "for every invoice, and the login lockout is kept in memory."),
        ("Partly met requirements: ", "no self-registration, no CSV upload, no filter by amount, and corrections are reused "
                                      "only for customer TRNs."),
        ("Scope: ", "no connection to an ASP or the Peppol network, and the rules are fixed at PINT AE 1.0.4."),
    ]),

    ("h2", "8.5 Future Work"),
    ("bullets", [
        ("Pilot with real SMEs: ", "test with real invoices and real accountants, under a data agreement, to measure accuracy "
                                   "and time saved outside the synthetic dataset."),
        ("ASP integration: ", "send approved invoices directly to a partner ASP's API instead of exporting files."),
        ("Supplier invoices: ", "use the same pipeline for incoming invoices that still arrive as PDFs."),
        ("Better messages: ", "rewrite the most frequent official rule messages in plain English and Arabic."),
        ("Scaling: ", "a separate job queue with workers, a stored anomaly model per business and a shared store for login "
                      "attempts."),
        ("Privacy: ", "evaluate a locally hosted model so that invoices don't leave the business's environment."),
        ("More anomaly types: ", "for example a supplier's bank account changing between invoices, which is a common sign of "
                                 "invoice fraud."),
        ("Completing the partly met requirements: ", "self-registration, CSV upload, an amount filter and wider use of past "
                                                     "corrections."),
    ]),

    ("h2", "8.6 Final Conclusion"),
    ("p", "The project set out to give UAE SMEs a practical way to turn the invoices they already produce into valid PINT AE "
          "e-invoices before the 2027 deadline. Mutabiq shows this is possible with tools that are available today; an LLM "
          "reads the document, the official rules decide whether the result is compliant, a few UAE checks and anomaly "
          "detectors catch what the rules can't see, and a person approves the final invoice. The most useful lesson from the "
          "project is that running the real rules early on realistic documents exposed problems that reading the "
          "specification didn't, and this is also the primary thing an SME would gain from using a system like this before the "
          "mandate starts."),
]

NEW_REFS = [
    'S. Ramírez, "FastAPI." [Online]. Available: https://fastapi.tiangolo.com/. [Accessed: Dec. 5, 2026].',
    'Saxonica, "SaxonC." [Online]. Available: https://www.saxonica.com/saxon-c/index.xml. [Accessed: Dec. 5, 2026].',
    'Google, "Structured output," Gemini API documentation. [Online]. Available: https://ai.google.dev/gemini-api/docs/structured-output. [Accessed: Dec. 5, 2026].',
    'F. Pedregosa et al., "Scikit-learn: Machine learning in Python," J. Mach. Learn. Res., vol. 12, pp. 2825-2830, 2011.',
    'OWASP Foundation, "Password storage cheat sheet," OWASP Cheat Sheet Series. [Online]. Available: https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html. [Accessed: Dec. 5, 2026].',
    'Python Cryptographic Authority, "Fernet (symmetric encryption)," cryptography documentation. [Online]. Available: https://cryptography.io/en/latest/fernet/. [Accessed: Dec. 5, 2026].',
    'Render, "Web services," Render documentation. [Online]. Available: https://render.com/docs/web-services. [Accessed: Dec. 5, 2026].',
    'Neon, "Neon documentation." [Online]. Available: https://neon.com/docs/introduction. [Accessed: Dec. 5, 2026].',
    'OWASP Foundation, "OWASP Top 10:2021." [Online]. Available: https://owasp.org/Top10/. [Accessed: Dec. 5, 2026].',
    'J. Nielsen, "Enhancing the explanatory power of usability heuristics," in Proc. SIGCHI Conf. Human Factors in Computing Systems (CHI \'94), 1994, pp. 152-158.',
    'United Arab Emirates, "Federal Decree-Law No. (45) of 2021 on the Protection of Personal Data," 2021.',
    'S. K. Card, T. P. Moran, and A. Newell, "The keystroke-level model for user performance time with interactive systems," Commun. ACM, vol. 23, no. 7, pp. 396-410, 1980.',
]

APPENDICES = [
    ("chapter", "Appendix A: Source Code and Live Demo"),
    ("p", "**Source code:** https://github.com/manaromar04/mutabiq"),
    ("p", "**Live demo:** https://mutabiq-8y95.onrender.com (the first visit after a quiet period can take up to a minute "
          "while the free service starts)."),
    ("p", "**Demo accounts:** owner@mutabiq.demo (business owner) and reviewer@mutabiq.demo (reviewer), both with the "
          "password Mutabiq-2026. These accounts only contain synthetic data."),
    ("p", "**Main folders:** app (pipeline, extraction, validation and web application), data_generator (synthetic dataset), "
          "data/synthetic (the 312 documents with ground truth), evaluation (evaluation scripts and results), tests "
          "(automated tests), docs/report (figures and the scripts that build this report)."),
    ("p", "**Running locally:** install Python 3.12, Tesseract with Arabic data and Poppler, then run "
          "pip install -r requirements.txt and uvicorn app.web.main:app. The tests run with pytest, and the evaluations with "
          "python -m evaluation.eval_detection, python -m evaluation.eval_performance and "
          "python -m evaluation.eval_extraction --llm tesseract (or --llm gemini with a GEMINI_API_KEY)."),
    ("chapter", "Appendix B: Automated Test Results"),
    ("p", "The following list is the output of pytest for all 61 tests, generated on {test_date}."),
    ("testlist",),
    ("chapter", "Appendix C: Declaration of Generative AI Use"),
    ("p", "In line with Ajman University's policy on generative AI, the table below declares how generative AI was used in "
          "this project. The last column is completed by the student."),
    ("table:ai", "Generative AI use", ["Tool", "What it was used for", "Date", "How the student checked or changed the output"], [
        ["Claude (Anthropic)", "Exploring project ideas; finding and summarising sources for Chapters One and Two", "Sep-Oct 2026", ""],
        ["Claude (Anthropic)", "Drafting Chapters One to Four, diagrams and the midterm presentation", "Oct-Nov 2026", ""],
        ["Claude (Anthropic)", "Writing the source code, tests, dataset generator and evaluation scripts; deploying the demo", "Nov-Dec 2026", ""],
        ["Claude (Anthropic)", "Drafting Chapters Five to Eight, the abstract and the appendices, and producing the charts", "Dec 2026", ""],
        ["Claude (Anthropic)", "Rewriting the text of Chapters Five to Eight and the abstract in the student's own writing style (based on a sample of her earlier work), because earlier drafts read as machine-written; facts, numbers and citations were kept unchanged", "Dec 5, 2026", ""],
        ["ChatGPT (OpenAI)", "Exploring project ideas; searching for and summarising sources", "Sep-Oct 2026", ""],
        ["Gemini (Google)", "Extracting fields from the synthetic invoices as part of the system itself (no real data sent)", "Dec 2026", ""],
    ], [1.1, 2.6, 0.9, 1.9]),
]
