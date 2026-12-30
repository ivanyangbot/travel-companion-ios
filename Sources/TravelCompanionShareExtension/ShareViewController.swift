import UIKit
import UniformTypeIdentifiers
import Network

/// Receives one public web URL or share-text link, persists it in the shared App Group, and asks
/// iOS to open the host's registered `travelcompanion://import` scheme.
/// `NSExtensionContext.open` is public API; the persisted value is the safe
/// fallback if iOS declines the open request or the host is not running.
final class ShareViewController: UIViewController {
    private let appGroup = "group.com.nuanxinban.indo"
    private let pendingURLKey = "pendingPublicTravelLink"
    private let hostScheme = "travelcompanion"

    override func viewDidLoad() {
        super.viewDidLoad()
        view.backgroundColor = .systemBackground
        let spinner = UIActivityIndicatorView(style: .large)
        spinner.translatesAutoresizingMaskIntoConstraints = false
        spinner.startAnimating()
        view.addSubview(spinner)
        NSLayoutConstraint.activate([
            spinner.centerXAnchor.constraint(equalTo: view.centerXAnchor),
            spinner.centerYAnchor.constraint(equalTo: view.centerYAnchor),
        ])
        loadSharedURL()
    }

    private func loadSharedURL() {
        guard let item = extensionContext?.inputItems.first as? NSExtensionItem else {
            cancel(with: String(localized: "shareext.noLink"))
            return
        }
        if let provider = item.attachments?.first(where: { $0.hasItemConformingToTypeIdentifier(UTType.url.identifier) }) {
            provider.loadObject(ofClass: NSURL.self) { [weak self] object, _ in
                let rawURL = (object as? NSURL)?.absoluteString
                Task { @MainActor [weak self] in self?.finishLoading(rawURL: rawURL) }
            }
            return
        }
        if let provider = item.attachments?.first(where: { $0.hasItemConformingToTypeIdentifier(UTType.plainText.identifier) }) {
            provider.loadObject(ofClass: NSString.self) { [weak self] object, _ in
                let text = object as? String ?? (object as? NSString).map(String.init)
                let rawURL = text.flatMap(Self.firstHTTPSURL(in:))
                Task { @MainActor [weak self] in self?.finishLoading(rawURL: rawURL) }
            }
            return
        }
        cancel(with: String(localized: "shareext.noLink"))
    }

    private func finishLoading(rawURL: String?) {
        guard let rawURL,
              let url = URL(string: rawURL),
              isPublicHTTPSURL(url) else {
            cancel(with: String(localized: "shareext.httpsOnly"))
            return
        }
        handoff(url)
    }

    nonisolated private static func firstHTTPSURL(in text: String) -> String? {
        guard let range = text.range(
            of: #"https://[^\s<>\"'，。；：！？、）】》〉」』”’]+"#,
            options: [.regularExpression, .caseInsensitive]
        ) else { return nil }
        return String(text[range]).trimmingCharacters(in: CharacterSet(charactersIn: "。．，,；;：:！!？?、）)]}】》〉」』”’\"'"))
    }

    private func handoff(_ url: URL) {
#if INDO_PERSONAL
        // A Personal Team has no shared container. Copy only after an explicit tap.
        view.subviews.compactMap { $0 as? UIActivityIndicatorView }.forEach { $0.stopAnimating() }
        let label = UILabel()
        label.numberOfLines = 0
        label.textAlignment = .center
        label.font = .preferredFont(forTextStyle: .body)
        label.text = "将 \(url.host ?? "") 的链接复制到本机剪贴板，10 分钟后过期。打开 Indo Personal，点粘贴后确认发送。"
        let copy = UIButton(configuration: .filled(), primaryAction: UIAction(title: "复制到 Indo") { [weak self] _ in
            UIPasteboard.general.setItems([[
                UTType.utf8PlainText.identifier: url.absoluteString,
                "com.yangzhiyuan.travelcompanion.personal.link": Data([1])
            ]], options: [.localOnly: true, .expirationDate: Date().addingTimeInterval(600)])
            self?.extensionContext?.completeRequest(returningItems: nil)
        })
        let cancel = UIButton(configuration: .plain(), primaryAction: UIAction(title: "取消") { [weak self] _ in
            self?.extensionContext?.completeRequest(returningItems: nil)
        })
        let stack = UIStackView(arrangedSubviews: [label, copy, cancel])
        stack.axis = .vertical
        stack.spacing = 16
        stack.translatesAutoresizingMaskIntoConstraints = false
        view.addSubview(stack)
        NSLayoutConstraint.activate([
            stack.leadingAnchor.constraint(equalTo: view.safeAreaLayoutGuide.leadingAnchor, constant: 24),
            stack.trailingAnchor.constraint(equalTo: view.safeAreaLayoutGuide.trailingAnchor, constant: -24),
            stack.centerYAnchor.constraint(equalTo: view.safeAreaLayoutGuide.centerYAnchor)
        ])
#else
        UserDefaults(suiteName: appGroup)?.set(url.absoluteString, forKey: pendingURLKey)
        guard let hostURL = URL(string: "\(hostScheme)://import") else {
            extensionContext?.completeRequest(returningItems: nil)
            return
        }
        extensionContext?.open(hostURL) { [weak self] _ in
            Task { @MainActor [weak self] in
                self?.extensionContext?.completeRequest(returningItems: nil)
            }
        }
#endif
    }

    private func isPublicHTTPSURL(_ url: URL) -> Bool {
        guard url.scheme?.lowercased() == "https",
              url.host?.isEmpty == false,
              url.user == nil,
              url.password == nil,
              let host = url.host else { return false }
        return isPublicHost(host)
    }

    private func isPublicHost(_ host: String) -> Bool {
        let normalized = host.lowercased()
        guard normalized != "localhost", !normalized.hasSuffix(".localhost") else { return false }
        if let ipv4 = IPv4Address(normalized) {
            let bytes = Array(ipv4.rawValue)
            return !(bytes[0] == 0 || bytes[0] == 10 || bytes[0] == 127 ||
                (bytes[0] == 169 && bytes[1] == 254) ||
                (bytes[0] == 172 && (16 ... 31).contains(bytes[1])) ||
                (bytes[0] == 192 && bytes[1] == 168))
        }
        if let ipv6 = IPv6Address(normalized) {
            let bytes = Array(ipv6.rawValue)
            let isUnspecified = bytes.allSatisfy { $0 == 0 }
            let isLoopback = bytes.dropLast().allSatisfy { $0 == 0 } && bytes.last == 1
            let isLinkLocal = bytes[0] == 0xfe && (bytes[1] & 0xc0) == 0x80
            let isUniqueLocal = (bytes[0] & 0xfe) == 0xfc
            let isIPv4Mapped = bytes.prefix(10).allSatisfy { $0 == 0 } && bytes[10] == 0xff && bytes[11] == 0xff
            if isUnspecified || isLoopback || isLinkLocal || isUniqueLocal { return false }
            if isIPv4Mapped {
                return isPublicHost("\(bytes[12]).\(bytes[13]).\(bytes[14]).\(bytes[15])")
            }
        }
        return true
    }

    private func cancel(with message: String) {
        extensionContext?.cancelRequest(withError: NSError(
            domain: "TravelCompanionShareExtension",
            code: 1,
            userInfo: [NSLocalizedDescriptionKey: message]
        ))
    }
}
