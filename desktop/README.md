# BitCofre LABS — cofre local de senhas, gráfico e por terminal

> **Versão funcional completa (2026-12-21e), ainda sem auditoria
> externa independente.** Comece com dados fictícios de teste, migre
> senhas reais aos poucos e mantenha backup do cofre cifrado.

Cofre de senhas **para Linux**, local, sem login nem sincronização
automática. Janela gráfica estilo Seu Bit (PySide6) e versão de
terminal (`--cli`), sobre o mesmo núcleo criptográfico e o mesmo
formato de arquivo — cofre criado numa interface abre na outra.
Guarda senha e PIN. O backup único cifrado pode ficar numa pasta
local do Google Drive ou ser enviado manualmente ao Drive. Há
versões Windows e Android com o mesmo formato de cofre/backup.

Produção: Seu Bit LABS
Idealização e execução: Décio Soares
Ferramentas usadas: Inkscape; Gimp; Python e; IA

## Logo ao abrir: ele pede suas novas chaves

Na primeira abertura, ainda sem cofre definitivo, a primeira tela já
pede as **novas chaves**: as três perguntas e respostas definitivas,
direto, sem caçar menu — com os avisos de perguntas visíveis, sem
recuperação e respostas fortes, campos mascarados com
mostrar/ocultar, contagem de caracteres e confirmação de cada
resposta. Se só existir o cofre fictício de teste, ele continua
acessível sem apagar nada, e o caminho principal é criar o
definitivo. Nas aberturas seguintes, a tela pede as três respostas
para desbloquear. Com o cofre aberto, dá para **trocar as perguntas
e respostas** (recifra com chave e salt novos).

## A ideia em 30 segundos

- Para abrir o cofre, você responde a **três perguntas** que você
  mesmo criou. As três respostas, combinadas, derivam a chave com
  **Argon2id** (64 MiB, 3 passadas, salt aleatório).
- As entradas (título, usuário, senha, PIN, URL, notas) ficam cifradas com
  **AES-256-GCM**, nonce novo a cada salvamento, salvamento atômico,
  permissão 0600. Biblioteca consagrada, nada de criptografia
  caseira.
- Errou? O programa **não diz qual resposta errou** e espera um tempo
  cada vez maior entre tentativas (atraso progressivo, com contagem
  visível na janela).
- Maiúsculas, acentos e espaços extras não importam: `São PAULO` e
  `sao paulo` são a mesma resposta. Caracteres invisíveis de terminal
  ou colagem também são limpos na leitura.
- Identidade Seu Bit: grafite `#1E2430`, verde Bit `#2ECC71`, âmbar
  Café `#F2B705`, off-white `#F7F3E9`; ícone **Chave Bit** (padrão),
  com Cadeado Pixel Clássico e Terminal Seguro alternáveis em
  Configurações → Aparência, com prévia dos três.
- Janela dentro da área útil do monitor desde a primeira abertura
  (mínimo pequeno, painéis com rolagem), lembrando tamanho/posição.
- Senha mostrada some sozinha após alguns segundos; copiar limpa a
  área de transferência depois do uso; bloquear (manual ou por
  inatividade) limpa segredos da tela e a chave da memória, no
  melhor esforço do Python.
- **Backup único cifrado**: exportar substitui atomicamente o backup
  anterior no destino, sem `.bak` dele; restaurar pede somente as
  três respostas e só substitui o cofre atual depois de conferir a
  descriptografia autenticada. Erro ou corrupção não tocam no atual.
- **PIN próprio** por entrada, mascarado, fora da busca; cofres
  antigos sem PIN migram com PIN em branco, sem perda.
- Convite discreto no cabeçalho e no **Sobre** para o canal Seu Bit
  (`https://www.youtube.com/@SeuBit-DSV`), aberto no navegador
  padrão somente ao clicar; sem rede ao iniciar e sem rastreamento.
- Botão **Sobre** visível no cabeçalho da janela principal, abrindo
  diálogo com versão, créditos, limites honestos e o convite do
  canal — mesmo conteúdo da aba **Sobre** em Configurações (fonte
  única `_conteudo_sobre`, sem texto duplicado divergente).

## Limites honestos (leia antes de confiar)

1. **As perguntas ficam visíveis** na tela de desbloqueio — é o
   desenho pedido, mas é um risco conhecido: quem vir as perguntas
   pode tentar adivinhar as respostas. Respostas precisam ser
   **fortes e nada óbvias**. Três respostas fracas = cofre fraco.
2. **Não há recuperação.** Esqueceu uma resposta, o cofre não abre.
3. **O atraso progressivo só vale nesta janela.** Contra cópia do
   arquivo atacada por fora, a defesa é o custo do Argon2id e a força
   das respostas.
