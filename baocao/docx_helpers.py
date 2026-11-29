"""Cong cu dung bao cao Word tu file mau MauBaocaoBigData.docx (python-docx + lxml).

Giu nguyen trang bia, style, dau trang cua mau; sinh phan con lai bang code:
tieu de, doan van, danh sach, bang, hinh, cong thuc (Equation cua Word), so do ve bang hinh khoi cua Word,
muc luc va danh muc hinh/bang (truong TOC, Word tu cap nhat so trang).
"""
import copy
import re

from docx import Document
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_TAB_ALIGNMENT
from docx.oxml import parse_xml
from docx.oxml.ns import qn
from docx.shared import Cm, Pt, Twips
from lxml import etree

W = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"
M = "http://schemas.openxmlformats.org/officeDocument/2006/math"
NSDECL = (
    f'xmlns:w="{W}" xmlns:m="{M}" '
    'xmlns:wp="http://schemas.openxmlformats.org/drawingml/2006/wordprocessingDrawing" '
    'xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main" '
    'xmlns:wpg="http://schemas.microsoft.com/office/word/2010/wordprocessingGroup" '
    'xmlns:wps="http://schemas.microsoft.com/office/word/2010/wordprocessingShape" '
    'xmlns:mc="http://schemas.openxmlformats.org/markup-compatibility/2006"'
)
TEXT_WIDTH = 9121          # do rong vung chu cua mau (twips): 12240 - 1985 - 1134
BODY, H0, H1, H2, H3 = "Nội dung văn bản", "Chương", "Tiểu mục cấp 1", "Tiểu mục cấp 2", "Tiểu mục cấp 3"
MONO = "Courier New"
_INLINE = re.compile(r"(\*\*.+?\*\*|\*.+?\*|`.+?`)")


def esc(s: str) -> str:
    return s.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


