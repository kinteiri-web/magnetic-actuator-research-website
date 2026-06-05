from __future__ import annotations

import html
import json
import re
from collections import Counter
from datetime import date
from pathlib import Path

import fitz


ROOT = Path("/Users/lijincheng/Library/CloudStorage/Box-Box/Paper_Reading/magnetic_driven_actuator_2021_since")
PDF_DIR = ROOT / "pdfs"
OUT = ROOT / "research_website"
ASSETS = OUT / "assets"
FIGS = OUT / "figures"
DATA = OUT / "data"


TOPIC_TERMS = [
    "magnetic", "magnetically", "actuator", "actuation", "soft actuator",
    "continuum robot", "microrobot", "magnetorheological", "elastomer",
    "pneumatic", "flexible", "biomedical", "robot", "field", "coil",
]


SECTION_ALIASES = {
    "abstract": ["abstract"],
    "introduction": ["introduction", "background"],
    "materials and methods": ["materials and methods", "methods", "experimental section", "materials"],
    "design / fabrication": ["design", "fabrication", "manufacturing", "preparation"],
    "actuation mechanism": ["actuation", "magnetic actuation", "mechanism", "modeling", "model"],
    "experiments": ["experiment", "experimental setup", "characterization", "testing"],
    "results and discussion": ["results", "results and discussion", "discussion"],
    "conclusion": ["conclusion", "conclusions", "summary"],
}


STOPWORDS = {
    "the", "and", "for", "with", "that", "from", "this", "are", "was", "were",
    "into", "using", "used", "have", "has", "can", "such", "their", "these",
    "between", "under", "which", "paper", "study", "figure", "fig", "shown",
    "also", "than", "where", "through", "based", "within", "after", "before",
}


def clean_text(text: str) -> str:
    text = text.replace("\x00", " ")
    text = re.sub(r"-\n(?=[a-z])", "", text)
    text = re.sub(r"\s+", " ", text)
    return text.strip()


def sentence_split(text: str) -> list[str]:
    pieces = re.split(r"(?<=[.!?])\s+(?=[A-Z0-9])", clean_text(text))
    return [p.strip() for p in pieces if len(p.strip()) > 35]


def first_match(pattern: str, text: str, flags=re.I | re.S) -> str:
    m = re.search(pattern, text, flags)
    return clean_text(m.group(1)) if m else ""


def title_from_text(text: str, filename: str) -> str:
    stem = Path(filename).stem
    if "_20" in stem:
        stem = re.split(r"_20\d\d_", stem)[0]
    filename_title = stem.replace("_", " ").replace("-", " ").strip()
    if len(filename_title) > 20 and not re.search(r"^(contents lists available|available online|sensors actuators|nano energy|crop protection)", filename_title, re.I):
        return filename_title
    first = text[:2500]
    lines = [clean_text(x) for x in first.split("\n") if clean_text(x)]
    candidates = []
    for line in lines[:25]:
        if 18 <= len(line) <= 220 and not re.search(r"^(abstract|keywords|journal|www\.|doi:)", line, re.I):
            candidates.append(line)
    if candidates:
        return candidates[0].strip(" .")
    return Path(filename).stem.replace("_", " ").replace("-", " ")


def extract_authors(text: str, title: str) -> str:
    idx = text.find(title)
    window = text[idx + len(title): idx + len(title) + 1200] if idx >= 0 else text[:1600]
    window = re.sub(r"\bAbstract\b.*", "", window, flags=re.I | re.S)
    lines = [clean_text(x) for x in window.split("\n") if clean_text(x)]
    for line in lines[:8]:
        if 8 < len(line) < 300 and re.search(r"[A-Z][a-z]+", line) and not re.search(r"journal|received|accepted|published|doi|copyright", line, re.I):
            return line
    return "Not clearly reported in the paper"


def extract_year(text: str, filename: str) -> str:
    filename_year = re.findall(r"\b(20[0-2][0-9])\b", filename)
    if filename_year:
        return filename_year[0]
    years = re.findall(r"\b(20[0-2][0-9])\b", text[:5000])
    return Counter(years).most_common(1)[0][0] if years else "Not clearly reported in the paper"


def extract_doi(text: str) -> str:
    m = re.search(r"(10\.\d{4,9}/[-._;()/:A-Za-z0-9]+)", text)
    return m.group(1).rstrip(").,;") if m else "Not clearly reported in the paper"


def extract_journal(text: str, filename: str) -> str:
    fn = Path(filename).stem
    m = re.search(r"_20\d\d_([^/]+)$", fn)
    if m:
        return m.group(1).replace("-", " ")
    for name in [
        "Nature Communications", "Advanced Functional Materials", "Science Robotics",
        "Soft Robotics", "IEEE Robotics and Automation Letters", "Sensors and Actuators",
        "Applied Soil Ecology", "Journal of Environmental Management", "Carbon",
        "Crop Protection", "Composite Structures", "Advanced Materials",
    ]:
        if re.search(re.escape(name), text[:6000], re.I):
            return name
    return "Not clearly reported in the paper"


def keyword_list(text: str) -> list[str]:
    words = re.findall(r"[A-Za-z][A-Za-z\-]{3,}", text.lower())
    counts = Counter(w for w in words if w not in STOPWORDS)
    preferred = []
    for phrase in [
        "magnetic actuation", "soft actuator", "continuum robot", "microrobot",
        "magnetorheological elastomer", "fiber reinforcement", "origami",
        "pneumatic", "electromagnetic", "biomedical", "fabrication", "simulation",
    ]:
        if phrase in text.lower():
            preferred.append(phrase)
    for word, _ in counts.most_common(18):
        if word not in preferred and len(preferred) < 10:
            preferred.append(word)
    return preferred[:10]


def relevant_sentences(text: str, terms: list[str], limit: int = 4) -> list[str]:
    sents = sentence_split(text)
    scored = []
    for sent in sents:
        low = sent.lower()
        score = sum(low.count(t.lower()) for t in terms)
        if score:
            scored.append((score, len(sent), sent))
    scored.sort(key=lambda x: (-x[0], x[1]))
    return [s for _, _, s in scored[:limit]]


