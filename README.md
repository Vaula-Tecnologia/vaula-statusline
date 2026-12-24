# vaula-statusline

Painel da [Vaula Tecnologia](https://github.com/Vaula-Tecnologia) para a statusline do [Claude Code](https://code.claude.com): contexto, limites da assinatura, custo, cache e git, com gráficos no terminal.

**[Read this in English](README.en.md)**

```
vaula●  Opus 5.6 max  Statusline da Vaula
• CONTEXTO  █████████▎            46%  460k  ▇█▅▇▄▅▇█▅▇▄▅▇█▅▇▄▅▇▄  +3,0k/resposta  cheio em ~178 respostas
• LIMITE 5H ████████▍│            42%  zera qui 0h32 (em 2h36)  no ritmo atual: 88%
• LIMITE 7D ███████████│██▎       71%  esgota sex 13h09  zera sáb 21h56 (em 3d 0h)  no ritmo atual: 124%
• CUSTO     US$ 71,60 est.  ▂▂▅▅▁▁██▃▃▂▂▅▅▁▁██▃▃ 1h  US$ 20,30/h  sessão 3h24, API 3h14  +812 −97 linhas
• CACHE     98,7% de acerto  quente até 22h46  leu 183k, gravou 2,2k  2 falhas
• PASTA     D:\Dev\Vaula\projetos\vaula-statusline  ⎇ main ~3
```

## Instalar

Precisa de Python 3.9 ou mais novo e de um terminal com cores de 24 bits (Windows Terminal, iTerm2, Kitty, WezTerm...).

1. Baixe o projeto:

   ```
   git clone https://github.com/Vaula-Tecnologia/vaula-statusline.git
   ```

2. Em `~/.claude/settings.json`, acrescente o bloco abaixo com o caminho completo de onde você clonou. Se já houver um `statusLine`, substitua-o.

   macOS e Linux:

   ```json
   "statusLine": {
     "type": "command",
     "command": "python3 \"/caminho/para/vaula-statusline/statusline.py\"",
     "refreshInterval": 10
   }
   ```

   Windows (use barras normais no caminho):

   ```json
   "statusLine": {
     "type": "command",
     "command": "python \"C:/caminho/para/vaula-statusline/statusline.py\"",
     "refreshInterval": 10
   }
   ```

O painel aparece na próxima atualização. Os gráficos começam vazios e se preenchem com o uso.

## Idioma e fuso

O painel sai em português se o sistema estiver em português e em inglês nos demais casos. Para escolher, acrescente `--lang pt` ou `--lang en` ao fim do comando:

```json
"command": "python3 \"/caminho/para/vaula-statusline/statusline.py\" --lang en"
```

Os horários seguem o fuso do computador, inclusive o horário de verão.

## Como ler

| Linha | O que mostra |
|---|---|
| CONTEXTO | % até a compactação automática, tokens no contexto, gráfico do que cada resposta adicionou, crescimento mediano e respostas até encher |
| LIMITE 5H / 7D | % usada. O traço `│` marca quanto da janela já passou: barra além do traço é uso acima do ritmo. "No ritmo atual" é a projeção linear para o fim da janela; "esgota" só aparece se ela passar de 100% |
| CUSTO | estimativa a preço de tabela da API (não é cobrança da assinatura), gasto da última hora em fatias de 3 min, US$/h (após 5 min de observação) |
| CACHE | acerto na sessão, até quando fica quente, quanto será regravado se esfriou |
| PASTA | pasta, branch, `~` arquivos rastreados alterados, `↑↓` commits à frente/atrás, PR |

Os limites só aparecem para quem usa assinatura do Claude. Em terminal estreito, as partes menos importantes de cada linha somem.

## Privacidade

O script não acessa a rede e não lê suas conversas. Ele usa o JSON que o Claude Code envia, roda `git status` na pasta atual e grava só isto:

- Amostras de custo e contexto por sessão e o cache do git, em `%LOCALAPPDATA%\vaula-statusline` (Windows) ou `~/.cache/vaula-statusline`. Arquivos sem uso há 30 dias são apagados. A variável `VAULA_STATUSLINE_ESTADO` muda a pasta.
- `claude-rate-limits.json`, na pasta temporária: a última leitura dos limites, para scripts que queiram pausar antes de estourar.

## Desenvolver

```
python -m unittest -v
python test_statusline.py demo 130 en
```

O segundo comando desenha o painel com dados fictícios na largura e no idioma informados. Os campos de entrada estão na [documentação da statusline](https://code.claude.com/docs/en/statusline).

## Licença

[MIT](LICENSE). Projeto independente, sem vínculo com a Anthropic.
