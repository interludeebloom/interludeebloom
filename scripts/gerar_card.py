"""Gera o cartão estilo terminal do README (dark_mode.svg e light_mode.svg).

Edite o dicionário PERFIL abaixo para mudar as informações do cartão.
As estatísticas do GitHub são buscadas na API quando a variável GITHUB_TOKEN existe
(a GitHub Action passa esse token automaticamente). Rode localmente com:

    GITHUB_TOKEN=... python scripts/gerar_card.py
"""

import datetime as dt
import json
import os
import time
import urllib.error
import urllib.request
from pathlib import Path
from xml.sax.saxutils import escape

USUARIO = "interludeebloom"
RAIZ = Path(__file__).resolve().parent.parent

# Cada seção é uma lista de linhas. Uma linha é (chave, valor) ou None para uma linha vazia.
PERFIL = {
    "cabecalho": [
        ("Nome", "Amanda Weiler"),
        ("Local", "Brasília, Brasil"),
        ("Uptime", "{uptime}"),
        ("Curso", "Ciência da Computação · CEUB"),
        None,
        ("Linguagens", "Python, C++, SQL"),
        ("Interesses", "Backend, Dados, Full-Stack"),
        ("Ferramentas", "Git, GitHub"),
        None,
        ("Hobbies.Código", "Programação Competitiva"),
        ("Hobbies.Ensino", "Tutoria de Exatas"),
    ],
    "Experiência": [
        ("Bora na Tech?", "Embaixadora e criadora"),
        ("FAP-DF", "Iniciação Científica"),
        ("PinkBalloon · UnB", "Extensionista"),
    ],
    "Contato": [
        ("Email", "amandaweiler.dev@gmail.com"),
        ("Website", "interludeebloom.github.io"),
        ("LinkedIn", "linkedin.com/in/amandaweiler"),
    ],
}

LARGURA = 60  # caracteres por linha na coluna de texto
FONTE = 16
ALTURA_LINHA = 20
LARGURA_CHAR = FONTE * 0.6

TEMAS = {
    "dark": {
        "fundo": "#161b22", "borda": "#30363d", "texto": "#c9d1d9", "chave": "#ffa657",
        "valor": "#a5d6ff", "pontos": "#616e7f", "add": "#3fb950", "del": "#f85149",
        "arte": ["#e3b341", "#bb8009", "#7d5a1e"],
    },
    "light": {
        "fundo": "#f6f8fa", "borda": "#d0d7de", "texto": "#24292f", "chave": "#953800",
        "valor": "#0a3069", "pontos": "#c2cfde", "add": "#1a7f37", "del": "#cf222e",
        "arte": ["#4d2d00", "#7d4e00", "#9a6700"],
    },
}


# --------------------------------------------------------------------------- API

def api(caminho, tentativas=1):
    token = os.environ.get("GITHUB_TOKEN")
    req = urllib.request.Request(
        "https://api.github.com/" + caminho,
        headers={"Accept": "application/vnd.github+json", "User-Agent": "readme-card"}
        | ({"Authorization": f"Bearer {token}"} if token else {}),
    )
    for _ in range(tentativas):
        with urllib.request.urlopen(req, timeout=30) as resp:
            if resp.status == 202:  # estatísticas ainda sendo calculadas
                time.sleep(3)
                continue
            return json.load(resp)
    return None


def contar(busca):
    return api(f"search/issues?q={busca}&per_page=1")["total_count"]


def estatisticas():
    if not os.environ.get("GITHUB_TOKEN"):
        return None
    try:
        user = api(f"users/{USUARIO}")
        repos, pagina = [], 1
        while True:
            lote = api(f"users/{USUARIO}/repos?per_page=100&page={pagina}&type=owner")
            repos += lote
            if len(lote) < 100:
                break
            pagina += 1
        commits = api(f"search/commits?q=author:{USUARIO}&per_page=1")["total_count"]
        add = dele = 0
        for r in repos:
            if r["fork"]:
                continue
            dados = api(f"repos/{r['full_name']}/stats/contributors", tentativas=5) or []
            for c in dados:
                if (c.get("author") or {}).get("login", "").lower() == USUARIO.lower():
                    add += sum(w["a"] for w in c["weeks"])
                    dele += sum(w["d"] for w in c["weeks"])
        return {
            "criado": user["created_at"][:10],
            "repos": user["public_repos"],
            "stars": sum(r["stargazers_count"] for r in repos),
            "forks": sum(r["forks_count"] for r in repos),
            "seguindo": user["following"],
            "seguidores": user["followers"],
            "commits": commits,
            "prs": contar(f"author:{USUARIO}+type:pr"),
            "issues": contar(f"author:{USUARIO}+type:issue"),
            "add": add,
            "del": dele,
        }
    except (urllib.error.URLError, KeyError, TypeError) as erro:
        print("Não consegui buscar as estatísticas:", erro)
        return None


def uptime(criado):
    inicio = dt.date.fromisoformat(criado)
    hoje = dt.date.today()
    meses = (hoje.year - inicio.year) * 12 + hoje.month - inicio.month
    if hoje.day < inicio.day:
        meses -= 1
    ancora = inicio.replace(year=inicio.year + (inicio.month - 1 + meses) // 12,
                            month=(inicio.month - 1 + meses) % 12 + 1, day=min(inicio.day, 28))
    dias = (hoje - ancora).days
    anos, meses = divmod(meses, 12)
    partes = []
    for n, s, p in ((anos, "ano", "anos"), (meses, "mês", "meses"), (dias, "dia", "dias")):
        if n or (s == "dia" and not partes):
            partes.append(f"{n} {s if n == 1 else p}")
    return ", ".join(partes)


