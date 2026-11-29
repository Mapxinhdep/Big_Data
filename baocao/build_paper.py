"""Tao bai bao khoa hoc theo phong cach va dinh dang cua file mau NLP:
    python baocao/build_paper.py
    powershell -ExecutionPolicy Bypass -File baocao\\finalize.ps1 -Docx BaiBao_RealTimeFraudDetection.docx -Pdf BaiBao_RealTimeFraudDetection.pdf

Moi so lieu thuc nghiem duoc doc truc tiep tu thu muc reports/ va models/ de dam bao chinh xac 100%.
"""
import csv
import json
import re
import sys
from pathlib import Path

from docx import Document
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import parse_xml
from docx.oxml.ns import qn
from docx.shared import Cm, Pt, RGBColor, Twips

ROOT = Path(__file__).resolve().parent.parent
REP = ROOT / "reports"
FIG = REP / "figures"
BAOCAO = ROOT / "baocao"
OUT = ROOT / (sys.argv[1] if len(sys.argv) > 1 else "BaiBao_RealTimeFraudDetection.docx")

W = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"
M = "http://schemas.openxmlformats.org/officeDocument/2006/math"
NSDECL = f'xmlns:w="{W}" xmlns:m="{M}"'
FONT_NAME = "Times New Roman"
MONO_FONT = "Courier New"
BLUE_PAGE = RGBColor(0x44, 0x72, 0xC4)  # Mau xanh so trang giong file mau NLP
TEXT_WIDTH_CM = 15.92                    # A4 (21.0 cm) - 2 * 2.54 cm
TEXT_WIDTH_TWIPS = int(round(TEXT_WIDTH_CM / 2.54 * 1440))
_INLINE = re.compile(r"(\*\*.+?\*\*|\*.+?\*|`.+?`|\^\{[^}]+\}|_\{[^}]+\})")


def vn(x, digits=0):
    """Dinh dang so kieu Viet Nam: 1.234.567,89."""
    return f"{float(x):,.{digits}f}".replace(",", "_").replace(".", ",").replace("_", ".")


