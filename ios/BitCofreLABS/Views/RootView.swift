import SwiftUI
import UniformTypeIdentifiers

struct RootView: View {
    @EnvironmentObject private var store: VaultStore

    var body: some View {
        Group {
            switch store.state {
            case .loading:
                ProgressView().bitBackground()
            case .setup:
                SetupView()
            case .locked:
                UnlockView()
            case .unlocked:
                EntryListView()
            }
        }
        .alert("BitCofre LABS", isPresented: Binding(
            get: { store.errorMessage != nil },
            set: { if !$0 { store.errorMessage = nil } })) {
            Button("Entendi", role: .cancel) { store.errorMessage = nil }
        } message: {
            Text(store.errorMessage ?? "")
        }
    }
}

/// Campo mascarado com mostrar temporário e contagem de caracteres,
/// para a pessoa conferir o que digitou sem expor o segredo.
struct SecretField: View {
    let label: String
    @Binding var text: String
    @State private var showing = false
    @State private var hideTask: Task<Void, Never>?

    var body: some View {
        HStack {
            Group {
                if showing {
                    TextField(label, text: $text)
                } else {
                    SecureField(label, text: $text)
                }
            }
            .textInputAutocapitalization(.never)
            .autocorrectionDisabled()
            Text("\(text.count)")
                .font(.caption.monospacedDigit())
                .foregroundStyle(.secondary)
            Button {
                showing.toggle()
                hideTask?.cancel()
                if showing {
                    hideTask = Task {
                        try? await Task.sleep(for: .seconds(10))
                        if !Task.isCancelled { showing = false }
                    }
                }
            } label: {
                Image(systemName: showing ? "eye.slash" : "eye")
            }
            .accessibilityLabel(showing ? "Esconder" : "Mostrar por 10 segundos")
        }
    }
}

struct SetupView: View {
    @EnvironmentObject private var store: VaultStore
    @State private var questions = ["", "", ""]
    @State private var answers = ["", "", ""]
    @State private var repeated = ["", "", ""]
    @State private var acknowledged = false
    @State private var showingImporter = false
    @State private var restoreData: Data?
    @State private var localError: String?

    private var valid: Bool {
        acknowledged
            && questions.allSatisfy { !$0.trimmingCharacters(in: .whitespaces).isEmpty }
            && zip(answers, repeated).allSatisfy {
                !VaultCrypto.normalizeAnswer($0).isEmpty
                    && VaultCrypto.normalizeAnswer($0) == VaultCrypto.normalizeAnswer($1)
            }
    }

    var body: some View {
        NavigationStack {
            Form {
                Section {
                    BitHeader(subtitle: "Cofre local, backup único cifrado.\nLogo ao abrir, ele pede suas novas chaves.")
                        .listRowBackground(Color.clear)
                }
                Section("Suas três perguntas") {
                    ForEach(0..<3, id: \.self) { index in
                        TextField("Pergunta \(index + 1)", text: $questions[index])
                    }
                    Text("As perguntas ficam visíveis no desbloqueio. As respostas nunca são guardadas.")
                        .font(.footnote).foregroundStyle(.secondary)
                }
                Section("Suas três respostas") {
                    ForEach(0..<3, id: \.self) { index in
                        SecretField(label: "Resposta \(index + 1)", text: $answers[index])
                        SecretField(label: "Repita a resposta \(index + 1)", text: $repeated[index])
                    }
                }
                Section {
                    Toggle("Entendi: sem as três respostas não há recuperação.",
                           isOn: $acknowledged)
                    if let localError {
                        Text(localError).foregroundStyle(.red)
                    }
                    Button {
                        Task { await store.create(questions: questions, answers: answers) }
                    } label: {
                        if store.busy { ProgressView() } else { Text("Criar meu cofre") }
                    }
                    .disabled(!valid || store.busy)
                }
                Section("Já tem um backup?") {
                    Button("Restaurar backup existente") {
                        store.pickerExempt = true
                        showingImporter = true
                    }
                }
                Section {
                    Text("Comece com dados de teste e migre senhas reais aos poucos. Versão \(BitTheme.version).")
                        .font(.footnote).foregroundStyle(.secondary)
                }
            }
            .navigationTitle("BitCofre LABS")
            .fileImporter(isPresented: $showingImporter,
                          allowedContentTypes: [.json]) { result in
                handleImport(result)
            }
            .sheet(item: Binding(
                get: { restoreData.map { RestoreItem(data: $0) } },
                set: { restoreData = $0?.data })) { item in
                RestoreView(data: item.data)
            }
        }
    }

