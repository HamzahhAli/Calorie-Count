import XCTest
@testable import CalorieCount

final class ModelDecodingTests: XCTestCase {
    func testDecodesFoodEntrySnakeCase() throws {
        let json = """
        {"id": 7, "name": "Banana", "calories": 105.0, "protein": 1.3, "carbs": 27.0, "fat": 0.4,
         "serving_qty": 1, "serving_unit": "medium", "date": "2026-12-18", "fdc_id": 173944,
         "created_at": "2026-12-18T08:00:00Z"}
        """.data(using: .utf8)!
        let entry = try APIClient.decoder.decode(FoodEntry.self, from: json)
        XCTAssertEqual(entry.servingUnit, "medium")
        XCTAssertEqual(entry.fdcId, 173944)
        XCTAssertEqual(entry.calories, 105)
    }

    func testDecodesLookupWithPer100gAndPortions() throws {
        let json = """
        [{"fdc_id": 1, "name": "Rice, white, cooked", "brand": null, "data_type": "SR Legacy",
          "calories": 130, "protein": 2.7, "carbs": 28.2, "fat": 0.3, "serving_qty": 100, "serving_unit": "g",
          "per_100g": {"calories": 130, "protein": 2.7, "carbs": 28.2, "fat": 0.3},
          "portions": [{"label": "cup", "grams": 158}]}]
        """.data(using: .utf8)!
        let results = try APIClient.decoder.decode([LookupResult].self, from: json)
        XCTAssertEqual(results.first?.per100g?.calories, 130)
        XCTAssertEqual(results.first?.portions?.first?.label, "cup")
    }

    func testEncodesInputAsSnakeCase() throws {
        let input = FoodEntryInput(name: "Egg", calories: 72, protein: 6.3, carbs: 0.4, fat: 4.8,
                                   servingQty: 1, servingUnit: "large", date: "2026-12-18", fdcId: 42)
        let data = try APIClient.encoder.encode(input)
        let obj = try XCTUnwrap(JSONSerialization.jsonObject(with: data) as? [String: Any])
        XCTAssertEqual(obj["serving_unit"] as? String, "large")
        XCTAssertEqual(obj["fdc_id"] as? Int, 42)
    }

    func testSummaryProgress() throws {
        let json = """
        {"date": "2026-12-18", "total_calories": 1500, "total_protein": 80, "total_carbs": 150,
         "total_fat": 50, "daily_limit": 2000, "remaining": 500}
        """.data(using: .utf8)!
        let s = try APIClient.decoder.decode(DaySummary.self, from: json)
        XCTAssertEqual(s.progress ?? 0, 0.75, accuracy: 0.0001)
        XCTAssertEqual(s.foodGoal?.percent, 75)
        XCTAssertEqual(s.foodGoal?.detailText, "75% · 500 kcal left")
        XCTAssertNil(s.fitnessProgress, "no fitness fields from older backends")
    }

    func testSummaryFitnessProgress() throws {
        let json = """
        {"date": "2026-12-18", "total_calories": 2200, "total_protein": 80, "total_carbs": 150,
         "total_fat": 50, "daily_limit": 2000, "remaining": -200,
         "fitness_goal": 500, "total_burned": 320.5}
        """.data(using: .utf8)!
        let s = try APIClient.decoder.decode(DaySummary.self, from: json)
        XCTAssertEqual(s.foodGoal?.detailText, "110% · 200 kcal over")
        XCTAssertEqual(s.foodGoal?.isOver, true)
        let fit = try XCTUnwrap(s.fitnessProgress)
        XCTAssertEqual(fit.percent, 64)
        XCTAssertEqual(fit.detailText, "64% · 180 kcal left")
        XCTAssertTrue(fit.overIsGood)
    }

    func testPortionMath() {
        let per100g = Macros(calories: 130, protein: 2.7, carbs: 28.2, fat: 0.3)
        let cup = PortionMath.macros(per100g: per100g, qty: 1, unit: "cup", portions: [Portion(label: "cup", grams: 158)])
        XCTAssertEqual(cup?.calories ?? 0, 205.4, accuracy: 0.01)
        let oz = PortionMath.macros(per100g: per100g, qty: 2, unit: "oz", portions: [])
        XCTAssertEqual(oz?.calories ?? 0, 73.7, accuracy: 0.1)
        XCTAssertNil(PortionMath.macros(per100g: per100g, qty: 1, unit: "slice", portions: []))
    }

    func testDRFErrorMessages() {
        let detail = #"{"detail": "Invalid token."}"#.data(using: .utf8)!
        XCTAssertEqual(APIError.message(from: detail, status: 401), "Invalid token.")
        let fields = #"{"username": ["A user with that username already exists."]}"#.data(using: .utf8)!
        XCTAssertEqual(APIError.message(from: fields, status: 400), "username: A user with that username already exists.")
    }

    func testRequestKeepsTrailingSlashAndToken() throws {
        let client = APIClient(baseURL: URL(string: "http://127.0.0.1:8000")!, token: "abc")
        let req = try client.makeRequest("GET", "api/foods/", query: ["date": "2026-12-18"])
        XCTAssertEqual(req.url?.absoluteString, "http://127.0.0.1:8000/api/foods/?date=2026-12-18")
        XCTAssertEqual(req.value(forHTTPHeaderField: "Authorization"), "Token abc")
    }
}
