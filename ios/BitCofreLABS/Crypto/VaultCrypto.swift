import CryptoKit
import Foundation
import Security
import SwiftArgon2

/// Criptografia do BitCofre LABS para iOS — somente bibliotecas
/// consagradas, nenhuma criptografia caseira:
/// - Argon2id: pacote SwiftArgon2 (Swift Package Manager, MIT),
///   implementação RFC 9106 com paralelismo configurável. A libsodium
///   NÃO serve aqui: ela fixa o paralelismo em 1 e o formato atual usa 2.
/// - AES-256-GCM: CryptoKit da Apple, nonce novo a cada salvamento e o
///   cabeçalho canônico como dados associados (AAD), igual ao Linux.
enum VaultCrypto {
    static let format = "bitcofre-labs"
    static let backupFormat = "bitcofre-labs-backup"
    static let backupFilename = "bitcofre-backup.bitcofre.json"
    static let genericOpenError =
        "Não foi possível abrir o cofre. Confira as três respostas e tente de novo."
    static let genericRestoreError =
        "Não foi possível restaurar o backup. Confira as três respostas " +
        "e tente de novo. O cofre atual não foi alterado."

    // Parâmetros de produção, iguais ao Linux/Android.
    static let defaultTimeCost = 3
    static let defaultMemoryKiB = 64 * 1024
    static let defaultParallelism = 2
    static let defaultHashLen = 32
    static let defaultVersion = 19

    // Tetos ao ler um arquivo: um backup adulterado não pode pedir
    // memória/tempo absurdos ao iPhone. Arquivos legítimos passam folgado.
    private static let maxTimeCost = 10
    private static let maxMemoryKiB = 256 * 1024
    private static let maxParallelism = 8

    enum Failure: Error, LocalizedError {
        case generic(String)
        case message(String)
        var errorDescription: String? {
            switch self {
            case .generic(let text), .message(let text): return text
            }
        }
    }

    // MARK: - Normalização das respostas (contrato com o Linux)

    /// Remove caracteres invisíveis de digitação/colagem, como o
    /// `clean_typed_secret` do Python: backspace literal apaga o
    /// caractere anterior; controles (Cc) e formatação invisível (Cf)
    /// são descartados, exceto espaços de verdade.
    static func cleanTypedSecret(_ text: String) -> String {
        var out: [Unicode.Scalar] = []
        for scalar in text.unicodeScalars {
            if scalar == "\u{08}" || scalar == "\u{7f}" {
                if !out.isEmpty { out.removeLast() }
                continue
            }
            let category = scalar.properties.generalCategory
            let isSpace = CharacterSet.whitespacesAndNewlines.contains(scalar)
            if (category == .control || category == .format) && !isSpace {
                continue
            }
            out.append(scalar)
        }
        return String(String.UnicodeScalarView(out))
    }

    /// "  São   PAULO " e "sao paulo" viram a mesma coisa:
    /// NFKD, sem marcas combinantes, minúsculas, espaços colapsados.
    /// Reproduz o `normalize_answer` do Python, incluindo ß→ss e ς→σ
    /// do casefold. Caracteres exóticos raríssimos podem divergir.
    static func normalizeAnswer(_ answer: String) -> String {
        var text = cleanTypedSecret(answer)
        text = text.replacingOccurrences(of: "ß", with: "ss")
            .replacingOccurrences(of: "ẞ", with: "ss")
            .replacingOccurrences(of: "ς", with: "σ")
        let decomposed = text.decomposedStringWithCompatibilityMapping
        var scalars: [Unicode.Scalar] = []
        for scalar in decomposed.unicodeScalars {
            let category = scalar.properties.generalCategory
            if category == .nonspacingMark || category == .enclosingMark {
                continue
            }
            scalars.append(scalar)
        }
        let lowered = String(String.UnicodeScalarView(scalars)).lowercased()
        return lowered.split(whereSeparator: { $0.isWhitespace })
            .joined(separator: " ")
    }

    /// Domínio + cada resposta normalizada com comprimento prefixado
    /// (4 bytes big-endian): ("ab","c","d") nunca confunde com ("a","bc","d").
    static func combineAnswers(_ answers: [String]) throws -> Data {
        guard answers.count == 3 else {
            throw Failure.message("O cofre exige exatamente três respostas.")
        }
        var data = Data("bitcofre-labs-v1".utf8)
        data.append(0)
        for answer in answers {
            let encoded = Data(normalizeAnswer(answer).utf8)
            guard !encoded.isEmpty else {
                throw Failure.message("Resposta vazia não vale: responda às três perguntas.")
            }
            var length = UInt32(encoded.count).bigEndian
            withUnsafeBytes(of: &length) { data.append(contentsOf: $0) }
            data.append(encoded)
        }
        return data
    }

    // MARK: - AAD canônico (contrato com o Linux)

