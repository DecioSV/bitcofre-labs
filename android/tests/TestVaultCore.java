package br.seubit.bitcofre;

import java.io.File;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.util.Arrays;
import java.util.List;

/**
 * Testes do núcleo com dados 100% fictícios, rodando na JVM comum
 * (o mesmo código que vai no APK). Modos:
 *   selftest           — regras do formato/segurança
 *   make-fixture DIR   — cria cofre+backup "Android" para o Python abrir
 *   open-fixture DIR   — abre/restaura cofre+backup criados pelo Python
 */
public class TestVaultCore {
    static final String[] QUESTIONS = {
        "Qual a cidade fictícia?",
        "Qual o apelido do carro fictício?",
        "Qual a comida fictícia da avó?"};
    static final String[] ANSWERS = {
        "São Paulo Fictício", "Fusca Azul 1977", "Bolo de fubá da vovó"};
    // Mesmas respostas, digitadas de outro jeito: têm de abrir igual.
    static final String[] ANSWERS_VARIANT = {
        "  sao   paulo ficticio ", "FUSCA AZUL 1977", "bolo de fuba da vovo"};

    private static int passed = 0;

    private static void check(boolean condition, String name) {
        if (!condition) throw new AssertionError("FALHOU: " + name);
        passed++;
        System.out.println("ok - " + name);
    }

    private static void checkEquals(Object expected, Object actual,
                                    String name) {
        check(expected == null ? actual == null : expected.equals(actual),
              name + " (esperado=" + expected + ", obtido=" + actual + ")");
    }

    public static void main(String[] args) throws Exception {
        String mode = args.length > 0 ? args[0] : "selftest";
        if ("selftest".equals(mode)) {
            selftest();
        } else if ("make-fixture".equals(mode)) {
            makeFixture(new File(args[1]));
        } else if ("open-fixture".equals(mode)) {
            openFixture(new File(args[1]));
        } else {
            throw new IllegalArgumentException("modo desconhecido: " + mode);
        }
        System.out.println("PASSOU: " + passed + " verificações (" + mode + ")");
    }