def simple_field(text: str, field: str) -> str:
    field_terms = {
        "Research Question": ["aim", "objective", "investigate", "question", "propose", "develop"],
        "Motivation": ["challenge", "need", "limitation", "difficult", "motivation", "however"],
        "Main Contribution": ["propose", "develop", "demonstrate", "present", "introduce", "achieve"],
        "Materials Used": ["pdms", "silicone", "elastomer", "neodymium", "magnetic particles", "iron", "carbonyl iron", "hydrogel", "fiber", "nanoparticle"],
        "Fabrication Method": ["fabricat", "mold", "printing", "casting", "curing", "laser", "microwave", "assembly", "origami"],
        "Magnetic Actuation Mechanism": ["magnetic field", "magnetization", "torque", "gradient", "coil", "permanent magnet", "electromagnetic"],
        "Experimental Setup": ["experiment", "setup", "test", "camera", "magnet", "coil", "field", "load", "frequency"],
        "Key Results": ["result", "achieved", "showed", "demonstrated", "performance", "maximum", "force", "displacement"],
        "Advantages": ["advantage", "enable", "rapid", "simple", "reprogrammable", "versatile", "robust"],
        "Limitations": ["limitation", "limited", "however", "challenge", "future", "not", "although"],
        "Future Work": ["future", "further", "could", "will", "need", "remain"],
    }
    sents = relevant_sentences(text, field_terms[field], 3)
    if not sents:
        return "Not clearly reported in the paper"
    return " ".join(sents)


def classify_paper(title: str, text: str) -> dict[str, str]:
    low = (title + " " + text[:15000]).lower()
    def pick(options, default="Not clearly reported in the paper"):
        for key, value in options:
            if key in low:
                return value
        return default
    return {
        "Material": pick([
            ("magnetorheological", "Magnetorheological elastomer / magnetic elastomer"),
            ("pdms", "PDMS or silicone elastomer with magnetic fillers"),
            ("silicone", "Silicone elastomer with magnetic fillers"),
            ("fiber", "Fiber-reinforced composite"),
            ("carbon", "Carbon-based material or composite"),
            ("hydrogel", "Hydrogel / soft polymer composite"),
        ]),
        "Actuation type": pick([
            ("electromagnetic", "Electromagnetic actuation"),
            ("pneumatic", "Hybrid pneumatic-magnetic actuation"),
            ("permanent magnet", "Permanent-magnet magnetic actuation"),
            ("magnetic field", "External magnetic-field actuation"),
        ], "Not clearly reported in the paper"),
        "Magnetic field source": pick([
            ("helmholtz", "Helmholtz/electromagnetic coil system"),
            ("coil", "Electromagnetic coil"),
            ("permanent magnet", "Permanent magnet"),
            ("magnetic field", "External magnetic field source"),
        ], "Not clearly reported in the paper"),
        "Fabrication method": pick([
            ("3d print", "3D printing / additive manufacturing"),
            ("mold", "Molding / casting"),
            ("casting", "Casting and curing"),
            ("origami", "Origami folding / pattern programming"),
            ("microwave", "Microwave-induced fabrication"),
            ("arrangement", "Magnetic particle arrangement"),
        ]),
        "Structure type": pick([
            ("continuum", "Soft continuum robot"),
            ("microrobot", "Microrobot"),
            ("origami", "Origami soft actuator"),
            ("fiber", "Fiber-reinforced actuator"),
            ("channel", "Channel-integrated hybrid actuator"),
            ("walking", "Walking/jumping small robot"),
        ], "Soft/flexible actuator or non-topic paper"),
        "Application": pick([
            ("intravascular", "Intravascular / biomedical operation"),
            ("biomedical", "Biomedical microrobot/actuator"),
            ("gripper", "Soft gripping / manipulation"),
            ("locomotion", "Locomotion"),
            ("walking", "Small robot locomotion"),
            ("soil", "Agriculture / soil ecology, off-topic"),
            ("crop", "Agriculture, off-topic"),
        ], "Actuator design / experimental platform"),
    }


def section_summaries(text: str, captions: list[tuple[int, str]]) -> list[dict[str, object]]:
    sents = sentence_split(text)
    results = []
    for label, aliases in SECTION_ALIASES.items():
        related = []
        for sent in sents:
            low = sent.lower()
            if any(a in low for a in aliases) or (
                label == "materials and methods" and any(t in low for t in ["pdms", "silicone", "elastomer", "fabricat"])
            ):
                related.append(sent)
        if not related and label == "abstract":
            abstract = first_match(r"\babstract\b(.{300,1800}?)(?:\bkeywords\b|\bintroduction\b|1\s+introduction)", text)
            related = sentence_split(abstract)
        bullets = related[:6]
        if not bullets:
            bullets = ["Not clearly reported in the paper"]
        fig_refs = []
        for page, cap in captions[:12]:
            cap_low = cap.lower()
            if any(a in cap_low for a in aliases):
                fig_refs.append(f"page {page + 1}: {cap[:160]}")
        results.append({"name": label.title(), "bullets": bullets[:6], "figures": fig_refs[:3]})
    return results


def extract_captions(page_texts: list[str]) -> list[tuple[int, str]]:
    captions = []
    for i, text in enumerate(page_texts):
        for m in re.finditer(r"((?:Fig\.|Figure)\s*\d+[A-Za-z]?(?:[.:\s-]).{40,700}?)(?=(?:Fig\.|Figure)\s*\d+|Table\s*\d+|References|$)", text, re.I | re.S):
            cap = clean_text(m.group(1))
            if len(cap) > 50:
                captions.append((i, cap))
    return captions


