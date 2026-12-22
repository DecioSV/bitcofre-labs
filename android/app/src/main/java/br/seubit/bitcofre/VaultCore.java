package br.seubit.bitcofre;

import java.io.File;
import java.io.FileOutputStream;
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.security.SecureRandom;
import java.text.Normalizer;
import java.time.OffsetDateTime;
import java.time.format.DateTimeFormatter;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.Base64;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.UUID;

import javax.crypto.Cipher;
import javax.crypto.spec.GCMParameterSpec;
import javax.crypto.spec.SecretKeySpec;

// Argon2id da biblioteca Bouncy Castle (consagrada), com o pacote
// realocado de org.bouncycastle para bitcofre.bc na hora de montar o
// APK, para não colidir com o Bouncy Castle reduzido que já vem dentro
// do Android. Ver README.md e LICENCAS.md. Nada de criptografia caseira.
import bitcofre.bc.crypto.generators.Argon2BytesGenerator;
import bitcofre.bc.crypto.params.Argon2Parameters;

/**
 * Núcleo do BitCofre LABS para Android — mesmo formato de arquivo do
 * Linux (bitcofre/vault.py + bitcofre/crypto.py, versão 2026-12-21c):
 *
 *   cofre  = {"formato":"bitcofre-labs","versao":1,"criado_em":...,
 *             "perguntas":[3 visíveis],
 *             "kdf":{"nome":"argon2id","salt_b64":...,"time_cost":3,
 *                    "memory_cost_kib":65536,"parallelism":2,
 *                    "hash_len":32,"version":19},
 *             "cifra":{"nome":"AES-256-GCM","nonce_b64":...},
 *             "ciphertext_b64":...}
 *   backup = {"formato":"bitcofre-labs-backup","versao":1,
 *             "criado_em":...,"cofre":{documento acima}}
 *
 * O texto cifrado guarda {"entradas":[{id,titulo,usuario,senha,pin,
 * url,notas,criado_em,atualizado_em},...]}. O cabeçalho (formato,
 * versão, perguntas, kdf, nome da cifra) entra como AAD do AES-GCM,
 * canonizado igual ao Python. As respostas nunca são guardadas: a
 * chave é Argon2id sobre as três respostas normalizadas combinadas
 * com comprimento prefixado e domínio "bitcofre-labs-v1\0".
 *
 * Este arquivo não usa nenhuma API do Android: roda e é testado também
 * na JVM comum, contra o código Python do Linux (tests/).
 */
public final class VaultCore {
    private VaultCore() {}

    public static final String FORMAT = "bitcofre-labs";
    public static final long FORMAT_VERSION = 1;
    public static final String BACKUP_FORMAT = "bitcofre-labs-backup";
    public static final long BACKUP_FORMAT_VERSION = 1;
    public static final String BACKUP_FILENAME = "bitcofre-backup.bitcofre.json";

    /** Mensagem única de erro de abertura: nunca revela qual resposta
     *  errou, nem se o problema foi resposta ou arquivo. */
    public static final String GENERIC_OPEN_ERROR =
        "Não foi possível abrir o cofre. Confira as três respostas e tente de novo.";
    public static final String GENERIC_RESTORE_ERROR =
        "Não foi possível restaurar o backup. Confira as três respostas "
        + "e tente de novo. O cofre atual não foi alterado.";

    // Parâmetros Argon2id de produção, iguais aos do Linux.
    static final long DEFAULT_TIME_COST = 3;
    static final long DEFAULT_MEMORY_KIB = 64 * 1024;
    static final long DEFAULT_PARALLELISM = 2;
    static final long HASH_LEN = 32;
    static final long ARGON2_VERSION = 19; // 0x13, Argon2 1.3
    static final int SALT_LEN = 16;
    static final int NONCE_LEN = 12;

    // Tetos de segurança ao ler um arquivo (backup adulterado não pode
    // pedir memória/tempo absurdos ao celular). Arquivos legítimos do
    // Linux/Android usam 64 MiB, 3 passadas, paralelismo 2.
    private static final long MAX_TIME_COST = 10;
    private static final long MAX_MEMORY_KIB = 256 * 1024;
    private static final long MAX_PARALLELISM = 8;

