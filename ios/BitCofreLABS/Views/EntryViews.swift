import SwiftUI
import UniformTypeIdentifiers

/// Documento do backup único para o seletor de arquivos do iOS
/// (Arquivos, iCloud Drive, Google Drive e outros provedores).
struct BackupDocument: FileDocument {
    static var readableContentTypes: [UTType] { [.json] }
    var data: Data
    init(data: Data) { self.data = data }
    init(configuration: ReadConfiguration) throws {
        data = configuration.file.regularFileContents ?? Data()
    }
    func fileWrapper(configuration: WriteConfiguration) throws -> FileWrapper {
        FileWrapper(regularFileWithContents: data)
    }
}

struct EntryListView: View {
    @EnvironmentObject private var store: VaultStore
    @State private var search = ""
    @State private var editing: VaultEntry?
    @State private var creating = false
    @State private var showingExporter = false
    @State private var backupDocument: BackupDocument?
    @State private var shareURL: URL?
    @State private var showingImporter = false
    @State private var restoreData: Data?
    @State private var showingChangeQuestions = false
    @State private var showingAbout = false

    var body: some View {
        NavigationStack {
            List {
                ForEach(store.search(search)) { entry in
                    NavigationLink {
                        EntryDetailView(entryID: entry.id)
                    } label: {
                        VStack(alignment: .leading) {
                            Text(entry.titulo)
                            if !entry.usuario.isEmpty {
                                Text(entry.usuario)
                                    .font(.caption).foregroundStyle(.secondary)
                            }
                        }
                    }
                }
                .onDelete { offsets in
                    for entry in offsets.map({ store.search(search)[$0] }) {
                        store.deleteEntry(id: entry.id)
                    }
                }
                Section {
                    ChannelInvite()
                        .frame(maxWidth: .infinity)
                        .listRowBackground(Color.clear)
                }
            }
            .overlay {
                if store.entries.isEmpty {
                    ContentUnavailableView(
                        "Cofre vazio",
                        systemImage: "key",
                        description: Text("Toque em + para guardar a primeira senha ou PIN. Comece com dados de teste."))
                }
            }
            .searchable(text: $search, prompt: "Buscar título, usuário ou endereço")
            .navigationTitle("BitCofre LABS")
            .toolbar {
                ToolbarItem(placement: .primaryAction) {
                    Button { creating = true } label: { Image(systemName: "plus") }
                        .accessibilityLabel("Nova entrada")
                }
                ToolbarItem(placement: .topBarLeading) {
                    Menu {
                        Button {
                            if let data = store.makeBackupData() {
                                backupDocument = BackupDocument(data: data)
                                store.pickerExempt = true
                                showingExporter = true
                            }
                        } label: { Label("Exportar backup único", systemImage: "square.and.arrow.up") }
                        Button {
                            if let data = store.makeBackupData() {
                                let url = FileManager.default.temporaryDirectory
                                    .appendingPathComponent(VaultCrypto.backupFilename)
                                try? data.write(to: url, options: [.atomic, .completeFileProtection])
                                shareURL = url
                                store.pickerExempt = true
                            }
                        } label: { Label("Compartilhar backup cifrado", systemImage: "paperplane") }
                        Button {
                            store.pickerExempt = true
                            showingImporter = true
                        } label: { Label("Restaurar backup", systemImage: "square.and.arrow.down") }
                        Divider()
                        Button { showingChangeQuestions = true } label: {
                            Label("Trocar perguntas e respostas", systemImage: "questionmark.circle")
                        }
                        Divider()
                        Button(role: .destructive) { store.lock() } label: {
                            Label("Bloquear agora", systemImage: "lock")
                        }
                    } label: {
                        Image(systemName: "ellipsis.circle")
                    }
                    .accessibilityLabel("Menu do cofre")
                }
                ToolbarItemGroup(placement: .bottomBar) {
                    Spacer()
                    Button { showingAbout = true } label: {
                        Label("Sobre", systemImage: "info.circle")
                            .lineLimit(1)
                    }
                    .buttonStyle(.bordered)
                    .fixedSize(horizontal: true, vertical: false)
                    .accessibilityLabel("Sobre o BitCofre LABS")
                    Spacer()
                }
            }
            .sheet(isPresented: $creating) {
                EntryEditView(entry: VaultEntry(), isNew: true)
            }
            .sheet(isPresented: $showingChangeQuestions) {
                ChangeQuestionsView()
            }
            .sheet(isPresented: $showingAbout) {
                AboutView()
            }
            .sheet(item: Binding(
                get: { shareURL.map { ShareItem(url: $0) } },
                set: { shareURL = $0?.url })) { item in
                ShareSheet(url: item.url)
            }
            .sheet(item: Binding(
                get: { restoreData.map { RestoreItem(data: $0) } },
                set: { restoreData = $0?.data })) { item in
                RestoreView(data: item.data)
            }
            .fileExporter(isPresented: $showingExporter,
                          document: backupDocument,
                          contentType: .json,
                          defaultFilename: VaultCrypto.backupFilename) { _ in
                store.touch()
            }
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
            .task {
                while !Task.isCancelled {
                    store.checkInactivity()
                    try? await Task.sleep(for: .seconds(15))
                }
            }
            .simultaneousGesture(TapGesture().onEnded { store.touch() })
        }
    }
}

