import Foundation
import Observation

/// Entries and totals for one selected day.
@MainActor
@Observable
final class DayLogStore {
    var date = Date()
    private(set) var entries: [FoodEntry] = []
    private(set) var summary: DaySummary?
    private(set) var isLoading = false
    var errorMessage: String?

    var day: String { DayFormatter.string(from: date) }

    func load(using session: SessionStore) async {
        isLoading = true
        defer { isLoading = false }
        let requestedDay = day
        do {
            async let entries = session.api.foods(on: requestedDay)
            async let summary = session.api.summary(on: requestedDay)
            let (e, s) = try await (entries, summary)
            guard requestedDay == day else { return } // user moved to another day meanwhile
            self.entries = e
            self.summary = s
            errorMessage = nil
        } catch {
            handle(error, session: session)
        }
    }

    func shiftDay(by days: Int, using session: SessionStore) async {
        date = Calendar.current.date(byAdding: .day, value: days, to: date) ?? date
        entries = []
        summary = nil
        await load(using: session)
    }

    func delete(_ entry: FoodEntry, using session: SessionStore) async {
        do {
            try await session.api.deleteFood(id: entry.id)
            entries.removeAll { $0.id == entry.id }
            summary = try? await session.api.summary(on: day)
        } catch {
            handle(error, session: session)
        }
    }

    private func handle(_ error: Error, session: SessionStore) {
        if case APIError.unauthorized = error {
            session.handleUnauthorized()
        } else {
            errorMessage = error.localizedDescription
        }
    }
}
