# BitCofre LABS para iPhone — Manual do usuário

Versão 2026-12-21e (fontes para compilar no Mac/Xcode).

> Créditos: Produção: Seu Bit LABS · Idealização e execução: Décio
> Soares · Ferramentas usadas: Inkscape; Gimp; Python e; IA.

## 1. O que é o BitCofre LABS

É um cofre de senhas e PINs que mora no seu iPhone. Ele abre com
três perguntas que você mesmo cria e as três respostas delas. As
respostas nunca são guardadas: elas viram a chave que destranca o
cofre. Sem as três respostas, ninguém abre — nem a gente.

O mesmo backup funciona nas versões Linux, Windows e Android do
BitCofre LABS.

## 2. Antes de começar — leia com calma

- Comece com dados de teste. Migre senhas reais aos poucos.
- Guarde as três respostas também fora do celular, por exemplo numa
  folha de emergência em lugar seguro. Se esquecer, não há
  recuperação.
- Faça o backup cifrado e guarde no Google Drive ou no iCloud. Se o
  celular for roubado ou quebrar, é esse arquivo que salva você.
- O arquivo de backup já sai cifrado: quem pegar ele não vê senhas
  nem PINs sem as três respostas.

## 3. Instalar o aplicativo

Esta versão é entregue em fontes: alguém com um Mac compila no Xcode
e instala no iPhone, ou distribui pelo TestFlight/App Store por
conta própria. O passo a passo para quem compila está no
`README.md` que acompanha os fontes. Para você, usuário, o app chega
como qualquer outro: pelo TestFlight, pela App Store ou instalado
pelo Xcode de quem compilou.

## 4. Permissões

O BitCofre não pede nenhuma permissão especial. Exportar e restaurar
usa o seletor de arquivos do próprio iPhone, onde você escolhe a
pasta (Arquivos, iCloud Drive, Google Drive).

## 5. Primeira abertura: criar as três perguntas

1. Abra o BitCofre. Logo ao abrir, ele pede suas novas chaves.
2. Escreva três perguntas que só você sabe responder. As perguntas
   ficam visíveis no desbloqueio, então não escreva a resposta nelas.
3. Digite as três respostas e repita cada uma. O número ao lado do
   campo mostra quantos caracteres você digitou; o olho mostra a
   resposta por 10 segundos.
4. Marque que entendeu que sem as três respostas não há recuperação
   e toque em **Criar meu cofre**.

Maiúsculas, acentos e espaços extras não importam nas respostas:
"São Paulo" e "sao paulo" valem o mesmo.

Se você já tem um backup de outra versão, toque em **Restaurar
backup existente** e siga a seção 10.

## 6. Desbloquear o cofre

Digite as três respostas e toque em **Abrir cofre**. Se alguma
resposta estiver errada, o aviso é sempre o mesmo, sem dizer qual
errou, e a espera para tentar de novo dobra a cada erro (até 60
segundos). Fechar o aplicativo não zera a espera.

## 7. Suas entradas: guardar, buscar, editar

- Toque em **+** para guardar uma conta: título, usuário, senha,
  PIN, endereço e notas. Há um botão para gerar senha forte.
- Senha e PIN ficam mascarados. O olho mostra por 10 segundos; o
  botão de copiar limpa a área de transferência depois de 20
  segundos.
- A busca procura por título, usuário e endereço. Senha, PIN e notas
  nunca entram na busca.
- Toque numa entrada para ver, editar ou excluir. Deslizar na lista
  também exclui.

## 8. Bloquear o cofre

No menu (canto superior), **Bloquear agora**. O cofre também bloqueia
sozinho após 5 minutos sem uso e ao voltar de segundo plano depois
de 60 segundos — escolher arquivo de backup não conta como abandono.

## 9. Backup único cifrado: exportar

1. Com o cofre aberto, abra o menu e toque em **Exportar backup
   único**.
2. Escolha onde guardar o arquivo `bitcofre-backup.bitcofre.json`:
   uma pasta do Google Drive, do iCloud ou dos Arquivos.
3. Se já houver um backup lá com o mesmo nome, confirme a
   substituição. Fica só o mais recente, como deve ser.

Também dá para **Compartilhar backup cifrado** pelo menu, enviando o
arquivo para outro aplicativo. O arquivo sempre sai cifrado.

Faça um backup novo sempre que guardar ou trocar senhas importantes.

## 10. Restaurar um backup

1. No menu, **Restaurar backup** (ou na tela inicial, se ainda não
   houver cofre). Escolha o arquivo `bitcofre-backup.bitcofre.json`
   mais recente.
2. Responda somente às três perguntas do backup.
3. Se as respostas baterem, ele restaura e substitui o cofre atual
   deste aparelho. Se não baterem, nada muda no cofre atual.

## 11. Trocar as três perguntas e respostas

No menu, **Trocar perguntas e respostas**, com o cofre aberto.
Backup antigo continua abrindo com as respostas antigas: exporte um
backup novo logo depois da troca.

## 12. Botão Sobre e o convite para o canal Seu Bit

Na tela principal, com o cofre aberto, há um botão **Sobre** bem
visível na parte de baixo da tela. Toque nele para ver o nome do
aplicativo, a versão, os créditos e o aviso honesto: sem auditoria
externa independente, comece com dados de teste e migre senhas
reais aos poucos.

Na tela Sobre (e na tela do cofre) há também o convite "☕ Conheça
o canal Seu Bit". Ele só abre o canal no navegador quando você
toca. Nada abre sozinho, o aplicativo não acessa a rede por conta
própria e não tem telemetria.

## 13. Se o celular for roubado ou quebrar

1. Num aparelho novo, instale o BitCofre LABS.
2. Baixe do Google Drive/iCloud o `bitcofre-backup.bitcofre.json`
   mais recente.
3. Na primeira abertura, toque em **Restaurar backup existente**,
   escolha o arquivo e responda às três perguntas.

Entrar na conta Google ou no iCloud sozinho não abre o backup: sem
as três respostas, ele continua fechado.

## 14. Limites honestos

- Sem as três respostas não há recuperação. Ninguém pode abrir por
  você.
- O atraso entre tentativas protege a tela do aparelho; contra quem
  copiar o arquivo e atacar por fora, a defesa é a força das suas
  respostas e a criptografia (Argon2id + AES-256-GCM).
- Sem auditoria externa independente: dados de teste primeiro,
  senhas reais aos poucos.
- Esta versão em fontes mira iPhone com iOS 18 ou mais novo e ainda
  não foi compilada/testada em aparelho real pela equipe do LABS:
  quem compilar deve testar primeiro com dados fictícios.

## 15. Perguntas frequentes

**Esqueci uma resposta. E agora?**
Se o cofre ainda estiver aberto em algum aparelho, troque as
perguntas/respostas por lá e exporte um backup novo. Se não estiver,
não há como recuperar: é o desenho do cofre.

**Posso usar o mesmo backup no computador e no celular?**
Sim. O arquivo é o mesmo nas versões Linux, Windows, Android e
iPhone. Só o backup mais recente vale: exporte sempre com o mesmo
nome, substituindo o anterior.

**O backup vai para a nuvem sozinho?**
Não. Você escolhe a pasta no seletor de arquivos ou compartilha o
arquivo cifrado. O aplicativo não faz login em nuvem nenhuma.

**Onde ficam minhas senhas?**
Cifradas no aparelho e no arquivo de backup cifrado que você
exportar. Nada é enviado para servidor do Seu Bit LABS.
