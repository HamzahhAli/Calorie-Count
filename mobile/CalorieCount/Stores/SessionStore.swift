import Foundation
import Observation

/// Owns the signed-in user, the auth token and the shared API client.
@MainActor
@Observable
final class SessionStore {
    private static let tokenKey = "authToken"

    private(set) var user: User?
    private(set) var isRestoring = true
    let api: APIClient

    var isSignedIn: Bool { user != nil }

    init(api: APIClient = APIClient()) {
        self.api = api
    }

    func restore() async {
        defer { isRestoring = false }
        guard let token = KeychainStore.read(Self.tokenKey) else { return }
        api.token = token
        do {
            user = try await api.me()
        } catch APIError.unauthorized {
            clearLocal()
        } catch {
            // Offline or server down: keep the token so the user isn't logged out,
            // but we can't show the app without knowing who they are.
            user = nil
        }
    }

    func login(username: String, password: String) async throws {
        let response = try await api.login(username: username, password: password)
        adopt(response)
    }

    func register(username: String, email: String, password: String) async throws {
        let response = try await api.register(Credentials(username: username, password: password,
                                                          email: email.isEmpty ? nil : email))
        adopt(response)
    }

    func logout() async {
        try? await api.logout()
        clearLocal()
    }

    /// Call when any request comes back 401.
    func handleUnauthorized() {
        clearLocal()
    }

    func updateServer(_ url: String?) {
        AppConfig.setOverride(url)
        api.baseURL = AppConfig.baseURL
    }

    private func adopt(_ response: AuthResponse) {
        KeychainStore.save(response.token, for: Self.tokenKey)
        api.token = response.token
        user = response.user
    }

    private func clearLocal() {
        KeychainStore.delete(Self.tokenKey)
        api.token = nil
        user = nil
    }
}