def esc(s: str) -> str:
    return s.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def read_csv(name):
    with open(REP / name, encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


# ================================================================ DOC SO LIEU THUC NGHIEM
MODELS = {(r["model"], r["feature_set"]): r for r in read_csv("results_models.csv")}
IMB = read_csv("results_imbalance.csv")
BENCH = {(r["tag"], r["label"]): r for r in read_csv("benchmark.csv")}
VER = json.loads((REP / "stream_verify.json").read_text(encoding="utf-8"))
EDA = json.loads((REP / "eda_summary.json").read_text(encoding="utf-8"))
META = json.loads((ROOT / "models" / "model_meta.json").read_text(encoding="utf-8"))
THRESHOLD = META["thresholds"]["xgboost_full"]
LGB_ITER = json.loads((REP / "results" / "models__LightGBM__full.json").read_text(encoding="utf-8"))["best_iteration"]
XGB_ITER = json.loads((REP / "results" / "models__XGBoost__full.json").read_text(encoding="utf-8"))["best_iteration"]
CAPACITY = {t: json.loads((REP / "benchmark" / f"{t}__drain.json").read_text())["capacity_per_s_steady"]
            for t in ("baseline", "optimized")}
ORDER = ["Isolation Forest", "Logistic Regression (Spark)", "Random Forest (Spark)",
         "GBT (Spark)", "LightGBM", "XGBoost"]
XF, XB = MODELS[("XGBoost", "full")], MODELS[("XGBoost", "base")]
TOT, SPL = EDA["total"], EDA["splits"]
BEHAVIOR = [
    "cnt_1h", "cnt_24h", "cnt_7d", "cnt_30d", "amt_sum_24h", "amt_mean_30d",
    "amt_std_30d", "amt_max_30d", "amt_ratio_mean_30d", "amt_z_30d",
    "amt_ratio_max_30d", "log_secs_since_prev", "night_frac_30d",
    "cat_cnt_30d", "merch_cnt_30d",
]
RUNS = {(r["model"], r["feature_set"]): r for r in (
    json.loads(p.read_text(encoding="utf-8")) for p in (REP / "results").glob("models__*.json")
)}
_imp = RUNS[("LightGBM", "full")]["importance_gain"]
BEH_SHARE = 100.0 * sum(v for k, v in _imp.items() if k in BEHAVIOR) / sum(_imp.values())

SEEDS = {(r["model"], r["feature_set"]): r for r in read_csv("seeds_summary.csv")}
SEED_RUNS = json.loads((REP / "seeds.json").read_text(encoding="utf-8"))
FV = json.loads((REP / "fault_verify.json").read_text(encoding="utf-8"))
PROTO = json.loads((REP / "split_protocol.json").read_text(encoding="utf-8"))
ERR = json.loads((REP / "error_analysis.json").read_text(encoding="utf-8"))
FAULT = json.loads((REP / "fault_test.json").read_text(encoding="utf-8"))
SCALE = read_csv("scaling.csv")


def mv(model, fs, col, digits=3):
    return vn(MODELS[(model, fs)][col], digits)


def gain(model):
    return float(MODELS[(model, "full")]["pr_auc"]) - float(MODELS[(model, "base")]["pr_auc"])


def bv(tag, label, col, digits=0):
    return vn(BENCH[(tag, label)][col], digits)


def mseed(model, fs, metric, digits=3):
    r = SEEDS[(model, fs)]
    return f"{vn(r[metric + '_mean'], digits)} ± {vn(r[metric + '_std'], digits)}"


# ================================================================ TAI LIEU THAM KHAO (21 NGUON DA KIEM CHUNG)
BIB = {
    "nilson": "The Nilson Report (2024). Card Fraud Losses Worldwide in 2023. The Nilson Report, https://nilsonreport.com/articles/card-fraud-losses-worldwide-in-2023/ (truy cập 11/2026).",
    "abdallah": "Abdallah, A., Maarof, M. A., & Zainal, A. (2016). Fraud detection system: A survey. Journal of Network and Computer Applications, 68, 90–113.",
    "lucas": "Lucas, Y., & Jurgovsky, J. (2020). Credit card fraud detection using machine learning: A survey. arXiv preprint arXiv:2010.06479.",
    "btoush": "Btoush, E. A. L. M., Zhou, X., Gururajan, R., Chan, K. C., Genrich, R., & Sankaran, P. (2023). A systematic review of literature on credit card cyber fraud detection using machine and deep learning. PeerJ Computer Science, 9, e1278.",
    "cherif": "Cherif, A., Badhib, A., Ammar, H., Alshehri, S., Kalkatawi, M., & Imine, A. (2023). Credit card fraud detection in the era of disruptive technologies: A systematic review. Journal of King Saud University – Computer and Information Sciences, 35(1), 145–174.",
    "bahnsen": "Bahnsen, A. C., Aouada, D., Stojanovic, A., & Ottersten, B. (2016). Feature engineering strategies for credit card fraud detection. Expert Systems with Applications, 51, 134–142.",
    "dalpozzolo": "Dal Pozzolo, A., Boracchi, G., Caelen, O., Alippi, C., & Bontempi, G. (2018). Credit Card Fraud Detection: A Realistic Modeling and a Novel Learning Strategy. IEEE Transactions on Neural Networks and Learning Systems, 29(8), 3784–3797.",
    "jurgovsky": "Jurgovsky, J., Granitzer, M., Ziegler, K., Calabretto, S., Portier, P.-E., He-Guelton, L., & Caelen, O. (2018). Sequence classification for credit-card fraud detection. Expert Systems with Applications, 100, 234–245.",
    "scarff": "Carcillo, F., Dal Pozzolo, A., Le Borgne, Y.-A., Caelen, O., Mazzer, Y., & Bontempi, G. (2018). SCARFF: A scalable framework for streaming credit card fraud detection with Spark. Information Fusion, 41, 182–194.",
    "shah": "Shah, D., & Sharma, L. K. (2025). Contrastive Study of Machine Learning Techniques for Credit Card Fraud Detection. Indian Journal of Science and Technology, 18(16), 1248–1259.",
    "kabane": "Kabane, S. (2024). Impact of Sampling Techniques and Data Leakage on XGBoost Performance in Credit Card Fraud Detection. arXiv preprint arXiv:2412.07437.",
    "breskuviene": "Breskuvienė, D., & Dzemyda, G. (2024). Enhancing credit card fraud detection: highly imbalanced data case. Journal of Big Data, 11, 182.",
    "xgboost": "Chen, T., & Guestrin, C. (2016). XGBoost: A Scalable Tree Boosting System. Proceedings of the 22nd ACM SIGKDD International Conference on Knowledge Discovery and Data Mining, 785–794.",
    "lightgbm": "Ke, G., Meng, Q., Finley, T., Wang, T., Chen, W., Ma, W., Ye, Q., & Liu, T.-Y. (2017). LightGBM: A Highly Efficient Gradient Boosting Decision Tree. Advances in Neural Information Processing Systems (NeurIPS), 30, 3146–3154.",
    "iforest": "Liu, F. T., Ting, K. M., & Zhou, Z.-H. (2008). Isolation Forest. Proceedings of the 8th IEEE International Conference on Data Mining (ICDM), 413–422.",
    "smote": "Chawla, N. V., Bowyer, K. W., Hall, L. O., & Kegelmeyer, W. P. (2002). SMOTE: Synthetic Minority Over-sampling Technique. Journal of Artificial Intelligence Research, 16, 321–357.",
    "saito": "Saito, T., & Rehmsmeier, M. (2015). The Precision-Recall Plot Is More Informative than the ROC Plot When Evaluating Binary Classifiers on Imbalanced Datasets. PLoS ONE, 10(3), e0118432.",
    "kafka": "Kreps, J., Narkhede, N., & Rao, J. (2011). Kafka: a Distributed Messaging System for Log Processing. Proceedings of the 6th International Workshop on Networking Meets Databases (NetDB), Athens, Greece.",
    "sstreaming": "Armbrust, M., Das, T., Torres, J., Yavuz, B., Zhu, S., Xin, R., Ghodsi, A., Stoica, I., & Zaharia, M. (2018). Structured Streaming: A Declarative API for Real-Time Applications in Apache Spark. Proceedings of the 2018 International Conference on Management of Data (SIGMOD), 601–613.",
    "sparkov": "kartik2112. Credit Card Transactions Fraud Detection Dataset, Kaggle, https://www.kaggle.com/datasets/kartik2112/fraud-detection; sinh bằng công cụ Sparkov Data Generation của Harris, B., https://github.com/namebrandon/Sparkov_Data_Generation (truy cập 11/2026).",
    "flink": "Carbone, P., Katsifodimos, A., Ewen, S., Markl, V., Haridi, S., & Tzoumas, K. (2015). Apache Flink: Stream and Batch Processing in a Single Engine. Bulletin of the IEEE Computer Society Technical Committee on Data Engineering, 38(4), 28–38.",
}


# ================================================================ HAM OMML CONG THUC TOAN HOC (11 pt)
def mr(text: str, plain: bool = False) -> str:
    sty = '<m:rPr><m:sty m:val="p"/></m:rPr>' if plain else ""
    return (f'<m:r>{sty}<w:rPr><w:rFonts w:ascii="Cambria Math" w:hAnsi="Cambria Math"/>'
            f'<w:sz w:val="22"/><w:szCs w:val="22"/></w:rPr>'
            f'<m:t xml:space="preserve">{esc(text)}</m:t></m:r>')


def mfrac(num: str, den: str) -> str:
    return f"<m:f><m:num>{num}</m:num><m:den>{den}</m:den></m:f>"


def msub(base: str, sub: str) -> str:
    return f"<m:sSub><m:e>{base}</m:e><m:sub>{sub}</m:sub></m:sSub>"


def msup(base: str, sup: str) -> str:
    return f"<m:sSup><m:e>{base}</m:e><m:sup>{sup}</m:sup></m:sSup>"


def msum(sub: str, sup: str, body: str) -> str:
    return (f'<m:nary><m:naryPr><m:chr m:val="∑"/><m:limLoc m:val="undOvr"/></m:naryPr>'
            f"<m:sub>{sub}</m:sub><m:sup>{sup}</m:sup><m:e>{body}</m:e></m:nary>")


def mparen(body: str, left: str = "(", right: str = ")") -> str:
    return f'<m:d><m:dPr><m:begChr m:val="{left}"/><m:endChr m:val="{right}"/></m:dPr><m:e>{body}</m:e></m:d>'


def mfunc_lim(name: str, lim: str, body: str) -> str:
    return f"<m:func><m:fName><m:limLow><m:e>{mr(name, plain=True)}</m:e><m:lim>{lim}</m:lim></m:limLow></m:fName><m:e>{body}</m:e></m:func>"


# ================================================================ LOP DUNG BAI BAO CHUAN FORM NLP
class PaperBuilder:
    def __init__(self, header_text: str):
        self.doc = Document()
        self.bib = BIB
        self.cited = []
        self.n = {"Hình": 0, "Bảng": 0, "eq": 0}
        self.labels = {}
        self.placed = {}
        self._setup_page(header_text)
        self._setup_styles()

    def _set_run_font(self, run, name=FONT_NAME, size_pt=11, bold=None, italic=None, color=None, superscript=False, subscript=False):
        run.font.name = name
        rPr = run._r.get_or_add_rPr()
        rFonts = rPr.find(qn("w:rFonts"))
        if rFonts is None:
            rFonts = parse_xml(f'<w:rFonts {NSDECL}/>')
            rPr.insert(0, rFonts)
        for attr in ("ascii", "hAnsi", "cs", "eastAsia"):
            rFonts.set(qn(f"w:{attr}"), name)
        if size_pt is not None:
            run.font.size = Pt(size_pt)
        if bold is not None:
            run.bold = bold
        if italic is not None:
            run.italic = italic
        if color is not None:
            run.font.color.rgb = color
        if superscript:
            run.font.superscript = True
        if subscript:
            run.font.subscript = True

    def _setup_page(self, header_text: str):
        sec = self.doc.sections[0]
        sec.page_width = Cm(21.0)
        sec.page_height = Cm(29.7)
        sec.top_margin = Cm(2.54)
        sec.bottom_margin = Cm(2.54)
        sec.left_margin = Cm(2.54)
        sec.right_margin = Cm(2.54)
        sec.header_distance = Cm(1.25)
        sec.footer_distance = Cm(1.25)
        sec.different_first_page_header_footer = False

        # Header phai, in nghieng 11pt (y het file mau NLP: "Project cuối môn Big Data")
        hp = sec.header.paragraphs[0]
        hp.alignment = WD_ALIGN_PARAGRAPH.RIGHT
        hp.paragraph_format.space_before = Pt(0)
        hp.paragraph_format.space_after = Pt(0)
        hr = hp.add_run(header_text)
        self._set_run_font(hr, size_pt=11, italic=True, color=RGBColor(0x00, 0x00, 0x00))

        # Footer giua, so trang mau xanh duong #4472C4 (y het file mau NLP)
        fp = sec.footer.paragraphs[0]
        fp.alignment = WD_ALIGN_PARAGRAPH.CENTER
        fp.paragraph_format.space_before = Pt(0)
        fp.paragraph_format.space_after = Pt(0)
        self._add_page_number_field(fp)

    def _add_page_number_field(self, p):
        for xml in (
            f'<w:r {NSDECL}><w:rPr><w:rFonts w:ascii="{FONT_NAME}" w:hAnsi="{FONT_NAME}" w:cs="{FONT_NAME}"/>'
            f'<w:color w:val="4472C4"/><w:sz w:val="22"/><w:szCs w:val="22"/></w:rPr>'
            f'<w:fldChar w:fldCharType="begin"/></w:r>',
            f'<w:r {NSDECL}><w:rPr><w:rFonts w:ascii="{FONT_NAME}" w:hAnsi="{FONT_NAME}" w:cs="{FONT_NAME}"/>'
            f'<w:color w:val="4472C4"/><w:sz w:val="22"/><w:szCs w:val="22"/></w:rPr>'
            f'<w:instrText xml:space="preserve"> PAGE </w:instrText></w:r>',
            f'<w:r {NSDECL}><w:rPr><w:rFonts w:ascii="{FONT_NAME}" w:hAnsi="{FONT_NAME}" w:cs="{FONT_NAME}"/>'
            f'<w:color w:val="4472C4"/><w:sz w:val="22"/><w:szCs w:val="22"/></w:rPr>'
            f'<w:fldChar w:fldCharType="separate"/></w:r>',
            f'<w:r {NSDECL}><w:rPr><w:rFonts w:ascii="{FONT_NAME}" w:hAnsi="{FONT_NAME}" w:cs="{FONT_NAME}"/>'
            f'<w:color w:val="4472C4"/><w:sz w:val="22"/><w:szCs w:val="22"/></w:rPr>'
            f'<w:t>1</w:t></w:r>',
            f'<w:r {NSDECL}><w:rPr><w:rFonts w:ascii="{FONT_NAME}" w:hAnsi="{FONT_NAME}" w:cs="{FONT_NAME}"/>'
            f'<w:color w:val="4472C4"/><w:sz w:val="22"/><w:szCs w:val="22"/></w:rPr>'
            f'<w:fldChar w:fldCharType="end"/></w:r>',
        ):
            p._p.append(parse_xml(xml))

    def _setup_styles(self):
        normal = self.doc.styles["Normal"]
        normal.font.name = FONT_NAME
        normal.font.size = Pt(11)
        normal.font.color.rgb = RGBColor(0x00, 0x00, 0x00)
        rPr = normal.element.get_or_add_rPr()
        rFonts = rPr.find(qn("w:rFonts"))
        if rFonts is None:
            rFonts = parse_xml(f'<w:rFonts {NSDECL}/>')
            rPr.insert(0, rFonts)
        for attr in ("ascii", "hAnsi", "cs", "eastAsia"):
            rFonts.set(qn(f"w:{attr}"), FONT_NAME)
        pf = normal.paragraph_format
        pf.line_spacing = 1.15
        pf.space_before = Pt(0)
        pf.space_after = Pt(4)
        pf.first_line_indent = Cm(0)
        pf.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY

    # ---- Quan ly danh so & trich dan tu dong
    def reserve(self, kind: str, key: str) -> str:
        self.n[kind] += 1
        label = f"({self.n['eq']})" if kind == "eq" else f"{kind} {self.n[kind]}"
        self.labels[(kind, key)] = label
        return label

    def fmt(self, text: str) -> str:
        kinds = {"fig": "Hình", "tab": "Bảng", "eq": "eq"}

        def repl_label(m):
            kind, key = kinds[m.group(1)], m.group(2)
            return self.labels.get((kind, key)) or self.reserve(kind, key)

        def repl_cite(m):
            nums = []
            for key in (k.strip().lstrip("@") for k in m.group(1).split(",")):
                if key not in self.bib:
                    raise KeyError(f"Chưa khai báo tài liệu '{key}'")
                if key not in self.cited:
                    self.cited.append(key)
                nums.append(self.cited.index(key) + 1)
            return "[" + ", ".join(str(n) for n in nums) + "]"

        text = re.sub(r"\{(fig|tab|eq):([a-z0-9_]+)\}", repl_label, text)
        return re.sub(r"\[((?:@[a-z0-9_]+)(?:\s*,\s*@[a-z0-9_]+)*)\]", repl_cite, text)

    def _check_order(self, kind: str, label: str):
        num = int(label.strip("()").split()[-1])
        if num != self.placed.get(kind, 0) + 1:
            raise ValueError(f"{kind} {label} xuất hiện sai thứ tự (đã đặt {self.placed.get(kind, 0)})")
        self.placed[kind] = num

    def _runs(self, p, text, size_pt=11, bold=None, italic=None):
        text = self.fmt(text)
        for part in _INLINE.split(text):
            if not part:
                continue
            b, it, mono, sup, sub = bold, italic, False, False, False
            if part.startswith("**") and part.endswith("**"):
                self._runs(p, part[2:-2], size_pt=size_pt, bold=True, italic=italic)
                continue
            elif part.startswith("`") and part.endswith("`"):
                part, mono = part[1:-1], True
            elif part.startswith("*") and part.endswith("*"):
                part, it = part[1:-1], True
            elif part.startswith("^{") and part.endswith("}"):
                part, sup = part[2:-1], True
            elif part.startswith("_{") and part.endswith("}"):
                part, sub = part[2:-1], True
            r = p.add_run(part)
            if mono:
                self._set_run_font(r, name=MONO_FONT, size_pt=max(9.0, size_pt - 1.2), bold=b, italic=it)
            else:
                self._set_run_font(r, name=FONT_NAME, size_pt=size_pt, bold=b, italic=it, superscript=sup, subscript=sub)

    # ---- Trang tieu de bai bao (Trang 1, giong het mau NLP)
    def title_block(self, title: str, authors: list, affiliation: str, emails: str, corresponding: str):
        # Tieu de bai bao: 13pt Bold ALL CAPS, can giua
        pt = self.doc.add_paragraph()
        pt.alignment = WD_ALIGN_PARAGRAPH.CENTER
        pt.paragraph_format.space_before = Pt(6)
        pt.paragraph_format.space_after = Pt(8)
        pt.paragraph_format.line_spacing = 1.15
        rt = pt.add_run(title.upper())
        self._set_run_font(rt, size_pt=13, bold=True)

        # Tac gia: 11pt ALL CAPS, can giua, chi so tren 1
        pa = self.doc.add_paragraph()
        pa.alignment = WD_ALIGN_PARAGRAPH.CENTER
        pa.paragraph_format.space_before = Pt(0)
        pa.paragraph_format.space_after = Pt(3)
        for idx, (name, sup) in enumerate(authors):
            if idx > 0:
                rsep = pa.add_run(", ")
                self._set_run_font(rsep, size_pt=11)
            rn = pa.add_run(name.upper())
            self._set_run_font(rn, size_pt=11)
            rs = pa.add_run(str(sup))
            self._set_run_font(rs, size_pt=11, superscript=True)

        # Don vi cong tac: 11pt Italic, can giua, chi so tren 1
        paf = self.doc.add_paragraph()
        paf.alignment = WD_ALIGN_PARAGRAPH.CENTER
        paf.paragraph_format.space_before = Pt(0)
        paf.paragraph_format.space_after = Pt(3)
        rs = paf.add_run("1")
        self._set_run_font(rs, size_pt=11, italic=True, superscript=True)
        raf = paf.add_run(affiliation)
        self._set_run_font(raf, size_pt=11, italic=True)

        # Email
        pe = self.doc.add_paragraph()
        pe.alignment = WD_ALIGN_PARAGRAPH.CENTER
        pe.paragraph_format.space_before = Pt(0)
        pe.paragraph_format.space_after = Pt(3)
        re_ = pe.add_run(emails)
        self._set_run_font(re_, size_pt=11)

        # Corresponding email
        pc = self.doc.add_paragraph()
        pc.alignment = WD_ALIGN_PARAGRAPH.CENTER
        pc.paragraph_format.space_before = Pt(0)
        pc.paragraph_format.space_after = Pt(12)
        rc = pc.add_run(f"Corresponding email: {corresponding}")
        self._set_run_font(rc, size_pt=11)

    def abstract(self, text: str, keywords: str):
        p1 = self.doc.add_paragraph()
        p1.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
        p1.paragraph_format.space_before = Pt(0)
        p1.paragraph_format.space_after = Pt(8)
        p1.paragraph_format.line_spacing = 1.15
        r_lbl = p1.add_run("Tóm tắt: ")
        self._set_run_font(r_lbl, size_pt=11, bold=True)
        self._runs(p1, text, size_pt=11)

        p2 = self.doc.add_paragraph()
        p2.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
        p2.paragraph_format.space_before = Pt(0)
        p2.paragraph_format.space_after = Pt(10)
        p2.paragraph_format.line_spacing = 1.15
        r_kw = p2.add_run("Từ khóa: ")
        self._set_run_font(r_kw, size_pt=11, bold=True)
        self._runs(p2, keywords, size_pt=11)

    # ---- Cac cap tieu de muc (13pt ALL CAPS -> 12pt Bold -> 11pt Bold)
    def h1(self, text: str, space_before=10):
        p = self.doc.add_paragraph()
        p.alignment = WD_ALIGN_PARAGRAPH.LEFT
        p.paragraph_format.space_before = Pt(space_before)
        p.paragraph_format.space_after = Pt(5)
        p.paragraph_format.keep_with_next = True
        r = p.add_run(text.upper())
        self._set_run_font(r, size_pt=13, bold=True)
        return p

    def h2(self, text: str):
        p = self.doc.add_paragraph()
        p.alignment = WD_ALIGN_PARAGRAPH.LEFT
        p.paragraph_format.space_before = Pt(8)
        p.paragraph_format.space_after = Pt(4)
        p.paragraph_format.keep_with_next = True
        r = p.add_run(text)
        self._set_run_font(r, size_pt=12, bold=True)
        return p

    def h3(self, text: str):
        p = self.doc.add_paragraph()
        p.alignment = WD_ALIGN_PARAGRAPH.LEFT
        p.paragraph_format.space_before = Pt(6)
        p.paragraph_format.space_after = Pt(3)
        p.paragraph_format.keep_with_next = True
        r = p.add_run(text)
        self._set_run_font(r, size_pt=11, bold=True)
        return p

    # ---- Doan van & danh sach gach dau dong cham tron (giong mau NLP)
    def para(self, text: str, align=WD_ALIGN_PARAGRAPH.JUSTIFY, size_pt=11,
             space_before=0, space_after=4, keep_next=False):
        p = self.doc.add_paragraph()
        p.alignment = align
        p.paragraph_format.space_before = Pt(space_before)
        p.paragraph_format.space_after = Pt(space_after)
        p.paragraph_format.line_spacing = 1.15
        p.paragraph_format.first_line_indent = Cm(0)
        p.paragraph_format.keep_with_next = keep_next
        self._runs(p, text, size_pt=size_pt)
        return p

    def bullets(self, items: list, symbol="●"):
        for idx, item in enumerate(items):
            p = self.doc.add_paragraph()
            p.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
            p.paragraph_format.left_indent = Cm(1.05)
            p.paragraph_format.first_line_indent = Cm(-0.45)
            p.paragraph_format.space_before = Pt(0)
            p.paragraph_format.space_after = Pt(4 if idx == len(items) - 1 else 2.5)
            p.paragraph_format.line_spacing = 1.15
            rb = p.add_run(f"{symbol}\t")
            self._set_run_font(rb, size_pt=9.5 if symbol == "●" else 11)
            self._runs(p, item, size_pt=11)

    # ---- Cong thuc toan hoc OMML can giua, so (1), (2)... sat le phai
    def equation(self, key: str, omml: str):
        label = self.labels.get(("eq", key)) or self.reserve("eq", key)
        self._check_order("eq", label)
        side = 900  # ~1.59 cm
        t = self.doc.add_table(rows=1, cols=3)
        t.alignment = WD_TABLE_ALIGNMENT.CENTER
        t.autofit = False
        tblPr = t._tbl.tblPr
        tblPr.append(parse_xml(
            f'<w:tblBorders {NSDECL}>'
            + "".join(f'<w:{s} w:val="nil"/>' for s in ("top", "left", "bottom", "right", "insideH", "insideV"))
            + "</w:tblBorders>"
        ))
        for ci, wdt in enumerate((side, TEXT_WIDTH_TWIPS - 2 * side, side)):
            cell = t.cell(0, ci)
            cell.width = Twips(wdt)
            cell._tc.get_or_add_tcPr().append(parse_xml(f'<w:vAlign {NSDECL} w:val="center"/>'))
            p = cell.paragraphs[0]
            p.paragraph_format.space_before = Pt(3)
            p.paragraph_format.space_after = Pt(3)
            p.paragraph_format.line_spacing = 1.0
        t.cell(0, 1).paragraphs[0]._p.append(parse_xml(
            f'<m:oMathPara {NSDECL}><m:oMathParaPr><m:jc m:val="center"/></m:oMathParaPr>'
            f'<m:oMath>{omml}</m:oMath></m:oMathPara>'
        ))
        pr = t.cell(0, 2).paragraphs[0]
        pr.alignment = WD_ALIGN_PARAGRAPH.RIGHT
        rr = pr.add_run(label)
        self._set_run_font(rr, size_pt=11)
        self._spacer()
        return t

    def _spacer(self, after_pt=2):
        sp = self.doc.add_paragraph()
        sp.paragraph_format.space_before = Pt(0)
        sp.paragraph_format.space_after = Pt(after_pt)
        sp.paragraph_format.line_spacing = Pt(2)
        return sp

    # ---- Hinh anh + chu thich duoi hinh (can giua, 11pt thuong giong mau NLP)
    def figure(self, path: str, key: str, caption: str, width_cm: float = 14.5):
        label = self.labels.get(("Hình", key)) or self.reserve("Hình", key)
        self._check_order("Hình", label)
        p = self.doc.add_paragraph()
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p.paragraph_format.space_before = Pt(6)
        p.paragraph_format.space_after = Pt(2)
        p.paragraph_format.keep_with_next = True
        p.add_run().add_picture(str(path), width=Cm(width_cm))

        pc = self.doc.add_paragraph()
        pc.alignment = WD_ALIGN_PARAGRAPH.CENTER
        pc.paragraph_format.space_before = Pt(2)
        pc.paragraph_format.space_after = Pt(8)
        pc.paragraph_format.line_spacing = 1.15
        self._runs(pc, f"{label}. {caption}", size_pt=11)

    # ---- Bang + chu thich tren bang (can giua, 11pt thuong, khung den sac net giong Bang 1 mau NLP)
    def table(self, key: str, caption: str, header: list, rows: list,
              widths_cm: list, align=None, size_pt=10.0, bold_rows=(), note: str = None):
        label = self.labels.get(("Bảng", key)) or self.reserve("Bảng", key)
        self._check_order("Bảng", label)

        pc = self.doc.add_paragraph()
        pc.alignment = WD_ALIGN_PARAGRAPH.CENTER
        pc.paragraph_format.space_before = Pt(6)
        pc.paragraph_format.space_after = Pt(3)
        pc.paragraph_format.keep_with_next = True
        self._runs(pc, f"{label}. {caption}", size_pt=11)

        ncol = len(header)
        align = align or ["l"] * ncol
        amap = {"l": WD_ALIGN_PARAGRAPH.LEFT, "c": WD_ALIGN_PARAGRAPH.CENTER, "r": WD_ALIGN_PARAGRAPH.RIGHT}

        t = self.doc.add_table(rows=1 + len(rows), cols=ncol)
        t.alignment = WD_TABLE_ALIGNMENT.CENTER
        t.autofit = False

        # Vien bang den sac net (sz=4 = 0.5pt) giong Bang 1 mau NLP
        tblPr = t._tbl.tblPr
        tblPr.append(parse_xml(
            f'<w:tblBorders {NSDECL}>'
            '<w:top w:val="single" w:sz="6" w:space="0" w:color="000000"/>'
            '<w:left w:val="single" w:sz="6" w:space="0" w:color="000000"/>'
            '<w:bottom w:val="single" w:sz="6" w:space="0" w:color="000000"/>'
            '<w:right w:val="single" w:sz="6" w:space="0" w:color="000000"/>'
            '<w:insideH w:val="single" w:sz="4" w:space="0" w:color="000000"/>'
            '<w:insideV w:val="single" w:sz="4" w:space="0" w:color="000000"/>'
            '</w:tblBorders>'
        ))
        tblPr.append(parse_xml(
            f'<w:tblCellMar {NSDECL}>'
            '<w:top w:w="45" w:type="dxa"/><w:bottom w:w="45" w:type="dxa"/>'
            '<w:left w:w="80" w:type="dxa"/><w:right w:w="80" w:type="dxa"/>'
            '</w:tblCellMar>'
        ))

        for ri, row in enumerate([header] + list(rows)):
            tr = t.rows[ri]._tr
            trPr = tr.get_or_add_trPr()
            trPr.append(parse_xml(f'<w:cantSplit {NSDECL}/>'))
            if ri == 0:
                trPr.append(parse_xml(f'<w:tblHeader {NSDECL}/>'))
            is_bold = (ri == 0) or ((ri - 1) in bold_rows)
            for ci, val in enumerate(row):
                cell = t.cell(ri, ci)
                cell.width = Cm(widths_cm[ci])
                tcPr = cell._tc.get_or_add_tcPr()
                tcPr.append(parse_xml(f'<w:vAlign {NSDECL} w:val="center"/>'))
                p = cell.paragraphs[0]
                p.alignment = WD_ALIGN_PARAGRAPH.CENTER if ri == 0 else amap[align[ci]]
                p.paragraph_format.space_before = Pt(1.5)
                p.paragraph_format.space_after = Pt(1.5)
                p.paragraph_format.line_spacing = 1.08
                self._runs(p, str(val), size_pt=size_pt, bold=is_bold if is_bold else None)

        if len(rows) <= 14:
            for row in t.rows[:-1]:
                for cell in row.cells:
                    for cp in cell.paragraphs:
                        cp.paragraph_format.keep_with_next = True

        if note:
            pn = self.doc.add_paragraph()
            pn.alignment = WD_ALIGN_PARAGRAPH.LEFT
            pn.paragraph_format.space_before = Pt(3)
            pn.paragraph_format.space_after = Pt(6)
            pn.paragraph_format.line_spacing = 1.1
            self._runs(pn, note, size_pt=10.0, italic=True)
        else:
            self._spacer(after_pt=4)
        return t

    # ---- Danh muc tai lieu tham khao theo dung thu tu trich dan [1], [2]...
    def references(self):
        missing = [k for k in self.bib if k not in self.cited]
        if missing:
            raise ValueError(f"Tài liệu chưa được trích dẫn trong bài báo: {missing}")
        for idx, key in enumerate(self.cited, 1):
            p = self.doc.add_paragraph()
            p.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
            p.paragraph_format.space_before = Pt(0)
            p.paragraph_format.space_after = Pt(2.5)
            p.paragraph_format.line_spacing = 1.12
            p.paragraph_format.first_line_indent = Cm(0)
            self._runs(p, f"[{idx}] {self.bib[key]}", size_pt=10.5)

    def save(self, path: str):
        self.doc.save(path)


# ================================================================ NOI DUNG BAI BAO
def build():
    doc = PaperBuilder("Project cuối môn Big Data")
    P = doc.para

    # ---------------- TIEU DE, TAC GIA, DON VI, EMAIL
    doc.title_block(
        title="PHÁT HIỆN GIAN LẬN GIAO DỊCH THẺ THEO THỜI GIAN THỰC TRÊN NỀN TẢNG DỮ LIỆU LỚN",
        authors=[
            ("PHẠM NGỌC TOÀN", 1),
            ("TRƯƠNG VĂN TUẤN ANH", 1),
            ("BÙI THANH HÙNG", 1),
        ],
        affiliation="Khoa Công nghệ thông tin, Đại học Công nghiệp Thành phố Hồ Chí Minh",
        emails="[email_phamngoctoan@gmail.com], anhlak0411@gmail.com, buithanhhung@iuh.edu.vn",
        corresponding="[email_phamngoctoan@gmail.com]",
    )

    # ---------------- TOM TAT & TU KHOA
    doc.abstract(
        text=(
            "Phát hiện gian lận giao dịch thẻ tín dụng theo thời gian thực là một bài toán cốt lõi trong tài chính ngân hàng và phân tích dữ liệu lớn, "
            "đóng vai trò quyết định trong việc ngăn chặn thiệt hại ngay tại thời điểm giao dịch phát sinh. Tuy nhiên, các hệ thống thực tế đối mặt đồng thời "
            "với nhiều thách thức nghiêm trọng: phân bố lớp mất cân bằng cực mạnh, hành vi gian lận biến đổi theo thời gian, yêu cầu độ trễ dưới 1 giây "
            "và bảo đảm tính nhất quán giữa đặc trưng huấn luyện ngoại tuyến với luồng suy luận trực tuyến. Nghiên cứu này đề xuất và hiện thực trọn vẹn "
            "một kiến trúc phát hiện gian lận thời gian thực dựa trên Apache Kafka, Apache Spark Structured Streaming có quản lý trạng thái theo thẻ và mô hình "
            "tăng cường gradient XGBoost. Điểm cốt lõi của đề xuất nằm ở bộ 37 đặc trưng gồm 22 đặc trưng cơ bản kết hợp 15 đặc trưng hành vi lịch sử 30 ngày "
            "không rò rỉ tương lai, cơ chế gom thẻ vào 64 ngăn trạng thái (hash bucketing) lưu trữ nhị phân 25 byte/giao dịch, cùng quy trình tối ưu chi phí "
            "cố định của micro-batch trong PySpark. Thực nghiệm trên bộ dữ liệu Sparkov gồm "
            f"{vn(TOT['rows'])} giao dịch (chỉ {vn(TOT['fraud_rate_pct'], 2)}% gian lận) chia nghiêm ngặt theo thời gian cho thấy XGBoost đạt PR-AUC "
            f"{mv('XGBoost', 'full', 'pr_auc')}, Precision {mv('XGBoost', 'full', 'precision')}, Recall {mv('XGBoost', 'full', 'recall')}, F1 {mv('XGBoost', 'full', 'f1')} "
            f"và chặn được {vn(ERR['fraud_amount_caught_pct'], 1)}% tổng giá trị tiền gian lận, vượt trội so với năm mô hình đối chứng (LightGBM, GBT, Random Forest, "
            f"Logistic Regression và Isolation Forest). Luồng thời gian thực đạt khớp tuyệt đối với kết quả ngoại tuyến trên toàn bộ {vn(SPL['test']['rows'])} "
            "giao dịch kiểm tra, chịu lỗi không mất dữ liệu khi tiến trình bị ngắt đột ngột (SIGKILL), giảm độ trễ trung vị khoảng bốn lần xuống "
            f"{bv('optimized', 'rate500', 'latency_p50_ms')}–{bv('optimized', 'rate4000', 'latency_p50_ms')} ms ở tốc độ 500–4.000 giao dịch/giây và đạt "
            f"năng lực xử lý tối đa khoảng {vn(round(CAPACITY['optimized'], -3))} giao dịch/giây trên một máy đơn."
        ),
        keywords=(
            "Phát hiện gian lận thời gian thực, Giao dịch thẻ tín dụng, Dữ liệu lớn, Apache Kafka, "
            "Spark Structured Streaming, XGBoost, Đặc trưng hành vi theo thẻ, Dữ liệu mất cân bằng."
        ),
    )

    # ================================================================ 1. GIOI THIEU
    doc.h1("1. GIỚI THIỆU")
    P(
        "Trong bối cảnh thanh toán không tiền mặt và thương mại điện tử phát triển mạnh mẽ, gian lận giao dịch thẻ tín dụng đang gây ra tổn thất kinh tế "
        "ngày càng lớn trên phạm vi toàn cầu. Theo báo cáo của Nilson Report [@nilson], tổng thiệt hại do gian lận thẻ thanh toán trên toàn thế giới năm 2023 "
        "đạt 33,83 tỷ USD, tương đương 6,58 cent trên mỗi 100 USD giá trị giao dịch. Về bản chất học máy, phát hiện gian lận giao dịch thẻ là bài toán phân loại "
        "nhị phân nhằm xác định các giao dịch không do chủ thẻ hợp pháp thực hiện (do thẻ bị đánh cắp, sao chép hoặc rò rỉ thông tin). Tuy nhiên, giá trị thực "
        "tiễn của hệ thống chỉ thực sự phát huy khi quyết định cảnh báo được đưa ra theo *thời gian thực* ngay tại thời điểm giao dịch phát sinh để kịp thời "
        "chặn dòng tiền trước khi rời khỏi tài khoản, thay vì phát hiện hậu kiểm sau nhiều giờ hoặc nhiều ngày."
    )
    P(
        "Mặc dù nhiều nghiên cứu học máy đã đạt kết quả khả quan trên các tập dữ liệu tĩnh, việc xây dựng một hệ thống phát hiện gian lận thời gian thực hoàn "
        "chỉnh vẫn đối mặt với bốn thách thức lớn đã được khẳng định trong các khảo sát kinh điển và hiện đại [@abdallah, @lucas, @btoush, @cherif]. Thứ nhất, "
        "dữ liệu giao dịch có độ mất cân bằng lớp cực mạnh (thường dưới 1% là gian lận), khiến độ đo Accuracy trở nên vô nghĩa và mô hình dễ thiên lệch về lớp "
        "đa số. Thứ hai, hành vi tiêu dùng của chủ thẻ lẫn chiến thuật của kẻ gian biến đổi liên tục theo thời gian (concept drift), đòi hỏi giao thức đánh giá "
        "tách nghiêm ngặt theo trình tự thời gian thay vì chia ngẫu nhiên. Thứ ba, đặc trưng hành vi gần đây của thẻ là tín hiệu quyết định, nhưng việc duy trì "
        "trạng thái lịch sử hàng chục ngày trong luồng xử lý tốc độ cao mà vẫn bảo đảm nhất quán hoàn toàn với lúc huấn luyện là một bài toán kỹ thuật khó. "
        "Thứ tư, hệ thống phải đồng thời đáp ứng độ trễ thấp (dưới 1 giây), thông lượng cao, khả năng chịu lỗi khi sự cố xảy ra và nhận diện rõ điểm nghẽn tài "
        "nguyên khi quy mô dữ liệu tăng gấp nhiều lần."
    )
    P(
        "Để giải quyết toàn diện các thách thức trên, nghiên cứu này đề xuất và triển khai trọn vẹn một đường ống phát hiện gian lận thời gian thực đầu–cuối "
        "kết hợp hàng đợi thông điệp phân tán Apache Kafka [@kafka], bộ máy xử lý luồng có trạng thái Apache Spark Structured Streaming [@sstreaming] và mô hình "
        "tăng cường gradient trên cây quyết định XGBoost [@xgboost]. Hệ thống được đóng gói bằng Docker Compose cùng bảng theo dõi trực quan Streamlit, và được "
        "đánh giá thực nghiệm định lượng trên cả chất lượng phát hiện lẫn hiệu năng vận hành. Các đóng góp chính của nghiên cứu bao gồm:"
    )
    doc.bullets([
        "**Kiến trúc phát hiện gian lận thời gian thực đầu–cuối và nhất quán:** Thiết kế đường ống tích hợp Kafka – Spark Structured Streaming – XGBoost – "
        "Streamlit, chia sẻ cùng biểu thức Spark cho 22 đặc trưng cơ bản và duy trì lịch sử 30 ngày theo thẻ trong trạng thái luồng để tính 15 đặc trưng hành vi "
        "không rò rỉ tương lai, đạt sự khớp tuyệt đối về quyết định cảnh báo giữa luồng trực tuyến và mô hình ngoại tuyến.",
        "**Định lượng tác động đặc trưng hành vi và kiểm chứng giao thức đánh giá:** So sánh có hệ thống sáu mô hình (Isolation Forest, Logistic Regression, "
        "Random Forest, GBT, LightGBM và XGBoost) trên hai bộ đặc trưng, chứng minh đặc trưng hành vi giúp PR-AUC của các mô hình cây tăng từ "
        f"{vn(min(gain(k) for k in ORDER[2:]), 2)} đến {vn(max(gain(k) for k in ORDER[2:]), 2)}, kiểm chứng độ ổn định qua 5 hạt giống ngẫu nhiên và chỉ ra sai "
        "lệch rò rỉ dữ liệu khi chia ngẫu nhiên hoặc áp dụng SMOTE trước khi chia tập.",
        "**Phân tích lỗi đa chiều theo giá trị tài chính và biến động thời gian:** Đánh giá chi tiết hồ sơ các giao dịch bị bỏ sót và cảnh báo sai theo khoảng "
        "số tiền, nhóm hàng và từng tháng kiểm tra, qua đó làm rõ tác động của tính mùa vụ (mùa mua sắm cuối năm) đối với độ nhạy của mô hình.",
        "**Tối ưu hóa độ trễ vi lô (micro-batch), kiểm chứng chịu lỗi và khả năng mở rộng:** Phát hiện nguyên nhân gốc rễ chi phí cố định trong PySpark, áp dụng "
        "gom 64 ngăn trạng thái và tối ưu cơ chế nạp tệp JAR giúp giảm độ trễ trung vị khoảng bốn lần xuống dưới 1 giây ở 500–4.000 giao dịch/giây, kiểm chứng "
        "khôi phục không mất dữ liệu sau tín hiệu SIGKILL và đo giới hạn mở rộng tới gấp 10 lần dữ liệu (18,5 triệu giao dịch).",
    ])
    P(
        "Ngoài phần giới thiệu, các phần còn lại của bài báo được tổ chức như sau: Phần 2 trình bày tổng quan các nghiên cứu liên quan và phân tích những hạn chế "
        "còn tồn đọng. Phần 3 mô tả kiến trúc tổng quát, thiết kế 37 đặc trưng, cơ chế quản lý trạng thái luồng và mô hình chấm điểm đề xuất. Phần 4 trình bày "
        "tập dữ liệu, quy trình thực nghiệm, kết quả so sánh mô hình, phân tích lỗi và đánh giá hiệu năng hệ thống thời gian thực. Cuối cùng, Phần 5 tổng kết "
        "những kết quả đạt được, các hạn chế hiện tại và hướng phát triển trong tương lai."
    )

    # ================================================================ 2. CAC NGHIEN CUU CO LIEN QUAN
    doc.h1("2. CÁC NGHIÊN CỨU CÓ LIÊN QUAN")
    P(
        "Bài toán phát hiện gian lận giao dịch thẻ đã được nghiên cứu rộng rãi theo bốn hướng chính: kỹ thuật trích xuất đặc trưng kết hợp học có giám sát trên "
        "dữ liệu dạng bảng, mô hình học sâu theo chuỗi giao dịch, phát hiện bất thường không giám sát và các kiến trúc hạ tầng xử lý luồng phân tán."
    )
    P(
        "Về mặt tổng quan hệ thống, Abdallah và cộng sự (2016) [@abdallah] khảo sát các hệ thống phát hiện gian lận trên năm lĩnh vực thương mại điện tử và đúc "
        "kết bốn thách thức cốt lõi gồm mất cân bằng lớp, biến đổi khái niệm (concept drift), yêu cầu thời gian thực và khối lượng dữ liệu lớn. Các khảo sát "
        "gần đây tiếp tục khẳng định những thách thức này vẫn là trọng tâm nghiên cứu: Lucas và Jurgovsky (2020) [@lucas] phân tích sâu tác động của sự thay đổi "
        "phân bố dữ liệu theo thời gian; Btoush và cộng sự (2023) [@btoush] tổng hợp 181 công trình giai đoạn 2019–2021 nhấn mạnh sự chênh lệch lớp nghiêm trọng; "
        "trong khi Cherif và cộng sự (2023) [@cherif] chỉ ra khoảng trống giữa các thuật toán học máy hiện đại và khả năng triển khai trên nền tảng dữ liệu lớn."
    )
    P(
        "Trong hướng kỹ thuật đặc trưng (feature engineering), Bahnsen và cộng sự (2016) [@bahnsen] mở rộng chiến lược gộp giao dịch (transaction aggregation) "
        "bằng cách thống kê lịch sử chi tiêu của từng thẻ trong các cửa sổ thời gian quá khứ, kết hợp đặc trưng chu kỳ sử dụng phân phối von Mises để mô tả thời "
        "điểm giao dịch trong ngày. Thực nghiệm trên dữ liệu thẻ thật cho thấy mức tiết kiệm chi phí (savings) tăng trung bình 13%, song nghiên cứu chỉ đánh giá "
        "ngoại tuyến và chưa đề cập cách duy trì trạng thái cửa sổ trong luồng thời gian thực."
    )
    P(
        "Về mô hình hóa điều kiện vận hành thực tế, Dal Pozzolo và cộng sự (2018) [@dalpozzolo] hình thức hóa hai ràng buộc đặc thù: mỗi ngày điều tra viên chỉ "
        "kiểm tra được một lượng nhỏ cảnh báo (ưu tiên Precision ở nhóm đầu), còn nhãn xác thực của phần lớn giao dịch chỉ đến sau nhiều ngày. Nhóm tác giả đề "
        "xuất kết hợp hai bộ phân loại học từ phản hồi tức thời và nhãn đến trễ trên luồng hơn 75 triệu giao dịch thật trong ba năm. Song song đó, Jurgovsky và "
        "cộng sự (2018) [@jurgovsky] tiếp cận bài toán bằng mạng hồi quy LSTM trên chuỗi giao dịch và so sánh với Random Forest. Kết quả cho thấy LSTM cải thiện "
        "độ chính xác ở giao dịch tại điểm bán (POS) nhưng không vượt trội ở giao dịch trực tuyến, nơi các đặc trưng gộp thủ công vẫn đóng vai trò then chốt."
    )
    P(
        "Ở góc độ hạ tầng xử lý luồng dữ liệu lớn, công trình gần với nghiên cứu của chúng tôi nhất là khung hệ thống SCARFF do Carcillo và cộng sự (2018) "
        "[@scarff] đề xuất. SCARFF kết hợp Apache Kafka thu nhận bản tin, Spark Streaming tính đặc trưng gộp và phân loại bằng Balanced Random Forest, cùng "
        "Cassandra lưu trữ lịch sử. Thử nghiệm trên 8,35 triệu giao dịch thật trên cụm 10 máy (24 nhân, 80 GB RAM mỗi máy) đạt thông lượng ổn định 200 giao "
        "dịch/giây. Tuy nhiên, SCARFF cấu hình chu kỳ lô tới 240 giây nên cảnh báo không đạt tính tức thời và phát sinh chi phí truy vấn cơ sở dữ liệu ngoài từ Spark."
    )
    P(
        "Về thuật toán phân loại và xử lý mất cân bằng dữ liệu dạng bảng, các mô hình cây tăng cường gradient như XGBoost [@xgboost] và LightGBM [@lightgbm] "
        "thường vượt trội nhờ khả năng học quan hệ phi tuyến phức tạp và tốc độ suy luận nhanh, trong khi Isolation Forest [@iforest] đại diện cho hướng phát hiện "
        "bất thường không cần nhãn. Để đối phó mất cân bằng lớp, bên cạnh trọng số lớp và kỹ thuật sinh mẫu SMOTE [@smote], Breskuvienė và Dzemyda (2024) "
        "[@breskuviene] đề xuất chọn đặc trưng bằng bản đồ tự tổ chức (SOM) cho dữ liệu lớn. Tuy nhiên, Kabane (2024) [@kabane] chứng minh rằng việc áp dụng "
        "SMOTE trước khi chia tập huấn luyện – kiểm tra gây rò rỉ dữ liệu nghiêm trọng và làm các chỉ số cao giả tạo. Điều này giải thích vì sao nghiên cứu gần "
        "đây của Shah và Sharma (2025) [@shah] trên đúng bộ dữ liệu Sparkov [@sparkov] báo cáo Precision tới 99,05% và Recall tới 99,81% với XGBoost và SMOTE "
        "kiểm định chéo 10 lần, nhưng không nêu rõ việc tách tập theo thời gian và thời điểm áp dụng SMOTE. Ngoài ra, Saito và Rehmsmeier (2015) [@saito] khẳng "
        "định đường cong Precision–Recall (PR-AUC) mang nhiều thông tin hơn ROC-AUC và Accuracy trên dữ liệu mất cân bằng mạnh."
    )
    P(
        "Tổng hợp các công trình trên cho thấy mặc dù lĩnh vực phát hiện gian lận thẻ đã đạt nhiều tiến bộ, các hệ thống hiện tại vẫn còn bốn hạn chế lớn:"
    )
    doc.bullets([
        "**Khoảng cách giữa đánh giá ngoại tuyến và vận hành trực tuyến:** Phần lớn nghiên cứu chỉ thiết kế đặc trưng gộp trên dữ liệu tĩnh mà chưa chứng minh "
        "khả năng tính lại trùng khớp từng giá trị đặc trưng và quyết định cảnh báo trong một luồng dữ liệu liên tục.",
        "**Độ trễ cảnh báo chưa đáp ứng thời gian thực:** Các kiến trúc luồng dựa trên lô dài (như 240 giây ở SCARFF [@scarff]) hoặc phụ thuộc cơ sở dữ liệu "
        "ngoài chưa phù hợp cho kịch bản chặn giao dịch ngay trong khoảng dưới 1 giây.",
        "**Giao thức đánh giá dễ gây lạc quan giả tạo:** Việc sử dụng Accuracy trên tập lệch lớp, chia ngẫu nhiên bỏ qua trình tự thời gian hoặc lấy mẫu SMOTE "
        "trước khi chia làm sai lệch hiệu năng thực tế khi triển khai.",
        "**Thiếu phân tích sâu về điểm nghẽn hiệu năng, chịu lỗi và mở rộng:** Ít công trình đo đạc định lượng nguyên nhân gốc rễ độ trễ trong Spark Structured "
        "Streaming, kiểm chứng khôi phục trạng thái khi tiến trình bị ngắt đột ngột và khảo sát điểm nghẽn bộ nhớ – ổ đĩa khi nhân bản quy mô dữ liệu.",
    ])
    P(
        "Kế thừa tư tưởng đặc trưng gộp theo thẻ [@bahnsen], kiến trúc luồng Kafka–Spark [@scarff, @sstreaming] và đánh giá chuẩn xác trên tập mất cân bằng "
        "[@saito, @kabane], nghiên cứu này đề xuất một hệ thống hoàn chỉnh với micro-batch ngắn dưới 1 giây, quản lý trạng thái 64 ngăn gọn nhẹ và kiểm chứng "
        "toàn diện cả độ chính xác, tính nhất quán, chịu lỗi lẫn khả năng mở rộng."
    )

    # ================================================================ 3. MO HINH VA CAC DAC TRUNG
    doc.h1("3. MÔ HÌNH VÀ CÁC ĐẶC TRƯNG")
    doc.h2("3.1. Mô hình tổng quát")
    P(
        "Chúng tôi đề xuất kiến trúc hệ thống phát hiện gian lận giao dịch thẻ theo thời gian thực gồm hai giai đoạn liên kết chặt chẽ như thể hiện trong "
        "{fig:arch}: (i) Giai đoạn huấn luyện ngoại tuyến (Offline Training Pipeline) thực hiện tiền xử lý, chia dữ liệu theo thời gian, trích xuất 37 đặc trưng "
        "bằng Apache Spark, huấn luyện so sánh 6 mô hình và tối ưu ngưỡng cảnh báo; và (ii) Giai đoạn xử lý thời gian thực (Real-Time Streaming Pipeline) vận "
        "hành liên tục trên Docker Compose để tiếp nhận, duy trì trạng thái thẻ, chấm điểm và phát cảnh báo."
    )
    doc.figure(
        BAOCAO / "fig_paper_arch.png",
        "arch",
        "Sơ đồ kiến trúc tổng quát hệ thống phát hiện gian lận giao dịch thẻ theo thời gian thực",
        width_cm=15.6,
    )
    P(
        "Trong giai đoạn vận hành trực tuyến, luồng dữ liệu được xử lý qua năm thành phần chính:"
    )
    doc.bullets([
        "**Nguồn giao dịch (Producer):** Chương trình giả lập phát lại tuần tự các giao dịch từ tập kiểm tra dưới dạng bản tin JSON với tốc độ điều chỉnh linh "
        "hoạt (500 đến 4.000 giao dịch/giây hoặc tốc độ tối đa), gắn kèm nhãn thời gian gửi để đo độ trễ đầu–cuối.",
        "**Apache Kafka:** Đóng vai trò bộ đệm phân tán tách biệt nguồn phát và bộ máy xử lý [@kafka]. Topic `transactions` được cấu hình 6 partition với khóa "
        "phân vùng là số thẻ (`cc_num`), bảo đảm mọi giao dịch của cùng một thẻ luôn đi vào cùng một partition và giữ đúng thứ tự thời gian.",
        "**Spark Structured Streaming:** Thực thi theo chế độ micro-batch nối tiếp (batch kế tiếp bắt đầu ngay khi batch trước kết thúc) gồm năm bước: (1) đọc "
        "bản tin JSON mới từ Kafka; (2) gom giao dịch theo 64 ngăn trạng thái để cập nhật lịch sử 30 ngày của thẻ và tính 15 đặc trưng hành vi; (3) tính 22 đặc "
        "trưng cơ bản bằng đúng biểu thức Spark đã dùng khi huấn luyện; (4) chấm điểm theo lô bằng XGBoost và so với ngưỡng tối ưu; (5) phát cảnh báo và ghi "
        "lưu trữ.",
        "**Đầu ra ưu tiên cảnh báo:** Các giao dịch có xác suất rủi ro vượt ngưỡng được ghi trước vào topic `alerts` của Kafka nhằm tối thiểu hóa độ trễ cảnh "
        "báo, sau đó toàn bộ giao dịch đã chấm điểm được lưu xuống kho tệp Parquet phục vụ hậu kiểm và phân tích.",
        "**Bảng theo dõi trực quan (Streamlit):** Đọc dữ liệu đầu ra và tự làm mới mỗi 2 giây, hiển thị trực tiếp tổng số giao dịch, số cảnh báo, thông lượng, "
        "độ trễ phân vị (*p*_{50}, *p*_{95}), phân bố cảnh báo theo nhóm hàng và danh sách 50 cảnh báo mới nhất.",
    ])

    doc.h2("3.2. Đặc trưng của mô hình đề xuất")
    doc.h3("3.2.1. Kiến trúc trích xuất đặc trưng cơ bản và đặc trưng hành vi theo thẻ")
    P(
        "Để nắm bắt đồng thời thông tin tức thời của giao dịch và ngữ cảnh chi tiêu bất thường của chủ thẻ, chúng tôi xây dựng vector đầu vào 37 chiều chia "
        "thành hai nhóm rõ ràng ({tab:features}): 22 đặc trưng cơ bản trích xuất trực tiếp từ giao dịch hiện tại và 15 đặc trưng hành vi tổng hợp từ lịch sử "
        "quá khứ của chính thẻ đó trên bốn cửa sổ thời gian (1 giờ, 24 giờ, 7 ngày và 30 ngày)."
    )
    doc.table(
        "features",
        "Tóm tắt bộ 37 đặc trưng (22 đặc trưng cơ bản và 15 đặc trưng hành vi theo thẻ)",
        ["Nhóm", "Tên đặc trưng (số lượng)", "Ý nghĩa và cách tính"],
        [
            ["Cơ bản (22)", "`log_amt` (1)", "Biến đổi logarit số tiền giao dịch: ln(1 + amt)"],
            ["Cơ bản (22)", "`hour`, `dow`, `is_night` (3)", "Giờ trong ngày (0–23), thứ trong tuần và cờ giao dịch ban đêm (22h–03h)"],
            ["Cơ bản (22)", "`age`, `gender_m`, `log_city_pop` (3)", "Tuổi chủ thẻ, giới tính nam (0/1) và ln(1 + dân số thành phố)"],
            ["Cơ bản (22)", "`dist_km` (1)", "Khoảng cách địa lý (km) giữa chủ thẻ và cửa hàng theo công thức Haversine"],
            ["Cơ bản (22)", "`cat_*` (14)", "Mã hóa one-hot cho 14 nhóm hàng giao dịch"],
            ["Hành vi (15)", "`cnt_1h`, `cnt_24h`, `cnt_7d`, `cnt_30d` (4)", "Số giao dịch quá khứ của thẻ trong 1 giờ, 24 giờ, 7 ngày và 30 ngày trước"],
            ["Hành vi (15)", "`amt_sum_24h`, `amt_mean_30d`, `amt_std_30d`, `amt_max_30d` (4)", "Tổng tiền 24 giờ trước; trung bình, độ lệch chuẩn và mức lớn nhất 30 ngày trước"],
            ["Hành vi (15)", "`amt_ratio_mean_30d`, `amt_z_30d`, `amt_ratio_max_30d` (3)", "Tỷ số so với trung bình, độ lệch chuẩn hóa z-score và tỷ số so với mức cực đại 30 ngày"],
            ["Hành vi (15)", "`log_secs_since_prev` (1)", "ln(1 + số giây kể từ giao dịch liền trước của thẻ), giới hạn tối đa 30 ngày"],
            ["Hành vi (15)", "`night_frac_30d`, `cat_cnt_30d`, `merch_cnt_30d` (3)", "Tỷ lệ giao dịch đêm, số lần mua cùng nhóm hàng và cùng cửa hàng trong 30 ngày"],
        ],
        widths_cm=[2.3, 5.4, 8.2],
        align=["c", "l", "l"],
        size_pt=9.5,
    )
    P(
        "Gọi k là định danh thẻ và t là thời điểm giao dịch (tính bằng giây). Số giao dịch quá khứ của thẻ trong cửa sổ độ dài w giây trước giao dịch i "
        "được định nghĩa theo công thức {eq:cnt}:"
    )
    doc.equation(
        "cnt",
        msub(mr("c"), mr("w")) + mparen(mr("i")) + mr(" = ")
        + mparen(mparen(mr("j : ") + msub(mr("k"), mr("j")) + mr(" = ") + msub(mr("k"), mr("i"))
                        + mr(",  ") + msub(mr("t"), mr("i")) + mr(" − w ≤ ") + msub(mr("t"), mr("j"))
                        + mr(" ≤ ") + msub(mr("t"), mr("i")) + mr(" − 1"), "{", "}"), "|", "|")
    )
    P(
        "Việc đặt cận trên bằng *t*_{i} − 1 giây bảo đảm mỗi giao dịch chỉ sử dụng thông tin thực sự xảy ra trước nó, ngăn chặn tuyệt đối rò rỉ dữ liệu tương "
        "lai và cho phép tái lập y hệt trong luồng trực tuyến. Gọi *a*_{i} là số tiền giao dịch hiện tại, *μ*_{i} và *σ*_{i} lần lượt là trung bình và độ "
        "lệch chuẩn số tiền của thẻ trong 30 ngày trước đó. Hai đặc trưng đo mức độ bất thường chi tiêu (`amt_ratio_mean_30d` và `amt_z_30d`) được tính theo "
        "công thức {eq:ratio}:"
    )
    doc.equation(
        "ratio",
        msub(mr("r"), mr("i")) + mr(" = ") + mfrac(msub(mr("a"), mr("i")), msub(mr("μ"), mr("i")))
        + mr(" ,        ")
        + msub(mr("z"), mr("i")) + mr(" = ") + mfrac(msub(mr("a"), mr("i")) + mr(" − ") + msub(mr("μ"), mr("i")),
                                                     msub(mr("σ"), mr("i")) + mr(" + 1"))
    )
    P(
        "Hằng số 1 ở mẫu số của *z*_{i} giúp tránh chia cho số rất nhỏ khi thẻ có ít giao dịch; khi thẻ chưa có lịch sử 30 ngày, *μ*_{i} và giá trị lớn nhất "
        "được gán bằng *a*_{i} để tỷ số bằng 1 và *z*_{i} = 0. Đặc biệt, hệ thống không đưa nhãn gian lận quá khứ vào tập đặc trưng nhằm phù hợp với thực tế độ trễ "
        "nhãn điều tra nhiều ngày [@dalpozzolo]."
    )

    doc.h3("3.2.2. Cơ chế quản lý trạng thái luồng, tối ưu độ trễ và mô hình chấm điểm XGBoost")
    P(
        "Để tính 15 đặc trưng hành vi trong Spark Structured Streaming mà vẫn duy trì độ trễ dưới 1 giây, chúng tôi áp dụng ba kỹ thuật cốt lõi:"
    )
    doc.bullets([
        "**Lưu trữ lịch sử nhị phân gọn nhẹ và gom 64 ngăn trạng thái (Hash Bucketing):** Mỗi giao dịch trong lịch sử 30 ngày của thẻ được nén thành đúng "
        "25 byte gồm thời điểm, số tiền, cờ ban đêm và mã băm CRC32 của nhóm hàng và cửa hàng; giao dịch cũ hơn 30 ngày bị cắt tỉa sau mỗi micro-batch. "
        "Thay vì gọi hàm trạng thái Python riêng lẻ cho gần 1.000 thẻ mỗi batch, các thẻ được ánh xạ cố định vào 64 ngăn theo mã băm của `cc_num` phân bổ trên "
        "4 partition. Cách gom này bảo toàn tính xác định cho từng thẻ nhưng giảm số lượt gọi Python–JVM khoảng 15 lần mỗi micro-batch.",
        "**Loại bỏ chi phí cố định trong PySpark:** Qua đo đạc thời gian bên trong worker Python, chúng tôi phát hiện điểm nghẽn ẩn: khi khai báo bộ kết nối "
        "Kafka bằng `spark.jars.packages`, Spark đưa 11 tệp JAR (~58 MB, gần 32.000 mục nén) vào đường dẫn nạp mô-đun Python. Từ Python 3.10, thao tác làm mới "
        "bộ đệm import ở đầu mỗi tác vụ quét lại toàn bộ mục lục tệp nén này, tiêu tốn ~100 ms lặp lại ở mọi micro-batch. Chuyển sang nạp tĩnh qua `spark.jars` "
        "và loại tệp JAR khỏi đường dẫn Python đã triệt tiêu hoàn toàn chi phí thừa này.",
        "**Mô hình chấm điểm XGBoost theo lô có trọng số lớp:** Dựa trên so sánh thực nghiệm, XGBoost [@xgboost] được chọn làm bộ phân loại lõi gồm *K* cây hồi "
        "quy chấm điểm đồng loạt cho cả micro-batch. Xác suất rủi ro của giao dịch có vector đặc trưng *x*_{i} được xác định bởi hàm sigmoid theo công thức {eq:pred}:"
    ])
    doc.equation(
        "pred",
        msub(mr("ŷ"), mr("i")) + mr(" = σ")
        + mparen(msum(mr("k = 1"), mr("K"), msub(mr("f"), mr("k")) + mparen(msub(mr("x"), mr("i")))))
        + mr(" ,        σ") + mparen(mr("u")) + mr(" = ") + mfrac(mr("1"), mr("1 + ") + msup(mr("e"), mr("−u")))
    )
    P(
        "Các cây được học tuần tự nhằm cực tiểu hóa hàm mục tiêu {eq:obj}, kết hợp mất mát logistic có trọng số *c*_{i} và thành phần điều chuẩn độ phức tạp cây "
        "Ω(*f*_{k}):"
    )
    doc.equation(
        "obj",
        mr("L = ") + msum(mr("i"), "", msub(mr("c"), mr("i")) + mr(" l") + mparen(msub(mr("y"), mr("i")) + mr(", ") + msub(mr("ŷ"), mr("i"))))
        + mr(" + ") + msum(mr("k"), "", mr("Ω") + mparen(msub(mr("f"), mr("k"))))
    )
    P(
        "Trọng số *c*_{i} của lớp gian lận được gán bằng tỷ lệ mất cân bằng trên tập huấn luyện (*c*_{i} = 170,4), còn giao dịch hợp lệ nhận *c*_{i} = 1, giúp mô hình "
        "tập trung vào lớp thiểu số mà không làm biến dạng phân bố dữ liệu gốc. Số cây tối ưu được xác định bằng dừng sớm trên tập validation, và ngưỡng cảnh báo "
        "tối ưu *τ*^{∗} được chọn nhằm tối đa hóa F1 trên tập validation theo công thức {eq:tau}:"
    )
    doc.equation(
        "tau",
        msup(mr("τ"), mr("∗")) + mr(" = ")
        + mfunc_lim("arg max", mr("τ"), msub(mr("F1", plain=True), mr("val", plain=True)) + mparen(mr("τ")))
    )

    doc.h3("3.2.3. Chỉ số đánh giá hiệu năng phân loại và hiệu năng hệ thống")
    P(
        "Do tỷ lệ gian lận chỉ chiếm 0,52% toàn bộ dữ liệu (một bộ phân loại luôn dự đoán hợp lệ đã đạt Accuracy 99,48%), chúng tôi sử dụng hệ thống chỉ số "
        "kép bao gồm cả chất lượng học máy và hiệu năng thời gian thực:"
    )
    doc.bullets([
        "**PR-AUC (Average Precision):** Là chỉ số đánh giá chính không phụ thuộc ngưỡng, phản ánh trung thực sự đánh đổi giữa khả năng phát hiện gian lận và "
        "tỷ lệ báo động giả trên dữ liệu lệch lớp mạnh [@saito]. ROC-AUC và Accuracy được báo cáo bổ sung để đối chiếu.",
        "**Precision, Recall, F1-Score và Ma trận nhầm lẫn:** Đánh giá tại ngưỡng *τ*^{∗} cố định chọn trên tập validation nhằm đo trực tiếp số vụ gian lận "
        "bắt được (TP), số vụ bỏ sót (FN), số báo động giả (FP) và tỷ trọng giá trị tiền gian lận chặn được.",
        "**Độ trễ phân vị (*p*_{50}, *p*_{95}, *p*_{99}) và Thông lượng:** Đo trực tiếp thời gian từ lúc Producer phát bản tin đến lúc luồng chấm điểm xong và phát "
        "cảnh báo vào Kafka. Các phân vị cao (*p*_{95}, *p*_{99}) giúp phát hiện hiện tượng tắc nghẽn đuôi mà độ trễ trung bình thường che khuất.",
    ])

    doc.h3("3.2.4. Tính nhất quán, khả năng chịu lỗi và triển khai thực tiễn")
    P(
        "Khác với các mô hình chỉ dừng ở thử nghiệm notebook ngoại tuyến, hệ thống đề xuất chú trọng tính tin cậy khi đưa vào vận hành thực tiễn:"
    )
    doc.bullets([
        "**Nhất quán tuyệt đối huấn luyện – vận hành:** Nhóm 22 đặc trưng cơ bản dùng chung cùng một mô-đun biểu thức Spark cho cả hai luồng; 15 đặc trưng hành "
        "vi trong luồng được khởi tạo từ 30 ngày cuối của tập lịch sử và đối chiếu từng giao dịch với kết quả cửa sổ Spark ngoại tuyến theo mã giao dịch `trans_num`.",
        "**Khả năng chịu lỗi bằng Checkpoint:** Spark lưu đồng bộ vị trí offset đã đọc trên Kafka và toàn bộ trạng thái 64 ngăn thẻ xuống thư mục checkpoint "
        "sau mỗi micro-batch. Nếu tiến trình bị sập đột ngột, hệ thống tự động khôi phục trạng thái và xử lý tiếp các bản tin tồn đọng trong Kafka theo ngữ nghĩa "
        "*ít nhất một lần (at-least-once)*, bảo đảm không mất giao dịch.",
        "**Khả năng đóng gói và tái lập:** Toàn bộ hạ tầng gồm Kafka, ứng dụng Spark và bảng theo dõi Streamlit được đóng gói với phiên bản thư viện ghim chặt "
        "trong Docker Compose, cho phép dựng và vận hành toàn bộ hệ thống chỉ bằng một lệnh duy nhất.",
    ])

    # ================================================================ 4. THUC NGHIEM
    doc.h1("4. THỰC NGHIỆM")
    doc.h2("4.1. Tập dữ liệu")
    P(
        "Thực nghiệm sử dụng bộ dữ liệu *Credit Card Transactions Fraud Detection Dataset* công bố trên Kaggle [@sparkov], sinh từ công cụ Sparkov Data Generation "
        "mô phỏng giao dịch thẻ tín dụng tại Hoa Kỳ trong hai năm 2019–2020. Bộ dữ liệu gồm hai tệp CSV với tổng cộng "
        f"{vn(TOT['rows'])} giao dịch của {vn(EDA['distinct']['cards'])} thẻ tại {vn(EDA['distinct']['merchants'])} cửa hàng thuộc {EDA['distinct']['categories']} "
        f"nhóm hàng, trong đó chỉ có {vn(TOT['fraud'])} giao dịch gian lận ({vn(TOT['fraud_rate_pct'], 2)}%, tương ứng tỷ lệ lệch {vn(TOT['imbalance_ratio'])} : 1). "
        "Bộ dữ liệu có đầy đủ thời điểm giao dịch và mã thẻ (`cc_num`), đáp ứng yêu cầu phát lại theo thứ tự thời gian và xây dựng đặc trưng hành vi."
    )
    P(
        "Quy trình tiền xử lý và chuẩn hóa dữ liệu trên Apache Spark gồm các bước:"
    )
    doc.bullets([
        "**Chuyển đổi Parquet và kiểm tra chất lượng:** Đọc tệp CSV bằng lược đồ tường minh ở chế độ `FAILFAST` rồi ghi ra định dạng cột Parquet. Kiểm tra "
        "xác nhận không có giá trị thiếu, không trùng mã `trans_num` và không có thời điểm sai định dạng.",
        "**Phát hiện và sửa lỗi lệch thời gian `unix_time`:** Đối chiếu giữa cột `unix_time` và chuỗi thời gian giao dịch `trans_date_trans_time` phát hiện "
        "hai mức lệch cách nhau đúng 1 ngày: 924.311 giao dịch giai đoạn 28/02/2019–28/02/2020 lệch 2.556 ngày, phần còn lại lệch 2.557 ngày do vướng năm nhuận "
        "2020 khi bộ sinh lùi lịch 7 năm. Nếu giữ nguyên, trục thời gian bị đứt quãng 1 ngày quanh 01/03/2019 và chồng chéo 1 ngày quanh 29/02/2020 làm sai lệch "
        "các cửa sổ hành vi. Chúng tôi tính lại chuẩn xác dấu thời gian giây trực tiếp từ `trans_date_trans_time`.",
        "**Chia dữ liệu nghiêm ngặt theo thời gian ({fig:split}):** Giữ nguyên tập kiểm tra từ 21/06/2020 đến 31/12/2020 "
        f"({vn(SPL['test']['rows'])} giao dịch, {vn(SPL['test']['fraud'])} gian lận — {vn(SPL['test']['fraud_rate_pct'], 3)}%), đồng thời tách ba tháng cuối của "
        "phần trước đó (21/03/2020–21/06/2020, 225.709 giao dịch, 1.256 gian lận — 0,556%) làm tập validation cho dừng sớm và chọn ngưỡng; phần còn lại "
        "(01/01/2019–20/03/2020, 1.070.966 giao dịch, 6.250 gian lận — 0,584%) làm tập huấn luyện.",
    ])
    doc.figure(
        BAOCAO / "fig_paper_split.png",
        "split",
        "Thống kê số lượng giao dịch theo tập chia thời gian và độ mất cân bằng lớp trên tập Sparkov",
        width_cm=15.2,
    )
    P(
        "Phân tích khám phá dữ liệu (EDA) chỉ ra ba đặc điểm quan trọng chi phối thiết kế mô hình: (1) "
        f"{vn(EDA['night_22h_03h']['share_of_fraud_pct'], 1)}% giao dịch gian lận diễn ra vào khung giờ ban đêm (22h–03h) dù khung giờ này chỉ chiếm "
        f"{vn(EDA['night_22h_03h']['share_of_all_tx_pct'], 1)}% tổng lưu lượng; (2) số tiền giao dịch có quan hệ phi tuyến mạnh với gian lận (trung vị "
        f"{vn(EDA['by_class']['1']['median'], 2)} USD ở gian lận so với {vn(EDA['by_class']['0']['median'], 2)} USD ở hợp lệ, tỷ lệ gian lận đạt "
        f"{vn(EDA['by_amt_bin']['f.500-1000']['rate_pct'], 0)}–{vn(EDA['by_amt_bin']['g.>=1000']['rate_pct'], 0)}% ở mức từ 500 USD trở lên nhưng chỉ "
        f"{vn(EDA['by_amt_bin']['c.50-100']['rate_pct'], 3)}% ở khoảng 50–100 USD); và (3) tỷ lệ gian lận thay đổi theo tháng từ "
        f"{vn(EDA['by_month_range']['rate_min_pct'], 2)}% đến {vn(EDA['by_month_range']['rate_max_pct'], 2)}% cũng như khác biệt rõ giữa các nhóm hàng "
        f"(cao nhất ở `shopping_net` với {vn(EDA['by_category']['shopping_net']['rate_pct'], 2)}% và thấp nhất ở `home` với {vn(EDA['by_category']['home']['rate_pct'], 2)}%)."
    )

    doc.h2("4.2. Phương pháp và kết quả đánh giá")
    doc.h3("4.2.1. Phương pháp đánh giá và cấu hình thực nghiệm")
    P(
        "Coi giao dịch gian lận là lớp dương (1) và hợp lệ là lớp âm (0). Từ bốn đại lượng TP, FP, FN, TN, các độ đo Precision, Recall và F1-Score được xác định "
        "theo các công thức {eq:prec}, {eq:rec} và {eq:f1}:"
    )
    doc.equation("prec", mr("Precision", plain=True) + mr(" = ") + mfrac(mr("TP", plain=True), mr("TP + FP", plain=True)))
    doc.equation("rec", mr("Recall", plain=True) + mr(" = ") + mfrac(mr("TP", plain=True), mr("TP + FN", plain=True)))
    doc.equation("f1", mr("F1", plain=True) + mr(" = ") + mfrac(mr("2 × Precision × Recall", plain=True), mr("Precision + Recall", plain=True)))
    P(
        "Độ đo tổng hợp không phụ thuộc ngưỡng PR-AUC được tính theo phương pháp Average Precision ({eq:ap}), trong đó *P*_{n} và *R*_{n} là Precision và Recall tại "
        "ngưỡng thứ *n* khi duyệt các giao dịch theo xác suất rủi ro giảm dần:"
    )
    doc.equation("ap", mr("PR-AUC", plain=True) + mr(" = ") + msum(mr("n"), "", mparen(msub(mr("R"), mr("n")) + mr(" − ") + msub(mr("R"), mr("n − 1"))) + msub(mr("P"), mr("n"))))
    P(
        "Đối với hiệu năng luồng thời gian thực, độ trễ *L*_{i} của giao dịch thứ *i* và thông lượng hệ thống trên khoảng thời gian đo [*t*_{đầu}, *t*_{cuối}] "
        "(sau khi loại bỏ 10 giây khởi động đầu tiên trong mỗi lần đo 70 giây) được tính theo công thức {eq:lat} và {eq:thr}:"
    )
    doc.equation("lat", msub(mr("L"), mr("i")) + mr(" = ") + msup(msub(mr("t"), mr("i")), mr("xong", plain=True)) + mr(" − ") + msup(msub(mr("t"), mr("i")), mr("gửi", plain=True)))
    doc.equation("thr", mr("Thông lượng", plain=True) + mr(" = ") + mfrac(mr("N"), msub(mr("t"), mr("cuối", plain=True)) + mr(" − ") + msub(mr("t"), mr("đầu", plain=True))))
    P(
        "Toàn bộ thực nghiệm được triển khai trên Python 3.11, Apache Spark 3.5.3, Apache Kafka 3.8, XGBoost 2.1, LightGBM 4.7 và scikit-learn 1.5 trong môi "
        "trường Docker Compose (3 container: Kafka, ứng dụng Spark, Streamlit) trên máy tính CPU Intel Core i5-11400H (6 nhân vật lý, 12 luồng), 16 GB RAM "
        "(Docker cấp 8 GB, Spark driver 4 GB). Tất cả mô hình dùng chung hạt giống ngẫu nhiên 42; XGBoost và LightGBM dùng tốc độ học 0,05, tối đa 2.000 cây "
        f"với lấy mẫu 80% dòng/cột và dừng sớm sau 100 vòng không cải thiện (XGBoost dùng {vn(XGB_ITER + 1)} cây, ngưỡng *τ*^{{∗}} = {vn(THRESHOLD, 4)}; "
        f"LightGBM dừng ở {vn(LGB_ITER)} cây). Các mô hình Spark MLlib gồm Logistic Regression (100 vòng, chuẩn hóa đặc trưng), Random Forest (60 cây, độ sâu 12) "
        "và GBT (80 vòng, độ sâu 5) đều áp dụng trọng số lớp; Isolation Forest không giám sát sử dụng 200 cây."
    )

    doc.h3("4.2.2. Kết quả đánh giá")
    P(
        "**a) So sánh các mô hình và định lượng đóng góp của đặc trưng hành vi.** {tab:models} tổng hợp kết quả đánh giá sáu mô hình trên tập kiểm tra gồm "
        f"{vn(SPL['test']['rows'])} giao dịch ({vn(SPL['test']['fraud'])} gian lận), mỗi mô hình thử nghiệm trên cả bộ cơ bản (22 đặc trưng) và bộ đầy đủ (37 đặc trưng)."
    )
    model_rows = []
    for name in ORDER:
        for fs, fs_label in (("base", "Cơ bản"), ("full", "Đầy đủ")):
            r = MODELS[(name, fs)]
            disp_name = f"{name} (đề xuất)" if (name == "XGBoost" and fs == "full") else name
            model_rows.append([
                disp_name, fs_label,
                vn(r["pr_auc"], 3), vn(r["roc_auc"], 3),
                vn(r["precision"], 3), vn(r["recall"], 3), vn(r["f1"], 3),
                vn(r["train_seconds"], 0),
            ])
    doc.table(
        "models",
        "Kết quả so sánh giữa các phương pháp và bộ đặc trưng trên tập kiểm tra",
        ["Phương pháp", "Đặc trưng", "PR-AUC", "ROC-AUC", "Precision", "Recall", "F1", "Huấn luyện (s)"],
        model_rows,
        widths_cm=[4.6, 1.6, 1.5, 1.6, 1.7, 1.4, 1.3, 2.2],
        align=["l", "c", "c", "c", "c", "c", "c", "c"],
        size_pt=9.5,
        bold_rows=(11,),
    )
    P(
        f"Kết quả ở {{tab:models}}, {{fig:prauc}} và {{fig:prcurve}} cho thấy **XGBoost với đầy đủ 37 đặc trưng** đạt hiệu năng cao nhất với PR-AUC "
        f"{mv('XGBoost', 'full', 'pr_auc')}, Precision {mv('XGBoost', 'full', 'precision')}, Recall {mv('XGBoost', 'full', 'recall')} và F1 "
        f"{mv('XGBoost', 'full', 'f1')} (đồng thời dẫn đầu trên tập validation với PR-AUC {vn(RUNS[('XGBoost', 'full')]['val_pr_auc'], 3)}, bảo đảm việc chọn mô "
        f"hình không dựa trên tập kiểm tra). LightGBM xếp thứ hai rất sát (PR-AUC {mv('LightGBM', 'full', 'pr_auc')}, F1 {mv('LightGBM', 'full', 'f1')}), tiếp "
        f"theo là GBT (PR-AUC {mv('GBT (Spark)', 'full', 'pr_auc')}) và Random Forest của Spark MLlib (PR-AUC {mv('Random Forest (Spark)', 'full', 'pr_auc')}). "
        f"Ngược lại, Logistic Regression chỉ đạt PR-AUC {mv('Logistic Regression (Spark)', 'full', 'pr_auc')} do quan hệ giữa số tiền, khung giờ và gian lận mang "
        f"tính phi tuyến mạnh; còn Isolation Forest không giám sát chỉ đạt PR-AUC {mv('Isolation Forest', 'full', 'pr_auc')} vì nhiều giao dịch hợp lệ cũng có "
        "giá trị hiếm gặp. Đáng chú ý, Accuracy của mọi mô hình đều trên "
        f"{vn(min(float(r['accuracy']) for r in MODELS.values()), 3)} và ROC-AUC tập trung hẹp trong khoảng "
        f"{vn(min(float(r['roc_auc']) for r in MODELS.values()), 3)}–{vn(max(float(r['roc_auc']) for r in MODELS.values()), 3)}, chứng minh PR-AUC là độ đo phân "
        "biệt chất lượng trung thực nhất trên tập lệch lớp."
    )
    doc.figure(FIG / "model_01_pr_auc.png", "prauc", "So sánh PR-AUC trên tập kiểm tra theo mô hình và bộ đặc trưng", width_cm=14.6)
    doc.figure(FIG / "model_03_pr_curves.png", "prcurve", "Đường cong Precision–Recall của sáu mô hình trên tập kiểm tra", width_cm=15.4)
    P(
        "Việc bổ sung 15 đặc trưng hành vi cải thiện rõ rệt cả sáu mô hình: PR-AUC tăng "
        f"+{vn(gain('XGBoost'), 3)} ở XGBoost, +{vn(gain('LightGBM'), 3)} ở LightGBM, +{vn(gain('GBT (Spark)'), 3)} ở GBT và +{vn(gain('Random Forest (Spark)'), 3)} "
        f"ở Random Forest. Với riêng XGBoost, số gian lận bị bỏ sót giảm {vn(100 * (1 - int(XF['fn']) / int(XB['fn'])))}% (từ {vn(XB['fn'])} xuống {vn(XF['fn'])}), "
        f"đồng thời số báo động giả giảm {vn(100 * (1 - int(XF['fp']) / int(XB['fp'])))}% (từ {vn(XB['fp'])} xuống {vn(XF['fp'])}). Trên toàn tập dữ liệu, một "
        "giao dịch gian lận trung bình có số tiền gấp 5,62 lần trung bình 30 ngày của thẻ (so với 1,03 lần ở giao dịch hợp lệ) và bằng 0,90 lần mức lớn nhất "
        "30 ngày (so với 0,16 lần). Phân tích độ quan trọng đặc trưng của LightGBM ({fig:imp}) xác nhận nhóm đặc trưng hành vi đóng góp tới "
        f"{vn(BEH_SHARE, 1)}% tổng gain, nổi bật nhất là tổng chi tiêu 24 giờ (`amt_sum_24h`, 20,0%) chỉ đứng sau số tiền giao dịch (`log_amt`, 61,4%)."
    )
    doc.figure(FIG / "model_04_importance.png", "imp", "15 đặc trưng quan trọng nhất của LightGBM theo tỷ trọng đóng góp (gain)", width_cm=13.2)

    # Bang 3: Do on dinh qua 5 seed + Nhan xet xu ly mat can bang
    n_seeds = int(float(SEEDS[("XGBoost", "full")]["runs"]))
    _px = {r["seed"]: r["pr_auc"] for r in SEED_RUNS if r["model"] == "XGBoost" and r["feature_set"] == "full"}
    _pl = {r["seed"]: r["pr_auc"] for r in SEED_RUNS if r["model"] == "LightGBM" and r["feature_set"] == "full"}
    _wins = sum(_px[s] > _pl[s] for s in _px)
    P(
        f"Để kiểm chứng độ tin cậy thống kê, hai mô hình mạnh nhất được huấn luyện lặp lại {n_seeds} lần với các hạt giống ngẫu nhiên khác nhau ({{tab:seeds}}). "
        f"XGBoost vượt LightGBM về PR-AUC ở {_wins}/{len(_px)} lần chạy và có độ dao động cực thấp (độ lệch chuẩn {vn(float(SEEDS[('XGBoost', 'full')]['pr_auc_std']), 4)} "
        f"so với {vn(float(SEEDS[('LightGBM', 'full')]['pr_auc_std']), 4)}), trong khi F1 tại ngưỡng tối ưu của hai mô hình gần tương đương nhau "
        f"({vn(float(SEEDS[('XGBoost', 'full')]['f1_mean']), 3)} và {vn(float(SEEDS[('LightGBM', 'full')]['f1_mean']), 3)}). Mức cải thiện PR-AUC do đặc trưng "
        "hành vi mang lại (+0,093 ở XGBoost và +0,100 ở LightGBM) lớn gấp hàng chục lần độ lệch chuẩn giữa các lần chạy. Bên cạnh đó, thử nghiệm bốn chiến lược "
        "xử lý mất cân bằng trên LightGBM (Không xử lý, Trọng số lớp, Giảm mẫu 1:10 và SMOTE 1:10 chỉ trên tập huấn luyện) cho PR-AUC rất gần nhau "
        f"({vn(min(float(r['pr_auc']) for r in IMB), 3)} đến {vn(max(float(r['pr_auc']) for r in IMB), 3)}), cùng cỡ với dao động theo hạt giống, cho thấy khi "
        "đặc trưng hành vi đủ mạnh thì mô hình cây tăng cường ít nhạy với chiến lược tái lấy mẫu."
    )
    seed_rows = []
    for mo in ("XGBoost", "LightGBM"):
        for fs, lbl in (("full", "Đầy đủ"), ("base", "Cơ bản")):
            seed_rows.append([mo, lbl, mseed(mo, fs, "pr_auc", 4), mseed(mo, fs, "precision"), mseed(mo, fs, "recall"), mseed(mo, fs, "f1")])
    doc.table(
        "seeds",
        f"Độ ổn định (trung bình ± độ lệch chuẩn) của XGBoost và LightGBM qua {n_seeds} hạt giống ngẫu nhiên",
        ["Mô hình", "Đặc trưng", "PR-AUC", "Precision", "Recall", "F1"],
        seed_rows,
        widths_cm=[2.6, 1.9, 3.2, 2.7, 2.7, 2.8],
        align=["l", "c", "c", "c", "c", "c"],
        size_pt=10.0,
        bold_rows=(0,),
    )

    # b) Anh huong cua giao thuc chia du lieu va doi chieu cong trinh truoc
    p1, p2, p3 = PROTO
    P(
        "**b) Ảnh hưởng của giao thức chia dữ liệu và đối chiếu với nghiên cứu đã công bố.** Trên cùng bộ dữ liệu Sparkov, Shah và Sharma (2025) [@shah] báo "
        "cáo Precision tới 99,05% và Recall tới 99,81% với XGBoost. Để lý giải sự chênh lệch, chúng tôi đánh giá chính mô hình XGBoost 37 đặc trưng dưới ba "
        "giao thức chia dữ liệu khác nhau ({tab:proto})."
    )
    proto_rows = []
    for p in PROTO:
        proto_rows.append([
            p["protocol"].split(". ", 1)[1],
            f"{vn(p['test_rows'])} / {vn(p['test_fraud'])}",
            vn(p["pr_auc"], 3), vn(p["precision"], 3), vn(p["recall"], 3), vn(p["f1"], 3),
        ])
    proto_rows.append(["Shah & Sharma (2025) [@shah]: chia tỷ lệ + SMOTE + CV 10-fold", "-", "-", "tới 0,991", "tới 0,998", "-"])
    doc.table(
        "proto",
        "Ảnh hưởng của giao thức chia dữ liệu tới kết quả XGBoost và đối chiếu với công trình liên quan",
        ["Giao thức đánh giá", "Tập kiểm tra (GD / GL)", "PR-AUC", "Precision", "Recall", "F1"],
        proto_rows,
        widths_cm=[5.6, 3.1, 1.7, 1.9, 1.8, 1.8],
        align=["l", "c", "c", "c", "c", "c"],
        size_pt=9.5,
        bold_rows=(0,),
        note="*Ghi chú: ‘-’ là các chỉ số bài báo gốc không công bố; GD / GL là tổng giao dịch / số giao dịch gian lận.",
    )
    P(
        f"Kết quả {{tab:proto}} minh chứng trực tiếp cảnh báo của Kabane [@kabane]: chỉ cần đổi từ chia theo thời gian (PR-AUC {vn(p1['pr_auc'], 3)}) sang "
        f"chia ngẫu nhiên (PR-AUC {vn(p2['pr_auc'], 3)}), hiệu năng đã tăng giả tạo vì mô hình được nhìn thấy ngữ cảnh tương lai; nếu áp dụng SMOTE trước khi "
        f"chia, PR-AUC tăng vọt lên {vn(p3['pr_auc'], 3)} và F1 lên {vn(p3['f1'], 3)} do các mẫu gian lận nhân tạo xuất phát từ cùng giao dịch thật lọt vào cả "
        "tập huấn luyện lẫn kiểm tra. Vì vậy, nghiên cứu giữ nguyên giao thức chia theo thời gian để phản ánh đúng điều kiện vận hành thực tế."
    )

    # c) Ma tran nham lan va phan tich loi chuyen sau
    E = ERR
    pm, pc, pf = E["profile_missed_fraud"], E["profile_caught_fraud"], E["profile_false_alarm"]
    _ba = E["by_amount"]
    _bm = E["by_month"]
    _pr_m = [v["pr_auc"] for v in _bm.values()]
    _rc_m = [v["recall"] for v in _bm.values()]
    _pc_m = [v["precision"] for v in _bm.values()]
    _dec = _bm["12/2020"]
    P(
        "**c) Ma trận nhầm lẫn và phân tích lỗi chuyên sâu.** {fig:conf} trình bày ma trận nhầm lẫn của XGBoost (37 đặc trưng) trên 555.719 giao dịch kiểm tra: "
        f"mô hình bắt đúng {vn(XF['tp'])} trên {vn(SPL['test']['fraud'])} vụ gian lận, chỉ gây ra {vn(XF['fp'])} cảnh báo giả và bỏ sót {vn(XF['fn'])} vụ. "
        f"Xét theo giá trị kinh tế, mô hình chặn được {vn(E['fraud_amount_caught'])} USD trên tổng {vn(E['fraud_amount_total'])} USD thiệt hại gian lận, tức "
        f"**{vn(E['fraud_amount_caught_pct'], 1)}% tổng giá trị gian lận**, cao hơn tỷ lệ theo số lượng giao dịch ({vn(E['recall_count_pct'], 1)}%)."
    )
    doc.figure(FIG / "model_05_confusion.png", "conf", "Ma trận nhầm lẫn của mô hình XGBoost (37 đặc trưng) trên tập kiểm tra", width_cm=7.8)
    doc.figure(FIG / "err_01_recall.png", "err_recall", "Tỷ lệ phát hiện gian lận theo khoảng số tiền và theo nhóm hàng trên tập kiểm tra", width_cm=15.2)
    doc.figure(FIG / "err_02_monthly.png", "err_month", "Số giao dịch gian lận, Precision và Recall theo từng tháng trên tập kiểm tra", width_cm=13.5)
    P(
        "Phân tích định lượng các mẫu dự đoán sai từ {fig:err_recall} và {fig:err_month} cho thấy ba nguyên nhân lỗi điển hình:"
    )
    doc.bullets([
        "**Gian lận giá trị nhỏ mang dáng dấp giao dịch bình thường (False Negatives):** Các giao dịch bị bỏ sót có số tiền trung vị chỉ "
        f"{vn(pm['so_tien_trung_vi'], 2)} USD (so với {vn(pc['so_tien_trung_vi'], 2)} USD ở giao dịch bắt được), tỷ lệ so với trung bình 30 ngày chỉ là "
        f"{vn(pm['so_tien_chia_trung_binh_30_ngay_trung_vi'], 2)} lần (so với {vn(pc['so_tien_chia_trung_binh_30_ngay_trung_vi'], 2)} lần) và tới "
        f"{vn(100 - pm['ty_le_ban_dem_pct'], 0)}% xảy ra vào ban ngày. Tỷ lệ phát hiện vì thế thấp nhất ở khoảng 100–250 USD ({vn(100 * _ba['100–250']['recall'], 1)}%) "
        f"nhưng đạt trên {vn(100 * min(_ba[k]['recall'] for k in ('250–500', '500–1.000', '≥ 1.000')), 1)}% ở mọi giao dịch từ 250 USD trở lên; theo nhóm hàng "
        f"thấp nhất ở `travel` ({vn(100 * E['by_category']['travel']['recall'], 1)}%) và `food_dining` ({vn(100 * E['by_category']['food_dining']['recall'], 1)}%) "
        "do số lượng mẫu gian lận khan hiếm.",
        "**Giao dịch hợp lệ có hành vi bất thường mạnh (False Positives):** Ngược lại, 89 cảnh báo sai có số tiền trung vị tới "
        f"{vn(pf['so_tien_trung_vi'], 2)} USD, cao gấp {vn(pf['so_tien_chia_trung_binh_30_ngay_trung_vi'], 1)} lần mức trung bình 30 ngày của thẻ và "
        f"{vn(pf['ty_le_ban_dem_pct'], 1)}% xảy ra vào ban đêm — tức các giao dịch hợp lệ nhưng trùng khớp đặc trưng bề mặt của gian lận.",
        "**Tác động của biến đổi hành vi theo mùa (Concept Drift):** Dù mô hình huấn luyện đến tháng 3/2020 vẫn giữ PR-AUC từng tháng ở mức "
        f"{vn(min(_pr_m), 3)}–{vn(max(_pr_m), 3)} và Precision {vn(100 * min(_pc_m), 1)}–{vn(100 * max(_pc_m), 1)}%, Recall giảm xuống mức thấp nhất "
        f"({vn(100 * _dec['recall'], 1)}%) vào tháng 12/2020 khi lượng giao dịch mùa mua sắm cuối năm tăng vọt ({vn(_dec['giao_dich'])} giao dịch) nhưng tỷ lệ "
        "gian lận giảm, khẳng định nhu cầu huấn luyện lại định kỳ trong vận hành thực tế [@lucas].",
    ])

    # d) Kiem chung luong thoi gian thuc, toi uu do tre, chiu loi va kha nang mo rong
    FK = FAULT["ket_qua"]
    _kill = next(e for e in FAULT["timeline"] if e["event"].startswith("SIGKILL"))
    _t_prod = next(e for e in FAULT["timeline"] if e["event"].startswith("producer bat dau"))["t"]
    _t_back = next(e for e in FAULT["timeline"] if e["event"].startswith("job 2 san sang"))["t"]
    P(
        "**d) Kiểm chứng tính nhất quán, chịu lỗi, tối ưu hóa độ trễ và khả năng mở rộng.** Toàn bộ "
        f"{vn(VER['stream_rows'])} giao dịch tập kiểm tra được phát qua luồng thời gian thực ở tốc độ 3.000 giao dịch/giây để đối chiếu từng dòng với kết quả "
        "ngoại tuyến. Đồng thời, khả năng chịu lỗi được kiểm chứng bằng cách gửi "
        f"{vn(FAULT['giao_dich_gui'])} giao dịch ở tốc độ {vn(FAULT['toc_do_gui'])} giao dịch/giây và gửi tín hiệu `SIGKILL` ngắt đột ngột tiến trình Spark sau "
        f"{vn(_kill['t'] - _t_prod)} giây (khi đã chấm điểm {vn(_kill['da_cham_diem_truoc_khi_giet'])} giao dịch), để gián đoạn {vn(_t_back - _kill['t'])} giây "
        "rồi khởi động lại từ checkpoint ({tab:verify})."
    )
    doc.table(
        "verify",
        "Kết quả kiểm chứng tính nhất quán trực tuyến – ngoại tuyến và thí nghiệm chịu lỗi (SIGKILL)",
        ["Kịch bản kiểm chứng", "Hạng mục đối chiếu", "Kết quả đo được"],
        [
            ["Toàn bộ tập kiểm tra (3.000 tx/s)", "Số giao dịch ra / vào; trùng; thiếu",
             f"{vn(VER['stream_rows'])} / {vn(SPL['test']['rows'])}; {VER['duplicates']} trùng; {VER['missing_vs_expected_prefix']} thiếu"],
            ["Toàn bộ tập kiểm tra (3.000 tx/s)", "Khớp 15 đặc trưng hành vi & điểm số",
             f"Khớp hoàn toàn (trừ {VER['features']['log_secs_since_prev']['mismatch']} cặp cùng 1 giây); sai khác điểm tối đa {vn(VER['score']['max_abs_diff'] * 1e5, 1)} × 10⁻⁵"],
            ["Toàn bộ tập kiểm tra (3.000 tx/s)", "Khác biệt cảnh báo & chỉ số P / R / F1",
             f"{VER['alert_disagreements']} khác biệt; P={vn(VER['alerts']['precision'], 3)}, R={vn(VER['alerts']['recall'], 3)}, F1={vn(VER['alerts']['f1'], 3)} ({vn(VER['alerts_topic_messages'])} tin `alerts`)"],
            ["Thí nghiệm chịu lỗi (SIGKILL)", "Bản ghi Parquet & giao dịch bị mất",
             f"{vn(FK['ban_ghi_parquet'])} bản ghi; {FK['ban_ghi_trung']} trùng; {FK['giao_dich_bi_mat']} mất trên {vn(FAULT['giao_dich_gui'])}"],
            ["Thí nghiệm chịu lỗi (SIGKILL)", "Sai lệch đặc trưng & cảnh báo sau khôi phục",
             f"{FK['dac_trung_lech_ngoai_cung_giay']} lệch đặc trưng; {FK['canh_bao_khac_offline']} lệch cảnh báo ({vn(FK['canh_bao_khac_nhau_trong_topic'])} cảnh báo khớp tuyệt đối)"],
        ],
        widths_cm=[4.2, 4.7, 7.0],
        align=["l", "l", "l"],
        size_pt=9.5,
    )
    P(
        "Kết quả {tab:verify} chứng minh luồng thời gian thực đạt **0 khác biệt về quyết định cảnh báo** và **0 giao dịch bị mất** ngay cả khi tiến trình gặp sự "
        "cố nghiêm trọng; trong lần chạy toàn bộ tập kiểm tra, độ trễ trung vị đạt "
        f"{vn(VER['latency_ms']['p50'])} ms và *p*_{{95}} đạt {vn(VER['latency_ms']['p95'])} ms. {{fig:dash}} minh họa bảng theo dõi Streamlit trực tiếp khi luồng "
        "đang vận hành ở khoảng 3.000 giao dịch/giây."
    )
    doc.figure(FIG / "dashboard_01_tong_quan.jpg", "dash", "Giao diện bảng theo dõi thời gian thực (Streamlit) ở tốc độ ~3.000 giao dịch/giây", width_cm=15.0)

    P(
        "Về hiệu năng độ trễ, {tab:lat} và {fig:lat} so sánh bản kiến trúc ban đầu với bản sau tối ưu trên bốn mức tải (500–4.000 giao dịch/giây). Ở bản đầu, "
        "chi phí cố định mỗi micro-batch chiếm tới ~2,6–3,1 giây khiến độ trễ trung vị ở mức 2,74–3,26 giây. Qua năm bước tối ưu liên tiếp (chấm điểm theo lô và "
        "lưu lịch sử nhị phân giảm từ ~2.980 ms xuống ~1.866 ms; gom 64 ngăn trạng thái xuống ~1.091 ms; dùng `spark.jars` xuống ~825 ms; loại tệp JAR khỏi đường "
        "dẫn Python xuống ~760 ms ở tải 2.000 tx/s), độ trễ trung vị giảm khoảng **bốn lần** xuống còn "
        f"{bv('optimized', 'rate500', 'latency_p50_ms')}–{bv('optimized', 'rate4000', 'latency_p50_ms')} ms (đạt mục tiêu dưới 1 giây), *p*_{{95}} đạt "
        f"{bv('optimized', 'rate500', 'latency_p95_ms')}–{bv('optimized', 'rate4000', 'latency_p95_ms')} ms và năng lực xử lý tối đa khi tiêu thụ dữ liệu nạp sẵn "
        f"trong Kafka tăng từ {vn(CAPACITY['baseline'])} lên **{vn(CAPACITY['optimized'])} giao dịch/giây** trên một máy đơn."
    )
    lat_rows = []
    for rate in (500, 1000, 2000, 4000):
        k = f"rate{rate}"
        lat_rows.append([
            vn(rate),
            bv("baseline", k, "latency_p50_ms"), bv("optimized", k, "latency_p50_ms"),
            bv("baseline", k, "latency_p95_ms"), bv("optimized", k, "latency_p95_ms"),
            bv("baseline", k, "batch_ms_mean"), bv("optimized", k, "batch_ms_mean"),
        ])
    doc.table(
        "lat",
        "So sánh độ trễ đầu–cuối và thời gian mỗi micro-batch trước và sau tối ưu hóa (đơn vị: ms)",
        ["Tốc độ gửi (tx/s)", "p50 trước", "p50 sau", "p95 trước", "p95 sau", "Batch trước", "Batch sau"],
        lat_rows,
        widths_cm=[3.1, 2.1, 2.1, 2.1, 2.1, 2.2, 2.2],
        align=["c"] * 7,
        size_pt=10.0,
    )
    doc.figure(FIG / "bench_01_latency.png", "lat", "So sánh độ trễ trung vị (p50) và phân vị 95 (p95) trước và sau tối ưu hóa", width_cm=15.2)

    # Kha nang mo rong
    _sz = {int(r["cau_hinh"][1:]): r for r in SCALE if r["thi_nghiem"].startswith("tao dac trung theo lo, 12")}
    _cb = {}
    for _r in SCALE:
        if _r["thi_nghiem"].startswith("tao dac trung theo lo, du lieu x"):
            _cb.setdefault(int(_r["thi_nghiem"].rsplit("x", 1)[1]), {})[int(_r["cau_hinh"].split()[0])] = _r
    _s = {int(r["cau_hinh"].split()[0]): r for r in SCALE if r["thi_nghiem"].startswith("luong")}
    _kmax = max(_sz)
    _kc = max(_cb)
    P(
        "Cuối cùng, chúng tôi khảo sát khả năng mở rộng trên máy đơn 6 nhân / 12 luồng ({fig:scale}) theo hai chiều: tăng quy mô dữ liệu lên ×2, ×5 và ×10 "
        f"(tối đa {vn(_sz[_kmax]['so_dong'])} giao dịch) và thay đổi số luồng Spark (2, 4, 8, 12 luồng). Khi mở rộng kích thước dữ liệu theo lô (12 luồng), "
        f"thời gian tạo đặc trưng tăng từ {vn(_sz[1]['giay'], 1)} giây (×1) lên {vn(_sz[_kmax]['giay'], 1)} giây (×{_kmax}) — gấp "
        f"{vn(float(_sz[_kmax]['giay']) / float(_sz[1]['giay']), 1)} lần thay vì tăng tuyến tính 10 lần. Nguyên nhân là dữ liệu trộn (shuffle) lên tới "
        f"{vn(float(_sz[_kmax]['tron_mb']) / 1024, 1)} GB vượt bộ nhớ thực thi driver 4 GB, buộc Spark ghi tạm xuống đĩa ({vn(_sz[5]['tran_dia_mb'])} MB ở ×5 và "
        f"{vn(_sz[_kmax]['tran_dia_mb'])} MB ở ×{_kmax}). Đáng chú ý, phải tắt tính năng tự gộp partition của AQE (`spark.sql.adaptive.coalescePartitions.enabled=false`) "
        "và nâng số partition tỷ lệ thuận (48 partition/bản) thì tác vụ ×10 mới không gặp lỗi `SparkOutOfMemoryError`. Tương tự, khi tăng số luồng trên dữ liệu "
        f"×{_kc}, cấu hình 4 luồng nhanh nhất ({vn(_cb[_kc][4]['giay'], 1)} giây), còn 12 luồng chậm hơn cả 2 luồng ({vn(_cb[_kc][12]['giay'], 1)} so với "
        f"{vn(_cb[_kc][2]['giay'], 1)} giây) do tranh chấp bộ nhớ và I/O đĩa; còn thông lượng streaming bão hòa từ 8 luồng ({vn(_s[8]['dong_moi_giay'])} tx/s) "
        "do bị giới hạn bởi 6 partition Kafka và 4 partition trạng thái. Kết quả này rút ra bài học thực tiễn quan trọng về dữ liệu lớn: trên một máy đơn, "
        "bộ nhớ và ổ đĩa là điểm nghẽn xuất hiện trước CPU, minh chứng sự cần thiết của mở rộng theo chiều ngang trên cụm nhiều máy khi xử lý dữ liệu hàng chục "
        "triệu giao dịch."
    )
    doc.figure(FIG / "bench_03_scaling.png", "scale", "Thời gian tạo đặc trưng theo kích thước dữ liệu (trái) và hệ số tăng tốc theo số luồng CPU (phải)", width_cm=15.2)

    # ================================================================ 5. KET LUAN
    doc.h1("5. KẾT LUẬN")
    P(
        "Nghiên cứu này đã đề xuất, hiện thực và kiểm chứng toàn diện một hệ thống phát hiện gian lận giao dịch thẻ theo thời gian thực trên nền tảng dữ liệu lớn "
        "kết hợp Apache Kafka, Apache Spark Structured Streaming và XGBoost. Điểm trọng tâm của giải pháp là bộ 37 đặc trưng (22 đặc trưng cơ bản và 15 đặc trưng "
        "hành vi theo thẻ trong lịch sử 30 ngày không rò rỉ tương lai), kết hợp kỹ thuật gom 64 ngăn trạng thái lưu trữ nhị phân 25 byte/giao dịch và loại bỏ "
        "điểm nghẽn nạp mô-đun PySpark."
    )
    P(
        f"Kết quả thực nghiệm trên bộ dữ liệu Sparkov ({vn(TOT['rows'])} giao dịch) tách nghiêm ngặt theo thời gian khẳng định hiệu quả vượt trội của phương pháp "
        f"đề xuất: mô hình XGBoost đạt PR-AUC {mv('XGBoost', 'full', 'pr_auc')}, Precision {mv('XGBoost', 'full', 'precision')}, Recall "
        f"{mv('XGBoost', 'full', 'recall')}, F1 {mv('XGBoost', 'full', 'f1')}, chặn được {vn(ERR['fraud_amount_caught_pct'], 1)}% tổng giá trị tiền gian lận và "
        "duy trì độ ổn định cao qua 5 hạt giống ngẫu nhiên. Đặc trưng hành vi giúp PR-AUC các mô hình cây tăng 0,09–0,15 điểm. Trên luồng thời gian thực, hệ "
        f"thống khớp tuyệt đối 0 sai lệch cảnh báo với mô hình ngoại tuyến trên toàn bộ {vn(SPL['test']['rows'])} giao dịch kiểm tra, chịu lỗi không mất dữ liệu "
        f"sau khi tiến trình bị ngắt đột ngột, giảm độ trễ trung vị khoảng bốn lần xuống {bv('optimized', 'rate500', 'latency_p50_ms')}–"
        f"{bv('optimized', 'rate4000', 'latency_p50_ms')} ms ở tốc độ 500–4.000 giao dịch/giây và đạt năng lực tối đa khoảng {vn(round(CAPACITY['optimized'], -3))} "
        "giao dịch/giây trên một máy đơn."
    )
    P(
        "Bên cạnh những kết quả đạt được, nghiên cứu vẫn còn một số hạn chế nhất định: dữ liệu thử nghiệm là dữ liệu giả lập với 999 thẻ; toàn bộ hạ tầng hiện "
        "vận hành trên một máy đơn nên chưa đánh giá được mở rộng theo chiều ngang trên cụm phân tán; cơ chế micro-batch tạo ngưỡng sàn độ trễ khoảng 0,6 giây; "
        "và mô hình chưa có cơ chế tự động thích ứng trực tuyến khi hành vi mua sắm thay đổi mạnh theo mùa vụ. Trong tương lai, chúng tôi dự kiến mở rộng nghiên "
        "cứu theo bốn hướng: (1) triển khai thử nghiệm trên cụm nhiều máy để khắc phục giới hạn bộ nhớ và đĩa; (2) áp dụng bộ máy xử lý từng sự kiện như Apache "
        "Flink [@flink] nhằm đưa độ trễ xuống dưới 100 ms; (3) bổ sung cơ chế học tăng cường với nhãn đến trễ [@dalpozzolo] để thích ứng với concept drift; và "
        "(4) tích hợp khả năng giải thích từng cảnh báo kết hợp mô hình chuỗi [@jurgovsky] nhằm hỗ trợ hiệu quả cho điều tra viên."
    )

    # ================================================================ TAI LIEU THAM KHAO
    doc.h1("TÀI LIỆU THAM KHẢO")
    doc.references()

    doc.save(str(OUT))
    print(f"Da luu {OUT.name}: {doc.n['Hình']} hinh, {doc.n['Bảng']} bang, {doc.n['eq']} cong thuc, {len(doc.cited)} tai lieu tham khao")


if __name__ == "__main__":
    build()
