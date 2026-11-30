import Foundation
import SGSimpleSettings

public enum FemboyGiftRarity: String, CaseIterable {
    case common
    case rare
    case epic
    case legendary

    public var title: String {
        switch self {
        case .common: return "обычный"
        case .rare: return "редкий"
        case .epic: return "эпический"
        case .legendary: return "легендарный"
        }
    }
}

public struct FemboyGift: Equatable {
    public let id: String
    public let title: String
    public let emoji: String
    public let rarity: FemboyGiftRarity
    public let stars: Int

    public init(id: String, title: String, emoji: String, rarity: FemboyGiftRarity, stars: Int) {
        self.id = id
        self.title = title
        self.emoji = emoji
        self.rarity = rarity
        self.stars = stars
    }
}

/// Local-only wallet and gift showcase. Nothing in this file talks to Telegram:
/// the balances are the same UserDefaults values the AyuGram UI already reads,
/// and the gift catalogue is a visual preview. Re-signing or a server-side
/// balance is never involved.
public enum VisualSpoofManager {
    public static let didChange = Notification.Name("FemboygramVisualSpoofDidChange")

    private static let lastGiftKey = "femboygram.gifts.last"
    private static let defaults = UserDefaults.standard

    public static var stars: Int64? {
        get { return AyuGramLarpBalance.stars }
        set {
            AyuGramLarpBalance.stars = newValue
            notifyChange()
        }
    }

    public static var tonNano: Int64? {
        get { return AyuGramLarpBalance.tonNano }
        set {
            AyuGramLarpBalance.tonNano = newValue
            notifyChange()
        }
    }

    public static var formattedStars: String {
        guard let stars else {
            return "выключено"
        }
        let formatter = NumberFormatter()
        formatter.groupingSeparator = " "
        formatter.numberStyle = .decimal
        return formatter.string(from: NSNumber(value: stars)) ?? "\(stars)"
    }

    public static var formattedTon: String {
        guard let tonNano else {
            return "выключено"
        }
        return AyuGramLarpBalance.formatTon(tonNano) + " TON"
    }

    @discardableResult
    public static func setStars(from text: String) -> Bool {
        if text.trimmingCharacters(in: .whitespacesAndNewlines).isEmpty {
            self.stars = nil
            return true
        }
        guard let value = AyuGramLarpBalance.parseStars(text) else {
            return false
        }
        self.stars = value
        return true
    }

    @discardableResult
    public static func setTon(from text: String) -> Bool {
        if text.trimmingCharacters(in: .whitespacesAndNewlines).isEmpty {
            self.tonNano = nil
            return true
        }
        guard let value = AyuGramLarpBalance.parseTon(text) else {
            return false
        }
        self.tonNano = value
        return true
    }

    public static func reset() {
        AyuGramLarpBalance.stars = nil
        AyuGramLarpBalance.tonNano = nil
        defaults.removeObject(forKey: lastGiftKey)
        notifyChange()
    }

    // MARK: - Gift atelier

    public static let gifts: [FemboyGift] = [
        FemboyGift(id: "pink-heart", title: "Розовое сердце", emoji: "💗", rarity: .common, stars: 15),
        FemboyGift(id: "neon-rose", title: "Неоновая роза", emoji: "🌹", rarity: .common, stars: 25),
        FemboyGift(id: "sticker-cat", title: "Кот-стикер", emoji: "🐱", rarity: .common, stars: 30),
        FemboyGift(id: "cyber-bow", title: "Кибер-бантик", emoji: "🎀", rarity: .rare, stars: 99),
        FemboyGift(id: "glitch-heart", title: "Глитч-сердце", emoji: "💖", rarity: .rare, stars: 149),
        FemboyGift(id: "moon-bunny", title: "Лунный зайка", emoji: "🌙", rarity: .rare, stars: 199),
        FemboyGift(id: "neon-crown", title: "Неоновая корона", emoji: "👑", rarity: .epic, stars: 499),
        FemboyGift(id: "hologram-fox", title: "Голографический лис", emoji: "🦊", rarity: .epic, stars: 649),
        FemboyGift(id: "star-dress", title: "Звёздное платье", emoji: "✨", rarity: .epic, stars: 899),
        FemboyGift(id: "plush-pepe", title: "Плюшевый Pepe", emoji: "🐸", rarity: .legendary, stars: 1499),
        FemboyGift(id: "diamond-wings", title: "Алмазные крылья", emoji: "💎", rarity: .legendary, stars: 2499),
        FemboyGift(id: "femboygram-crown", title: "Корона Femboygram", emoji: "🩷", rarity: .legendary, stars: 4999)
    ]

    public static var lastGift: FemboyGift? {
        guard let id = defaults.string(forKey: lastGiftKey) else {
            return nil
        }
        return gifts.first(where: { $0.id == id })
    }

    public static func markGiftSent(_ gift: FemboyGift) {
        defaults.set(gift.id, forKey: lastGiftKey)
        notifyChange()
    }

    private static func notifyChange() {
        DispatchQueue.main.async {
            NotificationCenter.default.post(name: didChange, object: nil)
        }
    }
}
