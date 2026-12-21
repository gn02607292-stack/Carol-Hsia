"""把這個資料夾的三份 md 檔轉成一個手機好讀的 index.html。

用法：python3 build.py（需要 pip install markdown）
md 檔是原始資料，改內容就改 md，再跑一次這支程式。
"""
import hashlib
import html
import re
from pathlib import Path

import markdown

HERE = Path(__file__).parent
TRIP = HERE / "沖繩跨年親子行_行程.md"
PACK = HERE / "沖繩親子行李清單.md"
CHAT = HERE / "沖繩跨年親子行_對話紀錄.md"
OUT = HERE / "index.html"

TASK_RE = re.compile(r"^(\s*)- \[( |x|X)\] (.*)$")


def key(scope, text):
    return scope + hashlib.md5(text.strip().encode()).hexdigest()[:10]


def md(text, scope):
    """md 轉 html：勾選項目變成可打勾的 checkbox，表格包捲動框，外部連結開新分頁。"""
    lines = []
    for ln in text.split("\n"):
        m = TASK_RE.match(ln)
        if m and scope == "p":
            ln = f"{m.group(1)}- {m.group(3)}"  # 行李清單只供瀏覽，打勾在行李清單頁
        elif m:
            ln = f"{m.group(1)}- ⟦T:{key(scope, m.group(3))}:{'1' if m.group(2) != ' ' else '0'}⟧ {m.group(3)}"
        lines.append(ln)
    out = markdown.markdown("\n".join(lines), extensions=["tables", "sane_lists", "nl2br"])

    def task(m):
        k, done, body = m.group(1), m.group(2), m.group(3)
        chk = " checked" if done == "1" else ""
        return (f'<li class="task"><input type="checkbox" id="{k}" data-k="{k}"{chk}>'
                f'<label for="{k}">{body}</label></li>')

    out = re.sub(r"<li>(?:\s*<p>)?⟦T:(\w+):([01])⟧ (.*?)(?:</p>\s*)?</li>", task, out, flags=re.S)
    out = out.replace("<table>", '<div class="scroll"><table>').replace("</table>", "</table></div>")
    out = re.sub(r'(?<![">=/])(https?://[^\s<>"）)」，。]+)', r'<a href="\1">\1</a>', out)
    out = re.sub(r'<a href="(https?://[^"]+)">', r'<a href="\1" target="_blank" rel="noopener">', out)
    return out


def split_h2(text):
    """依 ## 標題切段，回傳 (前言, [(標題, 內文), ...])。"""
    parts = re.split(r"^## (.+)$", text, flags=re.M)
    pre, rest = parts[0], parts[1:]
    return pre, [(rest[i].strip(), rest[i + 1]) for i in range(0, len(rest), 2)]


def strip_top(text):
    """拿掉 H1、線上版連結那幾行（頁首已經有了）。"""
    keep = []
    for ln in text.split("\n"):
        if ln.startswith("# ") or ln.startswith("線上版") or ln.startswith("- 行程頁：") or ln.startswith("- 行李清單："):
            continue
        keep.append(ln)
    return "\n".join(keep)


def short(title):
    t = re.sub(r"[｜|].*$", "", title).strip()
    return t if len(t) <= 14 else t[:13] + "…"


def build_doc(path, scope, label_prefix):
    pre, secs = split_h2(strip_top(path.read_text(encoding="utf-8")))
    body, nav = [], []
    pre_html = md(re.sub(r"\n---\s*$", "", pre.strip()), scope).strip()
    if pre_html and pre_html != "<hr />":
        body.append(f'<section class="card intro">{pre_html}</section>')
    for i, (title, content) in enumerate(secs):
        sid = f"{label_prefix}{i + 1}"
        m = re.search(r"(\d{1,2})/(\d{1,2})", title) if title.startswith("DAY") else None
        date = f' data-date="{m.group(1)}/{m.group(2)}"' if m else ""
        content = re.sub(r"\n---\s*$", "", content.rstrip()) + "\n"
        body.append(f'<section class="card" id="{sid}"{date}><h2>{html.escape(title)}</h2>{md(content, scope)}</section>')
        nav.append(f'<a href="#{sid}">{html.escape(short(title))}</a>')
    return "\n".join(body), "".join(nav)


def build_chat():
    text = CHAT.read_text(encoding="utf-8")
    pre, days = split_h2(strip_top(text))
    out, nav = [f'<section class="card intro">{md(re.sub(r"\n---\s*$", "", pre.strip()), "c")}</section>'], []
    for day, content in days:
        sid = "d" + day.replace("-", "")
        msgs = re.split(r"^### (.+)$", content, flags=re.M)
        items = []
        for j in range(1, len(msgs), 2):
            who, body = msgs[j].strip(), msgs[j + 1]
            body = re.sub(r"\n---\s*$", "", body.rstrip())
            if "我" in who and "Claude" not in who:
                t = re.search(r"（(.+?)）", who)
                head = f'<p class="who">我<span>{t.group(1) if t else ""}</span></p>'
                items.append(f'<div class="msg me">{head}{md(body, "c")}</div>')
            else:
                items.append(f'<div class="msg ai"><p class="who">Claude</p>{md(body, "c")}</div>')
        y, mo, d = day.split("-")
        out.append(f'<section class="day" id="{sid}"><h2 class="date">{int(mo)}月{int(d)}日<small>{y}</small></h2>{"".join(items)}</section>')
        nav.append(f'<a href="#{sid}">{int(mo)}/{int(d)}</a>')
    return "\n".join(out), "".join(nav)


trip_html, trip_nav = build_doc(TRIP, "t", "s")
pack_html, pack_nav = build_doc(PACK, "p", "k")
chat_html, chat_nav = build_chat()

tpl = (HERE / "template.html").read_text(encoding="utf-8")
page = (tpl.replace("{{TRIP}}", trip_html).replace("{{TRIP_NAV}}", trip_nav)
        .replace("{{PACK}}", pack_html).replace("{{PACK_NAV}}", pack_nav)
        .replace("{{CHAT}}", chat_html).replace("{{CHAT_NAV}}", chat_nav))
OUT.write_text(page, encoding="utf-8")
print(f"wrote {OUT} ({len(page.encode()):,} bytes)")