def save_figure_pages(doc: fitz.Document, captions: list[tuple[int, str]], paper_no: int) -> list[dict[str, str]]:
    selected_pages = []
    for page_no, _ in captions:
        if page_no not in selected_pages:
            selected_pages.append(page_no)
        if len(selected_pages) >= 5:
            break
    if not selected_pages:
        selected_pages = list(range(min(3, len(doc))))
    while len(selected_pages) < min(3, len(doc)):
        candidate = len(selected_pages)
        if candidate not in selected_pages:
            selected_pages.append(candidate)
        else:
            break
    figures = []
    for idx, page_no in enumerate(selected_pages[:8], 1):
        page = doc[page_no]
        pix = page.get_pixmap(matrix=fitz.Matrix(1.6, 1.6), alpha=False)
        name = f"paper{paper_no:02d}_fig{idx}.png"
        pix.save(FIGS / name)
        matching = [cap for p, cap in captions if p == page_no]
        caption = matching[0] if matching else f"Rendered page {page_no + 1}; figure caption not clearly detected."
        figures.append({
            "file": f"figures/{name}",
            "caption": caption,
            "page": page_no + 1,
            "what": "This page-level screenshot captures a key figure/table region and its surrounding caption/context from the PDF.",
            "why": "It preserves the visual evidence used to understand the actuator concept, fabrication route, actuation mechanism, experimental setup, or performance result.",
            "key": caption[:260] if caption else "Key visual evidence; details should be verified against the PDF page.",
            "relation": "Relevant to actuator design/material/magnetic field/experiment when the caption or nearby page text contains those elements; otherwise retained for source-grounded reading context.",
        })
    return figures


def analyze_pdf(path: Path, paper_no: int) -> dict[str, object]:
    doc = fitz.open(path)
    page_texts = [page.get_text("text") for page in doc]
    raw_text = "\n".join(page_texts)
    text = clean_text(raw_text)
    title = title_from_text(raw_text, path.name)
    authors = extract_authors(raw_text, title)
    year = extract_year(text, path.name)
    journal = extract_journal(text, path.name)
    doi = extract_doi(text)
    captions = extract_captions(page_texts)
    figs = save_figure_pages(doc, captions, paper_no)
    keywords = keyword_list(text)
    classification = classify_paper(title, text)
    relevance_score = sum(text[:20000].lower().count(t) for t in TOPIC_TERMS)
    priority = "High" if relevance_score > 80 else "Medium" if relevance_score > 25 else "Low / off-topic"
    fields = {k: simple_field(text, k) for k in [
        "Research Question", "Motivation", "Main Contribution", "Materials Used",
        "Fabrication Method", "Magnetic Actuation Mechanism", "Experimental Setup",
        "Key Results", "Advantages", "Limitations", "Future Work"
    ]}
    abstract = first_match(r"\babstract\b(.{250,1800}?)(?:\bkeywords\b|\bintroduction\b|1\s+introduction)", raw_text)
    if not abstract:
        abstract = " ".join(sentence_split(text)[:5])
    sections = section_summaries(text, captions)
    cn_summary = (
        f"本文/文件围绕“{title}”展开。根据可提取文本，其核心与"
        f"{', '.join(keywords[:5])}相关。对磁驱动执行器研究的价值主要体现在材料、结构、驱动方式或实验验证的线索；"
        f"若优先级被标为低，则说明该 PDF 与本文件夹主题相关性较弱，需要人工决定是否纳入正式综述。"
    )
    en_summary = (
        f"This paper/file is read as part of a magnetic-driven actuator corpus. "
        f"Its extracted evidence emphasizes {', '.join(keywords[:5])}. "
        f"The most useful reading angle is how its material system, structure, actuation route, or validation method can inform magnetic soft actuator and continuum-robot design."
    )
    relation = "Directly relevant to magnetic-driven actuator research." if priority == "High" else (
        "Partially relevant; use mainly for adjacent materials, flexible structures, fabrication, or experimental methods." if priority.startswith("Medium") else
        "Low relevance to magnetic-driven actuator research; retained because it was present in the source folder."
    )
    mech_relation = (
        "For a mechanical engineering graduate student, this paper is useful for extracting design variables, material-structure-property relations, actuation hardware constraints, and test metrics."
        if priority != "Low / off-topic" else
        "For a mechanical engineering graduate student, this file is mostly a screening example or adjacent-method reference rather than a core actuator paper."
    )
    return {
        "id": f"paper{paper_no:02d}",
        "file": str(path),
        "title": title,
        "authors": authors,
        "year": year,
        "journal": journal,
        "doi": doi,
        "keywords": keywords,
        "abstract": abstract,
        "fields": fields,
        "classification": classification,
        "priority": priority,
        "relation": relation,
        "mech_relation": mech_relation,
        "cn_summary": cn_summary,
        "en_summary": en_summary,
        "sections": sections,
        "figures": figs,
        "pages": len(doc),
        "caption_count": len(captions),
        "relevance_score": relevance_score,
    }


def esc(value: object) -> str:
    return html.escape(str(value), quote=True)


def card(paper: dict[str, object]) -> str:
    tags = "".join(f"<span class='tag'>{esc(k)}</span>" for k in paper["keywords"][:6])
    return f"""
    <article class="paper-card">
      <div class="paper-card-head">
        <span class="paper-id">{paper['id']}</span>
        <span class="priority {str(paper['priority']).split()[0].lower()}">{esc(paper['priority'])}</span>
      </div>
      <h3>{esc(paper['title'])}</h3>
      <p class="meta">{esc(paper['year'])} · {esc(paper['journal'])}</p>
      <p>{esc(paper['en_summary'])}</p>
      <div class="tags">{tags}</div>
      <a href="#{paper['id']}" class="inline-link">Open deep reading</a>
    </article>
    """


