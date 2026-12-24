"""Statusline da Vaula para o Claude Code. Uso: statusline.py [--lang pt|en]

Lê o JSON que o Claude Code manda no stdin e imprime o painel. Só usa a biblioteca padrão.
Campos de entrada: https://code.claude.com/docs/en/statusline
"""

import hashlib
import json
import os
import re
import subprocess
import sys
import tempfile
import time
import unicodedata
from statistics import median

HORA = 3600
JANELA_CUSTO = HORA      # o gráfico e o ritmo de custo olham a última hora
FATIAS_CUSTO = 20        # 20 fatias de 3 minutos
RESPOSTAS_CTX = 20       # respostas no gráfico de contexto
INTERVALO_AMOSTRA = 20   # segundos entre amostras quando o custo não mudou
MINIMO_RITMO = 300       # menos que 5 min de observação não dá um US$/h confiável
GIT_VALIDADE = 15
# Limite: (duração da janela, trecho recente que dita a previsão). 24 h na semanal
# cobrem um ciclo inteiro de dia e noite.
JANELAS = {"five_hour": (5 * HORA, HORA), "seven_day": (7 * 86400, 86400)}
ESTADO_VALIDADE = 30 * 86400

# Paleta da identidade Fio da Vaula e três cores de estado.
GELO, GELO_600 = (233, 238, 246), (163, 174, 194)
BORDA, TRILHO = (90, 103, 130), (28, 37, 57)
CHAMPANHE = (230, 201, 143)
VERDE, AMARELO, VERMELHO = (126, 200, 160), (236, 178, 84), (240, 110, 110)

ANSI = re.compile(r"\033\[[0-9;]*m")

TEXTOS = {
    "pt": {
        "decimal": ",", "hora": "{}h{:02d}", "moeda": "US$ ",
        "dias": ("seg", "ter", "qua", "qui", "sex", "sáb", "dom"),
        "contexto": "CONTEXTO", "limite_5h": "LIMITE 5H", "limite_7d": "LIMITE 7D",
        "custo": "CUSTO", "cache": "CACHE", "pasta": "PASTA",
        "rapido": "rápido", "por_resposta": "+{}/resposta", "cheio": "cheio em ~{} respostas",
        "esgota": "esgota {}", "zera": "zera {} (em {})", "no_ritmo": "no ritmo atual: {}%",
        "estimado": " est.", "sessao": "sessão {}, API {}", "linhas": " linhas",
        "acerto": "{}% de acerto", "quente": "quente até {}", "frio": "frio", "regrava": "frio: regrava {}",
        "leu_gravou": "leu {}, gravou {}", "falha": "{} falha", "falhas": "{} falhas",
        "erro": "erro na statusline",
    },
    "en": {
        "decimal": ".", "hora": "{:02d}:{:02d}", "moeda": "$",
        "dias": ("Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"),
        "contexto": "CONTEXT", "limite_5h": "5H LIMIT", "limite_7d": "7D LIMIT",
        "custo": "COST", "cache": "CACHE", "pasta": "FOLDER",
        "rapido": "fast", "por_resposta": "+{}/response", "cheio": "full in ~{} responses",
        "esgota": "runs out {}", "zera": "resets {} (in {})", "no_ritmo": "at this pace: {}%",
        "estimado": " est.", "sessao": "session {}, API {}", "linhas": " lines",
        "acerto": "{}% hit rate", "quente": "warm until {}", "frio": "cold", "regrava": "cold: rewrites {}",
        "leu_gravou": "read {}, wrote {}", "falha": "{} miss", "falhas": "{} misses",
        "erro": "statusline error",
    },
}
T = TEXTOS["en"]


# ---------- idioma ----------

def idioma_do_sistema():
    """Português se o sistema estiver em português; inglês nos demais casos."""
    if os.name == "nt":
        import ctypes
        # Os 10 bits baixos são o idioma principal; 0x16 é português.
        return "pt" if ctypes.windll.kernel32.GetUserDefaultUILanguage() & 0x3FF == 0x16 else "en"
    local = os.environ.get("LC_ALL") or os.environ.get("LC_MESSAGES") or os.environ.get("LANG") or ""
    return "pt" if local.lower().startswith("pt") else "en"


