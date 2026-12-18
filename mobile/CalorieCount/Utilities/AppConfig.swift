import Foundation

/// Resolves the backend base URL.
/// Order: user override (Settings screen) -> Info.plist `APIBaseURL` (set per build config in Config/*.xcconfig) -> localhost.
enum AppConfig {
    static let overrideKey = "apiBaseURLOverride"

    static var defaultBaseURL: URL {
        if let raw = Bundle.main.object(forInfoDictionaryKey: "APIBaseURL") as? String,
           let url = URL(string: raw.trimmingCharacters(in: .whitespaces)), url.scheme != nil {
            return url
        }
        return URL(string: "http://127.0.0.1:8000")!
    }

    static var baseURL: URL {
        if let raw = UserDefaults.standard.string(forKey: overrideKey),
           let url = URL(string: raw), url.scheme != nil {
            return url
        }
        return defaultBaseURL
    }

    static func setOverride(_ value: String?) {
        let trimmed = value?.trimmingCharacters(in: .whitespacesAndNewlines) ?? ""
        if trimmed.isEmpty {
            UserDefaults.standard.removeObject(forKey: overrideKey)
        } else {
            UserDefaults.standard.set(trimmed, forKey: overrideKey)
        }
    }
}
