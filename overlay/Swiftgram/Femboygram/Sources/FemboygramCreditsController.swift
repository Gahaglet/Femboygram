import Foundation
import UIKit

private struct FemboygramCredit {
    let role: String
    let name: String
    let detail: String
}

public final class FemboygramCreditsController: UITableViewController {
    private let credits: [FemboygramCredit] = [
        FemboygramCredit(
            role: "Ведущий разработчик",
            name: "DeepSeek V4.1 Flash",
            detail: "Код, архитектура и сборка"
        ),
        FemboygramCredit(
            role: "Соавтор",
            name: "Gahaglet",
            detail: "Идеи, тестирование и оформление"
        ),
        FemboygramCredit(
            role: "Друг создателя",
            name: "Elvix",
            detail: "Поддержка проекта"
        )
    ]

    public override func viewDidLoad() {
        super.viewDidLoad()

        self.title = "Credits"
        self.navigationItem.largeTitleDisplayMode = .never
        self.tableView.rowHeight = UITableView.automaticDimension
        self.tableView.estimatedRowHeight = 72.0
        self.view.backgroundColor = .systemGroupedBackground
        self.tableView.backgroundColor = .systemGroupedBackground
    }

    public override func numberOfSections(in tableView: UITableView) -> Int {
        return 1
    }

    public override func tableView(_ tableView: UITableView, numberOfRowsInSection section: Int) -> Int {
        return self.credits.count
    }

    public override func tableView(_ tableView: UITableView, titleForHeaderInSection section: Int) -> String? {
        return "FEMBOYGRAM"
    }

    public override func tableView(_ tableView: UITableView, titleForFooterInSection section: Int) -> String? {
        return "Спасибо всем, кто тестировал сборку и помогал проекту."
    }

    public override func tableView(_ tableView: UITableView, cellForRowAt indexPath: IndexPath) -> UITableViewCell {
        let credit = self.credits[indexPath.row]
        let cell = UITableViewCell(style: .subtitle, reuseIdentifier: nil)
        cell.textLabel?.text = credit.name
        cell.textLabel?.font = UIFont.systemFont(ofSize: 16.0, weight: .semibold)
        cell.detailTextLabel?.text = credit.role + " · " + credit.detail
        cell.detailTextLabel?.textColor = .secondaryLabel
        cell.detailTextLabel?.numberOfLines = 2
        cell.selectionStyle = .none
        cell.backgroundColor = .secondarySystemGroupedBackground
        return cell
    }
}