    private func handleImport(_ result: Result<URL, Error>) {
        guard case .success(let url) = result else { return }
        let scoped = url.startAccessingSecurityScopedResource()
        defer { if scoped { url.stopAccessingSecurityScopedResource() } }
        if let data = try? Data(contentsOf: url),
           store.backupQuestions(from: data) != nil {
            restoreData = data
        }
    }
}

struct RestoreItem: Identifiable {
    let id = UUID()
    let data: Data
}

/// Restaurar pede somente as três respostas do backup.
struct RestoreView: View {
    @EnvironmentObject private var store: VaultStore
    @Environment(\.dismiss) private var dismiss
    let data: Data
    @State private var answers = ["", "", ""]

    var body: some View {
        NavigationStack {
            Form {
                Section {
                    Text("Responda às três perguntas do backup. Se as respostas baterem, ele restaura e substitui o cofre atual deste aparelho. Se não baterem, nada muda.")
                }
                Section("Perguntas do backup") {
                    ForEach(Array((store.backupQuestions(from: data) ?? []).enumerated()),
                            id: \.offset) { index, question in
                        VStack(alignment: .leading) {
                            Text(question).font(.subheadline)
                            SecretField(label: "Resposta \(index + 1)", text: $answers[index])
                        }
                    }
                }
                if store.waitSeconds > 0 {
                    Section {
                        Text("Aguarde \(store.waitSeconds) s para tentar de novo.")
                            .foregroundStyle(BitTheme.ambar)
                    }
                }
                Section {
                    Button {
                        Task {
                            if await store.restore(data: data, answers: answers) {
                                dismiss()
                            }
                        }
                    } label: {
                        if store.busy { ProgressView() } else { Text("Conferir e restaurar") }
                    }
                    .disabled(store.busy || store.waitSeconds > 0
                              || answers.contains { VaultCrypto.normalizeAnswer($0).isEmpty })
                }
            }
            .navigationTitle("Restaurar backup")
            .toolbar {
                ToolbarItem(placement: .cancellationAction) {
                    Button("Cancelar") { dismiss() }
                }
            }
            .task {
                while !Task.isCancelled {
                    store.tickWait()
                    try? await Task.sleep(for: .seconds(1))
                }
            }
        }
    }
}

struct UnlockView: View {
    @EnvironmentObject private var store: VaultStore
    @State private var answers = ["", "", ""]
    @State private var showingImporter = false
    @State private var restoreData: Data?

    var body: some View {
        NavigationStack {
            Form {
                Section {
                    BitHeader(subtitle: "Responda às três perguntas para abrir.")
                        .listRowBackground(Color.clear)
                }
                Section("Suas três respostas") {
                    ForEach(Array(store.questions.enumerated()), id: \.offset) { index, question in
                        VStack(alignment: .leading) {
                            Text(question).font(.subheadline)
                            SecretField(label: "Resposta \(index + 1)", text: $answers[index])
                        }
                    }
                }
                if store.waitSeconds > 0 {
                    Section {
                        Text("Aguarde \(store.waitSeconds) s para tentar de novo.")
                            .foregroundStyle(BitTheme.ambar)
                    }
                }
                Section {
                    Button {
                        Task { await store.unlock(answers: answers) }
                    } label: {
                        if store.busy {
                            HStack { ProgressView(); Text("Abrindo…") }
                        } else { Text("Abrir cofre") }
                    }
                    .disabled(store.busy || store.waitSeconds > 0
                              || answers.contains { VaultCrypto.normalizeAnswer($0).isEmpty })
                    Button("Restaurar de um backup") {
                        store.pickerExempt = true
                        showingImporter = true
                    }
                }
                Section {
                    Text("Sem as três respostas não há recuperação. Maiúsculas, acentos e espaços extras não importam.")
                        .font(.footnote).foregroundStyle(.secondary)
                }
            }
            .navigationTitle("BitCofre LABS")
            .fileImporter(isPresented: $showingImporter,
                          allowedContentTypes: [.json]) { result in
                guard case .success(let url) = result else { return }
                let scoped = url.startAccessingSecurityScopedResource()
                defer { if scoped { url.stopAccessingSecurityScopedResource() } }
                if let data = try? Data(contentsOf: url),
                   store.backupQuestions(from: data) != nil {
                    restoreData = data
                }
            }
            .sheet(item: Binding(
                get: { restoreData.map { RestoreItem(data: $0) } },
                set: { restoreData = $0?.data })) { item in
                RestoreView(data: item.data)
            }
            .task {
                while !Task.isCancelled {
                    store.tickWait()
                    try? await Task.sleep(for: .seconds(1))
                }
            }
        }
    }
}
