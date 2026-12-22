# BitCofre LABS — Android

Versão Android do BitCofre LABS, **compatível com o mesmo cofre/backup**
das versões Linux (e Windows): três perguntas visíveis, três respostas que
nunca são guardadas, Argon2id + AES-256-GCM, entradas com
título/usuário/senha/PIN/URL/notas, backup único cifrado
`bitcofre-backup.bitcofre.json`, restauração somente conferindo as três
respostas, erro genérico, atraso progressivo, sem recuperação, sem
telemetria, sem nuvem própria e sem login Google automático. Botão
**Sobre** visível no canto superior direito do cabeçalho de todas as
telas (texto aprovado: versão, explicação do cofre, créditos, convite
tocável, lema do canal e aviso sobre a falta de auditoria externa) e
convite discreto
"☕ Conheça o canal Seu Bit" no rodapé e na tela Sobre, abrindo
https://www.youtube.com/@SeuBit-DSV só ao clicar.

- **Versão:** 2026-12-22a (`versionCode 20261225`), pacote `br.seubit.bitcofre`
- **APK pronto:** `dist/BitCofre-LABS-Android-2026-12-22a.apk` (+ `.sha256`)
- **Manual do usuário (fonte):** `MANUAL-ANDROID.md` — o PDF com índice
  clicável é gerado na integração com as outras versões.
- **Android mínimo:** 8.0 (API 26); alvo API 34. **Nenhuma permissão.**

## Tecnologia escolhida (e por quê)

Java puro, **sem AndroidX, sem Gradle, sem Kotlin**: interface programática
numa única `Activity`, núcleo (`VaultCore.java` + `Json.java`) sem nenhuma
API do Android — o mesmo código roda e é testado na JVM comum contra o
código Python do Linux.

O ambiente de construção não tinha Java/Android SDK e o proxy da rede
quebra downloads feitos pela JVM (sdkmanager/Gradle), mas `curl` funciona.
Por isso o APK é montado pela cadeia oficial de baixo nível, baixada via
curl para `.tools/` (pasta apagável, nada instalado no sistema):

```
aapt2 (recursos) -> javac -> d8 (dex) -> zipalign -> apksigner
```

`./build.sh` faz tudo, inclusive baixar JDK 17 (Temurin), platform 34 e
build-tools 34 na primeira vez. Só exige `curl`, `unzip`, `zip` e
`python3` no sistema.

### Argon2id no Android

O Android não oferece Argon2id na plataforma. Usamos o **Bouncy Castle**
(biblioteca consagrada, `bcprov-jdk18on 1.78.1`), com o pacote realocado
de `org.bouncycastle` para `bitcofre.bc` via jarjar — sem isso ele
colidiria com o Bouncy Castle reduzido que já vem dentro do Android.
Resultado em `app/libs/bcprov-relocated.jar` (gerado pelo `build.sh` se
faltar). O AES-256-GCM é o da plataforma (`javax.crypto`), com o cabeçalho
como AAD, igual ao Linux. Nada de criptografia caseira.

Conferência direta: para o mesmo segredo/salt/parâmetros de produção, o
Argon2id do Bouncy Castle realocado produz **byte a byte a mesma chave**
que o `argon2-cffi` do Linux (vetor verificado na construção desta
versão). No desktop a derivação leva ~0,5 s; no celular, alguns segundos —
a interface mostra progresso e o `largeHeap` está ligado porque o Argon2id
de produção usa 64 MiB.

## Formato (contrato com Linux/Windows)

Idêntico ao de `../bitcofre-labs/bitcofre/vault.py` + `crypto.py`
(2026-12-21c): documento JSON `bitcofre-labs` v1, envelope de backup
`bitcofre-labs-backup` v1, AAD canonizado como
`json.dumps(..., ensure_ascii=False, sort_keys=True, separators=(",", ":"))`,
respostas normalizadas (NFKD, sem acentos, casefold, espaços colapsados) e
combinadas com domínio `bitcofre-labs-v1\0` + comprimento prefixado.
Entradas antigas sem `pin` abrem com `pin=""` e ganham o campo ao salvar,
sem perder dados; campos desconhecidos de uma entrada são preservados.

Diferenças e limites conhecidos do núcleo Android:

- Ao ler um arquivo, parâmetros KDF têm tetos de segurança
  (`time_cost ≤ 10`, `memory_cost_kib ≤ 256 MiB`, `parallelism ≤ 8`,
  `hash_len = 32`, versão 16/19, salt 8–64 bytes) para um backup
  adulterado não pedir memória/tempo absurdos ao celular. Arquivos
  legítimos (64 MiB, 3, 2) passam com folga.
- A normalização reproduz o `casefold` do Python nos casos reais
  (incl. `ß → ss` e `ς → σ` tratados explicitamente); caracteres exóticos
  raríssimos poderiam divergir entre plataformas.
