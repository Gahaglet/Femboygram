import Foundation
import UIKit
import AsyncDisplayKit
import Display
import ChatTextInputActionButtonsNode
import Femboygram

/// Composer glue for Femboygram AI and the `/tldr` quick action.
///
/// The file lives in the `ChatTextInputPanelNode` module on purpose: it needs
/// the panel's public surface (`text`, `sendMessage`, `sendActionButtons`) but
/// the panel must not depend on the UI module that owns the settings screen.
/// `Femboygram` itself stays a small, UIKit-only library.
public enum FemboygramComposer {
    private static let spinnerTag = 0x0F3B1
    private static var busyPanels = Set<ObjectIdentifier>()

    /// Long-press on the send button toggles the AI role for the current chat.
    /// Returning `true` always keeps the base send-options menu from opening on
    /// top of the confirmation toast.
    @discardableResult
    public static func handleSendButtonLongPress(panel: ChatTextInputPanelNode) -> Bool {
        guard let peerId = panel.femboygramPeerId else {
            FemboygramChatBridge.showToast("Не удалось определить текущий чат")
            return true
        }

        let enabled = FemboygramSettings.toggleAI(for: peerId)
        if enabled && !FemboygramSettings.isAIEnabled {
            FemboygramSettings.isAIEnabled = true
        }

        if enabled {
            if FemboygramSettings.isConfigured {
                FemboygramChatBridge.showToast("Femboygram AI включён для этого чата")
            } else {
                FemboygramChatBridge.showToast("AI включён для чата. Заполни ключ в настройках Femboygram")
            }
        } else {
            FemboygramChatBridge.showToast("Femboygram AI выключен для этого чата")
        }

        UIImpactFeedbackGenerator(style: .medium).impactOccurred()
        return true
    }

    public static func shouldIntercept(panel: ChatTextInputPanelNode) -> Bool {
        guard FemboygramSettings.isAIEnabled else {
            return false
        }
        let text = panel.text.trimmingCharacters(in: .whitespacesAndNewlines)
        guard !text.isEmpty else {
            return false
        }
        // `/tldr` is a standalone command, so it does not require the per-chat
        // AI role. Regular messages are only rewritten when the role is on.
        if text.lowercased().hasPrefix("/tldr") {
            return true
        }
        guard let peerId = panel.femboygramPeerId, FemboygramSettings.isAIEnabled(for: peerId) else {
            return false
        }
        return true
    }

    public static func rewriteAndSend(panel: ChatTextInputPanelNode) {
        let identifier = ObjectIdentifier(panel)
        guard !busyPanels.contains(identifier) else {
            return
        }

        let original = panel.text
        let trimmed = original.trimmingCharacters(in: .whitespacesAndNewlines)
        guard !trimmed.isEmpty else {
            return
        }

        let isSummary = trimmed.lowercased().hasPrefix("/tldr")
        var payload = trimmed
        if isSummary {
            payload = String(trimmed.dropFirst(5)).trimmingCharacters(in: .whitespacesAndNewlines)
            guard !payload.isEmpty else {
                FemboygramChatBridge.showToast("После /tldr вставь текст для выжимки")
                return
            }
        }

        busyPanels.insert(identifier)
        showSpinner(on: panel)

        let completion: (Result<String, Error>) -> Void = { result in
            busyPanels.remove(identifier)
            hideSpinner(on: panel)
            switch result {
            case .success(let transformed):
                panel.text = isSummary ? "TL;DR:\n" + transformed : transformed
                panel.sendMessage()
                FemboygramChatBridge.showToast(isSummary ? "TL;DR готов" : "AI переписал сообщение")
            case .failure(let error):
                FemboygramChatBridge.showToast(error.localizedDescription)
            }
        }

        if isSummary {
            FemboygramAIService.shared.summarize(text: payload, completion: completion)
        } else {
            FemboygramAIService.shared.rewrite(text: original, completion: completion)
        }
    }

    private static func showSpinner(on panel: ChatTextInputPanelNode) {
        let host = panel.view
        host.viewWithTag(spinnerTag)?.removeFromSuperview()

        let buttonView = panel.sendActionButtons.sendButton.view
        let frame = host.convert(buttonView.bounds, from: buttonView)
        guard frame.width > 0.0, frame.height > 0.0 else {
            return
        }

        let spinner = UIActivityIndicatorView(style: .medium)
        spinner.tag = spinnerTag
        spinner.color = .white
        spinner.backgroundColor = UIColor.black.withAlphaComponent(0.48)
        spinner.layer.cornerRadius = frame.width / 2.0
        spinner.frame = frame
        spinner.autoresizingMask = [.flexibleLeftMargin, .flexibleRightMargin, .flexibleTopMargin, .flexibleBottomMargin]
        spinner.startAnimating()
        host.addSubview(spinner)
    }

    private static func hideSpinner(on panel: ChatTextInputPanelNode) {
        panel.view.viewWithTag(spinnerTag)?.removeFromSuperview()
    }
}