    private static final byte[] DOMAIN =
        "bitcofre-labs-v1\0".getBytes(StandardCharsets.UTF_8);
    private static final SecureRandom RANDOM = new SecureRandom();
    private static final String[] FIELDS =
        {"titulo", "usuario", "senha", "pin", "url", "notas"};

    public static class VaultException extends Exception {
        public VaultException(String msg) { super(msg); }
    }

    /** Erro genérico de abertura/restauração (resposta errada ou
     *  arquivo inválido — sem dizer qual). */
    public static class OpenException extends VaultException {
        public OpenException(String msg) { super(msg); }
    }

    // ------------------------------------------------------------------
    // Normalização e combinação das respostas (igual ao crypto.py)
    // ------------------------------------------------------------------

    /**
     * Maiúsculas/minúsculas, acentos e espaços extras não importam:
     * "  São   PAULO " e "sao paulo" viram a mesma coisa. Pontuação e
     * as palavras importam. Equivale ao normalize_answer do Python
     * (NFKD, fora marcas combinantes, casefold, espaços colapsados).
     * Diferença conhecida e documentada: o casefold do Python também
     * dobra alguns caracteres raros (ex.: "ß" -> "ss"); tratamos esse
     * caso explicitamente abaixo.
     */
    public static String normalizeAnswer(String answer) {
        String cleaned = cleanTypedSecret(answer == null ? "" : answer);
        String decomposed = Normalizer.normalize(cleaned, Normalizer.Form.NFKD);
        StringBuilder sb = new StringBuilder(decomposed.length());
        for (int i = 0; i < decomposed.length(); ) {
            int cp = decomposed.codePointAt(i);
            i += Character.charCount(cp);
            int type = Character.getType(cp);
            if (type == Character.NON_SPACING_MARK
                    || type == Character.ENCLOSING_MARK
                    || type == Character.COMBINING_SPACING_MARK) {
                continue;
            }
            sb.appendCodePoint(cp);
        }
        String folded = sb.toString().toLowerCase(Locale.ROOT)
            .replace("ß", "ss").replace("ς", "σ");
        String[] parts = folded.split("\\s+");
        StringBuilder out = new StringBuilder();
        for (String part : parts) {
            if (part.isEmpty()) continue;
            if (out.length() > 0) out.append(' ');
            out.append(part);
        }
        return out.toString();
    }

    /** Remove controles/formatação invisível vindos de colagem, igual
     *  ao clean_typed_secret do Python (sem as sequências de terminal,
     *  que não existem no teclado do celular). */
    static String cleanTypedSecret(String text) {
        StringBuilder out = new StringBuilder(text.length());
        for (int i = 0; i < text.length(); ) {
            int cp = text.codePointAt(i);
            i += Character.charCount(cp);
            if (cp == 0x08 || cp == 0x7f) {
                if (out.length() > 0) {
                    int last = out.codePointBefore(out.length());
                    out.delete(out.length() - Character.charCount(last),
                               out.length());
                }
                continue;
            }
            int type = Character.getType(cp);
            boolean space = Character.isWhitespace(cp);
            if ((type == Character.CONTROL || type == Character.FORMAT)
                    && !space) {
                continue;
            }
            out.appendCodePoint(cp);
        }
        return out.toString();
    }

    /** Combina as três respostas sem ambiguidade (comprimento na
     *  frente de cada uma), igual ao combine_answers do Python. */
    static byte[] combineAnswers(String[] answers) throws VaultException {
        if (answers == null || answers.length != 3) {
            throw new VaultException("O cofre exige exatamente três respostas.");
        }
        byte[][] encoded = new byte[3][];
        int total = DOMAIN.length;
        for (int i = 0; i < 3; i++) {
            encoded[i] = normalizeAnswer(answers[i])
                .getBytes(StandardCharsets.UTF_8);
            if (encoded[i].length == 0) {
                throw new VaultException(
                    "Resposta vazia não vale: responda às três perguntas.");
            }
            total += 4 + encoded[i].length;
        }
        byte[] out = new byte[total];
        int pos = 0;
        System.arraycopy(DOMAIN, 0, out, pos, DOMAIN.length);
        pos += DOMAIN.length;
        for (byte[] part : encoded) {
            out[pos++] = (byte) (part.length >>> 24);
            out[pos++] = (byte) (part.length >>> 16);
            out[pos++] = (byte) (part.length >>> 8);
            out[pos++] = (byte) part.length;
            System.arraycopy(part, 0, out, pos, part.length);
            pos += part.length;
        }
        return out;
    }

