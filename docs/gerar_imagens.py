"""Gera as imagens do README a partir da saída real do script, com dados fictícios.

python docs/gerar_imagens.py <caminho do Chrome ou Edge>
"""

import html
import os
import re
import subprocess
import sys
import tempfile
from pathlib import Path

DOCS = Path(__file__).resolve().parent
sys.path.insert(0, str(DOCS.parent))

import statusline
import test_statusline

# A demonstração usa uma data fixa em horário de Brasília, em qualquer computador.
statusline.time.localtime = lambda t: statusline.time.gmtime(t - 3 * 3600)

FONTE, LINHA, MARGEM = 16, 22, 24
PAGINA = """<!doctype html><meta charset="utf-8"><style>
body {{ margin: 0; background: {fundo}; }}
pre {{ margin: 0; padding: {margem}px; font: {fonte}px/{linha}px "Cascadia Mono", monospace; }}
span {{ display: inline-block; height: {linha}px; vertical-align: top; }}
</style><pre>{corpo}</pre>"""


def para_html(texto):
    def trecho(achado):
        codigos, conteudo = achado.groups()
        estilo = "font-weight:700;" if codigos.startswith("1;") else ""
        for alvo, propriedade in (("38", "color"), ("48", "background")):
            rgb = re.search(alvo + r";2;(\d+);(\d+);(\d+)", codigos)
            if rgb:
                estilo += f"{propriedade}:rgb({','.join(rgb.groups())});"
        return f'<span style="{estilo}">{html.escape(conteudo)}</span>'
    return re.sub(r"\033\[([0-9;]+)m(.*?)\033\[0m", trecho, texto)


def main(navegador):
    for idioma, nome, fundo, opcoes in [
            (idioma, *imagem) for idioma in ("pt", "en") for imagem in (
                ("", "#070B14", ["--theme", "dark"]),
                ("-light", "#FFFFFF", ["--theme", "light"]),
                ("-compact", "#070B14", ["--theme", "dark", "--compact"]))]:
        texto = test_statusline.demonstracao(idioma, statusline.configurar(["--lang", idioma, *opcoes]))
        linhas = texto.split("\n")
        # Cascadia Mono: cada caractere ocupa 0,586 da altura da fonte.
        largura = int(max(map(statusline.largura, linhas)) * FONTE * 0.586) + 2 * MARGEM + 8
        altura = len(linhas) * LINHA + 2 * MARGEM
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as pasta:
            pagina = Path(pasta, "pagina.html")
            pagina.write_text(PAGINA.format(fundo=fundo, margem=MARGEM, fonte=FONTE, linha=LINHA, corpo=para_html(texto)),
                              encoding="utf-8")
            destino = DOCS / f"statusline-{idioma}{nome}.png"
            subprocess.run([navegador, "--headless=new", "--disable-gpu", "--hide-scrollbars",
                            f"--user-data-dir={os.path.join(pasta, 'perfil')}",
                            "--force-device-scale-factor=2", f"--window-size={largura},{altura}",
                            f"--screenshot={destino}", pagina.as_uri()],
                           check=True, capture_output=True, timeout=60)
        print(destino, f"{largura}x{altura}")


if __name__ == "__main__":
    main(sys.argv[1])
