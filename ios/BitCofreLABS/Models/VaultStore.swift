import Foundation
import UIKit
import UniformTypeIdentifiers

/// Estado do cofre no iPhone: arquivo privado do app, sessão,
/// atraso progressivo persistido e bloqueio por inatividade/fundo.
@MainActor
final class VaultStore: ObservableObject {
    enum State: Equatable {
        case loading
        case setup          // nenhum cofre ainda: criar ou restaurar
        case locked         // cofre existe, aguardando as três respostas
        case unlocked
    }

    @Published private(set) var state: State = .loading
    @Published private(set) var entries: [VaultEntry] = []
    @Published private(set) var questions: [String] = []
    @Published var errorMessage: String?
    @Published private(set) var busy = false
    /// Segundos restantes do atraso progressivo (0 = pode tentar).
    @Published private(set) var waitSeconds = 0

    private var document: VaultDocument?
    private var key: Data?
    private var lastActivity = Date()
    private var backgroundedAt: Date?
    /// Seletor de arquivos/compartilhamento não contam como abandono.
    var pickerExempt = false

    private let defaults = UserDefaults.standard
    private let failuresKey = "bitcofre.falhasSeguidas"
    private let nextAllowedKey = "bitcofre.proximaTentativa"

    private var vaultURL: URL {
        let base = FileManager.default.urls(for: .applicationSupportDirectory,
                                            in: .userDomainMask)[0]
        return base.appendingPathComponent("cofre.bitcofre.json")
    }

    init() {
        refreshFromDisk()
        updateWait()
    }

    // MARK: - Arquivo local

    private func refreshFromDisk() {
        guard let data = try? Data(contentsOf: vaultURL),
              let doc = try? JSONDecoder().decode(VaultDocument.self, from: data),
              (try? VaultCrypto.validateDocument(doc)) != nil
        else {
            document = nil
            questions = []
            state = FileManager.default.fileExists(atPath: vaultURL.path) ? .locked : .setup
            return
        }
        document = doc
        questions = doc.perguntas
        if state != .unlocked { state = .locked }
    }

    /// Gravação atômica com proteção completa do iOS: o arquivo só é
    /// legível com o aparelho desbloqueado e fora do backup do iCloud
    /// (o backup que vale é o único cifrado, exportado pelo usuário).
    private func writeDocument(_ doc: VaultDocument) throws {
        let data = try VaultCrypto.documentData(doc)
        let directory = vaultURL.deletingLastPathComponent()
        try FileManager.default.createDirectory(at: directory,
                                                withIntermediateDirectories: true)
        try data.write(to: vaultURL, options: [.atomic, .completeFileProtection])
        var url = vaultURL
        var values = URLResourceValues()
        values.isExcludedFromBackup = true
        try? url.setResourceValues(values)
    }

    private func persist() {
        guard let document, let key else { return }
        do {
            let sealed = try VaultCrypto.sealDocument(document, key: key, entries: entries)
            try writeDocument(sealed)
            self.document = sealed
            touch()
        } catch {
            errorMessage = "Não foi possível salvar o cofre neste aparelho."
        }
    }

    // MARK: - Atraso progressivo (persistido: fechar o app não zera)

    private func updateWait() {
        let next = defaults.double(forKey: nextAllowedKey)
        waitSeconds = max(0, Int(ceil(next - Date().timeIntervalSince1970)))
    }

    func tickWait() { updateWait() }

    private func registerFailure() {
        let failures = defaults.integer(forKey: failuresKey) + 1
        defaults.set(failures, forKey: failuresKey)
        let delay = min(60.0, 2.0 * pow(2.0, Double(failures - 1)))
        defaults.set(Date().timeIntervalSince1970 + delay, forKey: nextAllowedKey)
        updateWait()
    }

    private func registerSuccess() {
        defaults.set(0, forKey: failuresKey)
        defaults.set(0.0, forKey: nextAllowedKey)
        updateWait()
    }

    // MARK: - Criar, abrir, bloquear

    func create(questions: [String], answers: [String]) async {
        guard !busy else { return }
        busy = true; defer { busy = false }
        do {
            let (doc, newKey) = try await VaultCrypto.newDocument(
                questions: questions, answers: answers)
            try writeDocument(doc)
            document = doc; key = newKey; entries = []
            self.questions = doc.perguntas
            registerSuccess(); touch()
            state = .unlocked
        } catch {
            errorMessage = (error as? LocalizedError)?.errorDescription
                ?? "Não foi possível criar o cofre."
        }
    }