# ---------------------------------------------------------------- cong thuc (OMML)
def mr(text: str, plain: bool = False) -> str:
    """Mot doan ky tu trong cong thuc; plain=True: chu dung (ten ham, chu thuong), mac dinh la chu nghieng."""
    sty = '<m:rPr><m:sty m:val="p"/></m:rPr>' if plain else ""
    return (f'<m:r>{sty}<w:rPr><w:rFonts w:ascii="Cambria Math" w:hAnsi="Cambria Math"/><w:sz w:val="26"/><w:szCs w:val="26"/></w:rPr>'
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


# ---------------------------------------------------------------- so do (hinh khoi cua Word)
def _emu(cm: float) -> int:
    return int(round(cm * 360000))


def _txbx(lines, size_pt=10, bold_first=False, align="center"):
    paras = []
    for i, line in enumerate(lines):
        b = "<w:b/>" if (bold_first and i == 0) else ""
        paras.append(
            f'<w:p><w:pPr><w:spacing w:after="0" w:line="240" w:lineRule="auto"/><w:jc w:val="{align}"/></w:pPr>'
            f'<w:r><w:rPr><w:rFonts w:ascii="Times New Roman" w:hAnsi="Times New Roman" w:cs="Times New Roman"/>{b}'
            f'<w:color w:val="000000"/><w:sz w:val="{int(size_pt * 2)}"/><w:szCs w:val="{int(size_pt * 2)}"/></w:rPr>'
            f'<w:t xml:space="preserve">{esc(line)}</w:t></w:r></w:p>'
        )
    return "".join(paras)


class Diagram:
    """So do gom cac hinh khoi (hop chu, mui ten) cua Word, chen noi dong; toa do tinh bang cm."""

    def __init__(self, width_cm: float, height_cm: float):
        self.w, self.h, self.shapes, self._id = width_cm, height_cm, [], 100

    def _next(self):
        self._id += 1
        return self._id

    def box(self, x, y, w, h, lines, bold_first=False, size_pt=10, dashed=False, anchor="ctr", border=True, align="center"):
        i = self._next()
        dash = '<a:prstDash val="dash"/>' if dashed else ""
        ln = f'<a:ln w="9525"><a:solidFill><a:srgbClr val="000000"/></a:solidFill>{dash}</a:ln>' if border else "<a:ln><a:noFill/></a:ln>"
        fill = '<a:solidFill><a:srgbClr val="FFFFFF"/></a:solidFill>' if border else "<a:noFill/>"
        self.shapes.append(
            f'<wps:wsp><wps:cNvPr id="{i}" name="Hop {i}"/><wps:cNvSpPr/>'
            f'<wps:spPr><a:xfrm><a:off x="{_emu(x)}" y="{_emu(y)}"/><a:ext cx="{_emu(w)}" cy="{_emu(h)}"/></a:xfrm>'
            f'<a:prstGeom prst="rect"><a:avLst/></a:prstGeom>{fill}{ln}</wps:spPr>'
            f'<wps:txbx><w:txbxContent>{_txbx(lines, size_pt, bold_first, align)}</w:txbxContent></wps:txbx>'
            f'<wps:bodyPr rot="0" vert="horz" wrap="square" lIns="36000" tIns="18000" rIns="36000" bIns="18000" anchor="{anchor}" anchorCtr="0"><a:noAutofit/></wps:bodyPr></wps:wsp>'
        )

    def label(self, x, y, w, h, text, bold=True, size_pt=10, align="left"):
        self.box(x, y, w, h, [text], bold_first=bold, size_pt=size_pt, border=False, align=align)

    def arrow(self, x1, y1, x2, y2):
        i = self._next()
        flip = (' flipH="1"' if x2 < x1 else "") + (' flipV="1"' if y2 < y1 else "")
        self.shapes.append(
            f'<wps:wsp><wps:cNvPr id="{i}" name="Mui ten {i}"/><wps:cNvCnPr/>'
            f'<wps:spPr><a:xfrm{flip}><a:off x="{_emu(min(x1, x2))}" y="{_emu(min(y1, y2))}"/>'
            f'<a:ext cx="{_emu(abs(x2 - x1))}" cy="{_emu(abs(y2 - y1))}"/></a:xfrm>'
            f'<a:prstGeom prst="straightConnector1"><a:avLst/></a:prstGeom>'
            f'<a:ln w="12700"><a:solidFill><a:srgbClr val="000000"/></a:solidFill><a:tailEnd type="triangle" w="med" len="med"/></a:ln></wps:spPr>'
            f"<wps:bodyPr/></wps:wsp>"
        )

    def xml(self, name: str) -> str:
        cx, cy = _emu(self.w), _emu(self.h)
        return (
            f'<w:r {NSDECL}><mc:AlternateContent><mc:Choice Requires="wpg"><w:drawing>'
            f'<wp:inline distT="0" distB="0" distL="0" distR="0"><wp:extent cx="{cx}" cy="{cy}"/><wp:effectExtent l="0" t="0" r="0" b="0"/>'
            f'<wp:docPr id="900" name="{esc(name)}"/><wp:cNvGraphicFramePr/>'
            f'<a:graphic><a:graphicData uri="http://schemas.microsoft.com/office/word/2010/wordprocessingGroup">'
            f'<wpg:wgp><wpg:cNvGrpSpPr/><wpg:grpSpPr><a:xfrm><a:off x="0" y="0"/><a:ext cx="{cx}" cy="{cy}"/>'
            f'<a:chOff x="0" y="0"/><a:chExt cx="{cx}" cy="{cy}"/></a:xfrm></wpg:grpSpPr>'
            + "".join(self.shapes)
            + "</wpg:wgp></a:graphicData></a:graphic></wp:inline></w:drawing></mc:Choice></mc:AlternateContent></w:r>"
        )


# ---------------------------------------------------------------- bao cao
class Report:
    def __init__(self, template: str, chapter: int = 1):
        self.doc = Document(template)
        self.body = self.doc.element.body
        self.chapter = chapter
        self.n = {"Hình": 0, "Bảng": 0, "eq": 0}
        self.placed = {}
        self.labels = {}                      # khoa -> "Hinh 1.3" / "Bang 1.2" / "(1.4)"
        self.bib = {}                         # khoa -> noi dung tai lieu tham khao
        self.cited = []                       # cac khoa theo thu tu duoc trich dan lan dau
        self._bullet_abs = self._add_abstract_num("bullet", "–")
        self._dec_abs = self._add_abstract_num("decimal", "%1.")
        self._ref_abs = self._add_abstract_num("decimal", "[%1]", left=567, hanging=567)

    # ---- danh so
    def _add_abstract_num(self, fmt, text, left=1004, hanging=284) -> int:
        numbering = self.doc.part.numbering_part.element
        ids = [int(a.get(qn("w:abstractNumId"))) for a in numbering.findall(qn("w:abstractNum"))]
        new_id = max(ids + [0]) + 1
        font = '<w:rPr><w:rFonts w:ascii="Times New Roman" w:hAnsi="Times New Roman" w:hint="default"/></w:rPr>' if fmt == "bullet" else ""
        el = parse_xml(
            f'<w:abstractNum {NSDECL} w:abstractNumId="{new_id}"><w:multiLevelType w:val="hybridMultilevel"/>'
            f'<w:lvl w:ilvl="0"><w:start w:val="1"/><w:numFmt w:val="{fmt}"/><w:lvlText w:val="{text}"/><w:lvlJc w:val="left"/>'
            f'<w:pPr><w:ind w:left="{left}" w:hanging="{hanging}"/></w:pPr>{font}</w:lvl></w:abstractNum>'
        )
        nums = numbering.findall(qn("w:num"))
        (nums[0].addprevious(el) if nums else numbering.append(el))
        return new_id

    def _new_num(self, abstract_id: int) -> int:
        numbering = self.doc.part.numbering_part.element
        ids = [int(n.get(qn("w:numId"))) for n in numbering.findall(qn("w:num"))]
        new_id = max(ids + [0]) + 1
        el = parse_xml(f'<w:num {NSDECL} w:numId="{new_id}"><w:abstractNumId w:val="{abstract_id}"/>'
                       f'<w:lvlOverride w:ilvl="0"><w:startOverride w:val="1"/></w:lvlOverride></w:num>')
        nums = numbering.findall(qn("w:num"))
        nums[-1].addnext(el) if nums else numbering.append(el)
        return new_id

    def reserve(self, kind: str, key: str) -> str:
        """Cap so truoc cho hinh/bang/cong thuc de phan chu co the nhac toi truoc khi no xuat hien."""
        self.n[kind] += 1
        label = f"({self.chapter}.{self.n['eq']})" if kind == "eq" else f"{kind} {self.chapter}.{self.n[kind]}"
        self.labels[key] = label
        return label

    def ref(self, key: str) -> str:
        return self.labels[key]

    def fmt(self, text: str) -> str:
        """Thay cac ky hieu trong chu: {fig:k} {tab:k} {eq:k} -> so hinh/bang/cong thuc; [@a,@b] -> [3, 4].

        So duoc cap theo thu tu nhac toi lan dau, nen tai lieu tham khao luon duoc danh so tang dan trong bao cao.
        """
        kinds = {"fig": "Hình", "tab": "Bảng", "eq": "eq"}

        def label(m):
            kind, key = kinds[m.group(1)], m.group(2)
            return self.labels.get(key) or self.reserve(kind, key)

        def cite(m):
            nums = []
            for key in (k.strip().lstrip("@") for k in m.group(1).split(",")):
                if key not in self.bib:
                    raise KeyError(f"chua khai bao tai lieu '{key}'")
                if key not in self.cited:
                    self.cited.append(key)
                nums.append(self.cited.index(key) + 1)
            return "[" + ", ".join(str(n) for n in nums) + "]"

        text = re.sub(r"\{(fig|tab|eq):([a-z0-9_]+)\}", label, text)
        return re.sub(r"\[((?:@[a-z0-9_]+)(?:\s*,\s*@[a-z0-9_]+)*)\]", cite, text)

    def append_elements(self, elements):
        """Dua lai cac phan tu giu tu file mau vao cuoi than van ban (truoc sectPr cuoi)."""
        last = self.body[-1]
        for el in elements:
            last.addprevious(el)

    # ---- van ban
    def _runs(self, p, text, size=None, bold=None, italic=None):
        text = self.fmt(text)
        for part in _INLINE.split(text):
            if not part:
                continue
            b, i, mono = bold, italic, False
            if part.startswith("**") and part.endswith("**"):
                part, b = part[2:-2], True
            elif part.startswith("`") and part.endswith("`"):
                part, mono = part[1:-1], True
            elif part.startswith("*") and part.endswith("*"):
                part, i = part[1:-1], True
            r = p.add_run(part)
            if b is not None:
                r.bold = b
            if i is not None:
                r.italic = i
            if mono:
                r.font.name = MONO
                r._r.rPr.rFonts.set(qn("w:cs"), MONO)
                r.font.size = Pt((size or 13) - 1.5)
            elif size:
                r.font.size = Pt(size)
        return p

    def para(self, text="", style=BODY, align=None, size=None, bold=None, italic=None, indent=True, keep_next=False, space_after=None, space_before=None):
        p = self.doc.add_paragraph(style=self.doc.styles[style])
        self._runs(p, text, size, bold, italic)
        if align is not None:
            p.alignment = align
        if not indent:
            p.paragraph_format.first_line_indent = Cm(0)
        if keep_next:
            p.paragraph_format.keep_with_next = True
        if space_after is not None:
            p.paragraph_format.space_after = Pt(space_after)
        if space_before is not None:
            p.paragraph_format.space_before = Pt(space_before)
        return p

    def heading(self, level: int, text: str, center=False, page_break=False):
        p = self.doc.add_paragraph(style=self.doc.styles[[H0, H1, H2, H3][level]])
        p.add_run(text)
        pf = p.paragraph_format
        pf.keep_with_next = True
        pf.space_before, pf.space_after = Pt(0 if level == 0 else 6), Pt(6 if level == 0 else 3)
        if center:
            p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        if page_break:
            pf.page_break_before = True
        return p

    def _list(self, items, abstract_id, left, hanging):
        num_id = self._new_num(abstract_id)
        for it in items:
            p = self.doc.add_paragraph(style=self.doc.styles[BODY])
            self._runs(p, it)
            pPr = p._p.get_or_add_pPr()
            pPr.append(parse_xml(f'<w:numPr {NSDECL}><w:ilvl w:val="0"/><w:numId w:val="{num_id}"/></w:numPr>'))
            pf = p.paragraph_format
            pf.left_indent, pf.first_line_indent = Twips(left), Twips(-hanging)

    def bullets(self, items):
        self._list(items, self._bullet_abs, 1004, 284)

    def numbered(self, items):
        self._list(items, self._dec_abs, 1004, 284)

    def references(self):
        """Danh muc tai lieu tham khao theo dung thu tu da trich dan trong bao cao."""
        missing = [k for k in self.bib if k not in self.cited]
        if missing:
            raise ValueError(f"tai lieu chua duoc trich dan trong bao cao: {missing}")
        self._list([self.bib[k] for k in self.cited], self._ref_abs, 567, 567)

    def code(self, lines, size=10):
        """Khoi lenh / ma nguon: chu don cach, khong thut dong."""
        for k, line in enumerate(lines):
            p = self.doc.add_paragraph(style=self.doc.styles["Normal"])
            r = p.add_run(line)
            r.font.name, r.font.size = MONO, Pt(size)
            r._r.rPr.rFonts.set(qn("w:cs"), MONO)
            pf = p.paragraph_format
            pf.left_indent, pf.space_after = Cm(0.75), Pt(6 if k == len(lines) - 1 else 0)

    def page_break(self):
        self.doc.add_page_break()

    # ---- truong (field)
    @staticmethod
    def _field(p, instr: str, placeholder: str = ""):
        for xml in (
            f'<w:r {NSDECL}><w:fldChar w:fldCharType="begin" w:dirty="true"/></w:r>',
            f'<w:r {NSDECL}><w:instrText xml:space="preserve"> {esc(instr)} </w:instrText></w:r>',
            f'<w:r {NSDECL}><w:fldChar w:fldCharType="separate"/></w:r>',
            f'<w:r {NSDECL}><w:t xml:space="preserve">{esc(placeholder)}</w:t></w:r>',
            f'<w:r {NSDECL}><w:fldChar w:fldCharType="end"/></w:r>',
        ):
            p._p.append(parse_xml(xml))

    def toc(self):
        p = self.doc.add_paragraph(style=self.doc.styles["toc 1"])
        self._field(p, 'TOC \\h \\z \\t "Chương,1,Tiểu mục cấp 1,2,Tiểu mục cấp 2,3,Tiểu mục cấp 3,4"', "Mục lục sẽ được Word cập nhật.")

    def list_of(self, kind: str):
        p = self.doc.add_paragraph(style=self.doc.styles["table of figures"])
        self._field(p, f'TOC \\h \\z \\c "{kind}"', "Danh mục sẽ được Word cập nhật.")

    def caption(self, kind: str, key: str, text: str, keep_next=False):
        """Chu thich 'Hinh 1.n: ...' / 'Bang 1.n: ...' co truong SEQ de Word lap danh muc."""
        label = self.labels.get(key) or self.reserve(kind, key)
        self._check_order(kind, label)
        number = label.split(".")[-1]
        text = self.fmt(text)
        p = self.doc.add_paragraph(style=self.doc.styles["caption"])
        p.add_run(f"{kind} {self.chapter}.")
        self._field(p, f"SEQ {kind} \\* ARABIC", number)
        p.add_run(f": {text}")
        pf = p.paragraph_format
        pf.keep_with_next = keep_next
        pf.space_before, pf.space_after = Pt(6 if kind == "Bảng" else 3), Pt(6 if kind == "Bảng" else 10)
        return p

    # ---- hinh, bang, cong thuc, so do
    def figure(self, path: str, key: str, caption: str, width_cm: float = 15.5):
        p = self.doc.add_paragraph(style=self.doc.styles["Normal"])
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p.paragraph_format.keep_with_next = True
        p.paragraph_format.space_before = Pt(6)
        p.add_run().add_picture(path, width=Cm(width_cm))
        self.caption("Hình", key, caption)

    def diagram(self, dg: Diagram, key: str, caption: str):
        p = self.doc.add_paragraph(style=self.doc.styles["Normal"])
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p.paragraph_format.keep_with_next = True
        p.paragraph_format.space_before = Pt(6)
        p._p.append(parse_xml(dg.xml(caption)))
        self.caption("Hình", key, caption)

    def equation(self, key: str, omml: str):
        """Cong thuc go bang Equation cua Word, canh giua, so (1.n) sat le phai.

        Dat trong bang 3 cot khong vien de cong thuc dung rieng 1 doan: Word chi ve phan so, tong... o co day du
        khi cong thuc khong chung dong voi chu khac.
        """
        label = self.labels.get(key) or self.reserve("eq", key)
        self._check_order("eq", label)
        side = 1100
        t = self.doc.add_table(rows=1, cols=3)
        t.alignment = WD_TABLE_ALIGNMENT.CENTER
        t.autofit = False
        tblPr = t._tbl.tblPr
        tblPr.append(parse_xml(
            f'<w:tblBorders {NSDECL}>' + "".join(f'<w:{s} w:val="nil"/>' for s in ("top", "left", "bottom", "right", "insideH", "insideV")) + "</w:tblBorders>"))
        for ci, wdt in enumerate((side, TEXT_WIDTH - 2 * side, side)):
            cell = t.cell(0, ci)
            cell.width = Twips(wdt)
            cell._tc.get_or_add_tcPr().append(parse_xml(f'<w:vAlign {NSDECL} w:val="center"/>'))
            p = cell.paragraphs[0]
            p.style = self.doc.styles["Normal"]
            p.paragraph_format.space_before, p.paragraph_format.space_after = Pt(4), Pt(4)
        t.cell(0, 1).paragraphs[0]._p.append(parse_xml(
            f'<m:oMathPara {NSDECL}><m:oMathParaPr><m:jc m:val="center"/></m:oMathParaPr><m:oMath>{omml}</m:oMath></m:oMathPara>'))
        right = t.cell(0, 2).paragraphs[0]
        right.alignment = WD_ALIGN_PARAGRAPH.RIGHT
        right.add_run(label).font.size = Pt(13)
        self._spacer()
        return t

    def _spacer(self):
        """Doan rat thap ngan cach 2 bang lien nhau (Word tu gop cac bang dung sat nhau)."""
        sp = self.doc.add_paragraph(style=self.doc.styles["Normal"])
        sp.paragraph_format.space_after = Pt(0)
        sp.paragraph_format.line_spacing = Pt(3)
        return sp

    def _check_order(self, kind: str, label: str):
        """Hinh/bang/cong thuc phai xuat hien dung thu tu so da cap khi duoc nhac toi lan dau."""
        number = int(label.rstrip(")").split(".")[-1])
        if number != self.placed.get(kind, 0) + 1:
            raise ValueError(f"{kind} {label} xuat hien sai thu tu (da dat {self.placed.get(kind, 0)})")
        self.placed[kind] = number

    def table(self, key, caption, header, rows, widths_cm, align=None, size=11, numbered=True, bold_rows=()):
        """Bang co ke khung. widths_cm: do rong tung cot; align: 'l'/'c'/'r' cho tung cot."""
        if numbered:
            self.caption("Bảng", key, caption, keep_next=True)
        ncol = len(header)
        align = align or ["l"] * ncol
        t = self.doc.add_table(rows=1 + len(rows), cols=ncol)
        t.style = self.doc.styles["Table Grid"]
        t.alignment = WD_TABLE_ALIGNMENT.CENTER
        t.autofit = False
        amap = {"l": WD_ALIGN_PARAGRAPH.LEFT, "c": WD_ALIGN_PARAGRAPH.CENTER, "r": WD_ALIGN_PARAGRAPH.RIGHT}
        for ri, row in enumerate([header] + list(rows)):
            tr = t.rows[ri]._tr
            trPr = tr.get_or_add_trPr()
            trPr.append(parse_xml(f'<w:cantSplit {NSDECL}/>'))
            if ri == 0:
                trPr.append(parse_xml(f'<w:tblHeader {NSDECL}/>'))
            for ci, val in enumerate(row):
                cell = t.cell(ri, ci)
                cell.width = Cm(widths_cm[ci])
                tcPr = cell._tc.get_or_add_tcPr()
                tcPr.append(parse_xml(f'<w:vAlign {NSDECL} w:val="center"/>'))
                p = cell.paragraphs[0]
                p.style = self.doc.styles["Normal"]
                self._runs(p, str(val), size=size, bold=True if (ri == 0 or (ri - 1) in bold_rows) else None)
                p.alignment = WD_ALIGN_PARAGRAPH.CENTER if ri == 0 else amap[align[ci]]
                pf = p.paragraph_format
                pf.space_before, pf.space_after = Pt(2), Pt(2)
        if len(rows) <= 15:   # bang ngan: giu tron tren 1 trang, khong de dong tieu de tach khoi than bang
            for row in t.rows[:-1]:
                for cell in row.cells:
                    for cp in cell.paragraphs:
                        cp.paragraph_format.keep_with_next = True
        self._spacer().paragraph_format.space_after = Pt(6)
        return t

    # ---- phan (section)
    def section_break(self, sectPr):
        """Ket thuc phan hien tai bang sectPr sao chep tu mau (giu dinh dang so trang, dau trang)."""
        p = self.doc.add_paragraph(style=self.doc.styles["Normal"])
        p._p.get_or_add_pPr().append(copy.deepcopy(sectPr))

    def save(self, path: str):
        self.doc.save(path)


def unstyle_headings(el, size_half_pts=26):
    """Bo style tieu de (Chuong, Tieu muc...) khoi cac doan ben trong el, giu chu dam, de chung khong lot vao muc luc."""
    heading = {"Chng": True, "Tiumccp1": True, "Tiumccp2": True, "Tiumccp3": False}
    for p in el.iter(qn("w:p")):
        st = p.find(qn("w:pPr") + "/" + qn("w:pStyle"))
        if st is None or st.get(qn("w:val")) not in heading:
            continue
        bold = heading[st.get(qn("w:val"))]
        st.getparent().remove(st)
        for r in p.iter(qn("w:r")):
            rpr = r.find(qn("w:rPr"))
            if rpr is None:
                rpr = etree.SubElement(r, qn("w:rPr"))
                r.insert(0, rpr)
            for tag in ("w:sz", "w:szCs"):
                for old in rpr.findall(qn(tag)):
                    rpr.remove(old)
                rpr.append(parse_xml(f'<{tag} {NSDECL} w:val="{size_half_pts}"/>'))
            if bold and rpr.find(qn("w:b")) is None and r.getparent().find(qn("w:pPr")) is not None:
                # chi giu dam cho doan dung la tieu de muc (o cot "Noi dung"); so thu tu, diem giu chu thuong
                pass


def strip_comments(body):
    """Xoa cac dau binh luan cua mau khoi than van ban."""
    for tag in ("w:commentRangeStart", "w:commentRangeEnd"):
        for el in list(body.iter(qn(tag))):
            el.getparent().remove(el)
    for ref in list(body.iter(qn("w:commentReference"))):
        run = ref.getparent()
        run.getparent().remove(run)


def set_runs(p_el, texts):
    """Thay noi dung 1 doan cua mau: run co chu thu k nhan texts[k] (giu dinh dang cua run do), cac run chu con lai bi xoa."""
    runs = [r for r in p_el.findall(qn("w:r")) if r.find(qn("w:t")) is not None]
    if len(runs) < len(texts):
        raise ValueError(f"doan chi co {len(runs)} run chu, can {len(texts)}")
    for r, text in zip(runs, texts):
        ts = r.findall(qn("w:t"))
        ts[0].text = text
        ts[0].set("{http://www.w3.org/XML/1998/namespace}space", "preserve")
        for extra in ts[1:]:
            r.remove(extra)
    for r in runs[len(texts):]:
        p_el.remove(r)


def mfunc_lim(name: str, lim: str, body: str) -> str:
    """Ham co chi so viet ben duoi, vi du arg max theo tau."""
    return f"<m:func><m:fName><m:limLow><m:e>{mr(name, plain=True)}</m:e><m:lim>{lim}</m:lim></m:limLow></m:fName><m:e>{body}</m:e></m:func>"
