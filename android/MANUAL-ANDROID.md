# BitCofre LABS para Android — Manual do usuário

> Versão do aplicativo: **2026-12-22a** · Para celulares Android 8.0 ou mais novos.
> Este manual foi escrito para quem não é da área de informática. Se alguma
> palavra parecer estranha, ela é explicada no caminho.

## 1. O que é o BitCofre LABS

O BitCofre é um cofre de senhas que mora **só no seu celular**. Nele você
guarda entradas como banco, e-mail e cartão — cada uma com título, usuário,
senha, PIN, site e notas. Tudo fica **cifrado** (embaralhado com matemática
forte) dentro do aparelho.

Ele não tem conta, não tem login com Google, não manda nada para a internet
e não pede nenhuma permissão ao Android. A única saída de dados é o
**backup cifrado** que você mesmo exporta, quando quiser, para o Google
Drive ou para uma pasta sua.

O cofre abre com as respostas de **três perguntas criadas por você**. As
perguntas ficam visíveis na tela de desbloqueio; as respostas nunca são
guardadas em lugar nenhum — nem no celular, nem no backup.

## 2. Antes de começar — leia com calma

- **Não há recuperação.** Se você esquecer uma das três respostas, ninguém
  consegue abrir o cofre: nem o Seu Bit LABS, nem o Google, nem um técnico.
  Isso é de propósito — é o que protege suas senhas se o celular for roubado.
- **Escolha respostas fortes e nada óbvias.** Evite nome de filho, data de
  nascimento, time do coração e outras coisas que aparecem nas redes
  sociais. Prefira lembranças só suas, com várias palavras.
- **Comece com dados de teste.** Crie o cofre, guarde uma entrada inventada,
  faça o backup, bloqueie, desbloqueie, restaure. Só depois de ver que
  funciona, coloque senhas de verdade — e aos poucos.
- **Faça o backup logo depois de criar o cofre** (capítulo 8). Sem backup,
  se o celular quebrar ou for roubado, o cofre vai junto.
- Este aplicativo ainda **não passou por auditoria externa independente**
  (capítulo 14). Ele usa bibliotecas de criptografia consagradas e o mesmo
  formato do BitCofre do computador, mas a recomendação continua: teste
  primeiro, senhas reais aos poucos.

## 3. Instalar o aplicativo (arquivo APK)

O BitCofre Android não está na Play Store. Ele chega como um arquivo
chamado **APK** (por exemplo, `BitCofre-LABS-Android-2026-12-22a.apk`),
parecido com um instalador de programa no computador.

1. Receba o arquivo APK (por exemplo, pelo Google Drive, e-mail ou cabo) e
   toque nele no celular.
2. O Android pode avisar que o arquivo veio de fora da Play Store e pedir
   permissão para instalar. Isso é normal para aplicativos distribuídos
   assim. Toque em **Configurações**, permita **Instalar aplicativos
   desconhecidos** apenas para o aplicativo que você usou para abrir o APK
   (Arquivos, Drive etc.) e volte.
3. Toque em **Instalar**. Se o Play Protect mostrar um aviso de aplicativo
   desconhecido, toque em **Mais detalhes** e depois em **Instalar assim
   mesmo** — somente se o arquivo veio de uma fonte em que você confia
   (o Seu Bit LABS).
4. Abra o **BitCofre LABS** pelo ícone novo na tela inicial.

Sobre a **assinatura**: o APK é assinado com uma chave própria do Seu Bit
LABS (não é a assinatura da Play Store). É essa assinatura que garante que
uma atualização futura veio do mesmo lugar: o Android só aceita atualizar o
BitCofre com um APK assinado pela **mesma chave**. Se um dia aparecer um
"BitCofre" pedindo para desinstalar o atual antes de instalar, desconfie e
não instale.

Para atualizar no futuro, basta instalar o APK novo por cima do atual, sem
desinstalar: o cofre e as entradas continuam lá. **Nunca desinstale o
aplicativo sem antes exportar o backup** — desinstalar apaga o cofre do
aparelho.