    // ------------------------------------------------------------------
    // Criptografia (bibliotecas consagradas; nada caseiro)
    // ------------------------------------------------------------------

    static byte[] deriveKey(String[] answers, byte[] salt,
                            long timeCost, long memoryKib,
                            long parallelism, long version)
            throws VaultException {
        byte[] secret = combineAnswers(answers);
        try {
            Argon2Parameters params = new Argon2Parameters
                .Builder(Argon2Parameters.ARGON2_id)
                .withSalt(salt)
                .withIterations((int) timeCost)
                .withMemoryAsKB((int) memoryKib)
                .withParallelism((int) parallelism)
                .withVersion(version == 16
                    ? Argon2Parameters.ARGON2_VERSION_10
                    : Argon2Parameters.ARGON2_VERSION_13)
                .build();
            Argon2BytesGenerator generator = new Argon2BytesGenerator();
            generator.init(params);
            byte[] key = new byte[(int) HASH_LEN];
            generator.generateBytes(secret, key);
            return key;
        } finally {
            Arrays.fill(secret, (byte) 0);
        }
    }

    private static byte[] aesGcm(int mode, byte[] key, byte[] nonce,
                                 byte[] aad, byte[] data) throws Exception {
        Cipher cipher = Cipher.getInstance("AES/GCM/NoPadding");
        cipher.init(mode, new SecretKeySpec(key, "AES"),
                    new GCMParameterSpec(128, nonce));
        cipher.updateAAD(aad);
        return cipher.doFinal(data);
    }

    static void wipe(byte[] key) {
        if (key != null) Arrays.fill(key, (byte) 0);
    }

    // ------------------------------------------------------------------
    // Documento do cofre
    // ------------------------------------------------------------------

    private static String nowIso() {
        String text = OffsetDateTime.now().format(
            DateTimeFormatter.ofPattern("yyyy-MM-dd'T'HH:mm:ssXXX"));
        return text.endsWith("Z") ? text.substring(0, text.length() - 1) + "+00:00"
                                  : text;
    }

    private static String b64(byte[] data) {
        return Base64.getEncoder().encodeToString(data);
    }

    private static byte[] unb64(Object value) throws OpenException {
        if (!(value instanceof String)) throw new OpenException(GENERIC_OPEN_ERROR);
        try {
            return Base64.getDecoder().decode((String) value);
        } catch (IllegalArgumentException e) {
            throw new OpenException(GENERIC_OPEN_ERROR);
        }
    }

    @SuppressWarnings("unchecked")
    private static Map<String, Object> asMap(Object value) {
        return value instanceof Map ? (Map<String, Object>) value : null;
    }

    private static long asLong(Object value, long fallback) {
        if (value instanceof Json.Num) return ((Json.Num) value).longValue();
        if (value instanceof Number) return ((Number) value).longValue();
        return fallback;
    }

    /** AAD: cabeçalho canonizado igual ao _aad do vault.py. */
    private static byte[] aad(Map<String, Object> header) {
        Map<String, Object> cifra = asMap(header.get("cifra"));
        LinkedHashMap<String, Object> canonical =
            new LinkedHashMap<String, Object>();
        canonical.put("formato", header.get("formato"));
        canonical.put("versao", header.get("versao"));
        canonical.put("perguntas", header.get("perguntas"));
        canonical.put("kdf", header.get("kdf"));
        canonical.put("cifra_nome", cifra == null ? null : cifra.get("nome"));
        return Json.writeCanonical(canonical)
            .getBytes(StandardCharsets.UTF_8);
    }

