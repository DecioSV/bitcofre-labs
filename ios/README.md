# BitCofre LABS — fontes para iPhone/iOS

Versão **2026-12-21e** (somente fontes). Este pacote é para quem
quiser compilar o BitCofre LABS para iPhone por conta própria: não há
instalador pronto, certificado, conta Apple nem segredo aqui dentro.

O app é **compatível com o mesmo cofre/backup** das versões Linux,
Windows e Android: três perguntas visíveis, três respostas que nunca
são guardadas, Argon2id + AES-256-GCM, entradas com
título/usuário/senha/PIN/URL/notas, backup único cifrado
`bitcofre-backup.bitcofre.json`, restauração somente conferindo as
três respostas, erro genérico, atraso progressivo persistido, sem
recuperação, sem telemetria, sem nuvem própria e sem login Google
automático. Na tela principal (cofre aberto) há um botão visível
**Sobre** na barra inferior, abrindo a tela Sobre com nome, versão,
créditos, aviso honesto e o convite "☕ Conheça o canal Seu Bit",
que abre https://www.youtube.com/@SeuBit-DSV só ao tocar.

Créditos: Produção: Seu Bit LABS · Idealização e execução: Décio
Soares · Ferramentas usadas: Inkscape; Gimp; Python e; IA.

## O que você precisa

- Um **Mac** com **Xcode 16 ou mais novo** (grátis na Mac App Store).
- Um iPhone com **iOS 18 ou mais novo** (o projeto mira iOS 18; veja
  "Limites" abaixo), ou o simulador do Xcode.
- Para instalar no seu próprio iPhone por alguns dias, uma conta
  Apple gratuita basta (o app expira em 7 dias e precisa ser
  reinstalado pelo Xcode). Para **TestFlight** ou **App Store**, é
  preciso o **Apple Developer Program**, pago por ano (US$ 99/ano na
  data desta versão — confira o valor atual na Apple), por sua conta.

## Como compilar e rodar

1. Descompacte o zip e abra `BitCofreLABS.xcodeproj` no Xcode.
2. Na primeira abertura, o Xcode baixa a dependência pelo Swift
   Package Manager (precisa de internet uma vez): **SwiftArgon2
   1.0.4** (versão exata fixada no projeto).
3. Selecione o alvo **BitCofreLABS** → aba **Signing & Capabilities**:
   - em **Team**, escolha a sua conta Apple;
   - se o **Bundle Identifier** `br.seubit.bitcofre` estiver em uso
     na sua conta, troque por um seu (ex.: `com.seunome.bitcofre`).
     Troque também o do alvo de testes, se for rodá-los no aparelho.
4. Escolha o destino (simulador ou seu iPhone conectado) e aperte
   **Run** (▶). No iPhone, pode ser preciso confiar no desenvolvedor
   em Ajustes → Geral → VPN e Gerenciamento de Dispositivo.
5. Testes: **Product → Test** (⌘U). Eles incluem um backup fictício
   gerado pelo código Linux; abrir esse vetor prova a compatibilidade
   do formato. Só dados fictícios, sempre.

O projeto já compila o app em modo otimizado também em Debug
(`SWIFT_OPTIMIZATION_LEVEL = -O`): sem isso, o Argon2id em Swift puro
fica lento demais para testar o desbloqueio.

## TestFlight e App Store (por sua conta)

1. Assine o Apple Developer Program com a sua conta.
2. No Xcode: **Product → Archive** e depois **Distribute App** →
   App Store Connect. A conta, os certificados e a revisão da Apple
   são seus; nada disso vai nestes fontes.
3. Para TestFlight, convide os testadores no App Store Connect.
   Builds de teste expiram (90 dias na data desta versão).
4. Na ficha da App Store, declare o uso de criptografia padrão
   (AES-256-GCM/Argon2id para proteger as senhas do próprio usuário)
   conforme o questionário da Apple e as regras do seu país. O
   `PrivacyInfo.xcprivacy` já declara: sem rastreamento, sem coleta
   de dados, UserDefaults só para o atraso progressivo.
5. O app não pede nenhuma permissão especial. Exportar/restaurar usa
   o seletor de arquivos do iOS (Arquivos, iCloud Drive, Google
   Drive e outros provedores instalados).

## Formato (contrato com Linux/Windows/Android)

Idêntico ao de `bitcofre/vault.py` + `bitcofre/crypto.py` do Linux
(2026-12-21c): documento JSON `bitcofre-labs` v1, envelope de backup
`bitcofre-labs-backup` v1, AAD canonizado como o `json.dumps(...,
ensure_ascii=False, sort_keys=True, separators=(",", ":"))` do
Python (reproduzido à mão em `VaultCrypto.canonicalAAD` — não troque
por JSONSerialization), respostas normalizadas (NFKD, sem acentos,
minúsculas, espaços colapsados, ß→ss e ς→σ) e combinadas com domínio
`bitcofre-labs-v1\0` + comprimento prefixado. Entradas antigas sem
`pin` abrem com `pin=""`; campos desconhecidos são preservados.

