import SwiftUI

struct DayLogView: View {
    @Environment(SessionStore.self) private var session
    @State private var store = DayLogStore()
    @State private var showingAdd = false
    @State private var editing: FoodEntry?

    var body: some View {
        NavigationStack {
            List {
                Section {
                    SummaryCard(summary: store.summary)
                }

                if let error = store.errorMessage {
                    Section { Text(error).foregroundStyle(.red) }
                }

                Section("Foods") {
                    if store.entries.isEmpty && !store.isLoading {
                        Text("Nothing logged yet. Tap + to add a food.")
                            .foregroundStyle(.secondary)
                    }
                    ForEach(store.entries) { entry in
                        Button { editing = entry } label: { FoodRow(entry: entry) }
                            .buttonStyle(.plain)
                    }
                    .onDelete { offsets in
                        let targets = offsets.map { store.entries[$0] }
                        Task { for e in targets { await store.delete(e, using: session) } }
                    }
                }
            }
            .navigationTitle(DayFormatter.display(store.date))
            .toolbar {
                ToolbarItemGroup(placement: .topBarLeading) {
                    Button { Task { await store.shiftDay(by: -1, using: session) } } label: {
                        Image(systemName: "chevron.left")
                    }
                    .accessibilityLabel("Previous day")
                    Button { Task { await store.shiftDay(by: 1, using: session) } } label: {
                        Image(systemName: "chevron.right")
                    }
                    .accessibilityLabel("Next day")
                    .disabled(Calendar.current.isDateInToday(store.date))
                }
                ToolbarItem(placement: .topBarTrailing) {
                    Button { showingAdd = true } label: { Image(systemName: "plus") }
                        .accessibilityLabel("Add food")
                }
            }
            .refreshable { await store.load(using: session) }
            .task { await store.load(using: session) }
            .sheet(isPresented: $showingAdd) {
                FoodFormView(model: FoodFormModel(day: store.day)) {
                    Task { await store.load(using: session) }
                }
            }
            .sheet(item: $editing) { entry in
                FoodFormView(model: FoodFormModel(day: store.day, existing: entry)) {
                    Task { await store.load(using: session) }
                }
            }
        }
    }
}

struct SummaryCard: View {
    let summary: DaySummary?

    var body: some View {
        VStack(alignment: .leading, spacing: 12) {
            header
            if let food = summary?.foodGoal {
                GoalLine(title: "Food", progress: food)
            }
            if let fitness = summary?.fitnessProgress {
                GoalLine(title: "Fitness", progress: fitness, tint: .orange)
            }
        }
        .padding(.vertical, 8)
    }

    private var header: some View {
        HStack(spacing: 20) {
            CalorieRing(progress: summary?.progress ?? 0)
                .frame(width: 96, height: 96)
                .overlay {
                    VStack(spacing: 0) {
                        Text((summary?.totalCalories ?? 0).kcalText).font(.title2.bold())
                        Text("kcal").font(.caption).foregroundStyle(.secondary)
                    }
                }
            VStack(alignment: .leading, spacing: 6) {
                if let limit = summary?.dailyLimit, let remaining = summary?.remaining {
                    Text(remaining >= 0 ? "\(remaining.kcalText) left" : "\((-remaining).kcalText) over")
                        .font(.headline)
                        .foregroundStyle(remaining >= 0 ? Color.primary : Color.red)
                    Text("of \(limit.kcalText) kcal").font(.subheadline).foregroundStyle(.secondary)
                } else {
                    Text("No daily limit set").font(.headline)
                    Text("Set one in Settings").font(.subheadline).foregroundStyle(.secondary)
                }
                HStack(spacing: 12) {
                    MacroPill(label: "P", grams: summary?.totalProtein ?? 0, color: .blue)
                    MacroPill(label: "C", grams: summary?.totalCarbs ?? 0, color: .orange)
                    MacroPill(label: "F", grams: summary?.totalFat ?? 0, color: .purple)
                }
            }
            Spacer(minLength: 0)
        }
    }
}

struct CalorieRing: View {
    let progress: Double

    var body: some View {
        ZStack {
            Circle().stroke(Color.secondary.opacity(0.2), lineWidth: 10)
            Circle()
                .trim(from: 0, to: min(progress, 1))
                .stroke(progress > 1 ? Color.red : Color.accentColor,
                        style: StrokeStyle(lineWidth: 10, lineCap: .round))
                .rotationEffect(.degrees(-90))
                .animation(.easeOut, value: progress)
        }
    }
}

struct MacroPill: View {
    let label: String
    let grams: Double
    let color: Color

    var body: some View {
        HStack(spacing: 2) {
            Text(label).bold().foregroundStyle(color)
            Text("\(Int(grams.rounded()))g")
        }
        .font(.caption)
    }
}

struct FoodRow: View {
    let entry: FoodEntry

    var body: some View {
        HStack {
            VStack(alignment: .leading, spacing: 2) {
                Text(entry.name).font(.body)
                Text("\(entry.servingQty.clean) \(entry.servingUnit) · P \(Int(entry.protein.rounded()))g · C \(Int(entry.carbs.rounded()))g · F \(Int(entry.fat.rounded()))g")
                    .font(.caption)
                    .foregroundStyle(.secondary)
            }
            Spacer()
            Text("\(entry.calories.kcalText) kcal").monospacedDigit()
        }
        .contentShape(Rectangle())
    }
}