## 4. Permissões

O BitCofre **não pede nenhuma permissão**: nada de internet, contatos,
localização, câmera ou arquivos. Quando você exporta ou restaura um backup,
quem mostra as pastas e o Google Drive é o próprio Android (o "seletor de
arquivos"), e o BitCofre só enxerga o arquivo que você escolheu.

## 5. Primeira abertura: criar as três perguntas

Na primeira abertura, o aplicativo pede as suas três perguntas e respostas:

1. Escreva a **Pergunta 1** (ela ficará visível toda vez que você for
   desbloquear — não escreva a resposta dentro da pergunta!).
2. Escreva a **resposta** (ela fica escondida, com pontinhos; o botão
   **Mostrar** serve para conferir o que digitou).
3. **Repita a resposta** no campo seguinte. O aplicativo avisa com um "✓"
   quando as duas digitações conferem e quantos caracteres a resposta tem.
4. Faça o mesmo para as perguntas 2 e 3.
5. Leia os avisos, marque **"Entendi os avisos acima"** e toque em
   **Criar o cofre**.

A criação leva alguns segundos: é a proteção (chamada Argon2id) trabalhando.
Depois disso, exporte o backup (capítulo 9) antes de guardar qualquer senha
de verdade.

Dica: maiúsculas, acentos e espaços extras **não importam** nas respostas.
"São Paulo", "sao paulo" e "  SÃO   PAULO " abrem o mesmo cofre. As palavras
e a pontuação, sim, importam.

## 6. Desbloquear o cofre

Ao abrir o aplicativo, você vê as suas três perguntas. Responda às três e
toque em **Abrir o cofre**. A abertura leva alguns segundos (é a mesma
proteção da criação).

Se alguma resposta estiver errada, aparece sempre a mesma mensagem —
*"Não foi possível abrir o cofre. Confira as três respostas e tente de
novo."* — sem dizer qual resposta errou. Isso é de propósito, para não dar
pista a quem estiver tentando adivinhar.

Depois de um erro, o aplicativo impõe uma **espera que dobra a cada erro
seguido** (2 segundos, 4, 8… até no máximo 60 segundos). Fechar e abrir o
aplicativo não zera essa espera. Respire, confira as respostas com calma e
tente de novo.

## 7. Suas entradas: guardar, buscar, editar

Com o cofre aberto, você vê a lista das entradas e um campo de busca no
topo. A busca olha **só título, usuário e site** — senha, PIN e notas nunca
entram na busca, para não vazarem numa procura.

- **Nova entrada**: toque no botão, preencha o que quiser (só o título é
  obrigatório) e toque em **Salvar**. Os campos são: título, usuário,
  senha, PIN, site (URL) e notas.
- **Ver ou editar**: toque numa entrada da lista, altere o que precisar e
  salve.
- **Senha e PIN** ficam sempre escondidos com pontinhos. O botão
  **Mostrar** revela o valor por **10 segundos** e esconde de novo sozinho.
- **Copiar**: o botão **Copiar** coloca a senha ou o PIN na área de
  transferência para você colar em outro aplicativo. Depois de **20
  segundos**, o BitCofre limpa a área de transferência sozinho. Cole logo
  em seguida e não deixe a senha copiada esperando.
- **Excluir**: dentro da entrada, toque em **Excluir esta entrada** e
  confirme. Não há desfazer (um backup antigo, se existir, ainda terá a
  entrada).

## 8. Bloquear o cofre

- **Bloquear agora**: botão na lista de entradas. Use sempre que terminar.
- **Sozinho por inatividade**: depois de **5 minutos** sem tocar na tela, o
  cofre bloqueia sozinho.
- **Ao sair do aplicativo**: se você trocar de aplicativo e voltar depois
  de **mais de 1 minuto**, o cofre estará bloqueado. (Ao escolher arquivo
  de backup ou compartilhar, essa regra não vale, para você ter tempo de
  achar a pasta certa.)
- O botão **Voltar** do celular, na lista, também bloqueia.

Ao bloquear, as senhas somem da tela e da memória do aplicativo, e a área
de transferência é limpa se o conteúdo copiado era do BitCofre. O aplicativo
também impede capturas de tela das suas senhas.

## 9. Backup único cifrado: exportar

O backup é **um único arquivo cifrado** chamado
`bitcofre-backup.bitcofre.json`. Só o backup **mais recente** vale: cada
exportação nova deve **substituir** a anterior. Quem pegar esse arquivo
ainda precisa das suas três respostas para abrir — por isso ele pode morar
no Google Drive com segurança razoável.

Com o cofre aberto, toque em **Exportar backup cifrado**. Abre uma tela
própria do BitCofre com dois botões grandes — escolha um deles:

- **Salvar em pasta ou no Google Drive**: o Android mostra os
  lugares disponíveis. Escolha a pasta do Drive (ou outra) e confirme o
  nome `bitcofre-backup.bitcofre.json`. Se já existir um backup lá, o ideal
  é **substituir** o arquivo antigo. Alguns aplicativos, em vez de
  substituir, criam um arquivo novo com nome parecido
  (`bitcofre-backup (1).bitcofre.json`). Se isso acontecer, apague o antigo
  e deixe só o mais recente — de preferência renomeado para
  `bitcofre-backup.bitcofre.json`, para não confundir depois.
- **Compartilhar (Drive, e-mail, outro app)**: abre a lista de aplicativos
  para enviar o arquivo cifrado. No Google Drive, escolha a pasta e salve,
  substituindo o backup anterior do mesmo jeito.

Se uma das rotas não abrir no seu aparelho, o BitCofre volta para essa
tela e avisa: é só usar o outro botão.

O BitCofre **não faz login no Google nem sincroniza sozinho**: ele só
entrega o arquivo cifrado quando você pede. Faça um backup novo sempre que
adicionar ou trocar senhas importantes — e depois de trocar as perguntas
(capítulo 11).

## 10. Restaurar um backup

Serve para recuperar o cofre num celular novo, depois de reinstalar, ou
para trazer o cofre do computador (o formato é o mesmo do BitCofre do
Linux/Windows).

1. Toque em **Restaurar backup** (na tela de desbloqueio, na lista ou na
   primeira abertura).
2. Escolha o arquivo `bitcofre-backup.bitcofre.json` no seletor — pode estar
   no Google Drive, numa pasta do celular ou onde você guardou.
3. O aplicativo mostra as **três perguntas do backup**. Responda somente a
   elas e toque em **Restaurar este backup**.
4. Se as três respostas conferirem, o cofre é restaurado e já abre. Se
   alguma resposta estiver errada, ou o arquivo estiver danificado,
   aparece um aviso genérico e **o cofre atual do aparelho não é alterado**
   — nada é apagado por uma tentativa errada.

Atenção: restaurar **substitui** o cofre que estiver no aparelho pelo
conteúdo do backup. Entradas criadas depois daquele backup não estarão lá.

## 11. Trocar as três perguntas e respostas

Com o cofre aberto, toque em **Trocar as três perguntas**, escreva as novas
perguntas e respostas (com repetição) e confirme. As entradas continuam as
mesmas; só muda a "chave" do cofre.

Depois de trocar, **exporte um backup novo e substitua o antigo**: backups
antigos continuam abrindo com as respostas antigas. Se a troca foi porque
alguém descobriu suas respostas, apagar os backups antigos é essencial.

## 12. Botão Sobre e o convite para o canal Seu Bit

No canto superior direito do cabeçalho, em todas as telas, há um botão
**Sobre**. Tocando nele, abre uma tela com o nome do aplicativo, a versão
instalada, uma explicação curta do cofre, os créditos (produção do Seu
Bit LABS, idealização e execução de Décio Soares e as ferramentas
usadas), o lema do canal — "Sem prazo, sem pressão, só café e confusão."
— e o aviso de que, por ser uma criação particular, o programa ainda não
passou por auditoria externa independente: teste primeiro com dados
fictícios e migre suas senhas reais aos poucos, mantendo o backup
cifrado em lugar seguro. Toque em **Fechar** para voltar.

Na tela **Sobre**, o convite **"☕ Conheça o canal Seu Bit"** com o
endereço **youtube.com/@SeuBit-DSV** é tocável, e no rodapé das telas há
o mesmo convite discreto. Ele só faz alguma coisa se você tocar: abre o
canal do Seu Bit no YouTube (https://www.youtube.com/@SeuBit-DSV) no
navegador ou no aplicativo do YouTube. Sem tocar, nada acontece — o
BitCofre não acessa a internet por conta própria, não tem telemetria e
não pede nenhuma permissão.

## 13. Se o celular for roubado ou quebrar

1. Num celular novo, instale o BitCofre (capítulo 3).
2. Na primeira abertura, toque em **"Já tenho um backup — restaurar"**.
3. Escolha o `bitcofre-backup.bitcofre.json` do seu Google Drive e responda
   às três perguntas (capítulo 10).

Quem ficou com o celular antigo encontra o cofre bloqueado e cifrado. A
defesa, nesse caso, é a força das suas três respostas: a espera progressiva
só vale dentro do aplicativo; quem copiar o arquivo do cofre pode tentar
adivinhar por fora, sem espera — e é por isso que respostas fortes e nada
óbvias importam tanto. Se você suspeitar que alguém pode saber suas
respostas, restaure o backup, troque as perguntas (capítulo 11), exporte um
backup novo e apague os antigos.

## 14. Limites honestos

- **Sem auditoria externa independente** até o momento. O formato e a
  criptografia são os mesmos do BitCofre do computador (Argon2id +
  AES-256-GCM, bibliotecas consagradas, nada de criptografia caseira), e a
  compatibilidade entre Android e Linux é testada com dados fictícios a
  cada versão — mas ninguém de fora revisou o código ainda.
- **Assinatura fora da Play Store**: o Android avisa na instalação
  (capítulo 3). A assinatura própria do Seu Bit LABS protege as
  atualizações, mas a confiança inicial é sua: instale só o APK recebido de
  fonte confiável.
- **Celular desbloqueado é cofre aberto**: se alguém pegar seu celular com
  o cofre aberto na tela, vê tudo. Bloqueie ao sair e use uma boa senha de
  bloqueio no celular.
- **A espera progressiva não protege o arquivo copiado** (capítulo 13).
  Contra isso, só respostas fortes.
- **Abrir o cofre leva alguns segundos** de propósito: é o custo da
  proteção Argon2id. Em celulares mais antigos, pode demorar um pouco mais.
- **Backup é responsabilidade sua**: sem backup recente, celular perdido é
  cofre perdido. E lembre: só o backup mais recente vale — apague os
  antigos e os duplicados com "(1)" no nome.

## 15. Perguntas frequentes

**Esqueci uma resposta. E agora?**
Não há recuperação — nem pelo suporte, nem pelo Google. Se você tiver um
backup de uma época em que as respostas eram outras e você lembra delas,
restaure esse backup. Senão, o caminho é criar um cofre novo (desinstalar e
reinstalar apaga o cofre atual do aparelho) e recadastrar as senhas,
trocando-as nos sites quando possível.

**Posso usar o mesmo backup no computador e no celular?**
Sim. O formato é o mesmo nas três versões (Linux, Windows e Android): o
backup exportado num lugar restaura no outro, respondendo às três perguntas.

**O aplicativo funciona sem internet?**
Sim, totalmente. Internet só entra se você tocar no convite do canal ou
usar o Google Drive pelo seletor/compartilhamento.

**Por que ele não pede permissão nenhuma?**
Porque não precisa: o cofre fica no espaço privado do aplicativo e os
arquivos de backup passam pelo seletor do próprio Android.

**Troquei de celular. Preciso criar perguntas novas?**
Não. Instale o aplicativo, restaure o backup e continue com as mesmas
perguntas e respostas.