    /// Reproduz byte a byte o `json.dumps(..., ensure_ascii=False,
    /// sort_keys=True, separators=(",", ":"))` do Python sobre o
    /// cabeçalho. Não use JSONSerialization aqui: a ordem das chaves e
    /// os escapes precisam ser exatamente os do formato.
    static func canonicalAAD(_ document: VaultDocument) -> Data {
        let kdf = document.kdf
        let perguntas = document.perguntas.map(jsonString).joined(separator: ",")
        let texto = "{\"cifra_nome\":\(jsonString(document.cifra.nome)),"
            + "\"formato\":\(jsonString(document.formato)),"
            + "\"kdf\":{\"hash_len\":\(kdf.hash_len),"
            + "\"memory_cost_kib\":\(kdf.memory_cost_kib),"
            + "\"nome\":\(jsonString(kdf.nome)),"
            + "\"parallelism\":\(kdf.parallelism),"
            + "\"salt_b64\":\(jsonString(kdf.salt_b64)),"
            + "\"time_cost\":\(kdf.time_cost),"
            + "\"version\":\(kdf.version)},"
            + "\"perguntas\":[\(perguntas)],"
            + "\"versao\":\(document.versao)}"
        return Data(texto.utf8)
    }

    /// Escape de string igual ao do Python com ensure_ascii=False:
    /// aspas, barra invertida e controles; o resto vai em UTF-8 puro.
    private static func jsonString(_ text: String) -> String {
        var out = "\""
        for scalar in text.unicodeScalars {
            switch scalar {
            case "\"": out += "\\\""
            case "\\": out += "\\\\"
            case "\n": out += "\\n"
            case "\r": out += "\\r"
            case "\t": out += "\\t"
            case "\u{08}": out += "\\b"
            case "\u{0c}": out += "\\f"
            default:
                if scalar.value < 0x20 {
                    out += String(format: "\\u%04x", scalar.value)
                } else {
                    out.unicodeScalars.append(scalar)
                }
            }
        }
        return out + "\""
    }

    // MARK: - Derivação e cifra

    static func randomBytes(_ count: Int) throws -> Data {
        var bytes = [UInt8](repeating: 0, count: count)
        let status = SecRandomCopyBytes(kSecRandomDefault, count, &bytes)
        guard status == errSecSuccess else {
            throw Failure.message("Não foi possível gerar números aleatórios seguros.")
        }
        return Data(bytes)
    }

    static func validateKdf(_ kdf: KdfHeader) throws -> Data {
        guard kdf.nome == "argon2id",
              kdf.version == 19, // SwiftArgon2 é RFC 9106 (v=19)
              (1...maxTimeCost).contains(kdf.time_cost),
              kdf.memory_cost_kib >= 8 * kdf.parallelism,
              kdf.memory_cost_kib <= maxMemoryKiB,
              (1...maxParallelism).contains(kdf.parallelism),
              kdf.hash_len == 32,
              let salt = Data(base64Encoded: kdf.salt_b64),
              (8...64).contains(salt.count)
        else { throw Failure.generic(genericOpenError) }
        return salt
    }

    static func deriveKey(answers: [String], kdf: KdfHeader) async throws -> Data {
        let salt = try validateKdf(kdf)
        let secret = try combineAnswers(answers)
        let argon2 = try Argon2(params: Argon2Params(
            parallelism: kdf.parallelism,
            tagLength: kdf.hash_len,
            memorySize: kdf.memory_cost_kib,
            iterations: kdf.time_cost,
            variant: .argon2id))
        return try await argon2.compute(password: secret, salt: salt)
    }

    /// AES-256-GCM: devolve ciphertext+tag concatenados, como o
    /// `cryptography` do Python grava em ciphertext_b64.
    static func encrypt(key: Data, plaintext: Data, nonce: Data, aad: Data) throws -> Data {
        let sealed = try AES.GCM.seal(
            plaintext,
            using: SymmetricKey(data: key),
            nonce: AES.GCM.Nonce(data: nonce),
            authenticating: aad)
        return sealed.ciphertext + sealed.tag
    }

    static func decrypt(key: Data, ciphertextAndTag: Data, nonce: Data, aad: Data) throws -> Data {
        guard ciphertextAndTag.count > 16 else {
            throw Failure.generic(genericOpenError)
        }
        let ciphertext = ciphertextAndTag.dropLast(16)
        let tag = ciphertextAndTag.suffix(16)
        do {
            let box = try AES.GCM.SealedBox(
                nonce: AES.GCM.Nonce(data: nonce),
                ciphertext: ciphertext,
                tag: tag)
            return try AES.GCM.open(box, using: SymmetricKey(data: key), authenticating: aad)
        } catch {
            // Erro único: não revela se foi resposta errada ou arquivo adulterado.
            throw Failure.generic(genericOpenError)
        }
    }

    // MARK: - Documento do cofre

    static func validateDocument(_ document: VaultDocument) throws {
        guard document.formato == format, document.versao == 1,
              document.perguntas.count == 3,
              document.perguntas.allSatisfy({ !$0.trimmingCharacters(in: .whitespaces).isEmpty }),
              document.cifra.nome == "AES-256-GCM"
        else { throw Failure.generic(genericOpenError) }
        _ = try validateKdf(document.kdf)
    }

