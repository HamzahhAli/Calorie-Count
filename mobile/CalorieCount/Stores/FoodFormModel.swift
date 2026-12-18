import Foundation
import Observation

/// State for adding or editing one food entry, including USDA lookup + autofill.
@MainActor
@Observable
final class FoodFormModel {
    // Editable fields
    var name = ""
    var calories = ""
    var protein = ""
    var carbs = ""
    var fat = ""
    var quantity = "100"
    var unit = "g"

    // Lookup state
    var searchText = ""
    private(set) var results: [LookupResult] = []
    private(set) var isSearching = false
    private(set) var selected: LookupResult?
    var errorMessage: String?

    let existing: FoodEntry?
    let day: String

    init(day: String, existing: FoodEntry? = nil) {
        self.day = existing?.date ?? day
        self.existing = existing
        if let e = existing {
            name = e.name
            calories = e.calories.kcalText
            protein = e.protein.gramsText
            carbs = e.carbs.gramsText
            fat = e.fat.gramsText
            quantity = e.servingQty.clean
            unit = e.servingUnit
        }
    }

    /// Units offered in the picker: mass units plus whatever USDA portions the food has.
    var unitOptions: [String] {
        var options = ["g", "oz"]
        for p in selected?.portions ?? [] where !options.contains(p.label) { options.append(p.label) }
        if !options.contains(unit) { options.append(unit) }
        return options
    }

    var canSave: Bool {
        !name.trimmingCharacters(in: .whitespaces).isEmpty && Double(calories) != nil && Double(quantity) != nil
    }

    func search(using api: APIClient) async {
        let q = searchText.trimmingCharacters(in: .whitespacesAndNewlines)
        guard q.count >= 2 else { results = []; return }
        isSearching = true
        defer { isSearching = false }
        do {
            let found = try await api.lookup(query: q, qty: Double(quantity) ?? 100, unit: massUnit(unit) ?? "g")
            guard q == searchText.trimmingCharacters(in: .whitespacesAndNewlines) else { return }
            results = found
            errorMessage = found.isEmpty ? "No foods found for “\(q)”." : nil
        } catch is CancellationError {
            // superseded by a newer keystroke
        } catch {
            errorMessage = error.localizedDescription
        }
    }

    /// Autofills every field from a lookup hit, then fetches the full portion list.
    func select(_ result: LookupResult, using api: APIClient) async {
        selected = result
        name = [result.brand, result.name].compactMap { $0 }.filter { !$0.isEmpty }.joined(separator: " ")
        quantity = result.servingQty.clean
        unit = result.servingUnit
        apply(result.macros)
        results = []
        searchText = ""

        if let fdcId = result.fdcId,
           let detail = try? await api.lookupDetail(fdcId: fdcId, qty: result.servingQty, unit: result.servingUnit) {
            selected = detail
        }
    }

    /// Recomputes macros after the quantity or unit changes.
    func portionChanged(using api: APIClient) async {
        guard let selected, let qty = Double(quantity), qty > 0 else { return }
        if let local = PortionMath.macros(per100g: selected.per100g, qty: qty, unit: unit, portions: selected.portions ?? []) {
            apply(local)
        } else if let fdcId = selected.fdcId,
                  let detail = try? await api.lookupDetail(fdcId: fdcId, qty: qty, unit: unit) {
            apply(detail.macros)
        }
    }

    func save(using api: APIClient) async throws -> FoodEntry {
        let input = FoodEntryInput(
            name: name.trimmingCharacters(in: .whitespaces),
            calories: Double(calories) ?? 0,
            protein: Double(protein) ?? 0,
            carbs: Double(carbs) ?? 0,
            fat: Double(fat) ?? 0,
            servingQty: Double(quantity) ?? 1,
            servingUnit: unit,
            date: day,
            fdcId: selected?.fdcId ?? existing?.fdcId
        )
        if let existing {
            return try await api.updateFood(id: existing.id, input)
        }
        return try await api.addFood(input)
    }

    private func apply(_ m: Macros) {
        calories = m.calories.kcalText
        protein = m.protein.gramsText
        carbs = m.carbs.gramsText
        fat = m.fat.gramsText
    }

    private func massUnit(_ u: String) -> String? {
        PortionMath.massUnits[u.lowercased()] != nil ? u.lowercased() : nil
    }
}

extension Double {
    /// "100" rather than "100.0", but keeps "1.5".
    var clean: String {
        self == rounded() ? String(Int(self)) : String(format: "%g", self)
    }
}
