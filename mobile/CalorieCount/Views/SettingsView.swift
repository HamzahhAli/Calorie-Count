import SwiftUI

struct SettingsView: View {
    @Environment(SessionStore.self) private var session
    @State private var limitText = ""
    @State private var serverText = ""
    @State private var status: String?
    @State private var isSaving = false

    var body: some View {
        NavigationStack {
            Form {
                Section("Account") {
                    LabeledContent("Username", value: session.user?.username ?? "")
                    if let email = session.user?.email, !email.isEmpty {
                        LabeledContent("Email", value: email)
                    }
                }

                Section {
                    HStack {
                        TextField("e.g. 2000", text: $limitText)
                            .keyboardType(.numberPad)
                        Text("kcal").foregroundStyle(.secondary)
                    }
                    Button(isSaving ? "Saving…" : "Save limit") { Task { await saveLimit() } }
                        .disabled(isSaving || Double(limitText) == nil)
                } header: {
                    Text("Daily calorie limit")
                } footer: {
                    if let status { Text(status) }
                }

                Section {
                    TextField(AppConfig.defaultBaseURL.absoluteString, text: $serverText)
                        .keyboardType(.URL)
                        .textInputAutocapitalization(.never)
                        .autocorrectionDisabled()
                    Button("Use this server") {
                        session.updateServer(serverText)
                        Task { await session.logout() }
                    }
                } header: {
                    Text("Server")
                } footer: {
                    Text("Leave empty to use the default. On a physical iPhone, use your computer's LAN address, e.g. http://192.168.1.20:8000. Changing it signs you out.")
                }

                Section {
                    Button("Sign out", role: .destructive) { Task { await session.logout() } }
                }
            }
            .navigationTitle("Settings")
            .task {
                serverText = UserDefaults.standard.string(forKey: AppConfig.overrideKey) ?? ""
                await loadLimit()
            }
        }
    }

    private func loadLimit() async {
        do {
            let limit = try await session.api.limit()
            limitText = limit.dailyLimit.kcalText
        } catch APIError.unauthorized {
            session.handleUnauthorized()
        } catch {
            status = error.localizedDescription
        }
    }

    private func saveLimit() async {
        guard let value = Double(limitText) else { return }
        isSaving = true
        defer { isSaving = false }
        do {
            let saved = try await session.api.setLimit(value)
            limitText = saved.dailyLimit.kcalText
            status = "Saved."
        } catch APIError.unauthorized {
            session.handleUnauthorized()
        } catch {
            status = error.localizedDescription
        }
    }
}
