import Foundation
import JavaScriptCore
import SGSimpleSettings

public struct FemboygramPlugin: Codable, Equatable {
    public var id: String
    public var name: String
    public var version: String
    public var author: String
    public var enabled: Bool
    public var installedAt: Double
    public var fileName: String

    public init(id: String, name: String, version: String, author: String, enabled: Bool, installedAt: Double, fileName: String) {
        self.id = id
        self.name = name
        self.version = version
        self.author = author
        self.enabled = enabled
        self.installedAt = installedAt
        self.fileName = fileName
    }
}

public enum FemboygramPluginError: LocalizedError {
    case empty
    case tooLarge
    case syntax(String)
    case storage(String)

    public var errorDescription: String? {
        switch self {
        case .empty:
            return "Файл плагина пустой."
        case .tooLarge:
            return "Плагин больше 512 КБ."
        case .syntax(let message):
            return "Ошибка JavaScript: \(message)"
        case .storage(let message):
            return "Не удалось сохранить плагин: \(message)"
        }
    }
}

/// A deliberately small JavaScriptCore bridge for Femboygram plugins.
///
/// A plugin is a single `.js` file with optional metadata comments and two
/// optional functions:
///
///     // @name Neon replies
///     // @version 1.0
///     // @author you
///     function onOutgoingMessage(text, peerId) { return text + " ✨"; }
///     function onIncomingMessage(text, peerId, authorId) { console.log(text); }
///
/// Outgoing hooks are chained into the base client's synchronous
/// `AyuGramPluginHooks.beforeSend`, so existing AyuGram plugins keep working.
public final class FemboygramPluginEngine {
    public static let shared = FemboygramPluginEngine()
    public static let didChange = Notification.Name("FemboygramPluginsDidChange")

    private static let maxSourceSize = 512 * 1024
    private static let metadataPrefix = "// @"

    private let queue = DispatchQueue(label: "com.femboygram.plugins")
    private var storedPlugins: [FemboygramPlugin] = []
    private var contexts: [String: JSContext] = [:]
    private var sources: [String: String] = [:]
    private var hooksInstalled = false

    private init() {
        self.storedPlugins = Self.loadIndex()
    }

    public var plugins: [FemboygramPlugin] {
        return self.queue.sync {
            self.storedPlugins
        }
    }

    public static var baseDirectory: URL {
        let base = FileManager.default.urls(for: .applicationSupportDirectory, in: .userDomainMask).first
            ?? FileManager.default.temporaryDirectory
        return base.appendingPathComponent("Femboygram/plugins", isDirectory: true)
    }

    private static var indexURL: URL {
        return baseDirectory.appendingPathComponent("plugins.json")
    }

    // MARK: - Install / remove

    public func install(source: String, name: String) throws {
        let trimmed = source.trimmingCharacters(in: .whitespacesAndNewlines)
        guard !trimmed.isEmpty else {
            throw FemboygramPluginError.empty
        }
        guard trimmed.utf8.count <= Self.maxSourceSize else {
            throw FemboygramPluginError.tooLarge
        }

        let metadata = Self.metadata(from: trimmed, fallbackName: name)
        let plugin = FemboygramPlugin(
            id: UUID().uuidString,
            name: metadata.name,
            version: metadata.version,
            author: metadata.author,
            enabled: true,
            installedAt: Date().timeIntervalSince1970,
            fileName: metadata.name.replacingOccurrences(of: "/", with: "-") + ".js"
        )

        try self.queue.sync {
            do {
                try FileManager.default.createDirectory(at: Self.baseDirectory, withIntermediateDirectories: true)
                let url = Self.baseDirectory.appendingPathComponent(plugin.id + ".js")
                try trimmed.write(to: url, atomically: true, encoding: .utf8)
                let context = try Self.makeContext(source: trimmed)
                self.storedPlugins.append(plugin)
                self.sources[plugin.id] = trimmed
                self.contexts[plugin.id] = context
                try self.saveIndex()
            } catch let error as FemboygramPluginError {
                throw error
            } catch {
                throw FemboygramPluginError.storage(error.localizedDescription)
            }
        }
        self.notifyChange()
    }

    public func remove(id: String) {
        self.queue.sync {
            self.storedPlugins.removeAll(where: { $0.id == id })
            self.contexts.removeValue(forKey: id)
            self.sources.removeValue(forKey: id)
            let url = Self.baseDirectory.appendingPathComponent(id + ".js")
            try? FileManager.default.removeItem(at: url)
            try? self.saveIndex()
        }
        self.notifyChange()
    }

    public func setEnabled(_ enabled: Bool, id: String) {
        self.queue.sync {
            guard let index = self.storedPlugins.firstIndex(where: { $0.id == id }) else {
                return
            }
            self.storedPlugins[index].enabled = enabled
            try? self.saveIndex()
        }
        self.notifyChange()
    }

    public func reload() {
        self.queue.sync {
            self.storedPlugins = Self.loadIndex()
            self.contexts.removeAll()
            self.sources.removeAll()
        }
        self.notifyChange()
    }

