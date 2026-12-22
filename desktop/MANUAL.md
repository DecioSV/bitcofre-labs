# BitCofre LABS — manual para leigos

Versão 2026-12-21e (Linux).

> **Versão funcional completa, ainda sem auditoria externa
> independente.** Comece com dados fictícios de teste, migre senhas
> reais aos poucos e mantenha backup do cofre cifrado.

Produção: Seu Bit LABS
Idealização e execução: Décio Soares
Ferramentas usadas: Inkscape; Gimp; Python e; IA

No PDF, o índice logo abaixo é clicável: toque num item para ir
direto à seção. Ao fim de cada seção principal há um link discreto
**Voltar ao índice**. O painel de marcadores do leitor de PDF também
lista as seções.

## O que é

Um cofre de senhas para **Linux**, que mora no seu computador. Para
abrir, você responde a **três perguntas** que você mesmo criou. Tem
janela gráfica, estilo Seu Bit, e também a versão de terminal — o
mesmo cofre abre nas duas. Ele guarda senha e também **PIN**, quando
o site pede um PIN além da senha.

O backup é **um único arquivo cifrado**. Você pode guardá-lo numa
pasta local do Google Drive ou enviá-lo manualmente ao Drive. Nesta
versão Linux, o BitCofre **não faz login no Google nem sincroniza
sozinho**. Há também as versões Windows e Android, com manuais próprios; o backup cifrado é o mesmo nas três.

No cabeçalho da janela há um convite discreto, **“☕ Conheça o canal
Seu Bit”**. Ele só abre o canal no navegador padrão quando você
clica; ao abrir o programa, nada é acessado na rede. No canto do
cabeçalho, o botão **Sobre** está sempre visível: ele abre uma
janela com a versão, os créditos, os limites honestos e o mesmo
convite para o canal. É o mesmo conteúdo da aba **Sobre** em
**Configurações**, sem precisar caçar menu.

## Instalando (uma vez só)

O caminho recomendado é o **ambiente virtual** (`.venv`) dentro da
pasta do projeto: não mexe no Python do sistema, não pede senha de
administrador (sem `sudo` no pip) e, para remover tudo, basta apagar
a pasta `.venv`. O único momento com internet é o download da
instalação, vindo do PyPI, o repositório oficial do Python; depois
disso o programa não usa rede nenhuma.

Na pasta do projeto, no seu Debian:

```bash
cd bitcofre-labs
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
.venv/bin/python main.py
```

Se você já tinha o `.venv` da versão de terminal, é só rodar o
`pip install -r requirements.txt` de novo: ele acrescenta a
biblioteca das janelas (PySide6) e mantém a criptografia nas versões
fixadas e testadas.

Alternativa: os pacotes do próprio Debian, instalados com o seu
`sudo` (decisão sua; o programa nunca instala nada sem você confirmar
antes, e o pip nunca roda com sudo):

```bash
sudo apt install python3-pyside6.qtwidgets python3-argon2 python3-cryptography
```

Ou o pacote `.deb` do BitCofre, que entra no menu **Particular →
BitCofre LABS** e já pede essas dependências. Atualizar o programa
nunca sobrescreve o cofre: ele mora na sua pasta de dados
(`~/.local/share/bitcofre-labs/`), separado dos fontes.

Ao abrir, o programa verifica as dependências. Se faltar alguma, ele
explica em português, mostra o comando exato e só instala com a sua
confirmação. Se você recusar, nada é instalado — e a versão de
terminal continua disponível com `python3 main.py --cli`.

## Logo ao abrir: ele pede suas novas chaves

Na **primeira abertura**, ainda sem cofre definitivo, a primeira tela
já pede as suas **novas chaves**: as três perguntas e as três
respostas definitivas, direto, sem caçar menu.

1. Leia os avisos com calma:
   - As **perguntas ficam visíveis** na tela de desbloqueio. Quem vir
     as perguntas pode tentar adivinhar: escolha respostas **fortes e
     nada óbvias** — nada de data de nascimento, nome do cachorro ou
     time do coração.
   - **Não há recuperação**: esqueceu uma resposta, o cofre não abre.
     Nem o programa, nem ninguém, consegue recuperar.
   - Maiúsculas, acentos e espaços extras não importam: `São PAULO`
     e `sao paulo` são a mesma resposta.