4. **Computador comprometido, cofre comprometido.** Vírus, keylogger
   ou alguém olhando a tela vencem qualquer cofre local.
5. **Sem auditoria externa independente.** A criptografia é de
   biblioteca consagrada, o formato está documentado e os testes
   passam, mas o conjunto não passou por auditoria de terceiros.
   Por isso: comece com dados de teste, migre aos poucos, backup
   sempre.

## Como rodar

Requer Python 3.11+. Dependências declaradas em `requirements.txt`:
PySide6-Essentials (janelas), argon2-cffi (Argon2id) e cryptography
(AES-GCM), com a criptografia em versões fixadas e testadas. Ao
abrir, o programa verifica as dependências: se faltar alguma, explica
em português, mostra o comando exato e só instala com a confirmação
do Patrão — nunca pip com sudo; no Python do Debian, o caminho é o
pacote apt.

Caminho recomendado, venv dentro da pasta do projeto (sem sudo, sem
tocar no Python do sistema; o único download é o do PyPI na
instalação — depois disso, nada de rede):

```bash
cd bitcofre-labs
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
.venv/bin/python main.py          # janela gráfica
.venv/bin/python main.py --cli    # versão de terminal
```

Quem já tinha o `.venv` da versão de terminal só roda o
`pip install -r requirements.txt` de novo: entra o PySide6 e a
criptografia continua nas versões fixadas.

Alternativa no Debian 13, pacotes do sistema (com o sudo do Patrão):

```bash
sudo apt install python3-pyside6.qtwidgets python3-argon2 python3-cryptography
python3 main.py
```

Ou o pacote `.deb` (`bitcofre-labs_2026.12.21e_all.deb`), menu
**Particular → BitCofre LABS**, com essas dependências declaradas.
Dados em `~/.local/share/bitcofre-labs/`, preservados em atualizações
— atualizar nunca sobrescreve o cofre.

Opções: `--cli`, `--pasta-dados PASTA`, `--cofre ARQUIVO`,
`--preferencias ARQUIVO`, `--versao`. Sem PySide6, a versão de
terminal continua; sem as bibliotecas de criptografia, o programa se
recusa a criar/abrir cofre — nunca usa substituto caseiro.

## Cofre de teste fictício (para brincar)

Existe um cofre **só de teste**, com perguntas, respostas e entradas
inventadas e descartáveis, em `cofre-teste-ficticio.bitcofre.json`,
fora do caminho do cofre definitivo — e ele **não vai no zip de
fontes** (cofre nenhum vai). Um comando recria e prova tudo:

```bash
.venv/bin/python teste_ponta_a_ponta.py
.venv/bin/python main.py --cofre cofre-teste-ficticio.bitcofre.json
```

Perguntas e respostas de teste — **públicas de propósito,
descartáveis; nunca use estas nem parecidas num cofre de verdade**:

| Pergunta | Resposta |
|---|---|
| [TESTE] Qual é a cor fictícia do café de mentira? | `azul de mentira` |
| [TESTE] Qual é o nome do robô imaginário de teste? | `Robô Zé Teste` |
| [TESTE] Qual é a palavra mágica descartável de teste? | `abracadabra-teste` |

## Arquivos locais

| Arquivo | O que é |
|---|---|
| `cofre.bitcofre.json` | O cofre cifrado (formato abaixo). Permissão 0600. |
| `cofre.bitcofre.json.bak` | Rede de segurança local anterior ao salvar/trocar perguntas (também cifrada). Não é o backup exportado. |
| `bitcofre-backup.bitcofre.json` | Backup único exportado (envelope abaixo), para pasta/arquivo escolhido, ex. pasta local do Drive. |
| `preferencias.json` | Só aparência/comportamento/janela. **Sem segredos** — o programa recusa gravar chave que pareça segredo. |

Criar um cofre **nunca sobrescreve** um cofre existente.

### Formato do arquivo do cofre

JSON legível por fora, segredo nenhum em texto puro:

```json
{
  "formato": "bitcofre-labs",
  "versao": 1,
  "criado_em": "2026-12-19T14:00:00-03:00",
  "perguntas": ["...", "...", "..."],
  "kdf": {
    "nome": "argon2id",
    "salt_b64": "...",
    "time_cost": 3, "memory_cost_kib": 65536,
    "parallelism": 2, "hash_len": 32, "version": 19
  },
  "cifra": { "nome": "AES-256-GCM", "nonce_b64": "..." },
  "ciphertext_b64": "..."
}
```