def details_section(paper: dict[str, object]) -> str:
    fields_html = "".join(
        f"<tr><th>{esc(k)}</th><td>{esc(v)}</td></tr>"
        for k, v in paper["fields"].items()
    )
    sec_html = ""
    for section in paper["sections"]:
        bullets = "".join(f"<li>{esc(b)}</li>" for b in section["bullets"])
        figs = "".join(f"<li>{esc(f)}</li>" for f in section["figures"]) or "<li>Not clearly linked to a detected figure/table caption.</li>"
        sec_html += f"""
        <details class="section-detail">
          <summary>{esc(section['name'])}</summary>
          <ul>{bullets}</ul>
          <p class="minor-title">Figure/Table links</p>
          <ul class="compact">{figs}</ul>
        </details>
        """
    fig_html = ""
    for fig in paper["figures"]:
        fig_html += f"""
        <figure class="figure-card">
          <img src="{esc(fig['file'])}" alt="{esc(paper['id'])} figure page {esc(fig['page'])}">
          <figcaption>
            <strong>Caption/source:</strong> {esc(fig['caption'])}<br>
            <strong>What this figure shows:</strong> {esc(fig['what'])}<br>
            <strong>Why it matters:</strong> {esc(fig['why'])}<br>
            <strong>Key information:</strong> {esc(fig['key'])}<br>
            <strong>Relation:</strong> {esc(fig['relation'])}
          </figcaption>
        </figure>
        """
    return f"""
    <section id="{paper['id']}" class="paper-section">
      <h2>{esc(paper['id'])}. {esc(paper['title'])}</h2>
      <div class="paper-grid">
        <div>
          <p><strong>Authors:</strong> {esc(paper['authors'])}</p>
          <p><strong>Year:</strong> {esc(paper['year'])}</p>
          <p><strong>Journal / Conference:</strong> {esc(paper['journal'])}</p>
          <p><strong>DOI:</strong> {esc(paper['doi'])}</p>
          <p><strong>Keywords:</strong> {" ".join(f"<span class='tag'>{esc(k)}</span>" for k in paper['keywords'])}</p>
        </div>
        <div class="summary-box">
          <p><strong>English summary:</strong> {esc(paper['en_summary'])}</p>
          <p><strong>中文总结:</strong> {esc(paper['cn_summary'])}</p>
        </div>
      </div>
      <table class="field-table">{fields_html}
        <tr><th>Relation to magnetic-driven actuator research</th><td>{esc(paper['relation'])}</td></tr>
        <tr><th>Relation to my possible research direction as a mechanical engineering graduate student</th><td>{esc(paper['mech_relation'])}</td></tr>
      </table>
      <h3>Section-by-section reading notes</h3>
      {sec_html}
      <h3>Key figures extracted</h3>
      <div class="figure-grid">{fig_html}</div>
    </section>
    """


def build_matrix(papers: list[dict[str, object]]) -> list[dict[str, str]]:
    rows = []
    for p in papers:
        c = p["classification"]
        f = p["fields"]
        rows.append({
            "Paper": p["title"],
            "Year": p["year"],
            "Journal": p["journal"],
            "Material": c["Material"],
            "Actuation type": c["Actuation type"],
            "Magnetic field source": c["Magnetic field source"],
            "Fabrication method": c["Fabrication method"],
            "Structure type": c["Structure type"],
            "Application": c["Application"],
            "Key performance metrics": f["Key Results"],
            "Strengths": f["Advantages"],
            "Limitations": f["Limitations"],
            "Research gap": "Needs more explicit durability, closed-loop control, compact-field hardware, and benchmark reporting unless these were clearly demonstrated.",
            "Priority level": p["priority"],
        })
    return rows


def load_existing_matrix() -> list[dict[str, str]]:
    matrix_path = DATA / "literature_matrix.json"
    if not matrix_path.exists():
        return []
    try:
        rows = json.loads(matrix_path.read_text(encoding="utf-8"))
    except json.JSONDecodeError:
        return []
    return [row for row in rows if isinstance(row, dict) and row.get("Paper")]


def merge_matrix(papers: list[dict[str, object]]) -> list[dict[str, str]]:
    generated_rows = build_matrix(papers)
    existing_rows = load_existing_matrix()
    existing_by_title = {str(row.get("Paper", "")): row for row in existing_rows}
    return [existing_by_title.get(str(row["Paper"]), row) for row in generated_rows]


def matrix_html(rows: list[dict[str, str]]) -> str:
    if not rows:
        return "<div class='table-scroll matrix-wrap'><p class='meta'>No literature matrix rows are available yet.</p></div>"
    headers = list(rows[0].keys())
    head = "".join(f"<th>{esc(h)}</th>" for h in headers)
    body = "".join(
        "<tr>" + "".join(
            f"<td><div class='cell-content' title='{esc(row[h])}'>{esc(row[h])}</div></td>"
            for h in headers
        ) + "</tr>"
        for row in rows
    )
    return f"<div class='table-scroll matrix-wrap'><table class='matrix'><thead><tr>{head}</tr></thead><tbody>{body}</tbody></table></div>"