2. Para cada pergunta, digite a resposta duas vezes. Os campos são
   escondidos, com botão **Mostrar/Ocultar** e a **contagem de
   caracteres** ao lado — só a contagem, nunca o conteúdo — para você
   enxergar se entrou caractere a mais ou a menos. Se as duas
   digitações não conferirem, a tela diz os dois tamanhos.
3. Marque que entendeu os avisos e clique em **Criar meu cofre com
   estas chaves**. O cofre nasce aberto.

Se você já tinha o **cofre fictício de teste**, ele não é confundido
com o definitivo: a tela avisa que ele continua onde está, sem apagar
nada, e oferece o botão **Abrir o cofre fictício de teste** no fim da
página. O caminho principal continua sendo criar o definitivo com as
novas chaves. Criar um cofre **nunca sobrescreve** um cofre existente.

## Abrindo o cofre nas próximas vezes

Nas aberturas seguintes, a tela mostra as suas três perguntas e pede
as três respostas. Errou alguma? O programa **não diz qual** — confira
as três e tente de novo. A cada erro seguido, ele espera um pouco
mais antes da próxima tentativa, com a contagem visível no botão.
Isso é proteção, não defeito.

A janela abre sempre **dentro do monitor** e lembra o tamanho e a
posição que você deixar ao fechar (inclusive maximizada). Se o
monitor mudar, ela volta para dentro da tela em vez de abrir fora.

## O cofre aberto: suas entradas

- **Buscar** — por título, usuário ou URL, sem se importar com
  acentos e maiúsculas.
- **Nova entrada** — título, usuário, senha (digite ou clique em
  **Gerar senha forte**), **PIN** opcional, URL e notas. Cofres
  antigos, sem PIN, abrem normalmente com o PIN em branco.
- **Ver uma entrada** — clique nela na lista. Senha e PIN aparecem
  escondidos; **Mostrar** / **Mostrar PIN** revelam por alguns
  segundos e escondem sozinhos. A busca não procura pelo PIN.
- **Copiar senha / Copiar PIN / Copiar usuário** — copia para a área de
  transferência e **limpa depois de alguns segundos** (padrão: 20),
  para a senha não ficar esquecida no copiar-e-colar.
- **Editar** — muda a entrada; **Excluir** pede confirmação.
- **Gerador** — inventa uma senha forte na hora, com tamanho e tipos
  de caractere à sua escolha; dá para copiar ou guardar como entrada.
- **Bloquear agora** — fecha o cofre na hora, limpa os segredos da
  tela e da área de transferência. Ele também bloqueia sozinho após
  alguns minutos sem uso (padrão: 5).

## Trocar as perguntas e respostas

Com o cofre aberto, **Trocar perguntas** cria novas chaves: as
entradas continuam as mesmas, muda só a chave. A partir da troca, o
cofre abre com as respostas **novas** — as antigas deixam de valer. A
cópia de segurança `.bak` anterior, se ligada, ainda abre com as
antigas; apague-a quando tiver certeza das novas, se quiser fechar
essa porta.

## Backup único: exportar e restaurar

Só vale o **backup mais recente**. Exportar de novo substitui o
backup anterior no destino, sem guardar versão antiga ao lado.

### Exportar para uma pasta ou para o Google Drive

1. Abra o cofre com as três respostas.
2. Clique em **Exportar backup** (no terminal: opção **9** com o
   cofre aberto).
3. Escolha o arquivo `bitcofre-backup.bitcofre.json` ou uma pasta.
   Se escolher uma pasta local sincronizada do Google Drive, o
   arquivo nasce lá dentro com esse nome fixo. Se não tiver essa
   pasta, exporte para o computador e envie o arquivo ao Drive
   manualmente, sempre com o mesmo nome, substituindo o anterior.
4. Se já houver backup no destino, confirme a substituição.

O arquivo vai **sempre cifrado**: senhas, PINs e respostas não vão
em texto puro. Antes de substituir, o programa confere a
integridade do novo backup; a troca é atômica, para uma falha não
destruir o backup bom.

### Restaurar

1. Baixe do Drive o `bitcofre-backup.bitcofre.json` mais recente,
   se ele não estiver numa pasta local.
