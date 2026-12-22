import Foundation

/// Modelos do formato compartilhado BitCofre LABS v1.
/// O mesmo documento JSON é usado no Linux, Windows e Android.

struct KdfHeader: Codable, Equatable {
    var nome: String
    var salt_b64: String
    var time_cost: Int
    var memory_cost_kib: Int
    var parallelism: Int
    var hash_len: Int
    var version: Int
}

struct CipherHeader: Codable, Equatable {
    var nome: String
    var nonce_b64: String
}

struct VaultDocument: Codable, Equatable {
    var formato: String
    var versao: Int
    var criado_em: String
    var perguntas: [String]
    var kdf: KdfHeader
    var cifra: CipherHeader
    var ciphertext_b64: String
}

struct BackupEnvelope: Codable, Equatable {
    var formato: String
    var versao: Int
    var criado_em: String
    var cofre: VaultDocument
}

/// Valor JSON genérico, para preservar campos desconhecidos de uma
/// entrada criada por uma versão futura de outra plataforma.
enum JSONValue: Codable, Equatable {
    case string(String)
    case number(Double)
    case bool(Bool)
    case null
    case array([JSONValue])
    case object([String: JSONValue])

    init(from decoder: Decoder) throws {
        let container = try decoder.singleValueContainer()
        if container.decodeNil() { self = .null }
        else if let value = try? container.decode(Bool.self) { self = .bool(value) }
        else if let value = try? container.decode(Double.self) { self = .number(value) }
        else if let value = try? container.decode(String.self) { self = .string(value) }
        else if let value = try? container.decode([JSONValue].self) { self = .array(value) }
        else if let value = try? container.decode([String: JSONValue].self) { self = .object(value) }
        else { throw DecodingError.dataCorruptedError(in: container, debugDescription: "JSON inválido") }
    }

    func encode(to encoder: Encoder) throws {
        var container = encoder.singleValueContainer()
        switch self {
        case .string(let value): try container.encode(value)
        case .number(let value): try container.encode(value)
        case .bool(let value): try container.encode(value)
        case .null: try container.encodeNil()
        case .array(let value): try container.encode(value)
        case .object(let value): try container.encode(value)
        }
    }
}

struct VaultEntry: Codable, Identifiable, Equatable {
    var id: String
    var titulo: String
    var usuario: String
    var senha: String
    var pin: String
    var url: String
    var notas: String
    var criado_em: String
    var atualizado_em: String
    /// Campos desconhecidos vindos de outra versão; preservados ao salvar.
    var extras: [String: JSONValue] = [:]

    private enum CodingKeys: String, CodingKey, CaseIterable {
        case id, titulo, usuario, senha, pin, url, notas, criado_em, atualizado_em
    }

    init(id: String = UUID().uuidString.replacingOccurrences(of: "-", with: "").lowercased(),
         titulo: String = "", usuario: String = "", senha: String = "",
         pin: String = "", url: String = "", notas: String = "",
         criado_em: String = VaultDates.now(), atualizado_em: String = VaultDates.now(),
         extras: [String: JSONValue] = [:]) {
        self.id = id; self.titulo = titulo; self.usuario = usuario
        self.senha = senha; self.pin = pin; self.url = url; self.notas = notas
        self.criado_em = criado_em; self.atualizado_em = atualizado_em
        self.extras = extras
    }

    init(from decoder: Decoder) throws {
        let container = try decoder.container(keyedBy: DynamicKey.self)
        func texto(_ chave: String) -> String {
            (try? container.decode(String.self, forKey: DynamicKey(chave))) ?? ""
        }
        let agora = VaultDates.now()
        id = texto("id").isEmpty ? UUID().uuidString.replacingOccurrences(of: "-", with: "").lowercased() : texto("id")
        titulo = texto("titulo"); usuario = texto("usuario"); senha = texto("senha")
        pin = texto("pin") // cofres antigos sem PIN abrem com pin vazio
        url = texto("url"); notas = texto("notas")
        criado_em = texto("criado_em").isEmpty ? agora : texto("criado_em")
        atualizado_em = texto("atualizado_em").isEmpty ? criado_em : texto("atualizado_em")
        var resto: [String: JSONValue] = [:]
        let conhecidos = Set(CodingKeys.allCases.map(\.rawValue))
        for chave in container.allKeys where !conhecidos.contains(chave.stringValue) {
            if let valor = try? container.decode(JSONValue.self, forKey: chave) {
                resto[chave.stringValue] = valor
            }
        }
        extras = resto
    }

    func encode(to encoder: Encoder) throws {
        var container = encoder.container(keyedBy: DynamicKey.self)
        try container.encode(id, forKey: DynamicKey("id"))
        try container.encode(titulo, forKey: DynamicKey("titulo"))
        try container.encode(usuario, forKey: DynamicKey("usuario"))
        try container.encode(senha, forKey: DynamicKey("senha"))
        try container.encode(pin, forKey: DynamicKey("pin"))
        try container.encode(url, forKey: DynamicKey("url"))
        try container.encode(notas, forKey: DynamicKey("notas"))
        try container.encode(criado_em, forKey: DynamicKey("criado_em"))
        try container.encode(atualizado_em, forKey: DynamicKey("atualizado_em"))
        for (chave, valor) in extras {
            try container.encode(valor, forKey: DynamicKey(chave))
        }
    }

    private struct DynamicKey: CodingKey {
        var stringValue: String
        var intValue: Int? { nil }
        init(_ string: String) { stringValue = string }
        init?(stringValue: String) { self.stringValue = stringValue }
        init?(intValue: Int) { nil }
    }
}

struct VaultPlaintext: Codable, Equatable {
    var entradas: [VaultEntry]
}

enum VaultDates {
    static func now() -> String {
        let formatter = ISO8601DateFormatter()
        formatter.formatOptions = [.withInternetDateTime]
        formatter.timeZone = .current
        return formatter.string(from: Date())
    }
}
