import Foundation
import UIKit

/// UIKit-only helpers used by the composer patch. Keeping this file free of
/// Telegram imports makes it safe to link into the chat panel target.
public enum FemboygramChatBridge {
    private static let toastTag = 0x0F3B0

    public static func showToast(_ text: String) {
        DispatchQueue.main.async {
            guard let window = Self.keyWindow() else {
                return
            }
            window.viewWithTag(Self.toastTag)?.removeFromSuperview()

            let container = UIView()
            container.tag = Self.toastTag
            container.translatesAutoresizingMaskIntoConstraints = false
            container.backgroundColor = UIColor.black.withAlphaComponent(0.82)
            container.layer.cornerRadius = 18.0
            container.layer.cornerCurve = .continuous
            container.alpha = 0.0

            let label = UILabel()
            label.translatesAutoresizingMaskIntoConstraints = false
            label.text = text
            label.textColor = .white
            label.font = UIFont.systemFont(ofSize: 14.0, weight: .medium)
            label.numberOfLines = 0
            label.textAlignment = .center

            container.addSubview(label)
            window.addSubview(container)

            NSLayoutConstraint.activate([
                label.leadingAnchor.constraint(equalTo: container.leadingAnchor, constant: 16.0),
                label.trailingAnchor.constraint(equalTo: container.trailingAnchor, constant: -16.0),
                label.topAnchor.constraint(equalTo: container.topAnchor, constant: 10.0),
                label.bottomAnchor.constraint(equalTo: container.bottomAnchor, constant: -10.0),
                container.centerXAnchor.constraint(equalTo: window.centerXAnchor),
                container.topAnchor.constraint(equalTo: window.safeAreaLayoutGuide.topAnchor, constant: 12.0),
                container.widthAnchor.constraint(lessThanOrEqualTo: window.widthAnchor, multiplier: 0.86)
            ])

            UIView.animate(withDuration: 0.2, animations: {
                container.alpha = 1.0
            }, completion: { _ in
                UIView.animate(withDuration: 0.25, delay: 1.8, options: [], animations: {
                    container.alpha = 0.0
                }, completion: { _ in
                    container.removeFromSuperview()
                })
            })
        }
    }

    private static func keyWindow() -> UIWindow? {
        let scenes = UIApplication.shared.connectedScenes.compactMap { $0 as? UIWindowScene }
        for scene in scenes {
            if let window = scene.windows.first(where: { $0.isKeyWindow }) {
                return window
            }
        }
        return scenes.first?.windows.first
    }
}
