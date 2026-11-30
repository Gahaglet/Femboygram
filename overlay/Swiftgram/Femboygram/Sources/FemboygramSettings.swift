import Foundation

/// The model presets that the Femboygram AI screen exposes first. DeepSeek's
/// legacy identifiers stay available because existing keys may only have access
/// to those models.
public enum FemboygramAIProvider: String, CaseIterable {
    case deepSeek = "deepseek"
    case custom = "custom"

    public var title: String {
        switch self {
        case .deepSeek:
            return "DeepSeek"
        case .custom:
            return "Свой OpenAI-совместимый сервер"
        }
    }

    public var defaultEndpoint: String {
        switch self {
        case .deepSeek:
            return "https://api.deepseek.com/chat/completions"
        case .custom:
            return ""
        }
    }
}

/// The two visual identities shipped with the fork. `pinkNeon` is the branded
/// Femboygram look; `classic` follows the system colours.
public enum FemboygramTheme: String, CaseIterable {
    case classic
    case pinkNeon

    public var title: String {
        switch self {
        case .classic:
            return "Классическая"
        case .pinkNeon:
            return "Femboygram Pink/Neon"
        }
    }
}

/// All Femboygram-specific preferences live here. The base client keeps its own
/// `AyuGramSettings`; this type only owns the overlay so a future upstream sync
/// cannot silently overwrite the fork's choices.
public enum FemboygramSettings {
    public static let didChange = Notification.Name("FemboygramSettingsDidChange")

    private static let defaults = UserDefaults.standard

    private static let enabledKey = "femboygram.ai.enabled"
    private static let providerKey = "femboygram.ai.provider"
    private static let endpointKey = "femboygram.ai.endpoint"
    private static let apiKeyKey = "femboygram.ai.apiKey"
    private static let modelKey = "femboygram.ai.model"
    private static let promptKey = "femboygram.ai.systemPrompt"
    private static let chatsKey = "femboygram.ai.chats"
    private static let themeKey = "femboygram.theme"

    public static let deepSeekModels = [
        "deepseek-flash",
        "deepseek-v4-pro",
        "deepseek-chat",
        "deepseek-reasoner"
    ]

    public static let defaultSystemPrompt = """
    Ты — Femboygram AI, встроенный помощник в Telegram-клиенте Femboygram. \
    Перепиши сообщение пользователя так, чтобы оно звучало естественно, дружелюбно и уместно \
    в текущем чате. Сохрани смысл, факты, ссылки и язык оригинала. Не добавляй пояснений, \
    кавычек, заголовков и markdown. Верни только готовый текст сообщения.
    """

    // MARK: - Global AI switches

    public static var isAIEnabled: Bool {
        get {
            if defaults.object(forKey: enabledKey) == nil {
                return false
            }
            return defaults.bool(forKey: enabledKey)
        }
        set {
            defaults.set(newValue, forKey: enabledKey)
            notifyChange()
        }
    }

    public static var provider: FemboygramAIProvider {
        get {
            guard let raw = defaults.string(forKey: providerKey),
                  let value = FemboygramAIProvider(rawValue: raw) else {
                return .deepSeek
            }
            return value
        }
        set {
            defaults.set(newValue.rawValue, forKey: providerKey)
            notifyChange()
        }
    }

    public static var endpoint: String {
        get {
            let stored = defaults.string(forKey: endpointKey) ?? ""
            return stored.isEmpty ? provider.defaultEndpoint : stored
        }
        set {
            let trimmed = newValue.trimmingCharacters(in: .whitespacesAndNewlines)
            if trimmed.isEmpty {
                defaults.removeObject(forKey: endpointKey)
            } else {
                defaults.set(trimmed, forKey: endpointKey)
            }
            notifyChange()
        }
    }

    public static var apiKey: String {
        get {
            return defaults.string(forKey: apiKeyKey) ?? ""
        }
        set {
            let trimmed = newValue.trimmingCharacters(in: .whitespacesAndNewlines)
            if trimmed.isEmpty {
                defaults.removeObject(forKey: apiKeyKey)
            } else {
                defaults.set(trimmed, forKey: apiKeyKey)
            }
            notifyChange()
        }
    }

    public static var model: String {
        get {
            let stored = defaults.string(forKey: modelKey) ?? ""
            if !stored.isEmpty {
                return stored
            }
            return provider == .deepSeek ? "deepseek-v4-pro" : ""
        }
        set {
            let trimmed = newValue.trimmingCharacters(in: .whitespacesAndNewlines)
            if trimmed.isEmpty {
                defaults.removeObject(forKey: modelKey)
            } else {
                defaults.set(trimmed, forKey: modelKey)
            }
            notifyChange()
        }
    }

    public static var systemPrompt: String {
        get {
            let stored = defaults.string(forKey: promptKey) ?? ""
            return stored.isEmpty ? defaultSystemPrompt : stored
        }
        set {
            let trimmed = newValue.trimmingCharacters(in: .whitespacesAndNewlines)
            if trimmed.isEmpty {
                defaults.removeObject(forKey: promptKey)
            } else {
                defaults.set(trimmed, forKey: promptKey)
            }
            notifyChange()
        }
    }

    public static var isConfigured: Bool {
        return isAIEnabled && !apiKey.isEmpty && !endpoint.isEmpty && !model.isEmpty
    }

    // MARK: - Appearance

    public static var theme: FemboygramTheme {
        get {
            guard let raw = defaults.string(forKey: themeKey),
                  let value = FemboygramTheme(rawValue: raw) else {
                return .classic
            }
            return value
        }
        set {
            defaults.set(newValue.rawValue, forKey: themeKey)
            notifyChange()
        }
    }

    public static var isPinkNeon: Bool {
        return self.theme == .pinkNeon
    }

    public static func resetAI() {
        for key in [enabledKey, providerKey, endpointKey, apiKeyKey, modelKey, promptKey, chatsKey] {
            defaults.removeObject(forKey: key)
        }
        notifyChange()
    }

    // MARK: - Per-chat AI role

    public static func isAIEnabled(for peerId: Int64) -> Bool {
        return chatMap()[String(peerId)] ?? false
    }

    @discardableResult
    public static func toggleAI(for peerId: Int64) -> Bool {
        let key = String(peerId)
        var map = chatMap()
        let next = !(map[key] ?? false)
        if next {
            map[key] = true
        } else {
            map.removeValue(forKey: key)
        }
        defaults.set(map, forKey: chatsKey)
        notifyChange()
        return next
    }

    public static func setAI(_ enabled: Bool, for peerId: Int64) {
        let key = String(peerId)
        var map = chatMap()
        if enabled {
            map[key] = true
        } else {
            map.removeValue(forKey: key)
        }
        defaults.set(map, forKey: chatsKey)
        notifyChange()
    }

    public static var activeAIChatCount: Int {
        return chatMap().values.filter { $0 }.count
    }

    public static func clearAIChats() {
        defaults.removeObject(forKey: chatsKey)
        notifyChange()
    }

    private static func chatMap() -> [String: Bool] {
        guard let raw = defaults.dictionary(forKey: chatsKey) else {
            return [:]
        }
        var result: [String: Bool] = [:]
        for (key, value) in raw {
            if let boolValue = value as? Bool {
                result[key] = boolValue
            }
        }
        return result
    }

    private static func notifyChange() {
        DispatchQueue.main.async {
            NotificationCenter.default.post(name: didChange, object: nil)
        }
    }
}
