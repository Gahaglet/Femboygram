import Foundation
import UIKit
import UniformTypeIdentifiers
import SGSimpleSettings

public func femboygramSettingsController() -> UIViewController {
    return FemboygramSettingsController(style: .insetGrouped)
}

private enum FemboygramSettingsSection: Int, CaseIterable {
    case ai
    case theme
    case wallet
    case plugins
    case about
}

public final class FemboygramSettingsController: UITableViewController {
    private var observers: [NSObjectProtocol] = []

    public override func viewDidLoad() {
        super.viewDidLoad()

        self.title = "Femboygram"
        self.navigationItem.largeTitleDisplayMode = .never
        self.tableView.rowHeight = UITableView.automaticDimension
        self.tableView.estimatedRowHeight = 64.0
        self.tableView.keyboardDismissMode = .interactive
        self.tableView.register(UITableViewCell.self, forCellReuseIdentifier: "cell")
        self.applyTheme()

        self.navigationItem.leftBarButtonItem = UIBarButtonItem(
            title: "Закрыть",
            style: .plain,
            target: self,
            action: #selector(self.closePressed)
        )

        let center = NotificationCenter.default
        self.observers.append(center.addObserver(forName: FemboygramSettings.didChange, object: nil, queue: .main, using: { [weak self] _ in
            self?.tableView.reloadData()
        }))
        self.observers.append(center.addObserver(forName: FemboygramPluginEngine.didChange, object: nil, queue: .main, using: { [weak self] _ in
            self?.tableView.reloadData()
        }))
        self.observers.append(center.addObserver(forName: VisualSpoofManager.didChange, object: nil, queue: .main, using: { [weak self] _ in
            self?.tableView.reloadData()
        }))
    }

    public override func viewDidLayoutSubviews() {
        super.viewDidLayoutSubviews()
        guard let header = self.tableView.tableHeaderView, header.frame.width != self.tableView.bounds.width else {
            return
        }
        header.frame.size.width = self.tableView.bounds.width
        self.tableView.tableHeaderView = header
    }

    deinit {
        for observer in self.observers {
            NotificationCenter.default.removeObserver(observer)
        }
    }

    @objc private func closePressed() {
        if let navigationController, navigationController.viewControllers.first === self {
            self.dismiss(animated: true)
        } else {
            self.navigationController?.popViewController(animated: true)
        }
    }

    // MARK: - Table data

    public override func numberOfSections(in tableView: UITableView) -> Int {
        return FemboygramSettingsSection.allCases.count
    }

    public override func tableView(_ tableView: UITableView, numberOfRowsInSection section: Int) -> Int {
        guard let section = FemboygramSettingsSection(rawValue: section) else {
            return 0
        }
        switch section {
        case .ai:
            return 8
        case .theme:
            return 1
        case .wallet:
            return 4
        case .plugins:
            return 2 + max(1, FemboygramPluginEngine.shared.plugins.count)
        case .about:
            return 3
        }
    }

    public override func tableView(_ tableView: UITableView, titleForHeaderInSection section: Int) -> String? {
        guard let section = FemboygramSettingsSection(rawValue: section) else {
            return nil
        }
        switch section {
        case .ai:
            return "FEMBOYGRAM AI"
        case .theme:
            return "ТЕМА"
        case .wallet:
            return "ВИЗУАЛЬНЫЙ КОШЕЛЁК"
        case .plugins:
            return "JS-ПЛАГИНЫ"
        case .about:
            return "О СБОРКЕ"
        }
    }

    public override func tableView(_ tableView: UITableView, titleForFooterInSection section: Int) -> String? {
        guard let section = FemboygramSettingsSection(rawValue: section) else {
            return nil
        }
        switch section {
        case .ai:
            return "Долгое нажатие на кнопку отправки в чате включает AI-роль для этого чата. Пока роль активна, исходящий текст переписывается выбранной моделью. Команда /tldr <текст> делает краткую выжимку. Ключ хранится только в контейнере приложения."
        case .theme:
            return "Femboygram Pink/Neon перекрашивает экраны Femboygram в розово-неоновую палитру. Системная тема Telegram не меняется."
        case .wallet:
            return "Балансы и подарки — только визуальные. Они не отправляются в Telegram, не меняют серверный баланс и видны только в этой сборке."
        case .plugins:
            return "Плагины — обычные .js-файлы. Они выполняются внутри приложения и получают хуки onOutgoingMessage(text, peerId) и onIncomingMessage(text, peerId, authorId). Устанавливай только доверенный код."
        case .about:
            return "Femboygram — неофициальный форк AyuGram/Swiftgram под GPL-2.0. Не связан с Telegram FZ-LLC. Сборка не подписана; для установки переподпиши IPA своим сертификатом."
        }
    }

