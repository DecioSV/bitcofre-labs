# BitCofre LABS — manual para leigos (Windows)

Versão 2026-12-21e (Windows).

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

Um cofre de senhas para **Windows**, que mora no seu computador.
Para abrir, você responde a **três perguntas** que você mesmo criou.
Ele guarda senha e também **PIN**, quando o site pede um PIN além da
senha. É o mesmo cofre da versão Linux: o mesmo formato de arquivo,
a mesma criptografia (Argon2id + AES-256-GCM) — um backup feito
numa versão abre na outra.

O backup é **um único arquivo cifrado**
(`bitcofre-backup.bitcofre.json`). Você pode guardá-lo numa pasta
local do Google Drive ou enviá-lo manualmente ao Drive. O BitCofre
**não faz login no Google, não sincroniza sozinho, não tem
telemetria e não guarda nada em nuvem própria**: sem você clicar
para exportar, nada sai do seu computador.

No cabeçalho da janela há um convite discreto, **“☕ Conheça o canal Seu Bit”**. Ele só abre o canal no navegador padrão quando você
clica; ao abrir o programa, nada é acessado na rede. No canto do
cabeçalho, o botão **Sobre** está sempre visível: ele abre uma
janela com a versão, os créditos, os limites honestos e o mesmo
convite para o canal. É o mesmo conteúdo da aba **Sobre** em
**Configurações**, sem precisar caçar menu.

## Um limite honesto, antes de instalar

O programa pronto (`BitCofreLABS.exe`) **nasce no seu Windows**:
o instalador abaixo gera esse arquivo no seu próprio computador,
a partir dos fontes que você descompactou. Por isso ele ainda
**não foi testado num Windows real** pela equipe — o primeiro
teste de verdade é o seu. Comece com dados fictícios, confira se
abre, fecha, bloqueia e restaura o backup, e só depois migre
senhas reais, aos poucos. Se algo der erro, guarde um print da
tela do instalador e mostre para quem te passou o programa.

## Instalando (uma vez só)

Você precisa de internet **só nesta primeira vez** e de alguns
minutos. **Não precisa ser administrador.**

1. Descompacte o ZIP inteiro numa pasta sua (por exemplo, em
   Downloads ou Documentos). Não rode de dentro do ZIP sem
   descompactar.
2. Clique duas vezes em **`INSTALAR-WINDOWS.bat`** (ele fica na
   pasta descompactada; se não estiver na raiz, está dentro da
   pasta `packaging`).
3. Leia a tela preta e aperte uma tecla para continuar. O
   instalador faz, nesta ordem:
   - procura o Python 3.11 ou mais novo (o atalho falso da
     Microsoft Store **não** conta como Python e é recusado);
   - se não tiver, baixa o Python **oficial** de python.org e
     instala só para o seu usuário, com pip e PATH;
   - prepara as bibliotecas num ambiente isolado seu
     (`%LocalAppData%\BitCofreLABS-build\venv`), nas versões
     fixadas e testadas;
   - gera o `BitCofreLABS.exe` (arquivo único, com ícone);
   - instala o programa em
     `%LocalAppData%\Programs\BitCofreLABS` e cria atalhos na
     **Área de Trabalho** e no **Menu Iniciar → Particular**.
4. No fim, ele pergunta se quer abrir o BitCofre agora.

Depois de instalado, o programa abre pelo atalho e **não precisa
mais de Python nem de internet**. A pasta descompactada pode ser
guardada (para atualizar depois) ou apagada; o ambiente de
construção em `%LocalAppData%\BitCofreLABS-build` também pode ser
apagado — o instalador recria se precisar.

### O aviso azul do SmartScreen

Na primeira abertura, o Windows pode mostrar a tela azul
**“O Windows protegeu o seu PC”**. Isso acontece porque o programa
é novo e não tem assinatura digital paga — não quer dizer que ele
tenha vírus. Para abrir: clique em **“Mais informações”** e depois
em **“Executar assim mesmo”**. Se o seu antivírus perguntar, é a
mesma história: arquivo novo, gerado no seu computador. A primeira
abertura também demora um pouco mais, porque o arquivo único se
descompacta antes de mostrar a janela.

### Alternativa sem gerar o .exe

Quem já tem Python 3.11+ pode clicar duas vezes em
**`INICIAR.bat`**: ele roda o BitCofre direto dos fontes, com as
bibliotecas num ambiente isolado (`.venv`) dentro da pasta. O
cofre é o mesmo, no mesmo lugar. Sem Python, esse caminho não
funciona — use o instalador completo.

## Onde ficam os seus dados

- **Cofre e preferências:** `%APPDATA%\BitCofreLABS`
  (o arquivo do cofre é `cofre.bitcofre.json`; as preferências,
  `preferencias.json`, sem segredo nenhum).