    /** Valida o cabeçalho e devolve as três perguntas visíveis. */
    private static List<String> validateHeader(Map<String, Object> document)
            throws OpenException {
        if (document == null || !FORMAT.equals(document.get("formato"))
                || asLong(document.get("versao"), -1) != FORMAT_VERSION) {
            throw new OpenException(GENERIC_OPEN_ERROR);
        }
        Object perguntas = document.get("perguntas");
        if (!(perguntas instanceof List)
                || ((List<?>) perguntas).size() != 3) {
            throw new OpenException(GENERIC_OPEN_ERROR);
        }
        List<String> questions = new ArrayList<String>(3);
        for (Object item : (List<?>) perguntas) {
            if (!(item instanceof String) || ((String) item).trim().isEmpty()) {
                throw new OpenException(GENERIC_OPEN_ERROR);
            }
            questions.add((String) item);
        }
        return questions;
    }

    private static Map<String, Object> parseDocument(byte[] bytes)
            throws OpenException {
        try {
            Map<String, Object> document =
                asMap(Json.parse(new String(bytes, StandardCharsets.UTF_8)));
            if (document == null) throw new OpenException(GENERIC_OPEN_ERROR);
            return document;
        } catch (Json.ParseException e) {
            throw new OpenException(GENERIC_OPEN_ERROR);
        }
    }

    /**
     * Extrai o documento do cofre de um arquivo de backup (envelope)
     * ou, por compatibilidade, de um cofre cifrado sem envelope —
     * igual ao _ler_documento_backup do vault.py.
     */
    static Map<String, Object> backupToVaultDocument(byte[] backupBytes)
            throws OpenException {
        Map<String, Object> document;
        try {
            document = parseDocument(backupBytes);
        } catch (OpenException e) {
            throw new OpenException(GENERIC_RESTORE_ERROR);
        }
        if (BACKUP_FORMAT.equals(document.get("formato"))) {
            if (asLong(document.get("versao"), -1) != BACKUP_FORMAT_VERSION) {
                throw new OpenException(GENERIC_RESTORE_ERROR);
            }
            document = asMap(document.get("cofre"));
        }
        try {
            validateHeader(document);
        } catch (OpenException e) {
            throw new OpenException(GENERIC_RESTORE_ERROR);
        }
        return document;
    }

    /** Perguntas visíveis de um cofre ou backup, sem abrir nada. */
    public static List<String> readQuestions(byte[] vaultOrBackupBytes)
            throws OpenException {
        Map<String, Object> document = parseDocument(vaultOrBackupBytes);
        if (BACKUP_FORMAT.equals(document.get("formato"))) {
            document = backupToVaultDocument(vaultOrBackupBytes);
        }
        return validateHeader(document);
    }

    // ------------------------------------------------------------------
    // Entradas
    // ------------------------------------------------------------------

    /** Uma entrada do cofre. Campos desconhecidos vindos de outra
     *  versão são preservados ao salvar (igual ao Python). */
    public static final class Entry {
        final LinkedHashMap<String, Object> raw;

        Entry(Map<String, Object> source) {
            raw = new LinkedHashMap<String, Object>();
            if (source != null) raw.putAll(source);
            if (!(raw.get("id") instanceof String)
                    || ((String) raw.get("id")).isEmpty()) {
                raw.put("id", UUID.randomUUID().toString().replace("-", ""));
            }
            for (String field : FIELDS) {
                raw.put(field, stringValue(raw.get(field)));
            }
            if (!(raw.get("criado_em") instanceof String)) {
                raw.put("criado_em", nowIso());
            }
            if (!(raw.get("atualizado_em") instanceof String)) {
                raw.put("atualizado_em", raw.get("criado_em"));
            }
        }

        private static String stringValue(Object value) {
            if (value == null) return "";
            if (value instanceof String) return (String) value;
            if (value instanceof Boolean) {
                return ((Boolean) value) ? "True" : "False";
            }
            return String.valueOf(value);
        }

        public String id() { return (String) raw.get("id"); }
        public String get(String field) { return stringValue(raw.get(field)); }
        public String titulo() { return get("titulo"); }
        public String usuario() { return get("usuario"); }
        public String senha() { return get("senha"); }
        public String pin() { return get("pin"); }
        public String url() { return get("url"); }
        public String notas() { return get("notas"); }
    }

