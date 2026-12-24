"""Testes do instalador, sempre numa pasta de configuração temporária."""

import json
import os
import subprocess
import sys
import tempfile
import unittest

AQUI = os.path.dirname(os.path.abspath(__file__))


class Instalador(unittest.TestCase):
    def setUp(self):
        temporaria = tempfile.TemporaryDirectory(prefix="config com espaço ")
        self.addCleanup(temporaria.cleanup)
        self.pasta = temporaria.name
        self.settings = os.path.join(self.pasta, "settings.json")
        self.copia = os.path.join(self.pasta, "vaula-statusline", "statusline.py")

    def rodar(self, *argumentos):
        return subprocess.run(
            [sys.executable, os.path.join(AQUI, "install.py"), *argumentos], capture_output=True, text=True,
            timeout=60, env={**os.environ, "CLAUDE_CONFIG_DIR": self.pasta,
                             "VAULA_STATUSLINE_ESTADO": os.path.join(self.pasta, "estado")})

    def instalar(self, *argumentos):
        r = self.rodar(*argumentos)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)

    def gravar(self, texto):
        with open(self.settings, "w", encoding="utf-8") as arquivo:
            arquivo.write(texto)

    def ler(self):
        with open(self.settings, encoding="utf-8") as arquivo:
            return json.load(arquivo)

    def test_instala_atualiza_e_remove(self):
        antes = {"model": "opus", "nota": "ação", "statusLine": {"type": "command", "command": "outra"}, "z": 1}
        self.gravar(json.dumps(antes))
        self.instalar()
        self.instalar("--lang", "en")   # atualizar não pode perder a statusline anterior
        depois = self.ler()
        self.assertEqual(list(depois), list(antes))
        self.assertTrue(depois["statusLine"]["command"].endswith('statusline.py" --lang en'))
        self.assertTrue(os.path.exists(self.copia))
        self.instalar("--remove")
        self.assertEqual(self.ler(), antes)
        copias = [n for n in os.listdir(self.pasta) if n.startswith("settings.json.bak-vaula-")]
        self.assertEqual(len(copias), 3)   # uma por gravação, mesmo no mesmo segundo
        self.assertFalse(os.path.exists(os.path.dirname(self.copia)))

    def test_atualizar_mantem_as_opcoes(self):
        fim = lambda: self.ler()["statusLine"]["command"].split('statusline.py"')[1]
        self.instalar("--compact", "--theme", "light")
        self.assertEqual(fim(), " --compact --theme light")
        self.instalar()
        self.assertEqual(fim(), " --compact --theme light")
        self.instalar("--lines", "5h,cost")
        self.assertEqual(fim(), " --lines 5h,cost")
        self.instalar("--defaults")
        self.assertEqual(fim(), "")

    def test_opcao_invalida_nao_muda_nada(self):
        self.gravar("{}")
        self.assertNotEqual(self.rodar("--lines", "nada").returncode, 0)
        self.assertEqual(self.ler(), {})

    def test_sem_settings(self):
        self.instalar()
        self.assertEqual(list(self.ler()), ["statusLine"])
        self.instalar("--remove")
        self.assertEqual(self.ler(), {})

    def test_json_invalido_fica_intacto(self):
        self.gravar("{ // comentário\n}")
        self.assertNotEqual(self.rodar().returncode, 0)
        with open(self.settings, encoding="utf-8") as arquivo:
            self.assertEqual(arquivo.read(), "{ // comentário\n}")
        self.assertFalse(os.path.exists(self.copia))

    def test_remover_nao_mexe_na_statusline_de_outro(self):
        self.gravar('{"statusLine": {"type": "command", "command": "outra"}}')
        self.instalar("--remove")
        self.assertEqual(self.ler()["statusLine"]["command"], "outra")

    def test_comando_gravado_funciona_no_shell(self):
        self.instalar("--lang", "en")
        comando = self.ler()["statusLine"]["command"]
        shells = [["powershell", "-NoProfile", "-Command", comando]] if os.name == "nt" else [["sh", "-c", comando]]
        git_bash = r"C:\Program Files\Git\bin\bash.exe"
        if os.path.exists(git_bash):
            shells.append([git_bash, "-c", comando])
        for shell in shells:
            r = subprocess.run(shell, input=b'{"session_id": "x"}', capture_output=True, timeout=60,
                               env={**os.environ, "VAULA_STATUSLINE_ESTADO": os.path.join(self.pasta, "estado")})
            self.assertIn(b"CONTEXT", r.stdout, (shell, r.stderr))


if __name__ == "__main__":
    unittest.main()
