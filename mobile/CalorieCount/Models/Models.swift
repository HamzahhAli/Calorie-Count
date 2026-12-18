import Foundation

// Shapes match the Django REST API in HamzahhAli/Calorie-Count.
// JSON keys are snake_case on the wire; APIClient converts them automatically
// (e.g. `serving_qty` <-> `servingQty`, `per_100g` <-> `per100g`, `fdc_id` <-> `fdcId`).

struct User: Codable, Equatable {
    let id: Int
    let username: String
    let email: String?
}

struct AuthResponse: Decodable {
    let token: String
    let user: User
}

struct Credentials: Encodable {
    let username: String
    let password: String
    var email: String? = nil
}

struct Macros: Codable, Equatable, Hashable {
    var calories: Double
    var protein: Double
    var carbs: Double
    var fat: Double

    static let zero = Macros(calories: 0, protein: 0, carbs: 0, fat: 0)

    func scaled(by factor: Double) -> Macros {
        Macros(calories: calories * factor, protein: protein * factor,
               carbs: carbs * factor, fat: fat * factor)
    }
}

struct FoodEntry: Codable, Identifiable, Equatable, Hashable {
    let id: Int
    var name: String
    var calories: Double
    var protein: Double
    var carbs: Double
    var fat: Double
    var servingQty: Double
    var servingUnit: String
    var date: String
    var fdcId: Int?
    var createdAt: String?
}

/// Body for POST /api/foods/ and PATCH /api/foods/{id}/.
struct FoodEntryInput: Encodable, Equatable {
    var name: String
    var calories: Double
    var protein: Double
    var carbs: Double
    var fat: Double
    var servingQty: Double
    var servingUnit: String
    var date: String
    var fdcId: Int?
}

struct DailyLimit: Codable, Equatable {
    var dailyLimit: Double
}

struct DaySummary: Codable, Identifiable, Equatable {
    var id: String { date }
    let date: String
    let totalCalories: Double
    let totalProtein: Double
    let totalCarbs: Double
    let totalFat: Double
    let dailyLimit: Double?
    let remaining: Double?

    /// 0...1+ share of the limit eaten; nil when no limit is set.
    var progress: Double? {
        guard let limit = dailyLimit, limit > 0 else { return nil }
        return totalCalories / limit
    }
}

struct Portion: Codable, Equatable, Hashable {
    let label: String
    let grams: Double
}

/// One hit from GET /api/lookup/ (USDA FoodData Central, proxied by the backend).
struct LookupResult: Codable, Identifiable, Equatable, Hashable {
    var id: String { fdcId.map(String.init) ?? "\(name)|\(brand ?? "")" }
    let fdcId: Int?
    let name: String
    let brand: String?
    let dataType: String?
    let calories: Double
    let protein: Double
    let carbs: Double
    let fat: Double
    let servingQty: Double
    let servingUnit: String
    let per100g: Macros?
    let portions: [Portion]?

    var macros: Macros { Macros(calories: calories, protein: protein, carbs: carbs, fat: fat) }

    // `.convertFromSnakeCase` turns "per_100g" into "per100G" (Foundation capitalizes
    // the letter after the digits), so that key has to be spelled out here.
    enum CodingKeys: String, CodingKey {
        case fdcId, name, brand, dataType, calories, protein, carbs, fat, servingQty, servingUnit, portions
        case per100g = "per100G"
    }
}

/// Converts a quantity + unit to grams, using USDA portions for labels like "cup".
enum PortionMath {
    static let massUnits: [String: Double] = ["g": 1, "kg": 1000, "oz": 28.349523125, "lb": 453.59237]

    static func grams(qty: Double, unit: String, portions: [Portion]) -> Double? {
        let key = unit.lowercased()
        if let perUnit = massUnits[key] { return qty * perUnit }
        if let portion = portions.first(where: { $0.label.lowercased() == key }) {
            return qty * portion.grams
        }
        return nil
    }

    /// Macros for a portion, computed locally from per-100g values when possible.
    static func macros(per100g: Macros?, qty: Double, unit: String, portions: [Portion]) -> Macros? {
        guard let per100g, let g = grams(qty: qty, unit: unit, portions: portions) else { return nil }
        return per100g.scaled(by: g / 100)
    }
}