    // ------------------------------------------------------------------
    // Cofre aberto
    // ------------------------------------------------------------------

    public static final class Vault {
        private final File path;
        private Map<String, Object> header;
        private byte[] key;
        private List<Entry> entries;
        private boolean locked;

        private Vault(File path, Map<String, Object> header, byte[] key,
                      List<Entry> entries) {
            this.path = path;
            this.header = header;
            this.key = key;
            this.entries = entries;
        }

        public List<String> questions() {
            try {
                return validateHeader(header);
            } catch (OpenException e) {
                return new ArrayList<String>();
            }
        }

        public List<Entry> entries() {
            checkOpen();
            return new ArrayList<Entry>(entries);
        }

        private void checkOpen() {
            if (locked) throw new IllegalStateException("cofre bloqueado");
        }

        /** Busca só em título, usuário e URL. PIN, senha e notas
         *  nunca entram na busca. */
        public List<Entry> search(String term) {
            checkOpen();
            String normalized = normalizeAnswer(term == null ? "" : term);
            List<Entry> result = new ArrayList<Entry>();
            for (Entry entry : entries) {
                if (normalized.isEmpty()
                        || normalizeAnswer(entry.titulo() + " "
                                + entry.usuario() + " " + entry.url())
                            .contains(normalized)) {
                    result.add(entry);
                }
            }
            return result;
        }

        public Entry add(String titulo, String usuario, String senha,
                         String pin, String url, String notas)
                throws VaultException {
            checkOpen();
            if (titulo == null || titulo.trim().isEmpty()) {
                throw new VaultException("A entrada precisa de um título.");
            }
            LinkedHashMap<String, Object> raw =
                new LinkedHashMap<String, Object>();
            raw.put("titulo", titulo.trim());
            raw.put("usuario", usuario == null ? "" : usuario);
            raw.put("senha", senha == null ? "" : senha);
            raw.put("pin", pin == null ? "" : pin);
            raw.put("url", url == null ? "" : url);
            raw.put("notas", notas == null ? "" : notas);
            Entry entry = new Entry(raw);
            entries.add(entry);
            return entry;
        }

        public void update(String id, String titulo, String usuario,
                           String senha, String pin, String url,
                           String notas) throws VaultException {
            checkOpen();
            Entry entry = find(id);
            if (entry == null) throw new VaultException("Entrada não encontrada.");
            if (titulo == null || titulo.trim().isEmpty()) {
                throw new VaultException("A entrada precisa de um título.");
            }
            entry.raw.put("titulo", titulo.trim());
            entry.raw.put("usuario", usuario == null ? "" : usuario);
            entry.raw.put("senha", senha == null ? "" : senha);
            entry.raw.put("pin", pin == null ? "" : pin);
            entry.raw.put("url", url == null ? "" : url);
            entry.raw.put("notas", notas == null ? "" : notas);
            entry.raw.put("atualizado_em", nowIso());
        }

        public void delete(String id) throws VaultException {
            checkOpen();
            Entry entry = find(id);
            if (entry == null) throw new VaultException("Entrada não encontrada.");
            entries.remove(entry);
        }

        public Entry find(String id) {
            checkOpen();
            for (Entry entry : entries) {
                if (entry.id().equals(id)) return entry;
            }
            return null;
        }

        private byte[] plaintext() {
            List<Object> list = new ArrayList<Object>();
            for (Entry entry : entries) list.add(entry.raw);
            LinkedHashMap<String, Object> root =
                new LinkedHashMap<String, Object>();
            root.put("entradas", list);
            return Json.writePretty(root).getBytes(StandardCharsets.UTF_8);
        }

        /** Documento cifrado novo (nonce novo a cada salvamento). */
        private Map<String, Object> encryptedDocument() throws VaultException {
            byte[] nonce = new byte[NONCE_LEN];
            RANDOM.nextBytes(nonce);
            LinkedHashMap<String, Object> newHeader =
                new LinkedHashMap<String, Object>(header);
            LinkedHashMap<String, Object> cifra =
                new LinkedHashMap<String, Object>();
            cifra.put("nome", "AES-256-GCM");
            cifra.put("nonce_b64", b64(nonce));
            newHeader.put("cifra", cifra);
            byte[] ciphertext;
            try {
                ciphertext = aesGcm(Cipher.ENCRYPT_MODE, key, nonce,
                                    aad(newHeader), plaintext());
            } catch (Exception e) {
                throw new VaultException("Não foi possível cifrar o cofre.");
            }
            LinkedHashMap<String, Object> document =
                new LinkedHashMap<String, Object>(newHeader);
            document.put("ciphertext_b64", b64(ciphertext));
            header = newHeader;
            return document;
        }