    public override func tableView(_ tableView: UITableView, cellForRowAt indexPath: IndexPath) -> UITableViewCell {
        guard let section = FemboygramSettingsSection(rawValue: indexPath.section) else {
            return UITableViewCell()
        }

        switch section {
        case .ai:
            return self.aiCell(row: indexPath.row)
        case .theme:
            return self.themeCell()
        case .wallet:
            return self.walletCell(row: indexPath.row)
        case .plugins:
            return self.pluginCell(row: indexPath.row)
        case .about:
            return self.aboutCell(row: indexPath.row)
        }
    }

    private func aiCell(row: Int) -> UITableViewCell {
        switch row {
        case 0:
            let cell = self.subtitleCell(
                title: "AI-режим",
                subtitle: "Глобальный выключатель Femboygram AI"
            )
            let toggle = UISwitch()
            toggle.tag = 1000
            toggle.isOn = FemboygramSettings.isAIEnabled
            toggle.addTarget(self, action: #selector(self.switchChanged(_:)), for: .valueChanged)
            cell.accessoryView = toggle
            cell.selectionStyle = .none
            return cell
        case 1:
            return self.valueCell(title: "Провайдер", value: FemboygramSettings.provider.title)
        case 2:
            return self.valueCell(title: "Endpoint", value: FemboygramSettings.endpoint.isEmpty ? "не задан" : FemboygramSettings.endpoint)
        case 3:
            return self.valueCell(title: "Модель", value: FemboygramSettings.model.isEmpty ? "не задана" : FemboygramSettings.model)
        case 4:
            return self.valueCell(title: "API-ключ", value: FemboygramSettings.apiKey.isEmpty ? "не задан" : "••••••••")
        case 5:
            return self.valueCell(title: "Системный промпт", value: "изменить")
        case 6:
            return self.valueCell(title: "AI-чаты", value: "\(FemboygramSettings.activeAIChatCount)")
        default:
            return self.destructiveCell(title: "Сбросить настройки AI")
        }
    }

    private func themeCell() -> UITableViewCell {
        let cell = self.subtitleCell(
            title: FemboygramTheme.pinkNeon.title,
            subtitle: "Розово-неоновое оформление экранов Femboygram"
        )
        let toggle = UISwitch()
        toggle.tag = 3000
        toggle.isOn = FemboygramSettings.isPinkNeon
        toggle.onTintColor = FemboygramPalette.neonPink
        toggle.addTarget(self, action: #selector(self.switchChanged(_:)), for: .valueChanged)
        cell.accessoryView = toggle
        cell.selectionStyle = .none
        return cell
    }

    private func walletCell(row: Int) -> UITableViewCell {
        switch row {
        case 0:
            return self.valueCell(title: "Telegram Stars", value: VisualSpoofManager.formattedStars)
        case 1:
            return self.valueCell(title: "TON", value: VisualSpoofManager.formattedTon)
        case 2:
            return self.valueCell(title: "Ателье подарков", value: VisualSpoofManager.lastGift.map { $0.emoji + " " + $0.title } ?? "выбрать")
        default:
            return self.destructiveCell(title: "Сбросить визуальный кошелёк")
        }
    }

    private func pluginCell(row: Int) -> UITableViewCell {
        if row == 0 {
            return self.valueCell(title: "Импортировать .js", value: "Файлы")
        }
        if row == 1 {
            return self.valueCell(title: "Вставить из буфера", value: "JavaScript")
        }

        let plugins = FemboygramPluginEngine.shared.plugins
        let index = row - 2
        guard index < plugins.count else {
            let cell = self.subtitleCell(title: "Плагинов пока нет", subtitle: "Импортируй .js-файл или вставь код из буфера")
            cell.selectionStyle = .none
            return cell
        }

        let plugin = plugins[index]
        let cell = self.subtitleCell(
            title: plugin.name,
            subtitle: "v\(plugin.version) · \(plugin.author) · \(plugin.fileName)"
        )
        let toggle = UISwitch()
        toggle.tag = 2000 + index
        toggle.isOn = plugin.enabled
        toggle.addTarget(self, action: #selector(self.switchChanged(_:)), for: .valueChanged)
        cell.accessoryView = toggle
        cell.selectionStyle = .default
        return cell
    }

    private func aboutCell(row: Int) -> UITableViewCell {
        switch row {
        case 0:
            let version = Bundle.main.infoDictionary?["CFBundleShortVersionString"] as? String ?? "—"
            let build = Bundle.main.infoDictionary?["CFBundleVersion"] as? String ?? "—"
            return self.valueCell(title: "Версия", value: "\(version) (\(build))")
        case 1:
            return self.valueCell(title: "Основа", value: "AyuGram / Swiftgram")
        default:
            return self.valueCell(title: "Лицензия", value: "GPL-2.0")
        }
    }

    // MARK: - Theme

    private func applyTheme() {
        let neon = FemboygramSettings.isPinkNeon
        self.view.backgroundColor = FemboygramPalette.background
        self.tableView.backgroundColor = FemboygramPalette.background
        self.tableView.separatorColor = neon ? FemboygramPalette.neonPink.withAlphaComponent(0.28) : nil
        self.navigationController?.navigationBar.tintColor = neon ? FemboygramPalette.neonPink : nil
        self.navigationController?.navigationBar.titleTextAttributes = neon ? [.foregroundColor: UIColor.white] : nil
        if neon {
            let header = FemboygramHeaderView()
            header.frame.size.width = self.tableView.bounds.width
            header.autoresizingMask = [.flexibleWidth]
            self.tableView.tableHeaderView = header
        } else {
            self.tableView.tableHeaderView = nil
        }
        self.tableView.reloadData()
    }

    // MARK: - Cells

    private func valueCell(title: String, value: String) -> UITableViewCell {
        let cell = self.subtitleCell(title: title, subtitle: value)
        cell.accessoryType = .disclosureIndicator
        return cell
    }

    private func subtitleCell(title: String, subtitle: String) -> UITableViewCell {
        let cell = UITableViewCell(style: .subtitle, reuseIdentifier: nil)
        cell.textLabel?.text = title
        cell.textLabel?.font = UIFont.systemFont(ofSize: 16.0, weight: .medium)
        cell.textLabel?.textColor = FemboygramPalette.primaryText
        cell.detailTextLabel?.text = subtitle
        cell.detailTextLabel?.textColor = FemboygramPalette.secondaryText
        cell.detailTextLabel?.numberOfLines = 3
        cell.backgroundColor = FemboygramPalette.cell
        return cell
    }

    private func destructiveCell(title: String) -> UITableViewCell {
        let cell = UITableViewCell(style: .default, reuseIdentifier: nil)
        cell.textLabel?.text = title
        cell.textLabel?.textColor = .systemRed
        cell.backgroundColor = FemboygramPalette.cell
        return cell
    }

    // MARK: - Selection

    public override func tableView(_ tableView: UITableView, didSelectRowAt indexPath: IndexPath) {
        tableView.deselectRow(at: indexPath, animated: true)
        guard let section = FemboygramSettingsSection(rawValue: indexPath.section) else {
            return
        }

        switch section {
        case .ai:
            self.selectAI(row: indexPath.row)
        case .theme:
            FemboygramSettings.theme = FemboygramSettings.isPinkNeon ? .classic : .pinkNeon
            self.applyTheme()
            tableView.reloadData()
        case .wallet:
            self.selectWallet(row: indexPath.row)
        case .plugins:
            self.selectPlugin(row: indexPath.row)
        case .about:
            break
        }
    }

    private func selectAI(row: Int) {
        switch row {
        case 1:
            let options = FemboygramAIProvider.allCases.map { provider in
                (provider.title, { [weak self] in
                    let previousEndpoint = FemboygramSettings.endpoint
                    FemboygramSettings.provider = provider
                    if provider == .custom, previousEndpoint == FemboygramAIProvider.deepSeek.defaultEndpoint {
                        FemboygramSettings.endpoint = ""
                    }
                    if provider == .deepSeek, FemboygramSettings.endpoint.isEmpty {
                        FemboygramSettings.endpoint = FemboygramAIProvider.deepSeek.defaultEndpoint
                    }
                    self?.tableView.reloadData()
                })
            }
            self.choose(title: "Провайдер AI", options: options)
        case 2:
            self.prompt(
                title: "Endpoint",
                message: "Полный URL OpenAI-совместимого chat/completions.",
                value: FemboygramSettings.endpoint,
                placeholder: "https://api.example.com/v1/chat/completions",
                keyboard: .URL,
                secure: false
            ) { value in
                FemboygramSettings.endpoint = value
            }
        case 3:
            if FemboygramSettings.provider == .deepSeek {
                var options = FemboygramSettings.deepSeekModels.map { model in
                    (model, { FemboygramSettings.model = model })
                }
                options.append(("Своя модель", { [weak self] in
                    self?.prompt(title: "Модель", value: FemboygramSettings.model, placeholder: "deepseek-v4-pro") { value in
                        FemboygramSettings.model = value
                    }
                }))
                self.choose(title: "Модель DeepSeek", options: options)
            } else {
                self.prompt(title: "Модель", value: FemboygramSettings.model, placeholder: "gpt-4o-mini") { value in
                    FemboygramSettings.model = value
                }
            }
        case 4:
            self.prompt(
                title: "API-ключ",
                message: "Ключ хранится локально в UserDefaults. Не публикуй его.",
                value: FemboygramSettings.apiKey,
                placeholder: "sk-...",
                secure: true
            ) { value in
                FemboygramSettings.apiKey = value
            }
        case 5:
            self.editLongText(title: "Системный промпт", text: FemboygramSettings.systemPrompt) { value in
                FemboygramSettings.systemPrompt = value
            }
        case 6:
            let count = FemboygramSettings.activeAIChatCount
            guard count > 0 else {
                self.alert(title: "AI-чаты", message: "Пока ни один чат не получил AI-роль. Включи её долгим нажатием на кнопку отправки.")
                return
            }
            self.choose(title: "AI-чаты", options: [
                ("Очистить \(count)", { FemboygramSettings.clearAIChats() })
            ])
        case 7:
            self.confirm(title: "Сбросить AI?", message: "Будут удалены ключ, endpoint, модель, промпт и все AI-роли чатов.") {
                FemboygramSettings.resetAI()
            }
        default:
            break
        }
    }

    private func selectWallet(row: Int) {
        switch row {
        case 0:
            self.prompt(
                title: "Telegram Stars",
                message: "Пустое поле выключает визуальный баланс.",
                value: VisualSpoofManager.stars.map { String($0) } ?? "",
                placeholder: "1000000",
                keyboard: .numberPad,
                secure: false
            ) { value in
                if !VisualSpoofManager.setStars(from: value) {
                    self.alert(title: "Некорректное число", message: "Введи целое неотрицательное число.")
                }
            }
        case 1:
            self.prompt(
                title: "TON",
                message: "Пустое поле выключает визуальный баланс.",
                value: VisualSpoofManager.tonNano.map { AyuGramLarpBalance.formatTon($0) } ?? "",
                placeholder: "12.5",
                keyboard: .decimalPad,
                secure: false
            ) { value in
                if !VisualSpoofManager.setTon(from: value) {
                    self.alert(title: "Некорректная сумма", message: "Введи неотрицательное число TON.")
                }
            }
        case 2:
            self.navigationController?.pushViewController(FemboygramGiftPickerController(style: .insetGrouped), animated: true)
        default:
            self.confirm(title: "Сбросить кошелёк?", message: "Визуальные Stars, TON и выбранный подарок будут очищены.") {
                VisualSpoofManager.reset()
            }
        }
    }

    private func selectPlugin(row: Int) {
        if row == 0 {
            self.importPlugin()
            return
        }
        if row == 1 {
            self.importFromClipboard()
            return
        }
        let plugins = FemboygramPluginEngine.shared.plugins
        let index = row - 2
        guard index < plugins.count else {
            return
        }
        let plugin = plugins[index]
        let alert = UIAlertController(
            title: plugin.name,
            message: "Версия: \(plugin.version)\nАвтор: \(plugin.author)\nФайл: \(plugin.fileName)",
            preferredStyle: .alert
        )
        alert.addAction(UIAlertAction(title: "Удалить", style: .destructive, handler: { _ in
            FemboygramPluginEngine.shared.remove(id: plugin.id)
        }))
        alert.addAction(UIAlertAction(title: "Закрыть", style: .cancel))
        self.present(alert, animated: true)
    }

    // MARK: - Plugins

    private func importPlugin() {
        let jsType = UTType(filenameExtension: "js") ?? .plainText
        let picker = UIDocumentPickerViewController(forOpeningContentTypes: [jsType, .plainText], asCopy: true)
        picker.delegate = self
        picker.allowsMultipleSelection = false
        self.present(picker, animated: true)
    }

    private func importFromClipboard() {
        guard let source = UIPasteboard.general.string, !source.trimmingCharacters(in: .whitespacesAndNewlines).isEmpty else {
            self.alert(title: "Буфер пуст", message: "Скопируй JavaScript-код плагина и повтори.")
            return
        }
        do {
            try FemboygramPluginEngine.shared.install(source: source, name: "clipboard")
            FemboygramChatBridge.showToast("Плагин установлен")
        } catch {
            self.alert(title: "Не удалось установить плагин", message: error.localizedDescription)
        }
    }

    // MARK: - Helpers

    @objc private func switchChanged(_ sender: UISwitch) {
        if sender.tag == 1000 {
            FemboygramSettings.isAIEnabled = sender.isOn
            return
        }
        if sender.tag == 3000 {
            FemboygramSettings.theme = sender.isOn ? .pinkNeon : .classic
            self.applyTheme()
            self.tableView.reloadData()
            return
        }
        let index = sender.tag - 2000
        let plugins = FemboygramPluginEngine.shared.plugins
        guard index >= 0, index < plugins.count else {
            return
        }
        FemboygramPluginEngine.shared.setEnabled(sender.isOn, id: plugins[index].id)
    }

    private func prompt(
        title: String,
        message: String? = nil,
        value: String,
        placeholder: String,
        keyboard: UIKeyboardType = .default,
        secure: Bool = false,
        completion: @escaping (String) -> Void
    ) {
        let alert = UIAlertController(title: title, message: message, preferredStyle: .alert)
        alert.addTextField { field in
            field.text = value
            field.placeholder = placeholder
            field.keyboardType = keyboard
            field.isSecureTextEntry = secure
            field.autocapitalizationType = .none
            field.autocorrectionType = .no
        }
        alert.addAction(UIAlertAction(title: "Отмена", style: .cancel))
        alert.addAction(UIAlertAction(title: "Сохранить", style: .default, handler: { _ in
            completion(alert.textFields?.first?.text ?? "")
        }))
        self.present(alert, animated: true)
    }

    private func choose(title: String, options: [(String, () -> Void)]) {
        let alert = UIAlertController(title: title, message: nil, preferredStyle: .actionSheet)
        for option in options {
            alert.addAction(UIAlertAction(title: option.0, style: .default, handler: { _ in
                option.1()
            }))
        }
        alert.addAction(UIAlertAction(title: "Отмена", style: .cancel))
        alert.popoverPresentationController?.sourceView = self.view
        alert.popoverPresentationController?.sourceRect = CGRect(
            x: self.view.bounds.midX,
            y: self.view.bounds.midY,
            width: 1.0,
            height: 1.0
        )
        self.present(alert, animated: true)
    }

    private func alert(title: String, message: String) {
        let alert = UIAlertController(title: title, message: message, preferredStyle: .alert)
        alert.addAction(UIAlertAction(title: "Ок", style: .default))
        self.present(alert, animated: true)
    }

    private func confirm(title: String, message: String, action: @escaping () -> Void) {
        let alert = UIAlertController(title: title, message: message, preferredStyle: .alert)
        alert.addAction(UIAlertAction(title: "Отмена", style: .cancel))
        alert.addAction(UIAlertAction(title: "Сбросить", style: .destructive, handler: { _ in
            action()
        }))
        self.present(alert, animated: true)
    }

    private func editLongText(title: String, text: String, onSave: @escaping (String) -> Void) {
        let editor = FemboygramTextEditorController(title: title, text: text, onSave: onSave)
        if let navigationController {
            navigationController.pushViewController(editor, animated: true)
        } else {
            self.present(UINavigationController(rootViewController: editor), animated: true)
        }
    }
}

extension FemboygramSettingsController: UIDocumentPickerDelegate {
    public func documentPicker(_ controller: UIDocumentPickerViewController, didPickDocumentsAt urls: [URL]) {
        guard let url = urls.first else {
            return
        }
        do {
            let source = try String(contentsOf: url, encoding: .utf8)
            try FemboygramPluginEngine.shared.install(
                source: source,
                name: url.deletingPathExtension().lastPathComponent
            )
            FemboygramChatBridge.showToast("Плагин установлен")
        } catch {
            self.alert(title: "Не удалось установить плагин", message: error.localizedDescription)
        }
    }
}

private final class FemboygramTextEditorController: UIViewController {
    private let initialText: String
    private let onSave: (String) -> Void
    private let textView = UITextView()

    init(title: String, text: String, onSave: @escaping (String) -> Void) {
        self.initialText = text
        self.onSave = onSave
        super.init(nibName: nil, bundle: nil)
        self.title = title
    }

    required init?(coder: NSCoder) {
        fatalError("init(coder:) has not been implemented")
    }

    override func viewDidLoad() {
        super.viewDidLoad()
        self.view.backgroundColor = .systemGroupedBackground
        self.textView.translatesAutoresizingMaskIntoConstraints = false
        self.textView.font = UIFont.systemFont(ofSize: 16.0)
        self.textView.text = self.initialText
        self.textView.backgroundColor = .secondarySystemGroupedBackground
        self.textView.layer.cornerRadius = 12.0
        self.textView.layer.cornerCurve = .continuous
        self.textView.textContainerInset = UIEdgeInsets(top: 12.0, left: 12.0, bottom: 12.0, right: 12.0)
        self.view.addSubview(self.textView)

        NSLayoutConstraint.activate([
            self.textView.leadingAnchor.constraint(equalTo: self.view.leadingAnchor, constant: 16.0),
            self.textView.trailingAnchor.constraint(equalTo: self.view.trailingAnchor, constant: -16.0),
            self.textView.topAnchor.constraint(equalTo: self.view.safeAreaLayoutGuide.topAnchor, constant: 12.0),
            self.textView.bottomAnchor.constraint(equalTo: self.view.safeAreaLayoutGuide.bottomAnchor, constant: -12.0)
        ])

        self.navigationItem.rightBarButtonItem = UIBarButtonItem(
            title: "Сохранить",
            style: .done,
            target: self,
            action: #selector(self.savePressed)
        )
    }

    @objc private func savePressed() {
        self.onSave(self.textView.text)
        if let navigationController, navigationController.viewControllers.first !== self {
            navigationController.popViewController(animated: true)
        } else {
            self.dismiss(animated: true)
        }
    }
}

private final class FemboygramGiftPickerController: UITableViewController {
    override func viewDidLoad() {
        super.viewDidLoad()
        self.title = "Ателье подарков"
        self.view.backgroundColor = FemboygramPalette.background
        self.tableView.backgroundColor = FemboygramPalette.background
        self.tableView.separatorColor = FemboygramSettings.isPinkNeon ? FemboygramPalette.neonPink.withAlphaComponent(0.28) : nil
        self.tableView.rowHeight = UITableView.automaticDimension
        self.tableView.estimatedRowHeight = 64.0
    }

    override func tableView(_ tableView: UITableView, numberOfRowsInSection section: Int) -> Int {
        return VisualSpoofManager.gifts.count
    }

    override func tableView(_ tableView: UITableView, titleForFooterInSection section: Int) -> String? {
        return "Это визуальная примерка. Настоящий подарок не отправляется и Stars не списываются."
    }

    override func tableView(_ tableView: UITableView, cellForRowAt indexPath: IndexPath) -> UITableViewCell {
        let gift = VisualSpoofManager.gifts[indexPath.row]
        let cell = UITableViewCell(style: .subtitle, reuseIdentifier: nil)
        cell.textLabel?.text = "\(gift.emoji)  \(gift.title)"
        cell.textLabel?.font = UIFont.systemFont(ofSize: 16.0, weight: .medium)
        cell.textLabel?.textColor = FemboygramPalette.primaryText
        cell.detailTextLabel?.text = "\(gift.rarity.title) · \(gift.stars) Stars"
        cell.detailTextLabel?.textColor = FemboygramPalette.secondaryText
        cell.backgroundColor = FemboygramPalette.cell
        cell.accessoryType = VisualSpoofManager.lastGift?.id == gift.id ? .checkmark : .none
        return cell
    }

    override func tableView(_ tableView: UITableView, didSelectRowAt indexPath: IndexPath) {
        tableView.deselectRow(at: indexPath, animated: true)
        let gift = VisualSpoofManager.gifts[indexPath.row]
        let alert = UIAlertController(
            title: gift.emoji + " " + gift.title,
            message: "Отметить как визуально отправленный? Настоящий подарок не будет отправлен.",
            preferredStyle: .alert
        )
        alert.addAction(UIAlertAction(title: "Отмена", style: .cancel))
        alert.addAction(UIAlertAction(title: "Отметить", style: .default, handler: { _ in
            VisualSpoofManager.markGiftSent(gift)
            tableView.reloadData()
        }))
        self.present(alert, animated: true)
    }
}

private enum FemboygramPalette {
    static let neonPink = UIColor(red: 1.0, green: 0.23, blue: 0.62, alpha: 1.0)
    static let neonViolet = UIColor(red: 0.56, green: 0.18, blue: 0.96, alpha: 1.0)

    static var background: UIColor {
        return FemboygramSettings.isPinkNeon ? UIColor(red: 0.055, green: 0.02, blue: 0.085, alpha: 1.0) : .systemGroupedBackground
    }

    static var cell: UIColor {
        return FemboygramSettings.isPinkNeon ? UIColor(red: 0.12, green: 0.045, blue: 0.17, alpha: 1.0) : .secondarySystemGroupedBackground
    }

    static var primaryText: UIColor {
        return FemboygramSettings.isPinkNeon ? .white : .label
    }

    static var secondaryText: UIColor {
        return FemboygramSettings.isPinkNeon ? UIColor(white: 0.82, alpha: 1.0) : .secondaryLabel
    }
}

private final class FemboygramHeaderView: UIView {
    private let gradient = CAGradientLayer()

    init() {
        super.init(frame: CGRect(x: 0.0, y: 0.0, width: 1.0, height: 92.0))
        self.gradient.colors = [FemboygramPalette.neonViolet.cgColor, FemboygramPalette.neonPink.cgColor]
        self.gradient.startPoint = CGPoint(x: 0.0, y: 0.0)
        self.gradient.endPoint = CGPoint(x: 1.0, y: 1.0)
        self.layer.addSublayer(self.gradient)

        let label = UILabel()
        label.translatesAutoresizingMaskIntoConstraints = false
        label.text = "FEMBOYGRAM"
        label.font = UIFont.systemFont(ofSize: 30.0, weight: .heavy)
        label.textColor = .white
        self.addSubview(label)
        NSLayoutConstraint.activate([
            label.leadingAnchor.constraint(equalTo: self.leadingAnchor, constant: 20.0),
            label.trailingAnchor.constraint(lessThanOrEqualTo: self.trailingAnchor, constant: -20.0),
            label.bottomAnchor.constraint(equalTo: self.bottomAnchor, constant: -16.0)
        ])
    }

    required init?(coder: NSCoder) {
        fatalError("init(coder:) has not been implemented")
    }

    override func layoutSubviews() {
        super.layoutSubviews()
        self.gradient.frame = self.bounds
    }
}
