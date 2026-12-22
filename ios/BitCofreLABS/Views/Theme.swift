import SwiftUI

/// Paleta oficial do Seu Bit LABS.
enum BitTheme {
    static let grafite = Color(red: 0x1E / 255, green: 0x24 / 255, blue: 0x30 / 255)
    static let verde = Color(red: 0x2E / 255, green: 0xCC / 255, blue: 0x71 / 255)
    static let ambar = Color(red: 0xF2 / 255, green: 0xB7 / 255, blue: 0x05 / 255)
    static let offWhite = Color(red: 0xF7 / 255, green: 0xF3 / 255, blue: 0xE9 / 255)
    static let channelURL = URL(string: "https://www.youtube.com/@SeuBit-DSV")!
    static let version = "2026-12-21e"
}

/// Convite discreto para o canal; só abre o navegador ao tocar.
struct ChannelInvite: View {
    var font: Font = .footnote
    var body: some View {
        Link(destination: BitTheme.channelURL) {
            Text("☕ Conheça o canal Seu Bit")
                .font(font)
                .lineLimit(1)
                .minimumScaleFactor(0.8)
                .foregroundStyle(BitTheme.ambar)
        }
        .accessibilityHint("Abre o canal Seu Bit no navegador")
    }
}

struct BitHeader: View {
    var subtitle: String
    var showInvite: Bool = true
    var body: some View {
        VStack(spacing: 6) {
            Image(systemName: "key.fill")
                .font(.largeTitle)
                .foregroundStyle(BitTheme.verde)
            Text("BitCofre LABS")
                .font(.title.bold())
                .foregroundStyle(BitTheme.offWhite)
            Text(subtitle)
                .font(.subheadline)
                .foregroundStyle(BitTheme.offWhite.opacity(0.8))
                .multilineTextAlignment(.center)
            if showInvite {
                ChannelInvite()
            }
        }
        .frame(maxWidth: .infinity)
        .padding(.vertical, 12)
    }
}

extension View {
    func bitBackground() -> some View {
        background(BitTheme.grafite.ignoresSafeArea())
    }
}