### Argon2id no iOS

O iOS não oferece Argon2id na plataforma e a libsodium fixa o
paralelismo em 1 — o formato usa **paralelismo 2**, então ela não
serve. Usamos o pacote **SwiftArgon2 1.0.4** (MIT, Swift puro,
RFC 9106, paralelismo configurável), fixado em versão exata no
projeto. O AES-256-GCM é o **CryptoKit** da Apple, com o cabeçalho
como AAD, igual ao Linux. Nada de criptografia caseira. Licenças em
`LICENCAS.md`.

Diferenças e limites conhecidos do núcleo iOS:

- Só **Argon2 v=19** (RFC 9106). Um cofre hipotético v=16 (nunca
  gerado pelas versões atuais) é recusado com o erro genérico.
- Ao ler um arquivo, parâmetros KDF têm tetos de segurança
  (`time_cost ≤ 10`, `memory_cost_kib ≤ 256 MiB`, `parallelism ≤ 8`,
  `hash_len = 32`, salt 8–64 bytes). Arquivos legítimos (64 MiB, 3, 2)
  passam com folga.
- A normalização reproduz o `casefold` do Python nos casos reais;
  caracteres exóticos raríssimos poderiam divergir entre plataformas.
- O cofre local fica em Application Support com proteção completa do
  iOS e fora do backup do iCloud: a cópia que vale é o backup único
  cifrado exportado. Não há `.bak` ao lado, como no Android.
- Bloqueio manual, por inatividade (5 min) e ao voltar de segundo
  plano após 60 s; seletor de arquivos e compartilhamento são
  isentos para dar tempo de escolher a pasta.
- Copiar senha/PIN usa a área de transferência local com expiração
  de 20 s. Mostrar segredo dura 10 s.

## Comportamento do app

- Primeira abertura cria as três perguntas/respostas (com repetição,
  contagem de caracteres e confirmação do aviso sem recuperação), ou
  restaura um backup existente.
- Desbloqueio com erro genérico idêntico para qualquer resposta
  errada ou arquivo inválido; atraso progressivo (2 s dobrando até
  60 s) persistido — fechar o app não zera a espera.
- Lista com busca (só título/usuário/URL — PIN, senha e notas fora),
  CRUD completo, senha/PIN mascarados, mostrar temporário, copiar
  com limpeza, gerador de senha forte.
- Exportar backup pelo seletor de arquivos (serve para Google
  Drive/iCloud) ou compartilhar o arquivo cifrado. Restaurar pelo
  seletor, respondendo somente às três perguntas do backup; erro não
  toca no cofre atual. Só o backup mais recente vale: exportar com o
  mesmo nome substitui o anterior no destino escolhido.
- Trocar as três perguntas/respostas com o cofre aberto (chave e salt
  novos), avisando que backup antigo abre com as respostas antigas.
- Botão **Sobre** visível na barra inferior da tela principal (não
  escondido no menu), com versão, créditos, aviso sem auditoria
  externa/dados de teste primeiro e convite do canal só ao tocar.
- Visual Seu Bit (grafite `#1E2430`, verde `#2ECC71`, âmbar
  `#F2B705`, off-white `#F7F3E9`), ícone reaproveitado das outras
  versões, manual do usuário em `MANUAL-IOS.md`/`MANUAL-IOS.pdf`
  (índice clicável).

## Testes e vetor de compatibilidade

- `BitCofreLABSTests/VaultCryptoTests.swift`: normalização, vetor de
  combinação das respostas, vetor do AAD canônico, chave derivada
  conferindo com o Linux, abertura do backup fictício gerado pelo
  Python (com PIN), resposta errada com erro genérico, ida e volta
  com backup e entrada antiga sem PIN.
- `tools/verificar-vetor.py`: confere o mesmo vetor com o código
  Python do Linux (se a pasta `../bitcofre-labs` existir ao lado) e
  reimplementa a canonização/normalização para conferência cruzada.
  Só dados fictícios.

## Limites honestos

- **Compilação final não verificada**: estes fontes foram preparados
  sem Mac/Xcode/iPhone no ambiente de construção. O núcleo foi
  conferido por vetores gerados no Linux, mas o primeiro Run no seu
  Xcode é a prova de verdade. Se algo não compilar, o erro do Xcode
  aponta a linha; a API usada do SwiftArgon2 é a documentada do
  pacote (`Argon2(params:)`, `compute(password:salt:)`).
- iOS 18+ por causa do pacote SwiftArgon2. Para iOS mais antigo,
  seria preciso trocar a dependência (ex.: um wrapper da
  implementação C de referência do Argon2) mantendo os mesmos
  parâmetros — o restante do formato não muda.
- Sem auditoria externa independente: dados de teste primeiro,
  senhas reais aos poucos, backup cifrado sempre.
- A licença do código do Seu Bit LABS nestes fontes não foi definida
  pelo autor até aqui; as licenças de terceiros estão em
  `LICENCAS.md`. Não publique na App Store em nome do Seu Bit LABS
  sem combinar com o autor.