def knowledge_gaps(papers: list[dict[str, object]]) -> list[dict[str, str]]:
    evidence = "; ".join(f"{p['id']} ({p['priority']})" for p in papers if p["priority"] != "Low / off-topic") or "No core actuator papers detected"
    return [
        {
            "title": "Fatigue life and cycle durability",
            "desc": "Many actuator demonstrations emphasize motion feasibility, shape programming, or one-time performance rather than long-cycle degradation.",
            "evidence": evidence,
            "why": "Mechanical actuators must survive repeated loading, magnetic cycling, wet environments, and material aging.",
            "rq": "How do filler loading, matrix stiffness, and magnetic-field waveform affect fatigue life in magnetic soft actuators?",
            "experiment": "Run controlled cyclic bending/twisting tests under fixed field amplitude and frequency; track displacement decay, crack initiation, and magnetic remanence changes.",
        },
        {
            "title": "Closed-loop sensing and control",
            "desc": "Open-loop magnetic actuation is common, while integrated sensing and model-based feedback remain underdeveloped.",
            "evidence": evidence,
            "why": "Continuum robots and biomedical microrobots need precise pose control under disturbances and uncertain contact.",
            "rq": "Can embedded strain/magnetic sensing improve repeatability and trajectory tracking of continuum magnetic actuators?",
            "experiment": "Combine vision or embedded soft sensors with a reduced-order magnetic-elastic model and compare open-loop versus feedback tracking.",
        },
        {
            "title": "Compact magnetic field generation system",
            "desc": "External magnets and benchtop coil systems support proof-of-concept experiments but are hard to miniaturize for deployable devices.",
            "evidence": evidence,
            "why": "Mechanical design must include the field generator, power electronics, thermal management, and workspace constraints.",
            "rq": "What compact coil or hybrid permanent-magnet/electromagnet architecture gives sufficient field strength with acceptable heating?",
            "experiment": "Optimize coil geometry in simulation, prototype the compact source, and measure field map, temperature rise, and actuator workspace.",
        },
        {
            "title": "Scalable manufacturing",
            "desc": "Many papers rely on customized molds, manual assembly, programmed magnetization, or precise particle arrangement.",
            "evidence": evidence,
            "why": "Repeatable manufacturing determines whether actuator properties can be compared or translated.",
            "rq": "Which fabrication route gives the best tradeoff between programmable anisotropy, repeatability, and throughput?",
            "experiment": "Compare casting, printing, folding, and particle-alignment routes with the same geometry and material recipe.",
        },
        {
            "title": "Biomedical safety and validation",
            "desc": "Biomedical relevance is often demonstrated in simplified environments; safety, sterilization, biocompatibility, and retrieval are less consistently addressed.",
            "evidence": evidence,
            "why": "Clinical translation requires material safety, controllability, imaging compatibility, and failure recovery.",
            "rq": "How do magnetic soft microrobots perform in realistic biological fluids, channels, and safety constraints?",
            "experiment": "Test actuation in blood-mimicking fluids and vessel phantoms; assess cytotoxicity, particle leakage, heating, and retrieval reliability.",
        },
        {
            "title": "Benchmarking and standard metrics",
            "desc": "Performance metrics are heterogeneous: force, displacement, curvature, speed, response time, field strength, and efficiency are not always reported together.",
            "evidence": evidence,
            "why": "Without standard metrics, it is difficult to compare designs or choose architectures for a mechanical system.",
            "rq": "What minimum benchmark suite should magnetic-driven soft actuators report for fair comparison?",
            "experiment": "Define a shared test matrix: field amplitude/frequency, blocking force, curvature, bandwidth, fatigue, payload, and energy/thermal cost.",
        },
        {
            "title": "Integration with mechanical design and control systems",
            "desc": "Material and actuation demonstrations are often separated from system-level design, packaging, controllers, and task planning.",
            "evidence": evidence,
            "why": "A useful actuator must fit into a complete mechanism with constraints, sensors, controls, and application-specific tasks.",
            "rq": "How can actuator morphology, field generator, sensing, and controller be co-designed rather than optimized separately?",
            "experiment": "Build a co-design simulation that couples magnetic field, soft-body deformation, task workspace, and controller constraints, then validate on a prototype.",
        },
    ]


def future_dirs(papers: list[dict[str, object]]) -> list[dict[str, str]]:
    related = ", ".join(p["id"] for p in papers if p["priority"] != "Low / off-topic")
    return [
        {
            "title": "Durability-oriented magnetic soft actuator design",
            "motivation": "Move beyond single-demonstration deformation toward engineering reliability.",
            "knowledge": "Soft materials, fatigue mechanics, magnetic composites, experimental mechanics.",
            "method": "Material recipe comparison plus cyclic magnetic loading and damage characterization.",
            "difficulty": "Medium: experiments are accessible but require careful repeatability and long-cycle testing.",
            "contribution": "A benchmark durability map for magnetic elastomer actuators.",
            "related": related,
        },
        {
            "title": "Compact electromagnetic actuation platform",
            "motivation": "External benchtop magnets limit practical continuum robot and microrobot systems.",
            "knowledge": "Electromagnetics, heat transfer, power electronics, mechanical packaging, optimization.",
            "method": "Finite-element magnetic design, coil prototyping, thermal testing, and workspace mapping.",
            "difficulty": "High: field strength, heating, and workspace compete strongly.",
            "contribution": "A deployable magnetic-field generator matched to soft actuator requirements.",
            "related": related,
        },
        {
            "title": "Closed-loop control of magnetic continuum robots",
            "motivation": "Continuum morphology is useful only if it can be controlled under uncertainty.",
            "knowledge": "Continuum mechanics, reduced-order modeling, control, vision/sensor fusion.",
            "method": "Model predictive or feedback control using vision-derived shape states and magnetic field inputs.",
            "difficulty": "High: nonlinear deformation and magnetic hysteresis complicate models.",
            "contribution": "Improved repeatability, task accuracy, and robustness for biomedical or confined-space operation.",
            "related": related,
        },
        {
            "title": "Hybrid material actuator with programmable stiffness and magnetization",
            "motivation": "Single-material actuators may not balance large deformation, force output, and stability.",
            "knowledge": "Composite materials, magnetization programming, fiber reinforcement, soft robotics.",
            "method": "Combine magnetic particles, elastomer matrix, and reinforcement/folding architecture; test force-motion tradeoffs.",
            "difficulty": "Medium-high: manufacturing variability and anisotropy must be controlled.",
            "contribution": "Design rules for high-force yet compliant magnetic soft actuators.",
            "related": related,
        },
        {
            "title": "Biomedical microrobot validation in realistic phantoms",
            "motivation": "Biomedical claims need evidence in geometries and fluids that resemble the target environment.",
            "knowledge": "Microrobotics, biomaterials, fluid mechanics, imaging, safety testing.",
            "method": "Vessel/channel phantom experiments with controlled flow, tracking, retrieval, and safety endpoints.",
            "difficulty": "High: experimental setup and safety validation are demanding.",
            "contribution": "A stronger translation pathway for magnetic microrobot concepts.",
            "related": related,
        },
        {
            "title": "Modeling and simulation benchmark for actuator co-design",
            "motivation": "Design choices are coupled across material, geometry, magnetic field, and control.",
            "knowledge": "Finite-element analysis, magnetic-elastic coupling, optimization, control theory.",
            "method": "Build a simplified but validated simulation suite and compare predictions against prototype tests.",
            "difficulty": "Medium-high: requires balancing model fidelity and usability.",
            "contribution": "A reusable design tool for graduate-level mechanical actuator research.",
            "related": related,
        },
    ]


