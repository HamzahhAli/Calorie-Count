import SwiftUI

struct RootView: View {
    @Environment(SessionStore.self) private var session

    var body: some View {
        Group {
            if session.isRestoring {
                ProgressView("Loading…")
            } else if session.isSignedIn {
                MainTabView()
            } else {
                AuthView()
            }
        }
        .animation(.default, value: session.isSignedIn)
    }
}

struct MainTabView: View {
    var body: some View {
        TabView {
            DayLogView()
                .tabItem { Label("Today", systemImage: "fork.knife") }
            HistoryView()
                .tabItem { Label("History", systemImage: "chart.bar") }
            SettingsView()
                .tabItem { Label("Settings", systemImage: "gearshape") }
        }
    }
}