def usar_idioma(argumentos):
    """Aplica `--lang pt|en` ou, sem ele, o idioma do sistema."""
    global T
    T = TEXTOS[idioma_do_sistema()]
    if argumentos:
        if len(argumentos) != 2 or argumentos[0] != "--lang" or argumentos[1] not in TEXTOS:
            raise ValueError("use --lang pt | --lang en")
        T = TEXTOS[argumentos[1]]


# ---------- texto ----------

def cor(rgb, texto, fundo=None, negrito=False):
    codigos = ["1"] if negrito else []
    codigos.append("38;2;%d;%d;%d" % rgb)
    if fundo:
        codigos.append("48;2;%d;%d;%d" % fundo)
    return "\033[%sm%s\033[0m" % (";".join(codigos), texto)


def largura(texto):
    limpo = ANSI.sub("", texto)
    return sum(0 if unicodedata.combining(ch) else 2 if unicodedata.east_asian_width(ch) in "WF" else 1
               for ch in limpo)


def limpar(texto):
    """Tira caracteres de controle: nome de sessão, pasta e branch vêm de fora."""
    return "".join(ch for ch in str(texto) if unicodedata.category(ch)[0] != "C")


def encurtar(texto, maximo):
    if len(texto) <= maximo:
        return texto
    return "…" + texto[-(maximo - 1):] if maximo > 1 else "…"


def decimal(valor, casas):
    return f"{valor:.{casas}f}".replace(".", T["decimal"])


def tokens(n):
    if n >= 999_500:
        return decimal(n / 1e6, 1) + "M"
    if n >= 99_950:
        return f"{n / 1e3:.0f}k"
    if n >= 1_000:
        return decimal(n / 1e3, 1) + "k"
    return str(int(n))


