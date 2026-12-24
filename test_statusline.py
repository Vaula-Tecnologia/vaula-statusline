"""Testes: python -m unittest -v   |   Amostra visual: python test_statusline.py demo [colunas] [opções da statusline]"""

import contextlib
import json
import os
import subprocess
import sys
import tempfile
import time
import unittest
from unittest import mock

import statusline as s

AQUI = os.path.dirname(os.path.abspath(__file__))
AGORA = 1798073813.0


def exemplo(agora=AGORA):
    return {
        "session_id": "teste", "session_name": "Statusline da Vaula",
        "cwd": AQUI, "workspace": {"current_dir": AQUI},
        "model": {"display_name": "Opus 5.6 (1M context)"}, "effort": {"level": "max"},
        "cost": {"total_cost_usd": 71.6, "total_duration_ms": 12277000,
                 "total_api_duration_ms": 11645000, "total_lines_added": 812, "total_lines_removed": 97},
        "context_window": {"total_input_tokens": 460000, "used_percentage": 46,
                           "context_window_size": 1000000,
                           "current_usage": {"cache_read_input_tokens": 182600,
                                             "cache_creation_input_tokens": 2200}},
        "prompt_cache": {"warm": True, "hit_ratio": 0.987, "expires_at": agora + 3000, "misses": 2},
        "rate_limits": {"five_hour": {"used_percentage": 42, "resets_at": agora + 2.6 * 3600},
                        "seven_day": {"used_percentage": 71, "resets_at": agora + 3 * 86400}},
    }