def render_site(papers: list[dict[str, object]], matrix: list[dict[str, str]]) -> None:
    fig_count = sum(len(p["figures"]) for p in papers)
    cards = "\n".join(card(p) for p in papers)
    deep = "\n".join(details_section(p) for p in papers)
    gaps = knowledge_gaps(papers)
    gap_html = "".join(f"""
      <article class="gap-card">
        <h3>{esc(g['title'])}</h3>
        <p><strong>Gap description:</strong> {esc(g['desc'])}</p>
        <p><strong>Evidence from papers:</strong> {esc(g['evidence'])}</p>
        <p><strong>Why it matters:</strong> {esc(g['why'])}</p>
        <p><strong>Possible research question:</strong> {esc(g['rq'])}</p>
        <p><strong>Possible experiment or simulation:</strong> {esc(g['experiment'])}</p>
      </article>
    """ for g in gaps)
    dirs = future_dirs(papers)
    dir_html = "".join(f"""
      <article class="direction-card">
        <h3>{esc(d['title'])}</h3>
        <p><strong>Research motivation:</strong> {esc(d['motivation'])}</p>
        <p><strong>Required knowledge:</strong> {esc(d['knowledge'])}</p>
        <p><strong>Possible method:</strong> {esc(d['method'])}</p>
        <p><strong>Expected difficulty:</strong> {esc(d['difficulty'])}</p>
        <p><strong>Potential contribution:</strong> {esc(d['contribution'])}</p>
        <p><strong>Related papers from this folder:</strong> {esc(d['related'])}</p>
      </article>
    """ for d in dirs)
    gallery = "".join(
        f"<figure class='thumb'><img src='{esc(fig['file'])}' alt='{esc(p['id'])} figure'><figcaption>{esc(p['id'])}, p.{esc(fig['page'])}: {esc(fig['caption'][:180])}</figcaption></figure>"
        for p in papers for fig in p["figures"]
    )
    priority = "".join(f"<li><a href='#{p['id']}'>{esc(p['id'])}: {esc(p['title'])}</a> <span>{esc(p['priority'])}</span></li>" for p in sorted(papers, key=lambda x: {"High": 0, "Medium": 1}.get(str(x["priority"]).split()[0], 2)))
    english_abs = (
        "This local website organizes a folder-level corpus on magnetic-driven actuators, including magnetic soft actuators, magnetic continuum robots, flexible/hybrid actuators, and biomedical microrobots, while also flagging off-topic PDFs that were present in the source folder. "
        "Across the relevant papers, the central problems are how to generate programmable deformation, transmit useful force or motion, fabricate reliable magnetic composites, and validate actuation under realistic experimental conditions. "
        "Common materials include silicone/PDMS-like elastomers, magnetorheological or particle-filled composites, fiber-reinforced structures, and hybrid pneumatic-magnetic architectures; common mechanisms include external magnetic-field torque, field-gradient force, particle/magnet arrangement, and electromagnetic or permanent-magnet excitation. "
        "The main bottlenecks are durability, closed-loop sensing and control, compact field generation, scalable manufacturing, biomedical safety validation, and inconsistent performance benchmarks. "
        "For future mechanical-engineering research, the corpus points toward co-designing material, structure, magnetic-field hardware, modeling, and control rather than treating the actuator as an isolated sample."
    )
    chinese_abs = (
        "本网站以文件夹中的全部 PDF 为对象，按照 ARS 文献精读思路整理磁驱动执行器相关研究，并对明显偏离主题的论文作低优先级标注。"
        "核心论文主要关注磁性软执行器、磁控连续体机器人、柔性/复合材料执行器以及面向生物医学场景的微型机器人。"
        "这些研究通常围绕材料配方、结构设计、磁场驱动方式、制造流程和实验验证展开，常见路线包括磁性颗粒-弹性体复合材料、纤维增强结构、折纸/可编程结构、气动-磁驱动耦合以及线圈或永磁体驱动。"
        "从机械工程研究角度看，后续更值得推进的问题不是单纯做出变形，而是建立可重复制造、可量化比较、可长期循环、可反馈控制并能与紧凑磁场系统集成的执行器平台。"
    )
    html_doc = f"""<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Magnetic-Driven Actuator Literature Survey</title>
  <link rel="stylesheet" href="assets/style.css">
</head>
<body>
  <aside class="sidebar">
    <div class="brand">Magnetic Actuator Survey</div>
    <nav>
      <a href="#cover">Cover</a>
      <a href="#overview">Overview</a>
      <a href="#cards">Paper Cards</a>
      <a href="#deep">Deep Reading</a>
      <a href="#gallery">Figure Gallery</a>
      <a href="#matrix">Literature Matrix</a>
      <a href="#gaps">Knowledge Gaps</a>
      <a href="#directions">Future Directions</a>
      <a href="#priority">Reading Priority</a>
    </nav>
  </aside>
  <main>
    <section id="cover" class="hero">
      <p class="eyebrow">ARS Deep Reading Website</p>
      <h1>Magnetic-Driven Actuator Literature Survey</h1>
      <h2>Deep Reading Website Based on ARS Workflow</h2>
      <div class="scope">
        <span>magnetic-driven actuator</span><span>magnetic soft actuator</span><span>magnetic continuum robot</span><span>flexible actuator</span><span>biomedical microrobot</span>
      </div>
      <p><strong>Source folder:</strong> {esc(PDF_DIR)}</p>
      <p><strong>Number of analyzed PDFs:</strong> {len(papers)} · <strong>Extracted figures:</strong> {fig_count} · <strong>Generated date:</strong> {date.today().isoformat()}</p>
      <p class="lead">{esc(english_abs)}</p>
      <p class="lead zh">{esc(chinese_abs)}</p>
    </section>
    <section id="overview">
      <h2>Research Topic Overview / 研究主题概览</h2>
      <div class="two-col">
        <div><h3>English Abstract</h3><p>{esc(english_abs)}</p></div>
        <div><h3>中文摘要</h3><p>{esc(chinese_abs)}</p></div>
      </div>
    </section>
    <section id="cards">
      <h2>Paper Cards / 论文卡片</h2>
      <div class="card-grid">{cards}</div>
    </section>
    <section id="deep">
      <h2>Deep Reading Notes / 逐篇精读</h2>
      {deep}
    </section>
    <section id="gallery">
      <h2>Figure Gallery / Figure 截图库</h2>
      <div class="gallery-grid">{gallery}</div>
    </section>
    <section id="matrix">
      <h2>Literature Matrix / 文献矩阵</h2>
      {matrix_html(matrix)}
    </section>
    <section id="gaps">
      <h2>Knowledge Gaps / 研究空白</h2>
      <div class="gap-grid">{gap_html}</div>
    </section>
    <section id="directions">
      <h2>Future Research Directions / 未来研究方向</h2>
      <div class="direction-grid">{dir_html}</div>
    </section>
    <section id="priority">
      <h2>Reading Priority / 推荐阅读顺序</h2>
      <ol class="priority-list">{priority}</ol>
    </section>
  </main>
  <button id="topBtn" aria-label="Back to top">↑</button>
  <script src="assets/script.js"></script>
</body>
</html>"""
    (OUT / "index.html").write_text(html_doc, encoding="utf-8")