def duracao(segundos):
    minutos = int(max(0, segundos) // 60)
    dias, minutos = divmod(minutos, 1440)
    horas, minutos = divmod(minutos, 60)
    if dias:
        return f"{dias}d {horas}h"
    if horas:
        return f"{horas}h{minutos:02d}"
    return f"{minutos} min"


def horario(epoch, agora):
    """Horário no fuso do computador, com o dia da semana se não for hoje."""
    alvo, hoje = time.localtime(epoch), time.localtime(agora)
    texto = T["hora"].format(alvo.tm_hour, alvo.tm_min)
    if (alvo.tm_year, alvo.tm_yday) != (hoje.tm_year, hoje.tm_yday):
        texto = T["dias"][alvo.tm_wday] + " " + texto
    return texto


# ---------- gráficos ----------

def cor_nivel(pct):
    return VERMELHO if pct >= 90 else AMARELO if pct >= 70 else VERDE


def barra(pct, tamanho, tom, marca=None):
    """Barra com resolução de 1/8 de célula. `marca` (0 a 1) desenha um traço na posição."""
    oitavos = round(min(max(pct, 0), 100) / 100 * tamanho * 8)
    if pct > 0:
        oitavos = max(1, oitavos)
    posicao = None if marca is None else min(tamanho - 1, int(min(max(marca, 0), 1) * tamanho))
    saida = []
    for i in range(tamanho):
        cheio = min(8, max(0, oitavos - i * 8))
        if i == posicao:
            saida.append(cor(GELO, "│", tom if cheio >= 4 else TRILHO))
        else:
            saida.append(cor(tom, " ▏▎▍▌▋▊▉█"[cheio], TRILHO))
    return "".join(saida)


def grafico(valores, tom):
    topo = max(valores, default=0)
    if topo <= 0:
        return cor(BORDA, "▁" * len(valores))
    return "".join(
        cor(BORDA, "▁") if v <= 0 else cor(tom, "▁▂▃▄▅▆▇█"[min(7, max(1, round(v / topo * 7)))])
        for v in valores)


# ---------- entrada e estado ----------

def pega(dados, *chaves, padrao=None):
    for chave in chaves:
        dados = dados.get(chave) if isinstance(dados, dict) else None
        if dados is None:
            return padrao
    return dados


def pasta_estado():
    return os.environ.get("VAULA_STATUSLINE_ESTADO") or os.path.join(
        os.environ.get("LOCALAPPDATA") or os.path.expanduser("~/.cache"), "vaula-statusline")


def ler_json(caminho):
    try:
        with open(caminho, encoding="utf-8") as arquivo:
            dados = json.load(arquivo)
        return dados if isinstance(dados, dict) else {}
    except (OSError, ValueError):
        return {}


def gravar_json(caminho, dados):
    """Troca atômica: o Claude Code pode cancelar o script no meio da gravação."""
    provisorio = f"{caminho}.{os.getpid()}.tmp"
    try:
        os.makedirs(os.path.dirname(caminho), exist_ok=True)
        with open(provisorio, "w", encoding="utf-8") as arquivo:
            json.dump(dados, arquivo)
        os.replace(provisorio, caminho)
    except OSError:
        try:
            os.remove(provisorio)
        except OSError:
            pass


def chave(texto):
    return hashlib.sha256(str(texto).encode("utf-8", "replace")).hexdigest()[:20]


def limpar_antigos(pasta, agora):
    """Apaga só os arquivos que este script cria, sem uso há 30 dias."""
    try:
        for item in os.scandir(pasta):
            if re.fullmatch(r"(sessao|git|limites)-[0-9a-f]{20}\.json(\.\d+\.tmp)?", item.name) \
                    and agora - item.stat().st_mtime > ESTADO_VALIDADE:
                os.remove(item.path)
    except OSError:
        pass


def atualizar_historico(historico, custo, contexto, agora):
    """Amostras de custo [hora, total] e o tamanho do contexto a cada resposta."""
    amostras = historico.get("custo") or []
    if amostras and custo < amostras[-1][1] - 1e-9:   # /clear zera o custo
        amostras = []
    if not amostras or custo != amostras[-1][1] or agora - amostras[-1][0] >= INTERVALO_AMOSTRA:
        amostras.append([agora, custo])
    # Guarda uma amostra anterior à janela, como ponto de partida.
    while len(amostras) > 1 and amostras[1][0] <= agora - JANELA_CUSTO:
        amostras.pop(0)
    contextos = historico.get("contexto") or []
    if contexto and (not contextos or contextos[-1] != contexto):
        contextos.append(contexto)
    return {"custo": amostras, "contexto": contextos[-(RESPOSTAS_CTX + 1):]}


def atualizar_limites(guardados, lidos, anteriores, agora):
    """Junta as leituras de todas as sessões: {janela: {"zera", "amostras": [[hora, %]]}}.

    Uma sessão parada repete a última leitura que recebeu, já velha. Por isso só uma leitura
    diferente da anterior da mesma sessão pode baixar o uso ou trocar de janela.
    """
    novos = {}
    for nome, (_, recente) in JANELAS.items():
        atual = guardados.get(nome)
        if atual and atual["zera"] <= agora:
            atual = None
        pct, zera = pega(lidos, nome, "used_percentage"), pega(lidos, nome, "resets_at")
        if pct is not None and zera and zera > agora:
            anterior = anteriores.get(nome)
            nova = anterior is not None and anterior != [pct, zera]
            if atual and abs(zera - atual["zera"]) <= 60:
                ultimo = atual["amostras"][-1][1]
                if nova and pct <= ultimo - 3:     # queda real: limite ampliado ou zerado
                    atual = None
                elif pct > ultimo and (nova or anterior is None):
                    atual["amostras"].append([agora, pct])
            elif atual and (nova or zera > atual["zera"]):
                atual = None
            atual = atual or {"zera": zera, "amostras": [[agora, pct]]}
        if atual:
            while len(atual["amostras"]) > 1 and atual["amostras"][1][0] <= agora - recente:
                atual["amostras"].pop(0)
            novos[nome] = atual
    return novos


def ritmo_limite(amostras, media, recente, inicio, agora):
    """% por segundo no trecho recente; com pouca observação, puxa para a média da janela."""
    desde = agora - recente
    if not amostras or inicio >= desde:
        return media
    observado = agora - max(desde, amostras[0][0])
    if observado <= 0:
        return media
    base = [pct for quando, pct in amostras if quando <= desde] or [amostras[0][1]]
    peso = observado / recente
    return peso * (amostras[-1][1] - base[-1]) / observado + (1 - peso) * media


def ritmo_custo(amostras, agora):
    """(gasto por fatia, US$/h ou None) na última hora observada."""
    fatias = [0.0] * FATIAS_CUSTO
    inicio = agora - JANELA_CUSTO
    for (_, antes), (quando, depois) in zip(amostras, amostras[1:]):
        if quando > inicio:
            indice = int((quando - inicio) / JANELA_CUSTO * FATIAS_CUSTO)
            fatias[min(FATIAS_CUSTO - 1, indice)] += depois - antes
    observado = min(JANELA_CUSTO, agora - amostras[0][0]) if amostras else 0
    return fatias, sum(fatias) / observado * HORA if observado >= MINIMO_RITMO else None


def ritmo_contexto(contextos):
    """Crescimento mediano por resposta desde a última compactação."""
    aumentos = []
    for antes, depois in zip(contextos, contextos[1:]):
        if depois < antes * 0.7:
            aumentos = []
        elif depois > antes:
            aumentos.append(depois - antes)
    return median(aumentos) if len(aumentos) >= 3 else None


def projecao(pct, zera, janela, agora, amostras=(), recente=0):
    """(fração da janela já passada, uso previsto no fim, hora em que chega a 100%)."""
    passada = 1 - (zera - agora) / janela
    if not 0 < passada <= 1:
        return None, None, None
    if passada < 0.05 or pct <= 0:    # cedo demais para projetar
        return passada, None, None
    ritmo = ritmo_limite(amostras, pct / (passada * janela), recente, zera - janela, agora)
    previsto = pct + ritmo * (zera - agora)
    esgota = agora + (100 - pct) / ritmo if ritmo > 0 else zera
    return passada, previsto, esgota if agora < esgota < zera else None


def git(pasta, estado, agora):
    arquivo = os.path.join(estado, f"git-{chave(pasta)}.json")
    guardado = ler_json(arquivo)
    if 0 <= agora - guardado.get("quando", 0) < GIT_VALIDADE:
        return guardado
    info = {"quando": agora}
    try:
        saida = subprocess.run(
            ["git", "--no-optional-locks", "status", "--porcelain=v2", "--branch", "-uno"],
            cwd=pasta, capture_output=True, text=True, encoding="utf-8", errors="replace",
            timeout=1.5, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        if saida.returncode == 0:
            info["alterados"] = 0
            for linha in saida.stdout.splitlines():
                if linha.startswith("# branch.head "):
                    info["branch"] = linha[14:]
                elif linha.startswith("# branch.ab "):
                    a, b = linha[12:].split()
                    info["frente"], info["atras"] = int(a), -int(b)
                elif not linha.startswith("#"):
                    info["alterados"] += 1
    except subprocess.TimeoutExpired:
        # Repositório lento: mantém o último valor em vez de sumir com o branch.
        info = {**guardado, "quando": agora}
    except (OSError, ValueError):
        pass
    gravar_json(arquivo, info)
    return info


# ---------- painel ----------

def montar(partes, limite):
    """Junta as partes, em ordem de importância, enquanto couberem na largura."""
    linha = ""
    for parte in filter(None, partes):
        candidata = linha + ("  " if linha else "") + parte
        if largura(candidata) <= limite:
            linha = candidata
    return linha


def rotulo(texto):
    return cor(CHAMPANHE, "•") + " " + cor(GELO, f"{texto:<10}", negrito=True)


def fraco(texto):
    return cor(GELO_600, texto)


def linha_limite(nome, dados, janela, recente, tamanho, agora):
    pct, zera = pega(dados, "used_percentage"), pega(dados, "resets_at")
    if pct is None:
        return None
    passada = previsto = esgota = None
    if zera:
        passada, previsto, esgota = projecao(
            pct, zera, janela, agora, pega(dados, "amostras", padrao=()), recente)
    tom = cor_nivel(pct)
    partes = [rotulo(nome) + barra(pct, tamanho, tom, passada) + " " + cor(tom, f"{pct:3.0f}%")]
    if esgota:
        partes.append(cor(VERMELHO, T["esgota"].format(horario(esgota, agora))))
    if zera:
        partes.append(fraco(T["zera"].format(horario(zera, agora), duracao(zera - agora))))
    if previsto is not None:
        tom_previsto = VERMELHO if previsto >= 100 else AMARELO if previsto >= 85 else GELO_600
        partes.append(cor(tom_previsto, T["no_ritmo"].format(round(previsto))))
    return partes


def painel(dados, historico, info_git, colunas, agora):
    limite = max(20, colunas - 4)
    tamanho = 20 if limite >= 90 else 12
    linhas = []

    modelo = re.sub(r"\s*\([^)]*\)", "", limpar(pega(dados, "model", "display_name", padrao="?")))
    esforco = pega(dados, "effort", "level")
    sessao = pega(dados, "session_name")
    linhas.append([
        cor(GELO, "vaula", negrito=True) + cor(CHAMPANHE, "●"),
        cor(CHAMPANHE, modelo) + (fraco(f" {limpar(esforco)}") if esforco else ""),
        cor(AMARELO, T["rapido"]) if pega(dados, "fast_mode") else None,
        fraco(limpar(sessao)[:48]) if sessao else None,
    ])

    # Contexto: a porcentagem é relativa ao ponto de compactação automática.
    usados = pega(dados, "context_window", "total_input_tokens", padrao=0)
    pct = pega(dados, "context_window", "used_percentage", padrao=0)
    contextos = historico["contexto"]
    aumentos = [max(0, b - a) for a, b in zip(contextos, contextos[1:])]
    ritmo = ritmo_contexto(contextos)
    restam = None
    if ritmo and pct >= 5:
        restam = usados * (100 - pct) / pct / ritmo
    tom = cor_nivel(pct)
    linhas.append([
        rotulo(T["contexto"]) + barra(pct, tamanho, tom) + " " + cor(tom, f"{pct:3.0f}%"),
        cor(GELO, tokens(usados)),
        grafico(aumentos, CHAMPANHE) if aumentos else None,
        fraco(T["por_resposta"].format(tokens(ritmo))) if ritmo else None,
        fraco(T["cheio"].format(round(restam))) if restam is not None else None,
    ])

    limites = pega(dados, "rate_limits", padrao={})
    linhas.append(linha_limite(T["limite_5h"], pega(limites, "five_hour"), *JANELAS["five_hour"], tamanho, agora))
    linhas.append(linha_limite(T["limite_7d"], pega(limites, "seven_day"), *JANELAS["seven_day"], tamanho, agora))

    custo = pega(dados, "cost", "total_cost_usd", padrao=0)
    total = pega(dados, "cost", "total_duration_ms", padrao=0) / 1000
    api = pega(dados, "cost", "total_api_duration_ms", padrao=0) / 1000
    fatias, por_hora = ritmo_custo(historico["custo"], agora)
    mais = pega(dados, "cost", "total_lines_added", padrao=0)
    menos = pega(dados, "cost", "total_lines_removed", padrao=0)
    linhas.append([
        rotulo(T["custo"]) + cor(CHAMPANHE, T["moeda"] + decimal(custo, 2)) + fraco(T["estimado"]),
        grafico(fatias, CHAMPANHE) + fraco(" 1h"),
        cor(GELO, T["moeda"] + decimal(por_hora, 2) + "/h") if por_hora is not None else None,
        fraco(T["sessao"].format(duracao(total), duracao(api))),
        cor(VERDE, f"+{mais}") + " " + cor(VERMELHO, f"−{menos}") + fraco(T["linhas"]) if mais or menos else None,
    ])

    cache = pega(dados, "prompt_cache")
    uso = pega(dados, "context_window", "current_usage")
    if cache or uso:
        acerto = pega(cache, "hit_ratio")
        expira = pega(cache, "expires_at")
        falhas = pega(cache, "misses", padrao=0)
        refazer = pega(cache, "recache_tokens_if_cold")
        partes = []
        if acerto is not None:
            # hit_ratio é uma fração de 0 a 1
            partes.append(cor(VERDE if acerto >= 0.9 else AMARELO if acerto >= 0.7 else VERMELHO,
                              T["acerto"].format(decimal(int(acerto * 1000) / 10, 1))))
        if expira and expira > agora:
            partes.append(cor(GELO, T["quente"].format(horario(expira, agora))))
        elif expira:
            partes.append(cor(AMARELO, T["regrava"].format(tokens(refazer)) if refazer else T["frio"]))
        if uso:
            partes.append(fraco(T["leu_gravou"].format(
                tokens(pega(uso, "cache_read_input_tokens", padrao=0)),
                tokens(pega(uso, "cache_creation_input_tokens", padrao=0)))))
        if falhas:
            partes.append(cor(AMARELO, T["falha" if falhas == 1 else "falhas"].format(falhas)))
        if partes:
            partes[0] = rotulo(T["cache"]) + partes[0]
            linhas.append(partes)

    pasta = limpar(pega(dados, "workspace", "current_dir") or pega(dados, "cwd", padrao="?"))
    casa = os.path.expanduser("~")
    if pasta == casa or pasta.startswith(casa + os.sep):
        pasta = "~" + pasta[len(casa):]
    partes = [rotulo(T["pasta"]) + cor(GELO, encurtar(pasta, min(60, limite - 12)))]
    if info_git.get("branch"):
        texto = cor(VERDE, "⎇ " + limpar(info_git["branch"])[:40])
        if info_git.get("alterados"):
            texto += cor(AMARELO, f" ~{info_git['alterados']}")
        if info_git.get("frente"):
            texto += fraco(f" ↑{info_git['frente']}")
        if info_git.get("atras"):
            texto += fraco(f" ↓{info_git['atras']}")
        partes.append(texto)
    if pega(dados, "pr", "number"):
        partes.append(fraco(f"PR #{pega(dados, 'pr', 'number')}"))
    linhas.append(partes)

    return "\n".join(filter(None, (montar(linha, limite) for linha in linhas if linha)))


def compartilhar_limites(dados, anteriores, estado, agora):
    """Troca os limites de `dados` pelos mais atuais entre as sessões. Devolve a leitura original."""
    lidos = pega(dados, "rate_limits")
    if not lidos:
        return anteriores
    # Quem separa contas usa CLAUDE_CONFIG_DIR; cada uma tem os próprios limites.
    conta = os.environ.get("CLAUDE_CONFIG_DIR", "")
    arquivo = os.path.join(estado, f"limites-{chave(conta)}.json")
    limites = atualizar_limites(ler_json(arquivo), lidos, anteriores, agora)
    gravar_json(arquivo, limites)
    dados["rate_limits"] = {**lidos, **{
        nome: {"used_percentage": limite["amostras"][-1][1], "resets_at": limite["zera"],
               "amostras": limite["amostras"]} for nome, limite in limites.items()}}
    return {nome: [pega(lidos, nome, "used_percentage"), pega(lidos, nome, "resets_at")]
            for nome in JANELAS if pega(lidos, nome)}


def publicar_limites(dados, agora):
    """Foto dos limites na pasta temporária: sessões leem para pausar antes de estourar."""
    foto = {nome: {campo: pega(dados, "rate_limits", nome, campo)
                   for campo in ("used_percentage", "resets_at")}
            for nome in ("five_hour", "seven_day")}
    gravar_json(os.path.join(tempfile.gettempdir(), "claude-rate-limits.json"),
                {**foto, "written_at": agora})


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    try:
        usar_idioma(sys.argv[1:])
        agora = time.time()
        dados = json.loads(sys.stdin.buffer.read().decode("utf-8-sig"))
        estado = pasta_estado()
        arquivo = os.path.join(estado, f"sessao-{chave(dados.get('session_id', ''))}.json")
        novo = not os.path.exists(arquivo)
        guardado = ler_json(arquivo)
        historico = atualizar_historico(
            guardado, pega(dados, "cost", "total_cost_usd", padrao=0),
            pega(dados, "context_window", "total_input_tokens", padrao=0), agora)
        historico["limites"] = compartilhar_limites(dados, guardado.get("limites") or {}, estado, agora)
        gravar_json(arquivo, historico)
        if novo:
            limpar_antigos(estado, agora)
        if pega(dados, "rate_limits"):
            publicar_limites(dados, agora)
        pasta = pega(dados, "workspace", "current_dir") or pega(dados, "cwd")
        info_git = git(pasta, estado, agora) if pasta else {}
        try:
            colunas = int(os.environ.get("COLUMNS", ""))
        except ValueError:
            colunas = 120
        print(painel(dados, historico, info_git, colunas, agora))
    except Exception as erro:  # a barra nunca pode sumir sem dizer por quê
        print(cor(GELO, "vaula", negrito=True) + cor(CHAMPANHE, "●") + "  "
              + cor(VERMELHO, f"{T['erro']}: {type(erro).__name__}: {limpar(erro)[:80]}"))


if __name__ == "__main__":
    main()