    private static void selftest() throws Exception {
        File dir = Files.createTempDirectory("bitcofre-android-test").toFile();
        File vaultPath = new File(dir, "cofre.bitcofre.json");

        // Normalização igual à do Python.
        checkEquals("sao paulo", VaultCore.normalizeAnswer("  São   PAULO "),
                    "normalização acento/caixa/espaço");
        checkEquals("strasse", VaultCore.normalizeAnswer("Straße"),
                    "normalização ß -> ss (casefold)");

        // Combinação sem ambiguidade: ("ab","c","d") != ("a","bc","d").
        check(!Arrays.equals(
                VaultCore.combineAnswers(new String[] {"ab", "c", "d"}),
                VaultCore.combineAnswers(new String[] {"a", "bc", "d"})),
              "combinação de respostas sem ambiguidade");

        // Criar + CRUD + busca.
        VaultCore.Vault vault = VaultCore.create(vaultPath, QUESTIONS, ANSWERS);
        VaultCore.Entry banco = vault.add("Banco Fictício", "decio.ficticio",
            "Senha-Ficticia-123!", "97531",
            "https://banco-ficticio.example", "nota fictícia secreta");
        vault.add("E-mail Fictício", "decio@ficticio.example",
                  "Outra-Senha-456!", "24680", "", "");
        vault.save();
        checkEquals(2, vault.entries().size(), "CRUD: duas entradas");
        checkEquals(1, vault.search("banco").size(), "busca por título");
        checkEquals(1, vault.search("DECIO@FICTICIO").size(),
                    "busca por usuário sem caixa");
        checkEquals(0, vault.search("97531").size(), "PIN fora da busca");
        checkEquals(0, vault.search("Senha-Ficticia").size(),
                    "senha fora da busca");
        checkEquals(0, vault.search("nota fictícia").size(),
                    "notas fora da busca");
        vault.update(banco.id(), "Banco Fictício", "decio.ficticio",
                     "Senha-Ficticia-123!", "97531",
                     "https://banco-ficticio.example", "nota fictícia secreta");
        vault.save();

        // Nada de segredo em texto puro no arquivo.
        String fileText = new String(Files.readAllBytes(vaultPath.toPath()),
                                     StandardCharsets.UTF_8);
        for (String secret : new String[] {"Senha-Ficticia-123!", "97531",
                "24680", "nota fictícia secreta", "São Paulo Fictício",
                "sao paulo ficticio", "Fusca Azul 1977"}) {
            check(!fileText.contains(secret),
                  "sem texto puro no cofre: " + secret.substring(0, 4) + "…");
        }
        check(fileText.contains("\"formato\": \"bitcofre-labs\""),
              "formato bitcofre-labs");
        check(fileText.contains("Qual a cidade fictícia?"),
              "perguntas visíveis no cabeçalho");
        vault.lock();

        // Nunca sobrescreve cofre existente.
        boolean refused = false;
        try {
            VaultCore.create(vaultPath, QUESTIONS, ANSWERS);
        } catch (VaultCore.VaultException e) {
            refused = true;
        }
        check(refused, "criar por cima de cofre existente é recusado");

        // Reabrir com digitação variante; erro genérico em qualquer posição.
        VaultCore.Vault reopened = VaultCore.open(vaultPath, ANSWERS_VARIANT);
        checkEquals("97531", reopened.search("banco").get(0).pin(),
                    "reabrir com acento/caixa diferentes, PIN intacto");
        byte[] backup = reopened.exportBackupBytes();
        String backupText = new String(backup, StandardCharsets.UTF_8);
        check(backupText.contains("\"formato\": \"bitcofre-labs-backup\""),
              "envelope de backup");
        check(!backupText.contains("97531") && !backupText.contains("Senha-Ficticia"),
              "backup sem PIN/senha em texto puro");
        reopened.lock();

        String generic = null;
        for (int pos = 0; pos < 3; pos++) {
            String[] wrong = ANSWERS.clone();
            wrong[pos] = "resposta errada fictícia";
            try {
                VaultCore.open(vaultPath, wrong);
                check(false, "resposta errada na posição " + pos + " abre");
            } catch (VaultCore.OpenException e) {
                if (generic == null) generic = e.getMessage();
                checkEquals(generic, e.getMessage(),
                            "erro genérico idêntico (posição " + pos + ")");
            }
        }
        checkEquals(VaultCore.GENERIC_OPEN_ERROR, generic,
                    "mensagem genérica igual à do Linux");

        // Adulterar pergunta do cabeçalho invalida (AAD).
        File tampered = new File(dir, "adulterado.json");
        Files.write(tampered.toPath(), fileText.replace(
            "Qual a cidade fictícia?", "Qual a cidade trocada?")
            .getBytes(StandardCharsets.UTF_8));
        try {
            VaultCore.open(tampered, ANSWERS);
            check(false, "cabeçalho adulterado abre");
        } catch (VaultCore.OpenException e) {
            checkEquals(VaultCore.GENERIC_OPEN_ERROR, e.getMessage(),
                        "AAD detecta adulteração no cabeçalho");
        }

        // Restaurar: errado/corrompido não toca no destino; certo restaura.
        File dest = new File(dir, "destino.json");
        byte[] before = "cofre-atual-ficticio".getBytes(StandardCharsets.UTF_8);
        Files.write(dest.toPath(), before);
        try {
            VaultCore.restoreBackup(backup, dest,
                new String[] {"errada", "errada", "errada"});
            check(false, "restaurar com respostas erradas");
        } catch (VaultCore.OpenException e) {
            checkEquals(VaultCore.GENERIC_RESTORE_ERROR, e.getMessage(),
                        "erro genérico de restauração");
        }
        check(Arrays.equals(before, Files.readAllBytes(dest.toPath())),
              "restauração errada não altera o cofre atual");
        byte[] corrupted = backup.clone();
        corrupted[corrupted.length / 2] ^= 0x01;
        try {
            VaultCore.restoreBackup(corrupted, dest, ANSWERS);
            check(false, "restaurar backup corrompido");
        } catch (VaultCore.OpenException e) {
            check(true, "backup corrompido recusado com erro genérico");
        }
        check(Arrays.equals(before, Files.readAllBytes(dest.toPath())),
              "backup corrompido não altera o cofre atual");
        VaultCore.Vault restored = VaultCore.restoreBackup(backup, dest, ANSWERS);
        checkEquals(2, restored.entries().size(), "restauração correta");
        checkEquals("24680", restored.search("e-mail").get(0).pin(),
                    "PIN restaurado");
        restored.lock();

        // Trocar perguntas: antigas param, novas abrem, entradas ficam.
        VaultCore.Vault changing = VaultCore.open(dest, ANSWERS);
        String[] newQuestions = {"Pergunta nova um?", "Pergunta nova dois?",
                                 "Pergunta nova três?"};
        String[] newAnswers = {"resposta nova um", "resposta nova dois",
                               "resposta nova três"};
        changing.changeQuestions(newQuestions, newAnswers);
        changing.lock();
        try {
            VaultCore.open(dest, ANSWERS);
            check(false, "respostas antigas após troca");
        } catch (VaultCore.OpenException e) {
            check(true, "respostas antigas não abrem após a troca");
        }
        VaultCore.Vault changed = VaultCore.open(dest, newAnswers);
        checkEquals(2, changed.entries().size(),
                    "entradas preservadas na troca de perguntas");
        checkEquals("Pergunta nova um?", changed.questions().get(0),
                    "perguntas novas no cabeçalho");
        changed.delete(changed.search("banco").get(0).id());
        changed.save();
        changed.lock();
        VaultCore.Vault afterDelete = VaultCore.open(dest, newAnswers);
        checkEquals(1, afterDelete.entries().size(), "exclusão persiste");
        afterDelete.lock();
    }

