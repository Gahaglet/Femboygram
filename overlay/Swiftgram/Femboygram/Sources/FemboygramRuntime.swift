import Foundation

/// Installed once after AyuGram's own plugin manager has started. The plugin
/// engine captures the previous `beforeSend` hook and chains it, so neither
/// feature disables the other.
public enum FemboygramRuntime {
    private static var started = false

    public static func start() {
        guard !started else {
            return
        }
        started = true
        FemboygramPluginEngine.shared.reload()
        FemboygramPluginEngine.shared.installHooks()
    }
}
