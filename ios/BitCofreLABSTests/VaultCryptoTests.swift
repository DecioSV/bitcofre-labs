import XCTest
@testable import BitCofreLABS

/// Testes do núcleo com dados fictícios. O vetor
/// Fixtures/backup-ficticio.json foi gerado pelo código Python do
/// Linux (argon2-cffi + cryptography) com salt/nonce fixos; abrir
/// esse backup aqui prova a compatibilidade do formato.
final class VaultCryptoTests: XCTestCase {
    private let answers = ["Azul de Mentira", "Robô Zé Teste", "abracadabra-teste"]

    func testNormalizeAnswer() {
        XCTAssertEqual(VaultCrypto.normalizeAnswer("  São   PAULO "), "sao paulo")
        XCTAssertEqual(VaultCrypto.normalizeAnswer("Robô Zé Teste"), "robo ze teste")
        XCTAssertEqual(VaultCrypto.normalizeAnswer("straße"), "strasse")
    }

    func testCombineAnswersVector() throws {
        let combined = try VaultCrypto.combineAnswers(answers)
        XCTAssertEqual(
            combined.map { String(format: "%02x", $0) }.joined(),
            "626974636f6672652d6c6162732d7631000000000f617a756c206465206d656e74697261"
                + "0000000d726f626f207a652074657374650000001161627261636164616272612d7465737465")
    }

    func testCanonicalAADVector() throws {
        let data = try fixtureData()
        let document = try VaultCrypto.parseBackup(data)
        XCTAssertEqual(
            String(decoding: VaultCrypto.canonicalAAD(document), as: UTF8.self),
            "{\"cifra_nome\":\"AES-256-GCM\",\"formato\":\"bitcofre-labs\","
                + "\"kdf\":{\"hash_len\":32,\"memory_cost_kib\":65536,"
                + "\"nome\":\"argon2id\",\"parallelism\":2,"
                + "\"salt_b64\":\"AAECAwQFBgcICQoLDA0ODw==\",\"time_cost\":3,"
                + "\"version\":19},\"perguntas\":["
                + "\"[TESTE] Qual é a cor fictícia do café de mentira?\","
                + "\"[TESTE] Qual é o nome do robô imaginário de teste?\","
                + "\"[TESTE] Qual é a palavra mágica descartável de teste?\"],"
                + "\"versao\":1}")
    }

    func testDeriveKeyMatchesLinuxVector() async throws {
        let document = try VaultCrypto.parseBackup(try fixtureData())
        let key = try await VaultCrypto.deriveKey(answers: answers, kdf: document.kdf)
        XCTAssertEqual(
            key.map { String(format: "%02x", $0) }.joined(),
            "677410aac8150137bf3588e9f53da6baca57bf6fefc1431c492c69c8696e909e")
    }

    func testOpenLinuxBackupWithPIN() async throws {
        let document = try VaultCrypto.parseBackup(try fixtureData())
        let (_, entries) = try await VaultCrypto.openDocument(document, answers: answers)
        XCTAssertEqual(entries.count, 1)
        XCTAssertEqual(entries[0].titulo, "Conta fictícia")
        XCTAssertEqual(entries[0].senha, "senha-ficticia-123")
        XCTAssertEqual(entries[0].pin, "1234")
    }

    func testWrongAnswerGenericError() async throws {
        let document = try VaultCrypto.parseBackup(try fixtureData())
        do {
            _ = try await VaultCrypto.openDocument(
                document, answers: ["errada", answers[1], answers[2]])
            XCTFail("deveria recusar")
        } catch {
            XCTAssertEqual((error as? LocalizedError)?.errorDescription,
                           VaultCrypto.genericOpenError)
        }
    }

    func testRoundTripAndBackup() async throws {
        let (document, key) = try await VaultCrypto.newDocument(
            questions: ["P1?", "P2?", "P3?"], answers: answers)
        var entry = VaultEntry(titulo: "Teste", usuario: "u",
                               senha: "s-ficticia", pin: "9876")
        entry.extras["campo_futuro"] = .string("preservar")
        let backup = try VaultCrypto.backupData(document: document, key: key,
                                                entries: [entry])
        let parsed = try VaultCrypto.parseBackup(backup)
        let (_, entries) = try await VaultCrypto.openDocument(parsed, answers: answers)
        XCTAssertEqual(entries.first?.pin, "9876")
        XCTAssertEqual(entries.first?.extras["campo_futuro"], .string("preservar"))
    }

    func testOldEntryWithoutPIN() throws {
        let json = Data("""
        {"entradas":[{"id":"x","titulo":"Antiga","usuario":"u","senha":"s",
        "url":"","notas":"","criado_em":"2026-12-19T14:00:00-03:00",
        "atualizado_em":"2026-12-19T14:00:00-03:00"}]}
        """.utf8)
        let decoded = try JSONDecoder().decode(VaultPlaintext.self, from: json)
        XCTAssertEqual(decoded.entradas.first?.pin, "")
    }

    private func fixtureData() throws -> Data {
        let url = try XCTUnwrap(Bundle(for: Self.self).url(
            forResource: "backup-ficticio", withExtension: "json"))
        return try Data(contentsOf: url)
    }
}