    static func openDocument(_ document: VaultDocument, answers: [String]) async throws -> (key: Data, entries: [VaultEntry]) {
        try validateDocument(document)
        guard let nonce = Data(base64Encoded: document.cifra.nonce_b64), nonce.count == 12,
              let ciphertext = Data(base64Encoded: document.ciphertext_b64)
        else { throw Failure.generic(genericOpenError) }
        let key = try await deriveKey(answers: answers, kdf: document.kdf)
        let plaintext = try decrypt(key: key, ciphertextAndTag: ciphertext,
                                     nonce: nonce, aad: canonicalAAD(document))
        do {
            let decoded = try JSONDecoder().decode(VaultPlaintext.self, from: plaintext)
            return (key, decoded.entradas)
        } catch {
            throw Failure.generic(genericOpenError)
        }
    }

    /// Recifra as entradas com nonce novo, mantendo perguntas e KDF.
    static func sealDocument(_ document: VaultDocument, key: Data, entries: [VaultEntry]) throws -> VaultDocument {
        var novo = document
        let nonce = try randomBytes(12)
        novo.cifra = CipherHeader(nome: "AES-256-GCM", nonce_b64: nonce.base64EncodedString())
        let plaintext = try JSONEncoder().encode(VaultPlaintext(entradas: entries))
        let ciphertext = try encrypt(key: key, plaintext: plaintext,
                                     nonce: nonce, aad: canonicalAAD(novo))
        novo.ciphertext_b64 = ciphertext.base64EncodedString()
        return novo
    }

    static func newDocument(questions: [String], answers: [String]) async throws -> (document: VaultDocument, key: Data) {
        guard questions.count == 3,
              questions.allSatisfy({ !$0.trimmingCharacters(in: .whitespaces).isEmpty })
        else { throw Failure.message("São necessárias três perguntas preenchidas.") }
        _ = try combineAnswers(answers)
        let salt = try randomBytes(16)
        let kdf = KdfHeader(
            nome: "argon2id", salt_b64: salt.base64EncodedString(),
            time_cost: defaultTimeCost, memory_cost_kib: defaultMemoryKiB,
            parallelism: defaultParallelism, hash_len: defaultHashLen,
            version: defaultVersion)
        let key = try await deriveKey(answers: answers, kdf: kdf)
        let base = VaultDocument(
            formato: format, versao: 1, criado_em: VaultDates.now(),
            perguntas: questions.map { $0.trimmingCharacters(in: .whitespaces) },
            kdf: kdf,
            cifra: CipherHeader(nome: "AES-256-GCM", nonce_b64: ""),
            ciphertext_b64: "")
        return (try sealDocument(base, key: key, entries: []), key)
    }

    /// Troca perguntas/respostas: salt e chave novos, mesmas entradas.
    static func rekeyDocument(_ document: VaultDocument, entries: [VaultEntry],
                              questions: [String], answers: [String]) async throws -> (document: VaultDocument, key: Data) {
        var (novo, key) = try await newDocument(questions: questions, answers: answers)
        novo.criado_em = document.criado_em
        novo = try sealDocument(novo, key: key, entries: entries)
        return (novo, key)
    }

    // MARK: - Backup único

    static func backupData(document: VaultDocument, key: Data, entries: [VaultEntry]) throws -> Data {
        // Documento recifrado com nonce novo e conferido por
        // descriptografia autenticada antes de sair do aparelho.
        let selado = try sealDocument(document, key: key, entries: entries)
        guard let nonce = Data(base64Encoded: selado.cifra.nonce_b64),
              let ciphertext = Data(base64Encoded: selado.ciphertext_b64)
        else { throw Failure.generic(genericOpenError) }
        _ = try decrypt(key: key, ciphertextAndTag: ciphertext,
                        nonce: nonce, aad: canonicalAAD(selado))
        let envelope = BackupEnvelope(
            formato: backupFormat, versao: 1,
            criado_em: VaultDates.now(), cofre: selado)
        let encoder = JSONEncoder()
        encoder.outputFormatting = [.prettyPrinted, .sortedKeys, .withoutEscapingSlashes]
        return try encoder.encode(envelope)
    }

    /// Aceita o envelope de backup e, por compatibilidade, um cofre
    /// cifrado antigo sem envelope. Erro sempre genérico de restauração.
    static func parseBackup(_ data: Data) throws -> VaultDocument {
        let decoder = JSONDecoder()
        if let envelope = try? decoder.decode(BackupEnvelope.self, from: data) {
            guard envelope.formato == backupFormat, envelope.versao == 1 else {
                throw Failure.generic(genericRestoreError)
            }
            do { try validateDocument(envelope.cofre) }
            catch { throw Failure.generic(genericRestoreError) }
            return envelope.cofre
        }
        if let document = try? decoder.decode(VaultDocument.self, from: data) {
            do { try validateDocument(document) }
            catch { throw Failure.generic(genericRestoreError) }
            return document
        }
        throw Failure.generic(genericRestoreError)
    }

    static func documentData(_ document: VaultDocument) throws -> Data {
        let encoder = JSONEncoder()
        encoder.outputFormatting = [.prettyPrinted, .sortedKeys, .withoutEscapingSlashes]
        return try encoder.encode(document)
    }
}