    // MARK: - Hooks

    public func installHooks() {
        self.queue.sync {
            guard !self.hooksInstalled else {
                return
            }
            self.hooksInstalled = true

            let previousBeforeSend = AyuGramPluginHooks.beforeSend
            AyuGramPluginHooks.beforeSend = { peerId, text in
                var current = text
                if let previousBeforeSend {
                    switch previousBeforeSend(peerId, current) {
                    case .keep:
                        break
                    case .replace(let value):
                        current = value
                    case .cancel:
                        return .cancel
                    }
                }
                let transformed = FemboygramPluginEngine.shared.handleOutgoing(peerId: peerId, text: current)
                if transformed == current {
                    return .keep
                }
                return .replace(transformed)
            }
        }
    }

    public func handleOutgoing(peerId: Int64, text: String) -> String {
        return self.queue.sync {
            var current = text
            for plugin in self.storedPlugins where plugin.enabled {
                guard let context = self.context(for: plugin) else {
                    continue
                }
                guard let function = context.objectForKeyedSubscript("onOutgoingMessage"),
                      !function.isUndefined,
                      !function.isNull else {
                    continue
                }
                let result = function.call(withArguments: [current, String(peerId)])
                if context.exception != nil {
                    context.exception = nil
                    continue
                }
                if let result, result.isString, let value = result.toString() {
                    current = value
                }
            }
            return current
        }
    }

    public func handleIncoming(peerId: Int64, text: String, authorId: Int64?) {
        self.queue.sync {
            for plugin in self.storedPlugins where plugin.enabled {
                guard let context = self.context(for: plugin) else {
                    continue
                }
                guard let function = context.objectForKeyedSubscript("onIncomingMessage"),
                      !function.isUndefined,
                      !function.isNull else {
                    continue
                }
                let author = authorId.map { String($0) } ?? ""
                _ = function.call(withArguments: [text, String(peerId), author])
                if context.exception != nil {
                    context.exception = nil
                }
            }
        }
    }

    // MARK: - Private

    private func context(for plugin: FemboygramPlugin) -> JSContext? {
        if let cached = self.contexts[plugin.id] {
            return cached
        }
        guard let source = self.sources[plugin.id] ?? (try? String(contentsOf: Self.baseDirectory.appendingPathComponent(plugin.id + ".js"), encoding: .utf8)) else {
            return nil
        }
        guard let context = try? Self.makeContext(source: source) else {
            return nil
        }
        self.sources[plugin.id] = source
        self.contexts[plugin.id] = context
        return context
    }

    private static func makeContext(source: String) throws -> JSContext {
        guard let context = JSContext() else {
            throw FemboygramPluginError.syntax("JavaScriptCore недоступен")
        }
        var failure: String?
        context.exceptionHandler = { _, exception in
            failure = exception?.toString() ?? "неизвестная ошибка"
        }
        _ = context.evaluateScript(source)
        if let failure {
            throw FemboygramPluginError.syntax(failure)
        }
        if let exception = context.exception {
            throw FemboygramPluginError.syntax(exception.toString() ?? "неизвестная ошибка")
        }
        return context
    }

    private static func metadata(from source: String, fallbackName: String) -> (name: String, version: String, author: String) {
        var name = fallbackName.trimmingCharacters(in: .whitespacesAndNewlines)
        var version = "1.0"
        var author = "unknown"

        for line in source.split(separator: "\n", omittingEmptySubsequences: false).prefix(40) {
            let trimmed = String(line).trimmingCharacters(in: .whitespaces)
            guard trimmed.hasPrefix(Self.metadataPrefix) else {
                continue
            }
            let body = String(trimmed.dropFirst(Self.metadataPrefix.count))
            guard let separator = body.firstIndex(where: { $0 == " " || $0 == ":" }) else {
                continue
            }
            let key = String(body[..<separator]).lowercased()
            let value = String(body[body.index(after: separator)...]).trimmingCharacters(in: .whitespaces)
            switch key {
            case "name":
                if !value.isEmpty { name = value }
            case "version":
                if !value.isEmpty { version = value }
            case "author":
                if !value.isEmpty { author = value }
            default:
                break
            }
        }

        if name.isEmpty {
            name = "Femboygram plugin"
        }
        return (String(name.prefix(60)), String(version.prefix(20)), String(author.prefix(60)))
    }

    private static func loadIndex() -> [FemboygramPlugin] {
        guard let data = try? Data(contentsOf: Self.indexURL),
              let list = try? JSONDecoder().decode([FemboygramPlugin].self, from: data) else {
            return []
        }
        return list
    }

    private func saveIndex() throws {
        try FileManager.default.createDirectory(at: Self.baseDirectory, withIntermediateDirectories: true)
        let data = try JSONEncoder().encode(self.storedPlugins)
        try data.write(to: Self.indexURL, options: .atomic)
    }

    private func notifyChange() {
        DispatchQueue.main.async {
            NotificationCenter.default.post(name: Self.didChange, object: nil)
        }
    }
}
