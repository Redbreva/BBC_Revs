"""Post-pass for the user guide built by build_guide.sh: gallery captions go
in their pictures' cells, tables are kept on one page, sections that open with
a table start a new page, and Mark's table style and page size are applied."""
import re, sys, zipfile, shutil

src, dst = sys.argv[1], sys.argv[2]
zin = zipfile.ZipFile(src)
xml = zin.read("word/document.xml").decode("utf-8")

def keep_para(p):
    if "<w:keepNext/>" in p:
        return p
    if "<w:pPr>" in p:
        # keepNext comes straight after pStyle, if any (the schema's order)
        m = re.search(r"<w:pPr>(<w:pStyle [^>]*/>)?", p)
        return p[:m.end()] + "<w:keepNext/>" + p[m.end():]
    return re.sub(r"<w:p(\s[^>]*)?>", lambda m: m.group(0) + "<w:pPr><w:keepNext/></w:pPr>", p, count=1)

def fix_row(row, last):
    if "<w:trPr>" in row:
        row = row.replace("<w:trPr>", "<w:trPr><w:cantSplit/>", 1)
    else:
        row = re.sub(r"<w:tr(\s[^>]*)?>", lambda m: m.group(0) + "<w:trPr><w:cantSplit/></w:trPr>", row, count=1)
    if not last:
        row = re.sub(r"<w:p(?:\s[^>]*)?>.*?</w:p>", lambda m: keep_para(m.group(0)), row, flags=re.S)
    return row

def cells(row):
    return list(re.finditer(r"<w:tc>.*?</w:tc>", row, flags=re.S))

def merge_gallery(t):
    """A gallery table (a caption row over a picture row) becomes one row,
    each caption in its picture's own cell, so the two can never part."""
    rows = re.findall(r"<w:tr(?:\s[^>]*)?>.*?</w:tr>", t, flags=re.S)
    if len(rows) != 2 or "<w:drawing>" not in rows[1] or "<w:drawing>" in rows[0]:
        return t
    caps = [re.findall(r"<w:p(?:\s[^>]*)?>.*?</w:p>", c.group(0), flags=re.S) for c in cells(rows[0])]
    pics = cells(rows[1])
    out, pos = [], 0
    for cap, c in zip(caps, pics):
        out.append(rows[1][pos:c.start()])
        cell = c.group(0)
        cap = [keep_para(re.sub(r"<w:rPr>", "<w:rPr><w:b/>", x) if "<w:rPr>" in x else x.replace("<w:r>", "<w:r><w:rPr><w:b/></w:rPr>")) for x in cap]
        i = cell.index("<w:p")
        out.append(cell[:i] + "".join(cap) + cell[i:])
        pos = c.end()
    out.append(rows[1][pos:])
    t = t.replace(rows[0], "", 1).replace(rows[1], "".join(out), 1)
    return t.replace("<w:tblHeader/>", "")

def fix_table(t):
    t = merge_gallery(t)
    rows = list(re.finditer(r"<w:tr(?:\s[^>]*)?>.*?</w:tr>", t, flags=re.S))
    out, pos = [], 0
    for i, m in enumerate(rows):
        out.append(t[pos:m.start()])
        out.append(fix_row(m.group(0), i == len(rows) - 1))
        pos = m.end()
    out.append(t[pos:])
    return "".join(out)

n = 0
def sub(m):
    global n
    n += 1
    return fix_table(m.group(0))
xml = re.sub(r"<w:tbl>.*?</w:tbl>", sub, xml, flags=re.S)
# A heading or lead-in paragraph just before a table stays with it too
xml = re.sub(r"(<w:p(?:\s[^>]*)?>(?:(?!</w:p>).)*?</w:p>)(\s*<w:tbl>)", lambda m: keep_para(m.group(1)) + m.group(2), xml, flags=re.S)

# Sections that open with a table start on a new page: Word and WordCraft
# do not reliably keep a heading with the table under it.
for title in ("Gallery", "Controls", "The Window", "Playing Revs"):
    pat = r'(<w:p>)(<w:pPr><w:pStyle w:val="Heading[12]"\s*/>)((?:(?!</w:p>).)*?<w:t[^>]*>' + title + r'</w:t>)'
    xml, k = re.subn(pat, r'\1\2<w:pageBreakBefore/>\3', xml, count=1, flags=re.S)
    print("page break before", title, k)

# Mark's layout (edited in WordCraft, 4 December 2026): the control tables
# use the orange grid style with single borders, and the page is US Letter
# with 1 inch margins, the size his edit was laid out on.
BORDERS = ('<w:tblBorders>' + ''.join('<w:%s w:val="single" w:sz="4" w:space="0" w:color="auto"/>' % e
           for e in ("top", "left", "bottom", "right", "insideH", "insideV")) + '</w:tblBorders>')
def style_table(m):
    t = m.group(0)
    if "<w:drawing>" in t:
        return t
    t = re.sub(r'<w:tblStyle w:val="Table"\s*/>', '<w:tblStyle w:val="GridTable4AccentOrange"/>', t, count=1)
    return re.sub(r"(<w:tblW [^>]*/>)", lambda mm: mm.group(1) + BORDERS, t, count=1)
xml = re.sub(r"<w:tbl>.*?</w:tbl>", style_table, xml, flags=re.S)
SECT = ('<w:type w:val="nextPage"/><w:pgSz w:w="12240" w:h="15840"/>'
        '<w:pgMar w:top="1440" w:right="1440" w:bottom="1440" w:left="1440" w:header="720" w:footer="720" w:gutter="0"/>'
        '<w:cols w:space="720" w:num="1"/></w:sectPr>')
assert xml.count("</w:sectPr>") == 1 and "<w:pgSz" not in xml
xml = xml.replace("</w:sectPr>", SECT)

zout = zipfile.ZipFile(dst, "w", zipfile.ZIP_DEFLATED)
for item in zin.infolist():
    data = xml.encode("utf-8") if item.filename == "word/document.xml" else zin.read(item.filename)
    zout.writestr(item, data)
zout.close()
print("tables kept together:", n)
