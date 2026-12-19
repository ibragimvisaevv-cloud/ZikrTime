import XCTest

private class CalendarScreen {
    let app = XCUIApplication()
    var home: XCUIElement { app.buttons["home_city"] }
    var search: XCUIElement { app.textFields.firstMatch }
    var source: XCUIElement { field("schedule_source") }
    var place: XCUIElement { field("schedule_place") }

    func field(_ id: String) -> XCUIElement { app.descendants(matching: .any).matching(identifier: id).firstMatch }

    func launch(_ screen: String, seed: Bool = true) {
        app.launchArguments = ["-qa_screen", screen, "-qa_lang", "ru", "-online_times", "NO"]
        if seed { app.launchArguments += ["-qa_demo", "1"] }
        app.launch()
    }

    func select(_ id: String) throws {
        XCTAssertTrue(search.waitForExistence(timeout: 25), String(app.debugDescription.prefix(3200)))
        let button = field("city_" + id)
        do {
            // The previous view may still be resigning first responder after a picker return.
            // Wait for the keyboard before entering search text. A hardware keyboard may be
            // connected; in that case, reveal the original city row directly.
            let keyboard = app.keyboards.firstMatch
            search.tap()
            if !keyboard.waitForExistence(timeout: 3) { search.tap() }
            if keyboard.waitForExistence(timeout: 3) {
                search.typeText(id)
            } else {
                for _ in 0..<18 {
                    if button.isHittable { break }
                    if button.frame.midY > app.frame.midY { app.swipeUp() } else { app.swipeDown() }
                }
            }
        }
        XCTAssertTrue(button.waitForExistence(timeout: 20), id + String(app.debugDescription.prefix(2100)))
        let local = button.label
        button.tap()
        XCTAssertTrue(place.waitForExistence(timeout: 20), id + String(app.debugDescription.prefix(2100)))
        // Take all six times and the source from the same frame.
        var stack = [try app.snapshot()]
        var fields: [String: String] = [:]
        while let item = stack.popLast() {
            if item.identifier.hasPrefix("schedule_") { fields[item.identifier] = item.label }
            stack.append(contentsOf: item.children)
        }
        let name = try XCTUnwrap(fields["schedule_place"], id)
        let origin = try XCTUnwrap(fields["schedule_source"], id)
        XCTAssertTrue(local.contains(name) && !name.isEmpty, id + " " + name)
        XCTAssertFalse(origin.isEmpty, id)
        let names = ["fajr", "sunrise", "dhuhr", "asr", "maghrib", "isha"]
        let times = try names.map { key -> String in
            let label = try XCTUnwrap(fields["schedule_prayer_" + key], id)
            XCTAssertTrue(label.contains(":"), id + " " + key + " " + label)
            return label
        }
        print("IOS_CITY_OK|\(id)|\(name)|\(origin)|\(times.joined(separator: ","))|\(ISO8601DateFormatter().string(from: Date()))")
    }

    func returnToPicker() {
        let back = app.buttons["city_reselect"]
        if !back.isHittable { app.swipeUp() }
        back.tap()
        XCTAssertTrue(search.waitForExistence(timeout: 20), String(app.debugDescription.prefix(3000)))
    }
}

final class CalendarJourneyTests: XCTestCase {
    func testChechenCalendarCycle() throws {
        continueAfterFailure = false
        let ui = CalendarScreen()
        ui.launch("city")
        for id in ["grozny", "gudermes", "moscow", "grozny"] {
            try ui.select(id)
            let shot = XCTAttachment(screenshot: ui.app.screenshot())
            shot.name = id + "_calendar"
            shot.lifetime = .keepAlways
            add(shot)
            if id != "moscow", Calendar.current.component(.year, from: Date()) == 2026 {
                XCTAssertTrue(ui.source.label.contains("ДУМ ЧР"), ui.source.label)
                XCTAssertTrue(ui.field("schedule_link").exists)
            }
            ui.returnToPicker()
        }
    }

    func testCityProfilesPersistWithoutConnectivity() throws {
        continueAfterFailure = false
        let ui = CalendarScreen()
        func shot(_ title: String) {
            let item = XCTAttachment(screenshot: ui.app.screenshot())
            item.name = title
            item.lifetime = .keepAlways
            add(item)
        }
        func choose(_ id: String) {
            let change = ui.app.buttons["schedule_change"]
            if !change.isHittable { ui.app.swipeUp() }
            change.tap()
            let button = ui.field("select_" + id)
            XCTAssertTrue(button.waitForExistence(timeout: 8))
            button.tap()
            XCTAssertTrue(button.waitForNonExistence(timeout: 12), String(ui.app.debugDescription.prefix(3200)))
            XCTAssertTrue(ui.source.waitForExistence(timeout: 12))
        }
        ui.launch("city")
        XCTAssertTrue(ui.search.waitForExistence(timeout: 25), String(ui.app.debugDescription.prefix(3200)))
        shot("01_City_search")
        try ui.select("grozny")
        shot("02_Grozny")
        ui.returnToPicker()
        try ui.select("london")
        let first = ui.source.label
        XCTAssertTrue(first.contains("Mithl 1"), first)
        shot("03_London_published")
        choose("alternative")
        XCTAssertTrue(ui.source.label.contains("Mithl 2"), ui.source.label)
        shot("04_London_alternative")
        choose("calculated")
        XCTAssertTrue(ui.source.label.contains("Расчёт"), ui.source.label)
        shot("05_London_calculated")
        ui.app.terminate()
        ui.launch("city", seed: false)
        try ui.select("kazan")
        XCTAssertTrue(ui.source.label.contains("Татарстан"), ui.source.label)
        shot("06_Kazan")
        ui.returnToPicker()
        try ui.select("london")
        XCTAssertTrue(ui.source.label.contains("Расчёт"), ui.source.label)
        choose("primary")
        XCTAssertEqual(ui.source.label, first)
        let done = ui.app.buttons["city_done"]
        if !done.isHittable { ui.app.swipeUp() }
        done.tap()
        ui.app.terminate()
        ui.launch("home", seed: false)
        XCTAssertTrue(ui.home.waitForExistence(timeout: 10))
        XCTAssertTrue(ui.home.label.contains("Лондон"), ui.home.label)
        let homeTimes = ["fajr", "sunrise", "dhuhr", "asr", "maghrib", "isha"].map {
            ui.field("home_prayer_" + $0).label
        }
        XCTAssertTrue(homeTimes.allSatisfy { $0.contains(":") })
        let source = ui.field("home_source").label
        XCTAssertTrue(source.contains("Mithl 1"), source)
        print("IOS_CITY_OK|london|\(ui.home.label)|\(source)|\(homeTimes.joined(separator: ","))|\(ISO8601DateFormatter().string(from: Date()))")
        shot("07_London_home")
        ui.home.tap()
        XCTAssertTrue(ui.search.waitForExistence(timeout: 25), String(ui.app.debugDescription.prefix(3200)))
    }
}

