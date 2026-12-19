import SwiftUI

/// A thin progress line toward a calorie goal. Tap it (or hover with a pointer on
/// iPad/Mac) to see the percentage and how much is left or over.
struct GoalLine: View {
    let title: String
    let progress: GoalProgress
    var tint: Color = .accentColor

    @State private var hovering = false
    @State private var pinned = false

    private var showingDetail: Bool { hovering || pinned }

    private var barColor: Color {
        guard progress.isOver else { return tint }
        return progress.overIsGood ? .green : .red
    }

    var body: some View {
        VStack(alignment: .leading, spacing: 4) {
            HStack(spacing: 6) {
                Text(title).font(.caption.weight(.semibold))
                Spacer(minLength: 4)
                if showingDetail {
                    Text(progress.detailText)
                        .font(.caption.monospacedDigit())
                        .foregroundStyle(progress.isOver && !progress.overIsGood ? Color.red : Color.secondary)
                        .transition(.opacity)
                } else {
                    Text("\(Int(progress.value.rounded())) / \(Int(progress.goal.rounded())) kcal")
                        .font(.caption.monospacedDigit())
                        .foregroundStyle(.secondary)
                        .transition(.opacity)
                }
            }
            GeometryReader { geo in
                ZStack(alignment: .leading) {
                    Capsule().fill(Color.secondary.opacity(0.2))
                    Capsule()
                        .fill(barColor)
                        .frame(width: geo.size.width * min(max(progress.fraction, 0), 1))
                }
            }
            .frame(height: 6)
            .animation(.easeOut, value: progress.fraction)
        }
        .padding(.vertical, 2)
        .contentShape(Rectangle())
        .onHover { hovering = $0 }
        .onTapGesture { pinned.toggle() }
        .animation(.easeInOut(duration: 0.15), value: showingDetail)
        .help(progress.detailText)
        .accessibilityElement(children: .ignore)
        .accessibilityLabel("\(title) goal")
        .accessibilityValue(progress.detailText)
        .accessibilityAddTraits(.isButton)
    }
}

#Preview {
    VStack(spacing: 16) {
        GoalLine(title: "Food", progress: GoalProgress(value: 1250, goal: 2000, overIsGood: false))
        GoalLine(title: "Food", progress: GoalProgress(value: 2200, goal: 2000, overIsGood: false))
        GoalLine(title: "Fitness", progress: GoalProgress(value: 320, goal: 500, overIsGood: true), tint: .orange)
        GoalLine(title: "Fitness", progress: GoalProgress(value: 620, goal: 500, overIsGood: true), tint: .orange)
    }
    .padding()
}