2. No BitCofre, clique em **Restaurar backup** (no terminal: opção
   **5** com o cofre fechado ou **10** com ele aberto) e escolha o
   arquivo.
3. Confirme que, se as respostas baterem, o backup substitui o
   cofre atual deste computador.
4. Responda **somente às três perguntas do backup**.
5. Se as três respostas baterem, ele restaura e pede para abrir o
   cofre. Se alguma não bater, ou o arquivo estiver corrompido, ele
   mostra erro genérico, **não diz qual resposta errou**, espera um
   tempo cada vez maior entre tentativas e **não altera o cofre
   atual**.

Entrar na conta Google sozinho não abre o backup: sem as três
respostas, ele continua fechado. Guarde as respostas na memória e,
se quiser, numa folha de emergência impressa em lugar seguro, fora
do computador/celular.

Limite honesto: neste Linux não há login automático no Google
Drive nem sincronização automática. As versões Windows e Android
têm manuais próprios e usam o mesmo backup cifrado.

## Configurações

Botão **Configurações**, com abas. Você mexe numa cópia e só vale
depois de **Salvar**; **Cancelar** descarta; **Restaurar padrão**
volta ao jeitinho de fábrica (sem apagar cofre nem geometria da
janela).

- **Aparência** — prévia dos três ícones (Cadeado Pixel Clássico,
  **Chave Bit**, o padrão, e Terminal Seguro), tema grafite ou claro,
  contraste normal ou alto.
- **Segurança da sessão** — tempo para bloquear sozinho, atraso após
  erro, limpeza da área de transferência, tempo da senha mostrada e
  confirmações.
- **Gerador de senhas** — tamanho e tipos de caractere padrão.
- **Cofre local** — onde o cofre e as preferências moram, cópia
  local `.bak` antes de salvar, exportar e restaurar o backup único.
  Essa cópia `.bak` local é só uma rede de segurança ao salvar neste
  computador; o backup exportado continua sendo um só, o mais
  recente.
- **Sobre** — versão, como funciona, limites honestos, créditos e o
  mesmo convite clicável para o canal Seu Bit. O mesmo conteúdo abre
  pelo botão **Sobre** visível no cabeçalho da janela principal.

As preferências ficam num arquivo separado e **não guardam nenhum
segredo** — nem senha-mestra, nem as respostas.

## O cofre de teste fictício (para brincar)

Existe um cofre **só de teste**, com perguntas, respostas e entradas
inventadas e descartáveis — **nunca use estas nem parecidas num cofre
de verdade**:

1. *[TESTE] Qual é a cor fictícia do café de mentira?*
   → `azul de mentira`
2. *[TESTE] Qual é o nome do robô imaginário de teste?*
   → `Robô Zé Teste` (vale `robo ze teste`)
3. *[TESTE] Qual é a palavra mágica descartável de teste?*
   → `abracadabra-teste`

Um comando cria esse cofre e prova o programa de ponta a ponta:

```bash
.venv/bin/python teste_ponta_a_ponta.py
.venv/bin/python main.py --cofre cofre-teste-ficticio.bitcofre.json
```

## A versão de terminal

Tudo continua funcionando sem janela:

```bash
.venv/bin/python main.py --cli
```

O cofre criado no terminal abre na janela gráfica e vice-versa: é o
mesmo arquivo, o mesmo formato.

## Cuidados honestos

- **Sem auditoria externa independente.** A criptografia é de
  biblioteca consagrada (Argon2id + AES-256-GCM) e os testes passam,
  mas o conjunto ainda não foi auditado por terceiros. Comece com
  dados de teste e migre senhas reais aos poucos.
- **Perguntas visíveis** são um risco conhecido do desenho: respostas
  óbvias enfraquecem o cofre, por melhor que seja a cifra.
- **Sem recuperação.** Guarde as três respostas na memória — e o
  backup cifrado em lugar seguro.
- Se o computador tiver vírus ou alguém estiver olhando a tela,
  nenhum cofre local salva. Bloqueie ao sair de perto.
- O atraso entre tentativas vale nesta janela; contra uma cópia do
  arquivo atacada por fora, a defesa é o Argon2id e respostas fortes.

Sem prazo, sem pressão, só café e confusão. ☕