final class CalendarCoverageTests: XCTestCase {
    private func runCities(_ ids: [String]) throws {
        continueAfterFailure = false
        let ui = CalendarScreen()
        ui.launch("city")
        for id in ids {
            try ui.select(id)
            let item = XCTAttachment(screenshot: ui.app.screenshot())
            item.name = "calendar_" + id
            item.lifetime = .keepAlways
            add(item)
            ui.returnToPicker()
        }
    }

    func testRemaining01() throws { try runCities(["abakan","andijan","arkhangelsk","baku","barnaul","belgorod","bryansk","bukhara","cairo"]) }
    func testRemaining02() throws { try runCities(["cherkessk","chita","dubai","elista","fergana","ganja","gorno_altaysk","irkutsk","ivanovo"]) }
    func testRemaining03() throws { try runCities(["kaliningrad","kaluga","khanty_mansiysk","kostroma","krasnodar","krasnoyarsk","kursk","kyzyl","lipetsk"]) }
    func testRemaining04() throws { try runCities(["magadan","magas","maykop","namangan","nazran","novosibirsk","nukus","omsk","orel"]) }
    func testRemaining05() throws { try runCities(["petropavlovsk_kamchatsky","petrozavodsk","pskov","qarshi","ryazan","samarkand","saransk","smolensk","stavropol"]) }
    func testRemaining06() throws { try runCities(["sumgait","syktyvkar","tambov","tashkent","tomsk","tula","tver","ulan_ude","urgench"]) }
    func testRemaining07() throws { try runCities(["velikiy_novgorod","vladikavkaz","vladivostok","vologda","voronezh","yakutsk","yaroslavl"]) }

    func testRegion01() throws { try runCities(["abakan","agidel","aktobe","almaty","amsterdam","anadyr","andijan","ankara","arkhangelsk","astana","astrakhan","atyrau","baku","barnaul","baymak"]) }
    func testRegion02() throws { try runCities(["belebey","belgorod","beloretsk","berlin","birobidzhan","birsk","bishkek","blagoveshchensk","blagoveshchensk_rb","bokhtar","bryansk","bukhara","bursa","cairo","cheboksary"]) }
    func testRegion03() throws { try runCities(["chelyabinsk","cherkessk","chita","davlekanovo","derbent","dubai","dushanbe","elista","fergana","ganja","gorno_altaysk","grozny","gudermes","irkutsk","ishimbay"]) }
    func testRegion04() throws { try runCities(["istanbul","istaravshan","ivanovo","izhevsk","jalal_abad","kaliningrad","kaluga","karaganda","karakol","kazan","kemerovo","khabarovsk","khanty_mansiysk","khasavyurt","khorog"]) }
    func testRegion05() throws { try runCities(["khujand","kirov","kostroma","krasnodar","krasnoyarsk","kulob","kumertau","kurgan","kursk","kyzyl","lipetsk","london","magadan","magas","makhachkala"]) }
    func testRegion06() throws { try runCities(["maykop","mecca","medina","meleuz","mezhgorye","moscow","murmansk","nalchik","namangan","naryan_mar","nazran","neftekamsk","new_york","nizhny_novgorod","novosibirsk"]) }
    func testRegion07() throws { try runCities(["nukus","oktyabrsky_rb","omsk","orel","orenburg","osh","paris","penza","perm","petropavlovsk_kamchatsky","petrozavodsk","pskov","qarshi","rostov_on_don","ryazan"]) }
    func testRegion08() throws { try runCities(["saint_petersburg","salavat","salekhard","samara","samarkand","saransk","saratov","shymkent","sibay","smolensk","stavropol","sterlitamak","sumgait","syktyvkar","tambov"]) }
    func testRegion09() throws { try runCities(["taraz","tashkent","tomsk","tula","turkistan","tuymazy","tver","tyumen","uchaly","ufa","ulan_ude","ulyanovsk","urgench","velikiy_novgorod","vladikavkaz"]) }
    func testRegion10() throws { try runCities(["vladimir","vladivostok","volgograd","vologda","voronezh","yakutsk","yanaul","yaroslavl","yekaterinburg","yoshkar_ola","yuzhno_sakhalinsk"]) }
}