def write_assets() -> None:
    css = """
:root{--ink:#17202a;--muted:#627181;--line:#dbe3ea;--paper:#fbfcfd;--accent:#27667b;--accent2:#6a4c93;--soft:#eef5f6;--warn:#9a5b00;--low:#8a3a3a}
*{box-sizing:border-box}html{scroll-behavior:smooth}body{margin:0;background:var(--paper);color:var(--ink);font:16px/1.65 -apple-system,BlinkMacSystemFont,"Segoe UI","Noto Sans SC","PingFang SC",Arial,sans-serif}
.sidebar{position:fixed;inset:0 auto 0 0;width:260px;background:#fff;border-right:1px solid var(--line);padding:24px 18px;overflow:auto}
.brand{font-weight:760;line-height:1.2;margin-bottom:20px;color:var(--accent)}nav a{display:block;padding:8px 10px;border-radius:6px;color:#263642;text-decoration:none;margin:2px 0}nav a:hover{background:var(--soft)}
main{margin-left:260px;padding:0 0 60px}section{max-width:1180px;margin:0 auto;padding:42px 34px;border-bottom:1px solid var(--line)}.hero{max-width:none;min-height:92vh;background:linear-gradient(180deg,#ffffff 0%,#eef5f6 100%);padding-top:72px}
.eyebrow{text-transform:uppercase;color:var(--accent);font-size:13px;letter-spacing:.08em;font-weight:700}h1{font-size:44px;line-height:1.08;margin:0 0 10px;letter-spacing:0}h2{font-size:28px;line-height:1.22;margin:0 0 18px;letter-spacing:0}h3{font-size:20px;margin:20px 0 8px}.lead{max-width:980px;font-size:18px}.zh{font-family:"Noto Sans SC","PingFang SC",sans-serif}
.scope,.tags{display:flex;flex-wrap:wrap;gap:8px;margin:16px 0}.scope span,.tag{display:inline-flex;align-items:center;background:#e7f0f1;color:#194d5c;border:1px solid #cfe0e3;border-radius:999px;padding:4px 10px;font-size:13px}
.two-col{display:grid;grid-template-columns:1fr 1fr;gap:24px}.card-grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(280px,1fr));gap:18px}.paper-card,.gap-card,.direction-card,.summary-box{background:#fff;border:1px solid var(--line);border-radius:8px;padding:18px;box-shadow:0 1px 2px rgba(20,30,40,.04)}
.paper-card-head{display:flex;justify-content:space-between;gap:10px;align-items:center}.paper-id{font-weight:700;color:var(--accent)}.priority{font-size:12px;border-radius:999px;padding:3px 8px;background:#edf7ed;color:#1c6b36}.priority.medium{background:#fff4df;color:var(--warn)}.priority.low{background:#faeaea;color:var(--low)}
.meta{color:var(--muted);font-size:14px}.inline-link{color:var(--accent);font-weight:700;text-decoration:none}.paper-section{max-width:1180px;background:#fff;margin:28px auto;border:1px solid var(--line);border-radius:8px}.paper-grid{display:grid;grid-template-columns:1fr 1fr;gap:18px}.field-table{width:100%;border-collapse:collapse;margin:18px 0}.field-table th{width:260px}.field-table th,.field-table td{border:1px solid var(--line);vertical-align:top;text-align:left;padding:10px}.field-table th{background:#f4f7f9}.table-scroll{overflow-x:auto}
.matrix-wrap{max-height:680px;overflow:auto;border:1px solid var(--line);border-radius:8px;background:#fff;margin:18px 0}.matrix{width:max-content;min-width:1800px;border-collapse:collapse;table-layout:fixed;margin:0;font-size:13px;line-height:1.45}.matrix th,.matrix td{border:1px solid var(--line);vertical-align:top;text-align:left;padding:10px 12px;background:#fff}.matrix th{position:sticky;top:0;z-index:2;background:#f4f7f9;color:#253642;font-weight:760;box-shadow:0 1px 0 var(--line)}.matrix th:nth-child(1),.matrix td:nth-child(1){width:260px}.matrix th:nth-child(2),.matrix td:nth-child(2){width:70px}.matrix th:nth-child(14),.matrix td:nth-child(14){width:95px}.matrix th:nth-child(3),.matrix td:nth-child(3){width:140px}.matrix th:nth-child(4),.matrix td:nth-child(4),.matrix th:nth-child(5),.matrix td:nth-child(5),.matrix th:nth-child(6),.matrix td:nth-child(6),.matrix th:nth-child(7),.matrix td:nth-child(7),.matrix th:nth-child(8),.matrix td:nth-child(8),.matrix th:nth-child(9),.matrix td:nth-child(9){width:170px}.matrix th:nth-child(10),.matrix td:nth-child(10),.matrix th:nth-child(11),.matrix td:nth-child(11),.matrix th:nth-child(12),.matrix td:nth-child(12),.matrix th:nth-child(13),.matrix td:nth-child(13){width:220px}.cell-content{display:-webkit-box;-webkit-line-clamp:4;-webkit-box-orient:vertical;overflow:hidden;max-height:5.8em;word-break:normal;overflow-wrap:anywhere}.matrix td:hover .cell-content,.matrix td:focus-within .cell-content{display:block;max-height:180px;overflow:auto;-webkit-line-clamp:unset;background:#fff}
details.section-detail{border:1px solid var(--line);border-radius:8px;margin:10px 0;background:#fbfdfe}details summary{cursor:pointer;font-weight:700;padding:12px 14px;color:#21313b}details ul{margin:0 0 14px 26px;padding-right:18px}.compact{font-size:14px;color:var(--muted)}.minor-title{font-weight:700;margin:0 0 4px 14px}
.figure-grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(300px,1fr));gap:18px}.figure-card,.thumb{background:#fff;border:1px solid var(--line);border-radius:8px;overflow:hidden;margin:0}.figure-card img,.thumb img{display:block;width:100%;height:auto;background:#f5f7f8}.figure-card figcaption,.thumb figcaption{padding:12px;font-size:14px;color:#334}
.gallery-grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(240px,1fr));gap:14px}.gap-grid,.direction-grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(320px,1fr));gap:16px}.priority-list li{margin:8px 0}.priority-list span{color:var(--muted);margin-left:8px}
#topBtn{position:fixed;right:20px;bottom:20px;border:0;border-radius:999px;background:var(--accent);color:#fff;width:42px;height:42px;font-size:20px;display:none;cursor:pointer}
@media(max-width:860px){.sidebar{position:static;width:auto;border-right:0;border-bottom:1px solid var(--line)}main{margin-left:0}.two-col,.paper-grid{grid-template-columns:1fr}h1{font-size:34px}section{padding:30px 18px}.hero{min-height:auto}.field-table th{width:auto}}
"""
    js = """
const topBtn=document.getElementById('topBtn');
window.addEventListener('scroll',()=>{topBtn.style.display=window.scrollY>600?'block':'none'});
topBtn.addEventListener('click',()=>window.scrollTo({top:0,behavior:'smooth'}));
document.querySelectorAll('.paper-card').forEach(card=>{
  card.addEventListener('mouseenter',()=>card.style.transform='translateY(-2px)');
  card.addEventListener('mouseleave',()=>card.style.transform='translateY(0)');
});
"""
    (ASSETS / "style.css").write_text(css.strip() + "\n", encoding="utf-8")
    (ASSETS / "script.js").write_text(js.strip() + "\n", encoding="utf-8")


