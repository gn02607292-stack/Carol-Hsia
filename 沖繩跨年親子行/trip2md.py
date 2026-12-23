"""把行程頁的 HTML 轉成 repo 裡 沖繩跨年親子行_行程.md 的格式。用法：python3 -I trip2md.py in.html out.md"""
import re
import sys

from bs4 import BeautifulSoup, NavigableString

src, out = sys.argv[1], sys.argv[2]
soup = BeautifulSoup(open(src, encoding="utf-8").read(), "html.parser")
URL = "https://claude.ai/artifact/3mcpsACK2dSWUcPRixnVjM"


def inl(el):
    """行內轉換：b→**，a→[](), br→換行，small 照文字。"""
    if isinstance(el, NavigableString):
        return re.sub(r"\s*\n\s*", "", str(el))
    s = "".join(inl(c) for c in el.children)
    if el.name == "b":
        return f"**{s}**"
    if el.name == "a":
        return f"[{s}]({el['href']})"
    if el.name == "br":
        return "\n"
    return s


def lead(el):
    """開頭是粗體標籤的段落：粗體以「：」結尾時後面補空格。"""
    s = inl(el)
    return re.sub(r"^(\*\*[^*]+：\*\*)(?=\S)", r"\1 ", s)


def cell(td):
    s = ""
    brs = len(td.find_all("br"))
    for c in td.children:
        if getattr(c, "name", None) == "br":
            nxt = c.find_next_sibling()
            if nxt is not None and nxt.name == "small" and c.next_sibling is nxt and brs == 1:
                continue
            s += "" if s.endswith("。") else "。"
        elif getattr(c, "name", None) == "small":
            s += inl(c) if s.endswith("。") else f"（{inl(c)}）"
        else:
            s += inl(c)
    return s.strip()


def table(t):
    rows = [[cell(c) for c in tr.find_all(["th", "td"])] for tr in t.find_all("tr")]
    lines = ["| " + " | ".join(rows[0]) + " |", "|" + "---|" * len(rows[0])]
    lines += ["| " + " | ".join(r) + " |" for r in rows[1:]]
    return "\n".join(lines)


L = []
h = soup.find("header")
L.append(f"# {h.h1.get_text()}\n")
L.append(h.select_one(".eyebrow").get_text() + "\n" + inl(h.select_one(".sub")) + "\n")
L.append(f"線上版：{URL}\n")
rows = ["| | |", "|---|---|"]
for f in h.select(".fact"):
    k, v, d = (f.select_one(x) for x in (".k", ".v", ".d"))
    sep = "，" if "程" in k.get_text() else "。"
    rows.append(f"| **{k.get_text()}** | {inl(v)}{sep}{inl(d)} |")
L.append("\n".join(rows) + "\n")
for p in h.select(".principle"):
    L.append("> " + lead(p) + "\n")
L.append("---\n")

for sec in soup.select("section.day"):
    hd = sec.select_one(".day-head")
    L.append(f"## {hd.select_one('.day-no').get_text()}　{hd.h2.get_text()}｜{hd.select_one('.day-date').get_text()}\n")
    th = hd.select_one(".theme")
    if th:
        L.append(th.get_text() + "\n")
    items = []
    for li in sec.select("ol.items > li"):
        t = li.select_one(".t").get_text()
        what = li.select_one(".what").get_text()
        chips = "／".join(re.sub(r"（([^（）]+)）$", r"，\1", c.get_text()) for c in li.select(".chip"))
        head = f"*{t}　{what}*" if "rest" in (li.get("class") or []) else f"**{t}　{what}**"
        if chips:
            head += f"（{chips}）"
        lines = [f"- {head}"]
        for i, n in enumerate(li.select(".note")):
            txt = inl(n)
            lines.append(("  " if i == 0 else "  - ") + txt)
        items.append("\n".join(lines))
    L.append("\n".join(items) + "\n")

for sec in soup.select("section.section"):
    if sec is soup.select("section.section")[0]:
        L.append("---\n")
    L.append(f"## {sec.h2.get_text()}\n")
    for el in sec.find_all(recursive=False):
        if el.name == "h2":
            continue
        cls = el.get("class") or []
        if "callout" in cls:
            L.append("> " + lead(el) + "\n")
        elif "principle" in cls:
            L.append(lead(el) + "\n")
        elif "table-wrap" in cls:
            L.append(table(el.table) + "\n")
        elif "optional" in cls:
            parts = [f"### {el.h3.get_text()}"]
            for c in el.find_all(recursive=False):
                if c.name == "p":
                    parts.append(inl(c))
                elif c.name == "ul":
                    parts.append("\n".join("- " + inl(x) for x in c.find_all("li", recursive=False)))
            L.append("\n".join(parts) + "\n")
        elif el.name == "p":
            L.append(inl(el) + "\n")
        elif el.name == "ul" and "checks" in cls:
            L.append("\n".join(("- [ ] **" + inl(x) + "**") if "urgent" in (x.get("class") or []) else "- [ ] " + inl(x)
                               for x in el.find_all("li", recursive=False)) + "\n")
    L.append("---\n")

ft = soup.find("footer")
L.append(ft.span.get_text() + "\n")
L.append("\n".join(f"- [{a.get_text()}]({a['href']})" for a in ft.select("li a")) + "\n")
open(out, "w", encoding="utf-8").write("\n".join(L))
