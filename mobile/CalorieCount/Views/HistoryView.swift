import SwiftUI
import Charts

struct HistoryView: View {
    @Environment(SessionStore.self) private var session
    @State private var days: [DaySummary] = []
    @State private var errorMessage: String?
    @State private var range = 7

    var body: some View {
        NavigationStack {
            List {
                Section {
                    Picker("Range", selection: $range) {
                        Text("7 days").tag(7)
                        Text("30 days").tag(30)
                    }
                    .pickerStyle(.segmented)

                    Chart {
                        ForEach(days.reversed()) { day in
                            BarMark(
                                x: .value("Day", DayFormatter.date(from: day.date) ?? .now, unit: .day),
                                y: .value("Calories", day.totalCalories)
                            )
                            .foregroundStyle((day.progress ?? 0) > 1 ? Color.red : Color.accentColor)
                        }
                        if let limit = days.first?.dailyLimit {
                            RuleMark(y: .value("Limit", limit))
                                .lineStyle(StrokeStyle(lineWidth: 1, dash: [4]))
                                .foregroundStyle(.secondary)
                        }
                    }
                    .frame(height: 200)
                }

                if let errorMessage {
                    Section { Text(errorMessage).foregroundStyle(.red) }
                }

                Section("Days") {
                    ForEach(days) { day in
                        HStack {
                            Text(DayFormatter.date(from: day.date).map(DayFormatter.display) ?? day.date)
                            Spacer()
                            Text("\(day.totalCalories.kcalText) kcal").monospacedDigit()
                            if let limit = day.dailyLimit {
                                Text("/ \(limit.kcalText)").foregroundStyle(.secondary).monospacedDigit()
                            }
                        }
                    }
                }
            }
            .navigationTitle("History")
            .task(id: range) { await load() }
            .refreshable { await load() }
        }
    }

    private func load() async {
        do {
            days = try await session.api.history(days: range)
            errorMessage = nil
        } catch APIError.unauthorized {
            session.handleUnauthorized()
        } catch {
            errorMessage = error.localizedDescription
        }
    }
}