        /** Recifra e salva de forma atômica (temporário + troca). */
        public void save() throws VaultException, IOException {
            checkOpen();
            Map<String, Object> document = encryptedDocument();
            atomicWrite(path, documentBytes(document));
        }

        /**
         * Bytes do ÚNICO backup cifrado (envelope). O envelope é
         * conferido por descriptografia autenticada antes de ser
         * entregue para gravar/compartilhar. Quem grava deve
         * substituir o backup anterior: só o mais recente vale.
         */
        public byte[] exportBackupBytes() throws VaultException {
            checkOpen();
            Map<String, Object> document = encryptedDocument();
            // Conferência de integridade/autenticação antes de sair.
            decryptDocument(document, key);
            LinkedHashMap<String, Object> envelope =
                new LinkedHashMap<String, Object>();
            envelope.put("formato", BACKUP_FORMAT);
            envelope.put("versao", new Json.Num(BACKUP_FORMAT_VERSION));
            envelope.put("criado_em", nowIso());
            envelope.put("cofre", document);
            return documentBytes(envelope);
        }

        /** Troca as três perguntas/respostas com o cofre aberto:
         *  chave nova, salt novo, mesmas entradas. */
        public void changeQuestions(String[] questions, String[] answers)
                throws VaultException, IOException {
            checkOpen();
            validateQuestions(questions);
            combineAnswers(answers); // valida: três, nenhuma vazia
            byte[] salt = new byte[SALT_LEN];
            RANDOM.nextBytes(salt);
            byte[] newKey = deriveKey(answers, salt, DEFAULT_TIME_COST,
                                      DEFAULT_MEMORY_KIB,
                                      DEFAULT_PARALLELISM, ARGON2_VERSION);
            Map<String, Object> oldHeader = header;
            byte[] oldKey = key;
            try {
                header = newHeader(questions, salt,
                                   String.valueOf(oldHeader.get("criado_em")));
                key = newKey;
                save();
            } catch (VaultException | IOException e) {
                header = oldHeader;
                key = oldKey;
                wipe(newKey);
                throw e;
            }
            wipe(oldKey);
        }

        /** Bloqueia: apaga a chave e as entradas da memória
         *  (melhor esforço; ver limites no manual). */
        public void lock() {
            wipe(key);
            key = null;
            entries = new ArrayList<Entry>();
            locked = true;
        }

        public boolean isLocked() { return locked; }
    }

    private static byte[] documentBytes(Map<String, Object> document) {
        return (Json.writePretty(document) + "\n")
            .getBytes(StandardCharsets.UTF_8);
    }

    private static void validateQuestions(String[] questions)
            throws VaultException {
        if (questions == null || questions.length != 3) {
            throw new VaultException("São necessárias três perguntas preenchidas.");
        }
        for (String q : questions) {
            if (q == null || q.trim().isEmpty()) {
                throw new VaultException(
                    "São necessárias três perguntas preenchidas.");
            }
        }
    }

    private static Map<String, Object> newHeader(String[] questions,
                                                 byte[] salt,
                                                 String criadoEm) {
        LinkedHashMap<String, Object> kdf = new LinkedHashMap<String, Object>();
        kdf.put("nome", "argon2id");
        kdf.put("salt_b64", b64(salt));
        kdf.put("time_cost", new Json.Num(DEFAULT_TIME_COST));
        kdf.put("memory_cost_kib", new Json.Num(DEFAULT_MEMORY_KIB));
        kdf.put("parallelism", new Json.Num(DEFAULT_PARALLELISM));
        kdf.put("hash_len", new Json.Num(HASH_LEN));
        kdf.put("version", new Json.Num(ARGON2_VERSION));
        LinkedHashMap<String, Object> cifra = new LinkedHashMap<String, Object>();
        cifra.put("nome", "AES-256-GCM");
        cifra.put("nonce_b64", "");
        List<Object> perguntas = new ArrayList<Object>();
        for (String q : questions) perguntas.add(q.trim());
        LinkedHashMap<String, Object> header = new LinkedHashMap<String, Object>();
        header.put("formato", FORMAT);
        header.put("versao", new Json.Num(FORMAT_VERSION));
        header.put("criado_em", criadoEm == null ? nowIso() : criadoEm);
        header.put("perguntas", perguntas);
        header.put("kdf", kdf);
        header.put("cifra", cifra);
        return header;
    }

