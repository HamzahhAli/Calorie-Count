import Foundation

/// The API exchanges calendar days as `YYYY-MM-DD` strings in the user's local calendar.
enum DayFormatter {
    private static let formatter: DateFormatter = {
        let f = DateFormatter()
        f.calendar = Calendar(identifier: .gregorian)
        f.locale = Locale(identifier: "en_US_POSIX")
        f.timeZone = .current
        f.dateFormat = "yyyy-MM-dd"
        return f
    }()

    static func string(from date: Date) -> String { formatter.string(from: date) }
    static func date(from string: String) -> Date? { formatter.date(from: string) }

    static func display(_ date: Date) -> String {
        let cal = Calendar.current
        if cal.isDateInToday(date) { return "Today" }
        if cal.isDateInYesterday(date) { return "Yesterday" }
        return date.formatted(.dateTime.weekday(.abbreviated).month(.abbreviated).day())
    }
}

extension Double {
    /// Whole number for calories, one decimal for grams.
    var kcalText: String { String(Int(self.rounded())) }
    var gramsText: String { String(format: "%.1f", self) }
}
