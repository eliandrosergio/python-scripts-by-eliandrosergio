#!/usr/bin/env python3
import re, shutil, subprocess, sys
from collections import Counter
from html import unescape
from pathlib import Path
from urllib.parse import urlparse, unquote

SKIP = ("http", "mailto:", "javascript:", "#", "data:", "tel:")


def links_of(page: Path, base: Path):
    out, seen = [], set()
    try:
        html = page.read_text(encoding="utf-8", errors="ignore")
    except OSError:
        return out
    for h in re.findall(r'href="([^"]+)"', html):
        h = unquote(h.split("#")[0].split("?")[0])
        if not h or h.startswith(SKIP):
            continue
        p = (page.parent / h).resolve()
        if p.is_dir():
            p = p / "index.html"
        if p.is_file() and p.suffix == ".html" and base in p.parents and p not in seen:
            seen.add(p)
            out.append(p)
    return out


def title_of(p: Path):
    m = re.search(r"<title>(.*?)</title>", p.read_text(encoding="utf-8", errors="ignore"), re.S)
    return unescape(m.group(1).strip()) if m else p.parent.name


def main():
    if not shutil.which("wget"):
        sys.exit("wget não encontrado (sudo apt install wget)")

    url = input("URL: ").strip()
    if not re.match(r"https?://", url):
        url = "https://" + url
    u = urlparse(url)
    if "." not in u.path.rsplit("/", 1)[-1] and not url.endswith("/"):
        url += "/"

    dest = Path(re.sub(r"[^\w.-]+", "_", (u.netloc + u.path).strip("/")))
    dest.mkdir(exist_ok=True)

    subprocess.run(["wget", "-m", "-np", "-p", "-k", "-E", "-e", "robots=off",
                    "--wait=1", "-nv", "-P", str(dest), url])

    base = (dest / u.netloc / u.path.strip("/")).resolve()
    if base.is_file():
        base = base.parent
    if not base.is_dir():
        sys.exit("Nada foi descarregado.")

    pages = [p for p in sorted(base.rglob("*.html")) if p.name != "indice.html"]
    if not pages:
        sys.exit("Nenhuma página HTML encontrada.")

    # a página com mais links internos tem o menu completo -> dá a ordem
    hub = max(pages, key=lambda p: len(links_of(p, base)))
    ordered = links_of(hub, base)
    ordered += [p for p in pages if p not in ordered]

    titles = {p: title_of(p) for p in ordered}
    sufixos = Counter(t.rsplit(" - ", 1)[1] for t in titles.values() if " - " in t)
    if sufixos:
        suf, n = sufixos.most_common(1)[0]
        if n > len(titles) / 2:
            titles = {p: (t[: -len(suf) - 3] if t.endswith(" - " + suf) else t)
                      for p, t in titles.items()}

    rows = "".join(
        f'<li><a href="{p.relative_to(base).as_posix()}">{titles[p]}</a></li>'
        for p in ordered
    )
    (base / "indice.html").write_text(
        '<meta charset="utf-8"><title>Índice</title>'
        '<style>body{background:#0b1a2e;color:#e6eef8;font-family:sans-serif;'
        'max-width:720px;margin:2rem auto;padding:0 1rem}'
        'a{color:#7ec8ff;text-decoration:none}a:hover{text-decoration:underline}'
        'li{margin:.4rem 0}</style>'
        f"<h1>{u.netloc}{u.path}</h1><ol>{rows}</ol>",
        encoding="utf-8",
    )
    print(f"\n{len(ordered)} páginas -> {base / 'indice.html'}")


if __name__ == "__main__":
    main()