    /** Descriptografa e autentica um documento com a chave dada. */
    private static List<Entry> decryptDocument(Map<String, Object> document,
                                               byte[] key)
            throws OpenException {
        Map<String, Object> cifra = asMap(document.get("cifra"));
        if (cifra == null || !"AES-256-GCM".equals(cifra.get("nome"))) {
            throw new OpenException(GENERIC_OPEN_ERROR);
        }
        byte[] nonce = unb64(cifra.get("nonce_b64"));
        byte[] ciphertext = unb64(document.get("ciphertext_b64"));
        if (nonce.length != NONCE_LEN || ciphertext.length < 16) {
            throw new OpenException(GENERIC_OPEN_ERROR);
        }
        byte[] plaintext;
        try {
            plaintext = aesGcm(Cipher.DECRYPT_MODE, key, nonce,
                               aad(document), ciphertext);
        } catch (Exception e) {
            // Chave errada ou arquivo adulterado: mesmo erro genérico.
            throw new OpenException(GENERIC_OPEN_ERROR);
        }
        try {
            Map<String, Object> root = asMap(Json.parse(
                new String(plaintext, StandardCharsets.UTF_8)));
            Object entradas = root == null ? null : root.get("entradas");
            if (!(entradas instanceof List)) {
                throw new OpenException(GENERIC_OPEN_ERROR);
            }
            List<Entry> entries = new ArrayList<Entry>();
            for (Object item : (List<?>) entradas) {
                Map<String, Object> map = asMap(item);
                if (map == null) throw new OpenException(GENERIC_OPEN_ERROR);
                entries.add(new Entry(map));
            }
            return entries;
        } catch (Json.ParseException e) {
            throw new OpenException(GENERIC_OPEN_ERROR);
        } finally {
            Arrays.fill(plaintext, (byte) 0);
        }
    }

    private static Vault openDocument(Map<String, Object> document, File path,
                                      String[] answers)
            throws VaultException {
        validateHeader(document);
        Map<String, Object> kdf = asMap(document.get("kdf"));
        if (kdf == null || !"argon2id".equals(kdf.get("nome"))) {
            throw new OpenException(GENERIC_OPEN_ERROR);
        }
        long timeCost = asLong(kdf.get("time_cost"), -1);
        long memoryKib = asLong(kdf.get("memory_cost_kib"), -1);
        long parallelism = asLong(kdf.get("parallelism"), -1);
        long hashLen = asLong(kdf.get("hash_len"), -1);
        long version = asLong(kdf.get("version"), -1);
        byte[] salt = unb64(kdf.get("salt_b64"));
        if (timeCost < 1 || timeCost > MAX_TIME_COST
                || memoryKib < 8 * parallelism || memoryKib > MAX_MEMORY_KIB
                || parallelism < 1 || parallelism > MAX_PARALLELISM
                || hashLen != HASH_LEN
                || (version != 16 && version != 19)
                || salt.length < 8 || salt.length > 64) {
            throw new OpenException(GENERIC_OPEN_ERROR);
        }
        byte[] key = deriveKey(answers, salt, timeCost, memoryKib,
                               parallelism, version);
        try {
            List<Entry> entries = decryptDocument(document, key);
            LinkedHashMap<String, Object> header =
                new LinkedHashMap<String, Object>();
            for (String field : new String[] {"formato", "versao",
                    "criado_em", "perguntas", "kdf", "cifra"}) {
                header.put(field, document.get(field));
            }
            return new Vault(path, header, key, entries);
        } catch (VaultException e) {
            wipe(key);
            throw e;
        }
    }