struct ShareItem: Identifiable {
    let id = UUID()
    let url: URL
}

struct ShareSheet: UIViewControllerRepresentable {
    let url: URL
    func makeUIViewController(context: Context) -> UIActivityViewController {
        UIActivityViewController(activityItems: [url], applicationActivities: nil)
    }
    func updateUIViewController(_ controller: UIActivityViewController, context: Context) {}
}

struct SecretRow: View {
    @EnvironmentObject private var store: VaultStore
    let label: String
    let value: String
    @State private var showing = false
    @State private var hideTask: Task<Void, Never>?

    var body: some View {
        HStack {
            VStack(alignment: .leading) {
                Text(label).font(.caption).foregroundStyle(.secondary)
                Text(value.isEmpty ? "—" : (showing ? value : "••••••••"))
                    .font(.body.monospaced())
                    .textSelection(.disabled)
            }
            Spacer()
            if !value.isEmpty {
                Button {
                    showing.toggle()
                    hideTask?.cancel()
                    if showing {
                        hideTask = Task {
                            try? await Task.sleep(for: .seconds(10))
                            if !Task.isCancelled { showing = false }
                        }
                    }
                } label: { Image(systemName: showing ? "eye.slash" : "eye") }
                .accessibilityLabel(showing ? "Esconder \(label)" : "Mostrar \(label) por 10 segundos")
                Button { store.copySecret(value) } label: {
                    Image(systemName: "doc.on.doc")
                }
                .accessibilityLabel("Copiar \(label) (limpa em 20 segundos)")
            }
        }
    }
}

struct EntryDetailView: View {
    @EnvironmentObject private var store: VaultStore
    @Environment(\.dismiss) private var dismiss
    let entryID: String
    @State private var editing = false
    @State private var confirmingDelete = false

    private var entry: VaultEntry? {
        store.entries.first { $0.id == entryID }
    }

    var body: some View {
        Group {
            if let entry {
                Form {
                    Section("Conta") {
                        LabeledContent("Título", value: entry.titulo)
                        if !entry.usuario.isEmpty {
                            HStack {
                                LabeledContent("Usuário", value: entry.usuario)
                                Button { store.copySecret(entry.usuario) } label: {
                                    Image(systemName: "doc.on.doc")
                                }
                                .accessibilityLabel("Copiar usuário")
                            }
                        }
                        if !entry.url.isEmpty {
                            LabeledContent("Endereço", value: entry.url)
                        }
                    }
                    Section("Segredos") {
                        SecretRow(label: "Senha", value: entry.senha)
                        SecretRow(label: "PIN", value: entry.pin)
                    }
                    if !entry.notas.isEmpty {
                        Section("Notas") { Text(entry.notas) }
                    }
                    Section {
                        Button("Editar", systemImage: "pencil") { editing = true }
                        Button("Excluir entrada", systemImage: "trash", role: .destructive) {
                            confirmingDelete = true
                        }
                    }
                }
                .navigationTitle(entry.titulo)
                .sheet(isPresented: $editing) {
                    EntryEditView(entry: entry, isNew: false)
                }
                .confirmationDialog("Excluir esta entrada?",
                                    isPresented: $confirmingDelete,
                                    titleVisibility: .visible) {
                    Button("Excluir", role: .destructive) {
                        store.deleteEntry(id: entry.id)
                        dismiss()
                    }
                    Button("Cancelar", role: .cancel) {}
                } message: {
                    Text("A exclusão vale no cofre e no próximo backup exportado.")
                }
            } else {
                ContentUnavailableView("Entrada não encontrada", systemImage: "key.slash")
            }
        }
    }
}

struct EntryEditView: View {
    @EnvironmentObject private var store: VaultStore
    @Environment(\.dismiss) private var dismiss
    @State var entry: VaultEntry
    let isNew: Bool

    var body: some View {
        NavigationStack {
            Form {
                Section("Conta") {
                    TextField("Título", text: $entry.titulo)
                    TextField("Usuário", text: $entry.usuario)
                        .textInputAutocapitalization(.never)
                        .autocorrectionDisabled()
                    TextField("Endereço (URL)", text: $entry.url)
                        .textInputAutocapitalization(.never)
                        .autocorrectionDisabled()
                        .keyboardType(.URL)
                }
                Section("Segredos") {
                    SecretField(label: "Senha", text: $entry.senha)
                    Button("Gerar senha forte") {
                        entry.senha = PasswordGenerator.generate()
                    }
                    SecretField(label: "PIN", text: $entry.pin)
                        .keyboardType(.numberPad)
                }
                Section("Notas") {
                    TextField("Notas", text: $entry.notas, axis: .vertical)
                        .lineLimit(3...8)
                }
            }
            .navigationTitle(isNew ? "Nova entrada" : "Editar entrada")
            .toolbar {
                ToolbarItem(placement: .cancellationAction) {
                    Button("Cancelar") { dismiss() }
                }
                ToolbarItem(placement: .confirmationAction) {
                    Button("Salvar") {
                        store.saveEntry(entry)
                        dismiss()
                    }
                    .disabled(entry.titulo.trimmingCharacters(in: .whitespaces).isEmpty)
                }
            }
        }
    }
}