- `salt` aleatório de 16 bytes; chave de 32 bytes via Argon2id sobre
  as três respostas normalizadas e combinadas com comprimento
  prefixado (sem ambiguidade entre respostas).
- `nonce` aleatório novo a cada salvamento; o cabeçalho entra como
  dados associados (AAD) do AES-GCM: adulterar o cabeçalho invalida a
  abertura.
- Dentro do texto cifrado: `{"entradas": [{id, titulo, usuario,
  senha, pin, url, notas, criado_em, atualizado_em}, ...]}`. Entrada
  antiga sem `pin` é migrada em memória para `pin: ""`.

### Formato do backup único

```json
{
  "formato": "bitcofre-labs-backup",
  "versao": 1,
  "criado_em": "2026-12-21T13:51:09-03:00",
  "cofre": { "...documento do cofre acima..." }
}
```

Nome fixo recomendado: `bitcofre-backup.bitcofre.json`. Exportar
confere o envelope por descriptografia autenticada antes da troca
atômica e remove `.bak` do destino. Restaurar aceita este envelope
(e, por compatibilidade, um cofre cifrado antigo sem envelope),
deriva a chave das três respostas e só grava no destino depois que
o AES-GCM autentica; falha deixa o cofre atual intacto. Este é o
contrato para reaproveitar depois em outra plataforma.

## Configurações

Janela de Configurações com abas, editando uma cópia — só grava no
**Salvar**; **Cancelar** descarta; **Restaurar padrão** volta ao
jeitinho de fábrica sem apagar cofre nem geometria da janela.

- **Aparência** — prévia dos três ícones, tema grafite/claro,
  contraste, banner do terminal.
- **Segurança da sessão** — bloquear por inatividade (padrão 5 min),
  atraso após erro, limpeza da área de transferência (padrão 20 s),
  tempo da senha mostrada (padrão 10 s), confirmações.
- **Gerador de senhas** — comprimento, classes, evitar ambíguos.
- **Cofre local** — onde moram cofre e preferências, cópia `.bak`,
  exportar/restaurar backup único.
- **Sobre** — versão, como funciona, limites honestos, créditos
  (também pelo botão **Sobre** no cabeçalho da janela principal).

## Testes

Só dados fictícios, biblioteca padrão (`unittest`):

```bash
.venv/bin/python -m unittest discover -s tests -v
.venv/bin/python teste_ponta_a_ponta.py
```

Cobrem o núcleo (normalização, invisíveis, gerador, preferências sem
segredos, ícones/tema, atraso, timeout, CRUD, criar/abrir com
Argon2id + AES-GCM, erro sem revelar qual resposta, não sobrescrever,
sem texto puro, adulteração, fluxo interativo de criação) e as
novidades da versão gráfica (troca de perguntas recifrando,
backup único cifrado, geometria dentro do monitor, verificação
de dependências sem pip com sudo, e os fluxos da janela exercitados
offscreen: primeira abertura pedindo as novas chaves, cofre de teste
sem confundir, desbloqueio, CRUD/busca, gerador, bloqueio limpando a
área de transferência, PIN mascarado/copiar, troca de perguntas e
exportar/restaurar backup pela
tela). Sem PySide6, os testes gráficos são pulados com aviso.

## Estrutura

```
bitcofre-labs/
├── main.py                  # gráfica por padrão; --cli p/ terminal
├── teste_ponta_a_ponta.py   # cria/prova o cofre de teste fictício
├── requirements.txt         # PySide6 + criptografia (fixada)
├── README.md  MANUAL.md  MANUAL.pdf
├── assets/                  # ícone Chave Bit e retrato do Seu Bit
├── packaging/gerar-pacotes.py
├── bitcofre/
│   ├── gui.py               # janela gráfica estilo Seu Bit
│   ├── cli.py               # menus e fluxos do terminal
│   ├── vault.py             # formato, criar/abrir/trocar, backup
│   ├── crypto.py            # Argon2id + AES-256-GCM, normalização
│   ├── dependencias.py      # verificação amigável na abertura
│   ├── geometria.py         # janela dentro do monitor, lembrada
│   ├── prefs.py             # preferências separadas, sem segredos
│   ├── generator.py         # gerador de senhas (módulo secrets)
│   ├── session.py           # timeout e atraso progressivo
│   └── theme.py             # paleta e ícones do terminal
└── tests/                   # test_bitcofre.py + test_grafica.py
```

## Créditos

Produção: Seu Bit LABS
Idealização e execução: Décio Soares
Ferramentas usadas: Inkscape; Gimp; Python e; IA

Sem prazo, sem pressão, só café e confusão. ☕