def historico_exemplo(agora=AGORA):
    custos, total = [], 55.0
    for i in range(60):
        total += (0.1, 0.5, 0.0, 0.9, 0.2)[(i // 6) % 5]
        custos.append([agora - 3600 + i * 60, total])
    return {"custo": custos, "contexto": [400000 + i * 3000 + (i * i * 7919) % 2500 for i in range(21)]}


def demonstracao(idioma, mostrar=s.LINHAS):
    """Dados fictícios da imagem do README."""
    dados = exemplo()
    dados["session_name"] = {"pt": "Minha sessão", "en": "My session"}[idioma]
    dados["workspace"]["current_dir"] = "~/dev/vaula-statusline"
    dados["rate_limits"]["five_hour"]["amostras"] = [[AGORA - 4000, 24], [AGORA - 60, 42]]
    dados["rate_limits"]["seven_day"].update(
        used_percentage=48, amostras=[[AGORA - 90000, 37], [AGORA - 60, 48]])
    return s.painel(dados, historico_exemplo(), {"branch": "main", "alterados": 3}, 130, AGORA, mostrar)


def sem_cor(texto):
    return s.ANSI.sub("", texto)


class Base(unittest.TestCase):
    def setUp(self):
        s.configurar(["--lang", "pt", "--theme", "dark"])


class Calculos(Base):
    def test_projecao(self):
        passada, previsto, esgota = s.projecao(25, AGORA + 9000, 18000, AGORA)
        self.assertEqual((passada, previsto, esgota), (0.5, 50, None))
        _, previsto, esgota = s.projecao(80, AGORA + 9000, 18000, AGORA)
        self.assertEqual(previsto, 160)
        self.assertAlmostEqual(esgota, AGORA + 2250)   # 80% em 9000 s; faltam 20%

    def test_previsao_usa_o_ritmo_recente(self):
        zera = AGORA + 9000    # metade da janela de 5 h
        # Manhã calma (10%), depois 20 pontos na última hora: faltam 2,5 h, 30 + 50.
        amostras = [[AGORA - 4000, 10], [AGORA - 1800, 20], [AGORA - 60, 30]]
        _, previsto, esgota = s.projecao(30, zera, 18000, AGORA, amostras, 3600)
        self.assertAlmostEqual(previsto, 80)
        self.assertIsNone(esgota)
        # Parou de usar há mais de uma hora: fica onde está.
        self.assertAlmostEqual(s.projecao(30, zera, 18000, AGORA, [[AGORA - 4000, 30]], 3600)[1], 30)
        # Acelerou: 60 pontos na última hora, faltam 30.
        amostras = [[AGORA - 4000, 10], [AGORA - 60, 70]]
        self.assertAlmostEqual(s.projecao(70, zera, 18000, AGORA, amostras, 3600)[2], AGORA + 1800)

    def test_previsao_com_pouca_observacao_puxa_para_a_media(self):
        zera = AGORA + 9000
        previsto = lambda amostras: s.projecao(30, zera, 18000, AGORA, amostras, 3600)[1]
        self.assertAlmostEqual(previsto([[AGORA, 30]]), 60)            # nada observado: só a média
        self.assertAlmostEqual(previsto([[AGORA - 1800, 30]]), 45)     # meia hora parada: meio a meio
        self.assertLess(previsto([[AGORA - 20, 29], [AGORA, 30]]), 63)  # um ponto não vira alarme

    def limites(self, guardados, pct, anterior, zera=AGORA + 9000, agora=AGORA):
        lidos = {"five_hour": {"used_percentage": pct, "resets_at": zera}}
        anteriores = {"five_hour": anterior} if anterior else {}
        novo = s.atualizar_limites(json.loads(json.dumps(guardados)), lidos, anteriores, agora)["five_hour"]
        return novo["zera"] - AGORA, [p for _, p in novo["amostras"]]

    def test_limites_entre_sessoes(self):
        zera = AGORA + 9000
        g = {"five_hour": {"zera": zera, "amostras": [[AGORA - 600, 10], [AGORA - 60, 12]]}}
        self.assertEqual(self.limites(g, 15, [12, zera]), (9000, [10, 12, 15]))
        self.assertEqual(self.limites(g, 5, [5, zera]), (9000, [10, 12]))       # sessão parada
        self.assertEqual(self.limites(g, 5, None), (9000, [10, 12]))            # primeira leitura
        self.assertEqual(self.limites(g, 11, [9, zera]), (9000, [10, 12]))      # corrida entre sessões
        self.assertEqual(self.limites(g, 2, [12, zera]), (9000, [2]))           # queda real
        self.assertEqual(self.limites(g, 20, [20, zera]), (9000, [10, 12]))     # velha, antes da queda

    def test_limites_troca_de_janela(self):
        g = {"five_hour": {"zera": AGORA + 9000, "amostras": [[AGORA - 60, 80]]}}
        self.assertEqual(self.limites(g, 1, None, AGORA + 17000), (17000, [1]))
        self.assertEqual(self.limites(g, 9, [9, AGORA + 500], AGORA + 500), (9000, [80]))
        self.assertEqual(self.limites(g, 81, [80, AGORA + 9000], AGORA + 9030), (9000, [80, 81]))
        vencida = {"five_hour": {"zera": AGORA - 1, "amostras": [[AGORA - 60, 80]]}}
        self.assertEqual(self.limites(vencida, 3, None), (9000, [3]))
        self.assertEqual(s.atualizar_limites(vencida, {}, {}, AGORA), {})

    def test_limites_guardam_so_o_trecho_recente(self):
        g = {}
        for i in range(400):
            g = s.atualizar_limites(
                g, {"five_hour": {"used_percentage": i / 4, "resets_at": AGORA + 17000}},
                {"five_hour": [-1, 0]}, AGORA + i * 40)
        self.assertLessEqual(len(g["five_hour"]["amostras"]), 92)

    def test_projecao_cedo_demais_ou_vencida(self):
        self.assertIsNone(s.projecao(3, AGORA + 17900, 18000, AGORA)[1])
        self.assertEqual(s.projecao(3, AGORA - 1, 18000, AGORA), (None, None, None))

    def test_custo_por_hora(self):
        fatias, hora = s.ritmo_custo([[AGORA - 1800, 10], [AGORA - 900, 12], [AGORA, 15]], AGORA)
        self.assertAlmostEqual(sum(fatias), 5)
        self.assertAlmostEqual(hora, 10)

    def test_custo_ja_acumulado_nao_vira_ritmo(self):
        h = s.atualizar_historico({}, 71.6, 1000, AGORA)
        self.assertEqual(s.ritmo_custo(h["custo"], AGORA + 10), ([0.0] * s.FATIAS_CUSTO, None))

    def test_historico_limitado_e_zerado_no_clear(self):
        h = {}
        for i in range(1000):
            h = s.atualizar_historico(h, i * 0.1, i + 1, AGORA + i * 30)
        self.assertLessEqual(len(h["custo"]), 122)
        self.assertEqual(len(h["contexto"]), s.RESPOSTAS_CTX + 1)
        self.assertEqual(s.atualizar_historico(h, 0, 5, AGORA + 40000)["custo"], [[AGORA + 40000, 0]])

    def test_ritmo_contexto_recomeca_na_compactacao(self):
        self.assertEqual(s.ritmo_contexto([100, 900, 1700, 200, 210, 220, 230]), 10)
        self.assertIsNone(s.ritmo_contexto([100, 200]))

    def test_horario_nos_dois_idiomas(self):
        meia_noite_utc = 1798070400   # 2026-12-24T00:00Z, 21h de quarta em Brasília
        with mock.patch.object(s.time, "localtime", lambda t: time.gmtime(t - 3 * 3600)):
            self.assertEqual(s.horario(meia_noite_utc, meia_noite_utc), "21h00")
            self.assertEqual(s.horario(meia_noite_utc + 86400, meia_noite_utc), "qui 21h00")
            s.configurar(["--lang", "en"])
            self.assertEqual(s.horario(meia_noite_utc + 86400, meia_noite_utc), "Thu 21:00")

    @unittest.skipUnless(hasattr(time, "tzset"), "o Windows não troca de fuso por processo")
    def test_fuso_do_sistema_com_horario_de_verao(self):
        inverno, verao = 1798070400, 1782864000   # 2026-12-24 e 2026-07-01, 00:00Z
        try:
            for fuso, esperado in (("BRT3", ("21h00", "21h00")),
                                   ("EST5EDT,M3.2.0,M11.1.0", ("19h00", "20h00")),
                                   ("IST-5:30", ("5h30", "5h30"))):
                with mock.patch.dict(os.environ, TZ=fuso):
                    time.tzset()
                    self.assertEqual((s.horario(inverno, inverno), s.horario(verao, verao)), esperado)
        finally:
            time.tzset()

    def test_formatos(self):
        self.assertEqual([s.tokens(n) for n in (94, 2200, 99_960, 460_000, 999_600)],
                         ["94", "2,2k", "100k", "460k", "1,0M"])
        self.assertEqual([s.duracao(x) for x in (59, 3700, 90000)], ["0 min", "1h01", "1d 1h"])


class Idioma(Base):
    def test_mesmos_textos_e_lacunas(self):
        pt, en = s.TEXTOS["pt"], s.TEXTOS["en"]
        self.assertEqual(set(pt), set(en))
        for nome in set(pt) - {"dias", "hora"}:
            self.assertEqual(pt[nome].count("{}"), en[nome].count("{}"), nome)

    def test_ingles_sem_sobra_de_portugues(self):
        s.configurar(["--lang", "en"])
        texto = sem_cor(s.painel(exemplo(), historico_exemplo(), {"branch": "main"}, 200, AGORA))
        for trecho in ("CONTEXT ", "5H LIMIT", "at this pace: 88%", "$71.60 est.", "$20.30/h",
                       "session 3h24", "98.7% hit rate", "2 misses", "FOLDER"):
            self.assertIn(trecho, texto)
        self.assertNotRegex(texto, "LIMITE|zera|esgota|ritmo|resposta|sessão|linhas|acerto|leu|falha")

    @unittest.skipIf(os.name == "nt", "no Windows vale o idioma da interface")
    def test_idioma_pelo_ambiente(self):
        for ambiente, esperado in (({"LANG": "pt_BR.UTF-8"}, "pt"), ({"LANG": "de_DE.UTF-8"}, "en"),
                                   ({"LANG": "pt_BR.UTF-8", "LC_ALL": "en_US.UTF-8"}, "en"), ({}, "en")):
            with mock.patch.dict(os.environ, ambiente, clear=True):
                self.assertEqual(s.idioma_do_sistema(), esperado)


class Painel(Base):
    def test_cabe_em_qualquer_largura(self):
        for idioma in s.TEXTOS:
            for mostrar in (s.LINHAS, "compacto"):
                s.configurar(["--lang", idioma])
                for colunas in range(40, 201):
                    texto = s.painel(exemplo(), historico_exemplo(),
                                     {"branch": "main", "alterados": 3}, colunas, AGORA, mostrar)
                    for linha in texto.split("\n"):
                        self.assertLessEqual(s.largura(linha), colunas - 4, (colunas, sem_cor(linha)))

    def test_compacto(self):
        def linhas(dados, colunas):
            return sem_cor(s.painel(dados, historico_exemplo(), {"branch": "main"}, colunas, AGORA,
                                    "compacto")).split("\n")
        dados = exemplo()
        dados["rate_limits"]["seven_day"]["used_percentage"] = 40
        for colunas in range(50, 131):    # contexto e limites nunca somem
            cima, baixo = linhas(dados, colunas)
            self.assertRegex(linhas(exemplo(), max(60, colunas))[0], r"7d .*71% esgota sex 1\dh")
            self.assertRegex(cima, r"ctx .*46%.*5h .*42% →88%.*7d .*40% →70%")
            self.assertTrue(baixo.startswith("US$ 71,60 US$ 20,30/h  cache 98%  ⎇ main"), baixo)
        self.assertTrue(baixo.endswith("  " + os.path.basename(AQUI)), baixo)
        dados["prompt_cache"]["expires_at"] = AGORA - 1
        self.assertIn("cache frio", linhas(dados, 130)[1])
        minimo = {"session_id": "x", "cwd": "D:\\"}
        self.assertEqual(len(linhas(minimo, 130)), 2)

    def test_escolha_de_linhas(self):
        mostrar = s.configurar(["--lines", "7d,context", "--lang", "en"])
        texto = sem_cor(s.painel(exemplo(), historico_exemplo(), {}, 130, AGORA, mostrar)).split("\n")
        self.assertEqual([linha[2:10] for linha in texto], ["7D LIMIT", "CONTEXT "])

    def test_opcoes_invalidas(self):
        for opcoes in (["--lines", "nada"], ["--lines", ""], ["--lines"], ["--theme", "azul"], ["--lang"],
                       ["--compact", "--lines", "cost"], ["--outra"]):
            with self.assertRaises(ValueError, msg=opcoes):
                s.configurar(opcoes)

    def test_tema_segue_o_claude_code(self):
        with tempfile.TemporaryDirectory() as pasta, mock.patch.dict(os.environ, CLAUDE_CONFIG_DIR=pasta):
            for tema, esperado in (("light-daltonized", "light"), ("dark", "dark"), ("auto", "dark"), (None, "dark")):
                s.gravar_json(os.path.join(pasta, "settings.json"), {"theme": tema})
                s.configurar([])
                self.assertEqual(s.TINTA, s.TEMAS[esperado]["TINTA"], tema)
            s.configurar(["--theme", "light"])
            self.assertEqual(s.TINTA, s.TEMAS["light"]["TINTA"])

    def test_contraste_dos_temas(self):
        def luz(rgb):
            r, g, b = (c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4 for c in (v / 255 for v in rgb))
            return 0.2126 * r + 0.7152 * g + 0.0722 * b

        def contraste(a, b):
            claro, escuro = sorted((luz(a), luz(b)), reverse=True)
            return (claro + 0.05) / (escuro + 0.05)
        for tema, fundos in (("dark", [(12, 12, 12), (30, 30, 30)]), ("light", [(255, 255, 255), (245, 246, 248)])):
            cores = s.TEMAS[tema]
            for nome in ("TINTA", "SUAVE", "ACENTO", "VERDE", "AMARELO", "VERMELHO"):
                for fundo in fundos:
                    self.assertGreaterEqual(contraste(cores[nome], fundo), 4.5, (tema, nome, fundo))
            for nome in ("VERDE", "AMARELO", "VERMELHO"):    # barra e traço sobre ela
                self.assertGreaterEqual(contraste(cores[nome], cores["TRILHO"]), 3, (tema, nome))

    def test_barras_tem_tamanho_fixo(self):
        for pct in (-5, 0, 0.1, 50, 99.9, 100, 140):
            for marca in (None, 0, 0.5, 1):
                self.assertEqual(s.largura(s.barra(pct, 20, s.VERDE, marca)), 20)

    def test_controle_removido(self):
        dados = exemplo()
        dados["session_name"] = "a\033[2Jb\nc"
        texto = s.painel(dados, historico_exemplo(), {}, 150, AGORA)
        self.assertNotIn("\033[2J", texto)

    def test_cache_frio(self):
        dados = exemplo()
        dados["prompt_cache"].update(expires_at=AGORA - 1, recache_tokens_if_cold=460000)
        self.assertIn("frio: regrava 460k",
                      sem_cor(s.painel(dados, historico_exemplo(), {}, 150, AGORA)))


class Processo(unittest.TestCase):
    def rodar(self, entrada, *argumentos, pasta=None):
        with contextlib.nullcontext(pasta) if pasta else tempfile.TemporaryDirectory() as pasta:
            ambiente = {**os.environ, "VAULA_STATUSLINE_ESTADO": pasta, "TEMP": pasta, "TMP": pasta,
                        "TMPDIR": pasta, "COLUMNS": "140"}
            r = subprocess.run([sys.executable, os.path.join(AQUI, "statusline.py"),
                                *(argumentos or ("--lang", "pt"))],
                               input=entrada, capture_output=True, env=ambiente, timeout=20)
            limites = s.ler_json(os.path.join(pasta, "claude-rate-limits.json"))
        self.assertEqual((r.returncode, r.stderr), (0, b""))
        return sem_cor(r.stdout.decode("utf-8")), limites

    def test_completo(self):
        texto, limites = self.rodar(json.dumps(exemplo(time.time())).encode())
        self.assertNotIn("erro", texto)
        self.assertIn("US$ 71,60", texto)
        self.assertEqual(limites["five_hour"]["used_percentage"], 42)
        self.assertEqual(set(limites), {"five_hour", "seven_day", "written_at"})

    def test_sessao_parada_mostra_o_limite_atual(self):
        agora = time.time()
        with tempfile.TemporaryDirectory() as pasta:
            def sessao(nome, pct):
                dados = exemplo(agora)
                dados["session_id"] = nome
                dados["rate_limits"]["five_hour"]["used_percentage"] = pct
                return self.rodar(json.dumps(dados).encode(), pasta=pasta)
            sessao("a", 10)
            sessao("b", 25)
            texto, limites = sessao("a", 10)
        self.assertRegex(texto, r"LIMITE 5H.* 25%")
        self.assertEqual(limites["five_hour"]["used_percentage"], 25)

    def test_inicio_de_sessao_com_nulos(self):
        texto, limites = self.rodar(json.dumps({
            "session_id": "x", "model": {"display_name": "Opus 5.6"}, "cwd": AQUI,
            "context_window": {"used_percentage": None, "current_usage": None},
            "cost": {"total_cost_usd": 0}}).encode())
        self.assertNotIn("erro", texto)
        self.assertNotIn("LIMITE", texto)
        self.assertEqual(limites, {})

    def test_opcao_de_idioma(self):
        entrada = json.dumps(exemplo(time.time())).encode()
        self.assertIn("5H LIMIT", self.rodar(entrada, "--lang", "en")[0])
        self.assertIn("--lang pt|en", self.rodar(entrada, "--lang", "xx")[0])

    def test_entrada_invalida_aparece(self):
        for entrada in (b"", b"{", b"[]"):
            self.assertIn("erro na statusline", self.rodar(entrada)[0])


if __name__ == "__main__":
    if sys.argv[1:2] == ["demo"]:
        sys.stdout.reconfigure(encoding="utf-8")
        colunas = int(sys.argv[2]) if len(sys.argv) > 2 else 130
        mostrar = s.configurar(sys.argv[3:])
        print(s.painel(exemplo(), historico_exemplo(), {"branch": "main", "alterados": 3}, colunas, AGORA, mostrar))
    else:
        unittest.main()