    /** Cofre+backup criados pelo núcleo Android (parâmetros de
     *  produção), para o código Python do Linux abrir. */
    private static void makeFixture(File dir) throws Exception {
        dir.mkdirs();
        File vaultPath = new File(dir, "cofre-android.bitcofre.json");
        if (vaultPath.exists()) vaultPath.delete();
        VaultCore.Vault vault = VaultCore.create(vaultPath, QUESTIONS, ANSWERS);
        vault.add("Banco Fictício", "decio.ficticio", "Senha-Ficticia-123!",
                  "97531", "https://banco-ficticio.example",
                  "nota fictícia secreta");
        vault.add("Cartão Fictício", "", "Senha-Cartao-789!", "13579", "", "");
        vault.save();
        byte[] backup = vault.exportBackupBytes();
        Files.write(new File(dir, VaultCore.BACKUP_FILENAME).toPath(), backup);
        vault.lock();
        check(true, "fixture Android criada em " + dir);
    }

    /** Abre/restaura o que o Python do Linux criou (inclui entrada
     *  antiga sem campo pin, que deve ganhar pin=""). */
    private static void openFixture(File dir) throws Exception {
        File linuxVault = new File(dir, "cofre-linux.bitcofre.json");
        VaultCore.Vault vault = VaultCore.open(linuxVault, ANSWERS_VARIANT);
        List<VaultCore.Entry> entries = vault.entries();
        checkEquals(2, entries.size(), "cofre do Linux abre no Android");
        checkEquals("24680", vault.search("e-mail fictício").get(0).pin(),
                    "PIN vindo do Linux");
        VaultCore.Entry antiga = vault.search("antiga").get(0);
        checkEquals("", antiga.pin(), "entrada antiga sem pin ganha pin vazio");
        vault.save(); // regrava: pin passa a existir sem perder dados
        vault.lock();

        byte[] linuxBackup = Files.readAllBytes(
            new File(dir, "backup-linux.bitcofre.json").toPath());
        File dest = new File(dir, "restaurado-pelo-android.json");
        byte[] before = "atual-ficticio".getBytes(StandardCharsets.UTF_8);
        Files.write(dest.toPath(), before);
        try {
            VaultCore.restoreBackup(linuxBackup, dest,
                new String[] {"x", "y", "z"});
            check(false, "backup do Linux com respostas erradas");
        } catch (VaultCore.OpenException e) {
            checkEquals(VaultCore.GENERIC_RESTORE_ERROR, e.getMessage(),
                        "erro genérico ao restaurar backup do Linux");
        }
        check(Arrays.equals(before, Files.readAllBytes(dest.toPath())),
              "destino intacto após restauração errada do backup Linux");
        VaultCore.Vault restored =
            VaultCore.restoreBackup(linuxBackup, dest, ANSWERS);
        checkEquals(2, restored.entries().size(),
                    "backup do Linux restaura no Android");
        restored.lock();
    }
}