    func unlock(answers: [String]) async {
        guard !busy, let document else { return }
        updateWait()
        guard waitSeconds == 0 else { return }
        busy = true; defer { busy = false }
        do {
            let (newKey, opened) = try await VaultCrypto.openDocument(
                document, answers: answers)
            key = newKey; entries = opened
            registerSuccess(); touch()
            state = .unlocked
        } catch {
            registerFailure()
            errorMessage = VaultCrypto.genericOpenError
        }
    }

    func lock() {
        if var old = key { old.resetBytes(in: 0..<old.count) }
        key = nil
        entries = []
        errorMessage = nil
        refreshFromDisk()
        if document != nil { state = .locked }
    }

    func changeQuestions(questions: [String], answers: [String]) async {
        guard !busy, let document else { return }
        busy = true; defer { busy = false }
        do {
            let (doc, newKey) = try await VaultCrypto.rekeyDocument(
                document, entries: entries, questions: questions, answers: answers)
            try writeDocument(doc)
            if var old = key { old.resetBytes(in: 0..<old.count) }
            self.document = doc; key = newKey
            self.questions = doc.perguntas
            touch()
        } catch {
            errorMessage = (error as? LocalizedError)?.errorDescription
                ?? "Não foi possível trocar as perguntas."
        }
    }

    // MARK: - Entradas

    func search(_ term: String) -> [VaultEntry] {
        let normalized = VaultCrypto.normalizeAnswer(term)
        let sorted = entries.sorted {
            $0.titulo.localizedCaseInsensitiveCompare($1.titulo) == .orderedAscending
        }
        guard !normalized.isEmpty else { return sorted }
        // PIN, senha e notas nunca entram na busca.
        return sorted.filter {
            VaultCrypto.normalizeAnswer("\($0.titulo) \($0.usuario) \($0.url)")
                .contains(normalized)
        }
    }

    func saveEntry(_ entry: VaultEntry) {
        var entry = entry
        entry.titulo = entry.titulo.trimmingCharacters(in: .whitespaces)
        entry.atualizado_em = VaultDates.now()
        if let index = entries.firstIndex(where: { $0.id == entry.id }) {
            entries[index] = entry
        } else {
            entries.append(entry)
        }
        persist()
    }

    func deleteEntry(id: String) {
        entries.removeAll { $0.id == id }
        persist()
    }

    // MARK: - Backup único: exportar e restaurar

    func makeBackupData() -> Data? {
        guard let document, let key else { return nil }
        do {
            touch()
            return try VaultCrypto.backupData(document: document, key: key, entries: entries)
        } catch {
            errorMessage = "Não foi possível gerar o backup."
            return nil
        }
    }

    /// Lê as perguntas do backup escolhido, sem restaurar nada ainda.
    func backupQuestions(from data: Data) -> [String]? {
        do { return try VaultCrypto.parseBackup(data).perguntas }
        catch {
            errorMessage = VaultCrypto.genericRestoreError
            return nil
        }
    }

    /// Só substitui o cofre atual depois de conferir as três respostas
    /// contra o backup. Erro genérico e cofre atual intacto se não bater.
    func restore(data: Data, answers: [String]) async -> Bool {
        guard !busy else { return false }
        updateWait()
        guard waitSeconds == 0 else { return false }
        busy = true; defer { busy = false }
        do {
            let backup = try VaultCrypto.parseBackup(data)
            let (newKey, opened) = try await VaultCrypto.openDocument(
                backup, answers: answers)
            try writeDocument(backup)
            if var old = key { old.resetBytes(in: 0..<old.count) }
            document = backup; key = newKey; entries = opened
            questions = backup.perguntas
            registerSuccess(); touch()
            state = .unlocked
            return true
        } catch {
            registerFailure()
            errorMessage = VaultCrypto.genericRestoreError
            return false
        }
    }

    // MARK: - Sessão: inatividade e segundo plano

    func touch() { lastActivity = Date() }

    func scenePhaseChanged(active: Bool) {
        guard state == .unlocked else { return }
        if active {
            if let backgroundedAt, !pickerExempt,
               Date().timeIntervalSince(backgroundedAt) > 60 {
                lock()
            }
            backgroundedAt = nil
            pickerExempt = false
        } else if backgroundedAt == nil {
            backgroundedAt = Date()
        }
    }

    /// Chamado por um temporizador da tela principal.
    func checkInactivity() {
        guard state == .unlocked else { return }
        if Date().timeIntervalSince(lastActivity) > 5 * 60 {
            lock()
        }
    }

    // MARK: - Copiar com limpeza automática

    func copySecret(_ value: String) {
        UIPasteboard.general.setItems(
            [[UTType.plainText.identifier: value]],
            options: [.localOnly: true,
                      .expirationDate: Date().addingTimeInterval(20)])
        touch()
    }
}
