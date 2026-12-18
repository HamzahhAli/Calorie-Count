import SwiftUI

/// Add or edit a food. Searching USDA autofills name, portion and macros.
struct FoodFormView: View {
    @Environment(SessionStore.self) private var session
    @Environment(\.dismiss) private var dismiss
    @State var model: FoodFormModel
    var onSaved: () -> Void

    @State private var isSaving = false
    @State private var saveError: String?

    var body: some View {
        NavigationStack {
            Form {
                Section {
                    TextField("Search foods (e.g. banana, greek yogurt)", text: $model.searchText)
                        .autocorrectionDisabled()
                        .submitLabel(.search)
                    if model.isSearching {
                        HStack { ProgressView(); Text("Searching…").foregroundStyle(.secondary) }
                    }
                    ForEach(model.results) { result in
                        Button {
                            Task { await model.select(result, using: session.api) }
                        } label: {
                            LookupRow(result: result)
                        }
                        .buttonStyle(.plain)
                    }
                    if let error = model.errorMessage {
                        Text(error).font(.footnote).foregroundStyle(.secondary)
                    }
                } header: {
                    Text("Look up")
                } footer: {
                    Text("Nutrition data from USDA FoodData Central.")
                }

                Section("Food") {
                    TextField("Name", text: $model.name)
                    HStack {
                        TextField("Amount", text: $model.quantity)
                            .keyboardType(.decimalPad)
                        Picker("Unit", selection: $model.unit) {
                            ForEach(model.unitOptions, id: \.self) { Text($0) }
                        }
                        .labelsHidden()
                    }
                }

                Section("Nutrition") {
                    NumberField(label: "Calories", unit: "kcal", text: $model.calories)
                    NumberField(label: "Protein", unit: "g", text: $model.protein)
                    NumberField(label: "Carbs", unit: "g", text: $model.carbs)
                    NumberField(label: "Fat", unit: "g", text: $model.fat)
                }

                if let saveError {
                    Section { Text(saveError).foregroundStyle(.red) }
                }
            }
            .navigationTitle(model.existing == nil ? "Add food" : "Edit food")
            .navigationBarTitleDisplayMode(.inline)
            .toolbar {
                ToolbarItem(placement: .cancellationAction) {
                    Button("Cancel") { dismiss() }
                }
                ToolbarItem(placement: .confirmationAction) {
                    if isSaving {
                        ProgressView()
                    } else {
                        Button("Save") { Task { await save() } }
                            .disabled(!model.canSave)
                    }
                }
            }
            // Debounced search as the user types.
            .task(id: model.searchText) {
                try? await Task.sleep(for: .milliseconds(350))
                guard !Task.isCancelled else { return }
                await model.search(using: session.api)
            }
            .onChange(of: model.quantity) { Task { await model.portionChanged(using: session.api) } }
            .onChange(of: model.unit) { Task { await model.portionChanged(using: session.api) } }
        }
    }

    private func save() async {
        isSaving = true
        defer { isSaving = false }
        do {
            _ = try await model.save(using: session.api)
            onSaved()
            dismiss()
        } catch APIError.unauthorized {
            session.handleUnauthorized()
        } catch {
            saveError = error.localizedDescription
        }
    }
}

private struct NumberField: View {
    let label: String
    let unit: String
    @Binding var text: String

    var body: some View {
        HStack {
            Text(label)
            Spacer()
            TextField("0", text: $text)
                .keyboardType(.decimalPad)
                .multilineTextAlignment(.trailing)
                .frame(maxWidth: 100)
            Text(unit).foregroundStyle(.secondary).frame(width: 36, alignment: .leading)
        }
    }
}

private struct LookupRow: View {
    let result: LookupResult

    var body: some View {
        VStack(alignment: .leading, spacing: 2) {
            Text(result.name).lineLimit(2)
            HStack(spacing: 6) {
                if let brand = result.brand, !brand.isEmpty { Text(brand) }
                Text("\(result.calories.kcalText) kcal per \(result.servingQty.clean) \(result.servingUnit)")
            }
            .font(.caption)
            .foregroundStyle(.secondary)
        }
        .contentShape(Rectangle())
    }
}
