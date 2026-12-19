import XCTest

final class FocusTasbihTests: XCTestCase {
    private func launch(_ screen: String) -> XCUIApplication {
        let app = XCUIApplication()
        app.launchArguments = ["-qa_screen", screen, "-qa_lang", "ru", "-qa_demo", "1", "-online_times", "NO"]
        app.launch()
        return app
    }

    func testFocusTimerPersistsAcrossLaunch() {
        continueAfterFailure = false
        let app = launch("focus")
        if app.buttons["focus_end"].exists { app.buttons["focus_end"].tap() }
        let start = app.buttons["focus_start"]
        XCTAssertTrue(start.waitForExistence(timeout: 10))
        start.tap()
        let clock = app.descendants(matching: .any).matching(identifier: "focus_time_remaining").firstMatch
        func seconds() -> Int {
            guard clock.waitForExistence(timeout: 8) else {
                XCTFail("No countdown after Start: " + app.debugDescription)
                return 0
            }
            let fields = clock.label.split(separator: ":").compactMap { Int($0) }
            XCTAssertEqual(fields.count, 2, clock.label)
            return fields.count == 2 ? fields[0] * 60 + fields[1] : 0
        }
        let first = seconds()
        XCTAssertGreaterThan(first, 0)
        let shot = XCTAttachment(screenshot: app.screenshot())
        shot.name = "Focus_running"
        shot.lifetime = .keepAlways
        add(shot)
        app.terminate()
        app.launch()
        let stop = app.buttons["focus_end"]
        XCTAssertTrue(stop.waitForExistence(timeout: 10))
        let resumed = seconds()
        XCTAssertGreaterThan(resumed, 0)
        XCTAssertLessThan(resumed, first)
        stop.tap()
        XCTAssertTrue(start.waitForExistence(timeout: 5))
    }

    func testTasbihTapAndDownwardSwipeEachCountOnce() throws {
        continueAfterFailure = false
        let app = launch("tasbih")
        let settings = app.buttons["tasbih_settings"]
        XCTAssertTrue(settings.waitForExistence(timeout: 10))
        let beads = app.webViews.buttons.matching(NSPredicate(format: "label BEGINSWITH %@", "Коснитесь бусин")).firstMatch
        XCTAssertTrue(beads.waitForExistence(timeout: 12))

        func readCount() throws -> Int {
            settings.tap()
            let count = app.descendants(matching: .any).matching(identifier: "tasbih_count").firstMatch
            XCTAssertTrue(count.waitForExistence(timeout: 5))
            let n = try XCTUnwrap((count.value as? String).flatMap(Int.init))
            app.buttons["Готово"].tap()
            XCTAssertTrue(settings.waitForExistence(timeout: 5))
            return n
        }

        let before = try readCount()
        let point = app.coordinate(withNormalizedOffset: CGVector(dx: 0.19, dy: 0.46))
        point.tap()
        point.press(forDuration: 0.08, thenDragTo: app.coordinate(withNormalizedOffset: CGVector(dx: 0.19, dy: 0.72)))
        XCTAssertEqual(try readCount(), before + 2)
    }
}