# --------------------------------------------------------------------------- SVG

def fmt(n):
    return f"{n:,}".replace(",", ".")


def linha_chave(chave, valor, largura=LARGURA):
    """'. Chave: ....... valor' com os pontos preenchendo até a largura."""
    pontos = largura - len(chave) - len(valor) - 5
    return [("pontos", ". "), ("chave", chave), ("texto", ":"),
            ("pontos", " " + "." * max(pontos, 1) + " "), ("valor", valor)]


def linha_titulo(titulo):
    base = f"- {titulo} "
    return [("texto", base + "-" * (LARGURA - len(base)))]


def montar_linhas(st):
    up = uptime(st["criado"]) if st else "—"
    linhas = [[("texto", f"{USUARIO}@github "), ("texto", "-" * (LARGURA - len(USUARIO) - 8))]]
    for item in PERFIL["cabecalho"]:
        if item is None:
            linhas.append([("pontos", ". ")])
        else:
            linhas.append(linha_chave(item[0], item[1].replace("{uptime}", up)))
    for secao in ("Experiência", "Contato"):
        linhas.append([("pontos", ". ")])
        linhas.append(linha_titulo(secao))
        linhas += [linha_chave(k, v) for k, v in PERFIL[secao]]

    linhas.append([("pontos", ". ")])
    linhas.append(linha_titulo("GitHub Stats"))
    v = (lambda k: fmt(st[k])) if st else (lambda k: "—")
    metade = (LARGURA - 3) // 2
    for (k1, c1), (k2, c2) in [
        (("Repos", "repos"), ("Stars", "stars")),
        (("Seguindo", "seguindo"), ("Seguidores", "seguidores")),
        (("Commits", "commits"), ("PRs", "prs")),
        (("Issues", "issues"), ("Forks", "forks")),
    ]:
        esquerda = linha_chave(k1, v(c1), metade + 1)
        direita = linha_chave(k2, v(c2), LARGURA - metade - 2)[1:]  # sem o '. ' inicial
        linhas.append(esquerda + [("texto", " | ")] + direita)
    if st and (st["add"] or st["del"]):
        extra = f"( {fmt(st['add'])}++, {fmt(st['del'])}-- )"
        total = fmt(st["add"] - st["del"])
        base = linha_chave("Linhas de código", total + " " + extra)
        base[-1] = ("valor", total + " ")
        base += [("texto", "( "), ("add", fmt(st["add"]) + "++"), ("texto", ", "),
                 ("del", fmt(st["del"]) + "--"), ("texto", " )")]
        linhas.append(base)
    return linhas


def svg(tema, linhas, arte):
    c = TEMAS[tema]
    margem = 30
    x_arte = margem
    largura_arte = max(len(l) for l in arte) * LARGURA_CHAR
    x_texto = x_arte + largura_arte + 30
    largura = int(x_texto + LARGURA * LARGURA_CHAR + margem)
    altura = int(margem * 2 + max(len(linhas), len(arte)) * ALTURA_LINHA)
    y_arte = margem + ALTURA_LINHA + (len(linhas) - len(arte)) * ALTURA_LINHA / 2
    y_arte = max(y_arte, margem + ALTURA_LINHA)

    out = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{largura}" height="{altura}" '
        f'viewBox="0 0 {largura} {altura}" font-family="ConsolasFallback,Consolas,\'DejaVu Sans Mono\','
        f'\'Courier New\',monospace" font-size="{FONTE}px">',
        "<style>"
        + "".join(f".{k}{{fill:{c[k]}}}" for k in ("texto", "chave", "valor", "pontos", "add", "del"))
        + "".join(f".a{i}{{fill:{cor}}}" for i, cor in enumerate(c["arte"]))
        + "</style>",
        f'<rect width="{largura}" height="{altura}" rx="15" fill="{c["fundo"]}" stroke="{c["borda"]}"/>',
        f'<text x="{x_arte}" y="{y_arte}" xml:space="preserve">',
    ]
    densos, medios = set("@%#"), set("*+=")
    for i, l in enumerate(arte):
        out.append(f'<tspan x="{x_arte}" y="{y_arte + i * ALTURA_LINHA}">')
        for ch in l:
            cls = "a0" if ch in densos else "a1" if ch in medios else "a2"
            out.append(f'<tspan class="{cls}">{escape(ch)}</tspan>' if ch != " " else " ")
        out.append("</tspan>")
    out.append("</text>")
    out.append(f'<text x="{x_texto}" y="{margem + ALTURA_LINHA}" xml:space="preserve">')
    for i, partes in enumerate(linhas):
        out.append(f'<tspan x="{x_texto}" y="{margem + ALTURA_LINHA * (i + 1)}">')
        out += [f'<tspan class="{cls}">{escape(txt)}</tspan>' for cls, txt in partes]
        out.append("</tspan>")
    out.append("</text></svg>")
    return "".join(out)


def main():
    st = estatisticas()
    if st is None and (RAIZ / "assets" / "stats.json").exists():
        st = json.loads((RAIZ / "assets" / "stats.json").read_text(encoding="utf-8"))
    elif st is not None:
        (RAIZ / "assets" / "stats.json").write_text(json.dumps(st, indent=2) + "\n", encoding="utf-8")
    linhas = montar_linhas(st)
    for tema in TEMAS:
        arte = (RAIZ / "assets" / f"ascii_{tema}.txt").read_text(encoding="utf-8").rstrip("\n").split("\n")
        (RAIZ / f"{tema}_mode.svg").write_text(svg(tema, linhas, arte), encoding="utf-8")
    print("Cartões gerados.")


if __name__ == "__main__":
    main()
