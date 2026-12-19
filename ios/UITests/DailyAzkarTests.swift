import XCTest

final class DailyAzkarTests: XCTestCase {
    func testReadingPositionRestoresAndEveningIsIndependent() {
        continueAfterFailure = false
        let app = XCUIApplication()
        func field(_ id: String) -> XCUIElement {
            app.descendants(matching: .any).matching(identifier: id).firstMatch
        }
        func launch(_ period: String) {
            app.launchArguments = ["-qa_screen", "azkar_" + period, "-qa_lang", "ru", "-qa_demo", "1", "-online_times", "NO"]
            app.launch()
            XCTAssertTrue(field("azkar_position").waitForExistence(timeout: 20), String(app.debugDescription.prefix(2100)))
            XCTAssertTrue(field("azkar_marked").label.contains("Отмечено"))
            let shot = XCTAttachment(screenshot: app.screenshot())
            shot.name = "Azkar_" + period
            shot.lifetime = .keepAlways
            add(shot)
        }
        launch("morning")
        let first = field("azkar_title").label
        let start = field("azkar_position").label
        let next = field("azkar_next")
        for _ in 0..<6 where !next.isHittable { app.swipeUp() }
        XCTAssertTrue(next.isHittable)
        next.tap()
        let newPosition = field("azkar_position").label
        XCTAssertNotEqual(start, newPosition)
        let second = field("azkar_title").label
        XCTAssertNotEqual(first, second)
        app.terminate()
        launch("evening")
        XCTAssertEqual(field("azkar_position").label, start)
        XCTAssertNotEqual(field("azkar_title").label, first)
        app.terminate()
        launch("morning")
        XCTAssertEqual(field("azkar_title").label, second)
        XCTAssertEqual(field("azkar_position").label, newPosition)
    }
}
