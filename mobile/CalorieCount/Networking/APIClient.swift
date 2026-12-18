import Foundation

enum APIError: LocalizedError, Equatable {
    case unauthorized
    case server(status: Int, message: String)
    case network(String)
    case decoding(String)

    var errorDescription: String? {
        switch self {
        case .unauthorized: return "Your session has expired. Please sign in again."
        case .server(_, let message): return message
        case .network(let message): return "Can't reach the server. \(message)"
        case .decoding(let message): return "Unexpected response from the server. \(message)"
        }
    }

    /// Turns DRF error bodies ({"detail": "..."} or {"field": ["msg"]}) into one readable line.
    static func message(from data: Data, status: Int) -> String {
        guard let obj = try? JSONSerialization.jsonObject(with: data) else {
            return HTTPURLResponse.localizedString(forStatusCode: status).capitalized
        }
        if let dict = obj as? [String: Any] {
            if let detail = dict["detail"] as? String { return detail }
            let parts = dict.keys.sorted().compactMap { key -> String? in
                let value = dict[key]
                let text = (value as? [String])?.joined(separator: " ") ?? (value as? String)
                guard let text else { return nil }
                return key == "non_field_errors" ? text : "\(key.replacingOccurrences(of: "_", with: " ")): \(text)"
            }
            if !parts.isEmpty { return parts.joined(separator: "\n") }
        }
        if let list = obj as? [String], !list.isEmpty { return list.joined(separator: "\n") }
        return HTTPURLResponse.localizedString(forStatusCode: status).capitalized
    }
}

/// Thin async client for the Calorie Count REST API (DRF token auth).
final class APIClient {
    var baseURL: URL
    var token: String?
    private let session: URLSession

    static let decoder: JSONDecoder = {
        let d = JSONDecoder()
        d.keyDecodingStrategy = .convertFromSnakeCase
        return d
    }()

    static let encoder: JSONEncoder = {
        let e = JSONEncoder()
        e.keyEncodingStrategy = .convertToSnakeCase
        return e
    }()

    init(baseURL: URL = AppConfig.baseURL, token: String? = nil, session: URLSession = .shared) {
        self.baseURL = baseURL
        self.token = token
        self.session = session
    }

    // MARK: Auth

    func register(_ credentials: Credentials) async throws -> AuthResponse {
        try await send("POST", "api/auth/register/", body: credentials)
    }

    func login(username: String, password: String) async throws -> AuthResponse {
        try await send("POST", "api/auth/login/", body: Credentials(username: username, password: password))
    }

    func logout() async throws {
        let _: Empty = try await send("POST", "api/auth/logout/")
    }

    func me() async throws -> User {
        try await send("GET", "api/auth/me/")
    }

    // MARK: Foods

    func foods(on day: String) async throws -> [FoodEntry] {
        try await send("GET", "api/foods/", query: ["date": day])
    }

    func addFood(_ input: FoodEntryInput) async throws -> FoodEntry {
        try await send("POST", "api/foods/", body: input)
    }

    func updateFood(id: Int, _ input: FoodEntryInput) async throws -> FoodEntry {
        try await send("PATCH", "api/foods/\(id)/", body: input)
    }

    func deleteFood(id: Int) async throws {
        let _: Empty = try await send("DELETE", "api/foods/\(id)/")
    }

    // MARK: Limit & summaries

    func limit() async throws -> DailyLimit {
        try await send("GET", "api/limit/")
    }

    func setLimit(_ value: Double) async throws -> DailyLimit {
        try await send("PUT", "api/limit/", body: DailyLimit(dailyLimit: value))
    }

    func summary(on day: String) async throws -> DaySummary {
        try await send("GET", "api/summary/", query: ["date": day])
    }

    func history(days: Int) async throws -> [DaySummary] {
        try await send("GET", "api/history/", query: ["days": String(days)])
    }

    // MARK: Lookup (USDA FoodData Central via backend)

    func lookup(query: String, qty: Double = 100, unit: String = "g") async throws -> [LookupResult] {
        try await send("GET", "api/lookup/", query: ["query": query, "qty": qty.queryValue, "unit": unit])
    }

    func lookupDetail(fdcId: Int, qty: Double, unit: String) async throws -> LookupResult {
        try await send("GET", "api/lookup/\(fdcId)/", query: ["qty": qty.queryValue, "unit": unit])
    }

    // MARK: Plumbing

    struct Empty: Decodable {}
    private struct NoBody: Encodable {}

    func makeRequest(_ method: String, _ path: String, query: [String: String] = [:], bodyData: Data? = nil) throws -> URLRequest {
        guard var components = URLComponents(url: baseURL.appendingPathComponent(path), resolvingAgainstBaseURL: false) else {
            throw APIError.network("Invalid server address.")
        }
        // appendingPathComponent drops a trailing slash; Django needs it.
        if path.hasSuffix("/") && !components.path.hasSuffix("/") { components.path += "/" }
        if !query.isEmpty {
            components.queryItems = query.keys.sorted().map { URLQueryItem(name: $0, value: query[$0]) }
        }
        guard let url = components.url else { throw APIError.network("Invalid server address.") }
        var request = URLRequest(url: url)
        request.httpMethod = method
        request.timeoutInterval = 20
        request.setValue("application/json", forHTTPHeaderField: "Accept")
        if let token { request.setValue("Token \(token)", forHTTPHeaderField: "Authorization") }
        if let bodyData {
            request.httpBody = bodyData
            request.setValue("application/json", forHTTPHeaderField: "Content-Type")
        }
        return request
    }

    private func send<T: Decodable>(_ method: String, _ path: String, query: [String: String] = [:]) async throws -> T {
        try await send(method, path, query: query, body: Optional<NoBody>.none)
    }

    private func send<T: Decodable, B: Encodable>(_ method: String, _ path: String, query: [String: String] = [:], body: B?) async throws -> T {
        let bodyData = try body.map { try Self.encoder.encode($0) }
        let request = try makeRequest(method, path, query: query, bodyData: bodyData)

        let data: Data
        let response: URLResponse
        do {
            (data, response) = try await session.data(for: request)
        } catch {
            throw APIError.network(error.localizedDescription)
        }
        guard let http = response as? HTTPURLResponse else { throw APIError.network("No response.") }

        switch http.statusCode {
        case 200..<300:
            if T.self == Empty.self || data.isEmpty {
                if let empty = Empty() as? T { return empty }
            }
            do {
                return try Self.decoder.decode(T.self, from: data)
            } catch {
                throw APIError.decoding(String(describing: error))
            }
        case 401:
            throw APIError.unauthorized
        default:
            throw APIError.server(status: http.statusCode, message: APIError.message(from: data, status: http.statusCode))
        }
    }
}

private extension Double {
    var queryValue: String {
        self == rounded() ? String(Int(self)) : String(self)
    }
}
