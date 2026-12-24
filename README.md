# vaula-statusline

Painel da [Vaula Tecnologia](https://github.com/Vaula-Tecnologia) para a statusline do [Claude Code](https://code.claude.com): contexto, limites da assinatura, custo, cache e git, com gráficos no terminal.

**[Read this in English](README.en.md)**

![Painel com contexto, limites, custo, cache e pasta, em cores](docs/statusline-pt.png)

## Instalar

Precisa de Python 3.9 ou mais novo e de um terminal com cores de 24 bits (Windows Terminal, iTerm2, Kitty, WezTerm...).

No Claude Code, rode um comando de cada vez:

```
/plugin install vaula-statusline --marketplace Vaula-Tecnologia/vaula-statusline
/reload-plugins
/vaula-statusline:install
```

O último comando faz backup do `settings.json`, copia o script para `~/.claude/vaula-statusline` e troca só a chave `statusLine`. O painel aparece na próxima atualização, e os gráficos se preenchem com o uso.

Em versões do Claude Code anteriores à 2.1.275, troque a primeira linha por `/plugin marketplace add Vaula-Tecnologia/vaula-statusline` e `/plugin install vaula-statusline@vaula-statusline`.

- **Atualizar:** atualize o plugin em `/plugin` e rode `/vaula-statusline:install` de novo.
- **Remover:** rode `/vaula-statusline:uninstall`, que devolve a statusline anterior, e só depois desinstale o plugin.

### Sem o plugin

```
git clone https://github.com/Vaula-Tecnologia/vaula-statusline.git
cd vaula-statusline
python3 install.py
```

No Windows, use `python` no lugar de `python3`. Para remover, `python3 install.py --remove`.

## Opções

Passe as opções ao instalar, por exemplo `/vaula-statusline:install --compact`. Para mudar depois, rode o comando de novo com todas as opções que quiser. Sem opções, ele mantém as atuais; `--defaults` volta ao padrão.

| Opção | O que faz |
|---|---|
| `--compact` | duas linhas, com o essencial |
| `--lines 5h,7d,cost` | só as linhas escolhidas, nessa ordem: `model`, `context`, `5h`, `7d`, `cost`, `cache`, `folder` |
| `--theme light` ou `dark` | cores para fundo claro ou escuro |
| `--lang pt` ou `en` | idioma |

**Modo compacto.** `→89%` é a previsão para o fim da janela. Se faltar espaço, somem as barras e depois o modelo; os limites ficam.

![Modo compacto, em duas linhas](docs/statusline-pt-compact.png)

**Tema claro.** Sem `--theme`, o painel usa cores claras se o tema do Claude Code no seu `settings.json` for claro. Se ele for `auto` ou personalizado e o fundo do terminal for claro, use `--theme light`.

![Tema claro](docs/statusline-pt-light.png)

**Idioma e fuso.** Sem `--lang`, o painel sai em português se o sistema estiver em português e em inglês nos demais casos. Os horários seguem o fuso do computador, inclusive o horário de verão.

## Como ler

| Linha | O que mostra |
|---|---|
| CONTEXTO | % até a compactação automática, tokens no contexto, gráfico do que cada resposta adicionou, crescimento mediano e respostas até encher |
| LIMITE 5H / 7D | % usada. O traço `│` marca quanto da janela já passou: barra além do traço é uso acima do ritmo. "No ritmo atual" é a previsão para o fim da janela; "esgota" só aparece se ela passar de 100% |
| CUSTO | estimativa a preço de tabela da API (não é cobrança da assinatura), gasto da última hora em fatias de 3 min, US$/h (após 5 min de observação) |
| CACHE | acerto na sessão, até quando fica quente, quanto será regravado se esfriou |
| PASTA | pasta, branch, `~` arquivos rastreados alterados, `↑↓` commits à frente/atrás, PR |

### De onde vem a previsão

A previsão usa o ritmo recente: a última hora no limite de 5 horas e as últimas 24 horas no semanal. Assim, uma manhã parada não esconde uma hora puxada. Enquanto não há observação suficiente, ela é misturada com a média da janela inteira. As leituras são compartilhadas entre as sessões, então uma sessão parada também mostra o uso atual.

Os limites só aparecem para quem usa assinatura do Claude. Em terminal estreito, as partes menos importantes de cada linha somem.

## Privacidade

O script não acessa a rede e não lê suas conversas. Ele usa o JSON que o Claude Code envia, roda `git status` na pasta atual e grava só isto:

- Amostras de custo e contexto por sessão, leituras dos limites e o cache do git, em `%LOCALAPPDATA%\vaula-statusline` (Windows) ou `~/.cache/vaula-statusline`. Arquivos sem uso há 30 dias são apagados. A variável `VAULA_STATUSLINE_ESTADO` muda a pasta.
- `claude-rate-limits.json`, na pasta temporária: a última leitura dos limites, para scripts que queiram pausar antes de estourar.

## Desenvolver

```
python -m unittest -v
python test_statusline.py demo 130 --compact --lang en
```

`docs/gerar_imagens.py` refaz as imagens deste README. O segundo comando acima desenha o painel com dados fictícios na largura e com as opções informadas. Os campos de entrada estão na [documentação da statusline](https://code.claude.com/docs/en/statusline).

## Licença

[MIT](LICENSE). Projeto independente, sem vínculo com a Anthropic.