- Não há arquivo `.bak` ao lado do cofre no Android (o Linux mantém em
  algumas operações): a troca é atômica (temporário + fsync + rename) e
  só o backup único exportado conta como cópia.
- O atraso progressivo (2s dobrando até 60s) é **persistido** no Android:
  fechar o aplicativo não zera a espera. No Linux ele vale na janela.
- Compartilhar backup grava o arquivo **cifrado** no cache privado do app
  (`cacheDir/backup/`) para o outro aplicativo ler; ele é sobrescrito na
  próxima exportação e o sistema pode limpar o cache. Nunca há texto puro.

## Comportamento do app

- Primeira abertura cria as três perguntas/respostas (com repetição,
  conferência de caracteres e confirmação dos avisos), ou restaura um
  backup existente.
- Desbloqueio com erro genérico idêntico para qualquer resposta errada ou
  arquivo inválido; atraso progressivo persistido.
- Lista com busca (só título/usuário/URL — PIN, senha e notas fora),
  CRUD completo, senha/PIN mascarados, mostrar temporário (10s), copiar
  com limpeza da área de transferência (20s, só se o conteúdo ainda for o
  do BitCofre; marcado como sensível no Android 13+).
- Bloqueio manual, por inatividade (5 min) e ao voltar de segundo plano
  após 60s — seletor de arquivos e compartilhamento são isentos para dar
  tempo de escolher a pasta; o navegador do convite não é isento.
- Exportar backup pelo seletor de arquivos (`ACTION_CREATE_DOCUMENT`,
  serve para pasta do Google Drive) ou compartilhar (`ACTION_SEND` com
  provedor somente-leitura e permissão temporária). Restaurar pelo
  seletor (`ACTION_OPEN_DOCUMENT`), respondendo somente às três perguntas
  do backup; erro não toca no cofre atual.
- Trocar as três perguntas/respostas com o cofre aberto (chave e salt
  novos), avisando que backup antigo abre com as respostas antigas.
- `FLAG_SECURE` (sem captura de tela/miniatura nos recentes),
  `allowBackup=false` (cofre fora do backup automático do Android/Google),
  preenchimento automático desligado nos campos, visual Seu Bit
  (grafite `#1E2430`, verde `#2ECC71`, âmbar `#F2B705`, off-white
  `#F7F3E9`), ícone reaproveitado de
  `../bitcofre-labs/assets/bitcofre-labs.png`.

## Testes

```bash
./run-tests.sh   # núcleo JVM + compatibilidade cruzada com o Linux
./build.sh       # APK assinado em dist/ + verificação de assinatura
```

Os testes usam **só dados fictícios** e o código Python real do Linux
(somente leitura, `PYTHONDONTWRITEBYTECODE=1`): cofre e backup criados
pelo núcleo Android abrem/restauram no Linux e vice-versa, incluindo
entrada antiga sem PIN, restauração errada/corrompida sem tocar no destino,
AAD contra adulteração de cabeçalho, PIN/senha/notas fora da busca e
nenhum segredo em texto puro nos arquivos.

**Limite honesto:** não há emulador viável neste ambiente (sem KVM) nem
aparelho físico conectado, então o APK foi verificado por conteúdo,
assinatura, permissões e pelo núcleo idêntico rodando na JVM — mas ainda
**não foi instalado num celular real**. Primeiro teste no aparelho deve ser
com dados fictícios, seguindo o manual.

## Assinatura

APK assinado (esquemas v2+v3) com chave RSA 4096 própria do Seu Bit LABS,
gerada na primeira construção em `signing/` (keystore + senha em
`keystore.properties`, permissão 600). **Quem guarda `signing/` guarda a
identidade do app**: atualizações futuras só instalam por cima se forem
assinadas com a mesma chave. Não distribua a pasta `signing/` junto do
APK; faça cópia de segurança dela em lugar seguro. Se a chave se perder,
uma versão nova exigirá desinstalar a antiga (apagando o cofre do
aparelho — daí a importância do backup cifrado antes de atualizar).

## Estrutura

```
app/AndroidManifest.xml          sem permissões; allowBackup=false
app/res/                        cores/tema Seu Bit + ícones (do asset oficial)
app/src/main/java/br/seubit/bitcofre/
  VaultCore.java                formato + criptografia (sem Android)
  Json.java                     JSON compatível com o Python (AAD exato)
  MainActivity.java             interface completa
  BackupProvider.java           compartilha só o backup cifrado (leitura)
app/libs/bcprov-relocated.jar   Bouncy Castle realocado (Argon2id)
tests/                          testes JVM + compatibilidade cruzada
build.sh / run-tests.sh         construção e testes reproduzíveis
dist/                           APK assinado + sha256
signing/                        chave de assinatura (NÃO distribuir)
MANUAL-ANDROID.md               manual do usuário (fonte do PDF)
LICENCAS.md                     licenças de terceiros
.tools/                         JDK/SDK baixados (apagável)
```