    // ------------------------------------------------------------------
    // Criar / abrir / restaurar
    // ------------------------------------------------------------------

    /** Cria um cofre novo. NUNCA sobrescreve um cofre existente. */
    public static Vault create(File path, String[] questions,
                               String[] answers)
            throws VaultException, IOException {
        if (path.exists()) {
            throw new VaultException(
                "Já existe um cofre neste aparelho. Ele não foi tocado — "
                + "o BitCofre nunca sobrescreve um cofre existente.");
        }
        validateQuestions(questions);
        combineAnswers(answers);
        byte[] salt = new byte[SALT_LEN];
        RANDOM.nextBytes(salt);
        byte[] key = deriveKey(answers, salt, DEFAULT_TIME_COST,
                               DEFAULT_MEMORY_KIB, DEFAULT_PARALLELISM,
                               ARGON2_VERSION);
        Vault vault = new Vault(path, newHeader(questions, salt, null),
                                key, new ArrayList<Entry>());
        try {
            File parent = path.getParentFile();
            if (parent != null) parent.mkdirs();
            if (!path.createNewFile()) {
                throw new VaultException(
                    "Já existe um cofre neste aparelho. Ele não foi tocado.");
            }
            vault.save();
        } catch (VaultException | IOException e) {
            // Não deixa um arquivo vazio fingindo ser cofre.
            if (path.length() == 0) path.delete();
            vault.lock();
            throw e;
        }
        return vault;
    }

    /** Abre o cofre com as três respostas. Qualquer erro levanta
     *  OpenException com a MESMA mensagem genérica. */
    public static Vault open(File path, String[] answers)
            throws VaultException, IOException {
        byte[] bytes = Files.readAllBytes(path.toPath());
        return openDocument(parseDocument(bytes), path, answers);
    }

    /**
     * Restaura o backup único somente se as três respostas baterem.
     * A conferência é a descriptografia autenticada (AES-GCM) do
     * backup, feita ANTES de tocar no destino. Resposta errada ou
     * backup corrompido: erro genérico e o cofre atual fica byte a
     * byte intacto. Sucesso: troca atômica, sem deixar versão antiga
     * ao lado. Devolve o cofre já aberto.
     */
    public static Vault restoreBackup(byte[] backupBytes, File dest,
                                      String[] answers)
            throws VaultException, IOException {
        Map<String, Object> document = backupToVaultDocument(backupBytes);
        Vault validated;
        try {
            validated = openDocument(document, dest, answers);
        } catch (OpenException e) {
            throw new OpenException(GENERIC_RESTORE_ERROR);
        }
        try {
            atomicWrite(dest, documentBytes(document));
            File bak = new File(dest.getPath() + ".bak");
            if (bak.exists()) bak.delete();
        } catch (IOException e) {
            validated.lock();
            throw e;
        }
        return validated;
    }

    /** Grava via temporário na mesma pasta + fsync + troca atômica. */
    static void atomicWrite(File path, byte[] data) throws IOException {
        File parent = path.getParentFile();
        if (parent != null) parent.mkdirs();
        File tmp = new File(parent,
            "." + path.getName() + ".tmp-" + UUID.randomUUID().toString());
        try {
            FileOutputStream out = new FileOutputStream(tmp);
            try {
                out.write(data);
                out.flush();
                out.getFD().sync();
            } finally {
                out.close();
            }
            if (!tmp.renameTo(path)) {
                // Alguns sistemas de arquivos não trocam por cima:
                // tenta via Files.move e só então desiste sem tocar
                // no original se a troca não aconteceu.
                try {
                    Files.move(tmp.toPath(), path.toPath(),
                               java.nio.file.StandardCopyOption.REPLACE_EXISTING,
                               java.nio.file.StandardCopyOption.ATOMIC_MOVE);
                } catch (IOException e) {
                    Files.move(tmp.toPath(), path.toPath(),
                               java.nio.file.StandardCopyOption.REPLACE_EXISTING);
                }
            }
        } finally {
            if (tmp.exists()) tmp.delete();
        }
    }
}