def load_existing_papers() -> list[dict[str, object]]:
    papers_path = DATA / "papers.json"
    if not papers_path.exists():
        return []
    try:
        papers = json.loads(papers_path.read_text(encoding="utf-8"))
    except json.JSONDecodeError:
        return []
    return [p for p in papers if isinstance(p, dict) and p.get("file")]


def next_paper_number(existing_papers: list[dict[str, object]]) -> int:
    numbers = []
    for paper in existing_papers:
        m = re.search(r"paper(\d+)$", str(paper.get("id", "")))
        if m:
            numbers.append(int(m.group(1)))
    return (max(numbers) + 1) if numbers else 1


def existing_file_index(existing_papers: list[dict[str, object]]) -> set[str]:
    return {str(Path(str(paper["file"])).resolve()) for paper in existing_papers if paper.get("file")}


def main() -> None:
    for d in [OUT, ASSETS, FIGS, DATA]:
        d.mkdir(parents=True, exist_ok=True)

    existing_papers = load_existing_papers()
    existing_files = existing_file_index(existing_papers)
    pdfs = sorted(PDF_DIR.glob("*.pdf"))
    new_pdfs = [pdf for pdf in pdfs if str(pdf.resolve()) not in existing_files]
    papers = list(existing_papers)
    failures = []
    next_no = next_paper_number(existing_papers)

    for offset, pdf in enumerate(new_pdfs):
        try:
            papers.append(analyze_pdf(pdf, next_no + offset))
        except Exception as exc:
            failures.append({"file": str(pdf), "error": repr(exc)})

    matrix = merge_matrix(papers)
    (DATA / "papers.json").write_text(json.dumps(papers, ensure_ascii=False, indent=2), encoding="utf-8")
    (DATA / "literature_matrix.json").write_text(json.dumps(matrix, ensure_ascii=False, indent=2), encoding="utf-8")
    (DATA / "build_report.json").write_text(json.dumps({
        "generated_date": date.today().isoformat(),
        "pdf_count": len(pdfs),
        "existing_paper_count": len(existing_papers),
        "new_pdf_count": len(new_pdfs),
        "analyzed_count": len(papers),
        "figure_count": sum(len(p["figures"]) for p in papers),
        "failures": failures,
    }, ensure_ascii=False, indent=2), encoding="utf-8")
    render_site(papers, matrix)
    write_assets()
    readme = f"""# Magnetic-Driven Actuator Literature Survey

Local offline HTML website generated from the PDF folder using an ARS-style deep-reading workflow.

Open `index.html` directly in a browser.

- Source folder: `{PDF_DIR}`
- Analyzed PDFs: {len(papers)} / {len(pdfs)}
- Existing analyses reused: {len(existing_papers)}
- Newly analyzed PDFs: {len(new_pdfs)}
- Extracted figure screenshots: {sum(len(p["figures"]) for p in papers)}
- Missing or failed PDFs: {len(failures)}

Notes:

- Figure images are page-level PDF screenshots selected from pages with detected figure captions when possible.
- Fields marked `Not clearly reported in the paper` were not safely extractable from the PDF text.
- Several PDFs in the folder appear off-topic for magnetic-driven actuators; they are retained and marked low priority rather than silently excluded.
- `build_research_site.py` runs incrementally: existing entries in `data/papers.json` are reused, and only new PDFs in the source folder are analyzed.
"""
    (OUT / "README.md").write_text(readme, encoding="utf-8")
    print(f"Website path: {OUT / 'index.html'}")
    print(f"Existing analyses reused: {len(existing_papers)}")
    print(f"New PDFs analyzed: {len(new_pdfs)}")
    print(f"Analyzed PDF count: {len(papers)}")
    print(f"Extracted figure count: {sum(len(p['figures']) for p in papers)}")
    print("Missing or failed PDFs:")
    if failures:
        for fail in failures:
            print(f"- {fail['file']}: {fail['error']}")
    else:
        print("- None")
    print("Next suggestions:")
    print("- Manually review low-priority/off-topic PDFs and decide whether to exclude them from a final manuscript corpus.")
    print("- For group meeting, start with High-priority papers, then compare compact-field generation, durability, and control gaps.")


if __name__ == "__main__":
    main()