enum PasswordGenerator {
    static func generate(length: Int = 20) -> String {
        let alphabet = Array("abcdefghjkmnpqrstuvwxyzABCDEFGHJKMNPQRSTUVWXYZ23456789!@#$%&*+-=?")
        var generator = SystemRandomNumberGenerator()
        return String((0..<length).map { _ in alphabet.randomElement(using: &generator)! })
    }
}

struct ChangeQuestionsView: View {
    @EnvironmentObject private var store: VaultStore
    @Environment(\.dismiss) private var dismiss
    @State private var questions = ["", "", ""]
    @State private var answers = ["", "", ""]
    @State private var repeated = ["", "", ""]

    private var valid: Bool {
        questions.allSatisfy { !$0.trimmingCharacters(in: .whitespaces).isEmpty }
            && zip(answers, repeated).allSatisfy {
                !VaultCrypto.normalizeAnswer($0).isEmpty
                    && VaultCrypto.normalizeAnswer($0) == VaultCrypto.normalizeAnswer($1)
            }
    }

    var body: some View {
        NavigationStack {
            Form {
                Section {
                    Text("Backup antigo continua abrindo com as respostas antigas. Exporte um backup novo depois da troca.")
                        .font(.footnote).foregroundStyle(.secondary)
                }
                Section("Novas perguntas") {
                    ForEach(0..<3, id: \.self) { index in
                        TextField("Pergunta \(index + 1)", text: $questions[index])
                    }
                }
                Section("Novas respostas") {
                    ForEach(0..<3, id: \.self) { index in
                        SecretField(label: "Resposta \(index + 1)", text: $answers[index])
                        SecretField(label: "Repita a resposta \(index + 1)", text: $repeated[index])
                    }
                }
            }
            .navigationTitle("Trocar perguntas")
            .toolbar {
                ToolbarItem(placement: .cancellationAction) {
                    Button("Cancelar") { dismiss() }
                }
                ToolbarItem(placement: .confirmationAction) {
                    Button("Trocar") {
                        Task {
                            await store.changeQuestions(questions: questions, answers: answers)
                            dismiss()
                        }
                    }
                    .disabled(!valid || store.busy)
                }
            }
        }
    }
}

struct AboutView: View {
    @Environment(\.dismiss) private var dismiss
    var body: some View {
        NavigationStack {
            ScrollView {
                VStack(alignment: .leading, spacing: 16) {
                    Text("BitCofre LABS")
                        .font(.title.bold())
                        .fixedSize(horizontal: false, vertical: true)
                    Text("Versão 2026-12-21e")
                        .fixedSize(horizontal: false, vertical: true)
                    Text("Cofre local de senhas e PINs do Seu Bit LABS.\nSuas senhas ficam cifradas no seu aparelho e o backup também sai cifrado. Para restaurar, só as três respostas abrem.")
                        .fixedSize(horizontal: false, vertical: true)
                    VStack(alignment: .leading, spacing: 4) {
                        Text("Créditos")
                            .font(.headline)
                            .fixedSize(horizontal: false, vertical: true)
                        Text("Produção: Seu Bit LABS")
                            .fixedSize(horizontal: false, vertical: true)
                        Text("Idealização e execução: Décio Soares")
                            .fixedSize(horizontal: false, vertical: true)
                        Text("Ferramentas usadas: Inkscape; Gimp; Python e; IA.")
                            .fixedSize(horizontal: false, vertical: true)
                    }
                    // Convite: só abre o navegador ao tocar; sem rede
                    // automática nem telemetria.
                    Link(destination: BitTheme.channelURL) {
                        VStack(alignment: .leading, spacing: 2) {
                            Text("☕ Conheça o canal Seu Bit")
                                .fixedSize(horizontal: false, vertical: true)
                            Text("youtube.com/@SeuBit-DSV")
                                .fixedSize(horizontal: false, vertical: true)
                        }
                        .frame(maxWidth: .infinity, alignment: .leading)
                    }
                    .accessibilityHint("Abre o canal Seu Bit no navegador")
                    Text("Sem prazo, sem pressão, só café e confusão.")
                        .fixedSize(horizontal: false, vertical: true)
                    Text("Aviso: em razão de se tratar de uma criação particular, este programa ainda não passou por auditoria externa independente. Teste primeiro com dados fictícios e migre suas senhas reais aos poucos, mantendo o backup cifrado em lugar seguro.")
                        .fixedSize(horizontal: false, vertical: true)
                }
                .frame(maxWidth: .infinity, alignment: .leading)
                .padding()
            }
            .navigationTitle("Sobre")
            .toolbar {
                ToolbarItem(placement: .confirmationAction) {
                    Button("Fechar") { dismiss() }
                }
            }
        }
    }
}