- **Programa:** `%LocalAppData%\Programs\BitCofreLABS`
  (o `.exe`, o manual e o desinstalador).
- **Ambiente de construção:** `%LocalAppData%\BitCofreLABS-build`
  (só serve para gerar o `.exe`; pode apagar).

Atualizar ou desinstalar o programa **nunca apaga nem sobrescreve
o cofre**: ele mora separado, na pasta de dados. Para achar a
pasta de dados, aperte `Win+R`, digite `%APPDATA%\BitCofreLABS` e
aperte Enter.

## Logo ao abrir: ele pede suas novas chaves

Na **primeira abertura**, ainda sem cofre, a primeira tela já pede
suas **novas chaves**: crie as **três perguntas** e as **três
respostas** definitivas. São elas que abrem o cofre — maiúsculas,
acentos e espaços extras não importam, mas a resposta precisa ser
a mesma. As perguntas ficam visíveis na tela de desbloqueio (para
você lembrar), então escolha perguntas cujas respostas só você
saiba.

**Não há recuperação.** Se esquecer uma resposta, ninguém — nem o
Seu Bit LABS — consegue abrir o cofre. Guarde as três respostas
num lugar seguro fora do computador, se isso fizer sentido para
você.

Nas aberturas seguintes, a tela pede as três respostas para
desbloquear. Se errar, a mensagem é genérica (não diz qual
resposta falhou) e a espera para tentar de novo cresce a cada erro
(atraso progressivo). O cofre bloqueia sozinho após alguns minutos
sem uso e ao fechar a janela.

## Guardando senhas e PINs

Com o cofre aberto, cada entrada guarda nome, usuário, senha e,
quando o site pede, um **PIN** separado — senha e PIN ficam
mascarados na tela e só aparecem quando você pede para mostrar.
Copiar coloca o valor na área de transferência, que é limpa depois
de alguns segundos. Bloqueie o cofre ao sair de perto do
computador: computador comprometido ou alguém olhando a tela
vencem qualquer cofre local.

## Backup único cifrado

O botão de exportar grava **um único arquivo cifrado**,
`bitcofre-backup.bitcofre.json`, no lugar que você escolher — por
exemplo, a pasta local do Google Drive no seu Windows, um pen
drive ou outra pasta. Exportar de novo **substitui** o backup
anterior: só o mais recente vale, sem versões antigas acumuladas.
O arquivo vai cifrado com as mesmas três respostas; quem pegar o
arquivo sem as respostas não lê nada.

Faça o backup depois de cadastrar ou mudar senhas importantes, e
guarde uma cópia fora do computador (Drive, pen drive). É esse
arquivo que salva você se o computador quebrar ou for roubado.

## Restaurando o backup

Em outro computador (ou no mesmo, depois de um problema), instale
o BitCofre, abra e use **Restaurar backup cifrado**, escolhendo o
arquivo `bitcofre-backup.bitcofre.json`. O programa mostra as três
perguntas do backup e pede as três respostas: **só restaura se as
respostas baterem**. Se não baterem, nada muda — o cofre atual
deste computador fica intacto. Depois de restaurar, abra o cofre
com as três respostas dele, como sempre.

## Atualizando

Descompacte a versão nova e rode o `INSTALAR-WINDOWS.bat` de novo.
Ele regenera o `.exe`, substitui o programa e os atalhos, e o
cofre em `%APPDATA%\BitCofreLABS` continua onde estava, sem ser
tocado. Feche o BitCofre antes de atualizar, para o arquivo poder
ser substituído.

## Desinstalando

Na pasta do programa (`%LocalAppData%\Programs\BitCofreLABS`) há o
**`DESINSTALAR.bat`**: ele remove o programa, os atalhos e o
ambiente de construção, sem pedir administrador — e **preserva o
cofre** em `%APPDATA%\BitCofreLABS`. Se um dia quiser remover tudo
mesmo, apague essa pasta na mão, mas só depois de fazer o backup
único cifrado e guardar as três respostas.

## Se algo der errado

- **“Python não encontrado” no INICIAR.bat:** use o
  `INSTALAR-WINDOWS.bat`, que instala o Python oficial sozinho.
- **O instalador parou no download:** confira a internet e rode de
  novo; ele continua de onde parou e não apaga nada.
- **A janela não abriu:** guarde um print da tela de erro e mostre
  para quem te passou o programa. Seu cofre não foi tocado.
- **Esqueci uma resposta:** não há recuperação — é assim por
  desenho, para ninguém abrir seu cofre. O backup também pede as
  mesmas três respostas.

Sem prazo, sem pressão, só café e confusão. ☕
