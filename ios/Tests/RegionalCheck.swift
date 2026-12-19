import Foundation

@main
struct RegionalCheck {
    static func main() throws {
        let assets = URL(fileURLWithPath: CommandLine.arguments[1]).appendingPathComponent("ios/CalendarAssets")
        let base = try CityCatalog.parse(Data(contentsOf: assets.appendingPathComponent("cities.json")))
        let catalog = try base.addingRegions(String(contentsOf: assets.appendingPathComponent("cities_ru_regions.tsv"), encoding: .utf8))
        precondition(Set(catalog.cities.map(\.id)).count == catalog.cities.count)
        precondition(Set(RegionalPrayerSource.sources.keys).isSubset(of: Set(catalog.cities.map(\.id))))
        let files = ["regional", "published-2026"].map { assets.appendingPathComponent("prayer/\($0).tsv") }
        let source = RegionalPrayerSource.sources["grozny"]!
        let rows = source.bundledTable(files: files)
        let date = LocalDay(year: 2026, month: 11, day: 19)
        precondition(rows[date.key] == [337,412,750,877,992,1082])
        precondition(rows["2027-11-19"] == nil)
        let gps = City(id: nil, name: "Грозный", latitude: 43.318, longitude: 45.696)
        precondition(RegionalPrayerSource.match(gps, entries: catalog.cities)?.city == "grozny")
        let distant = City(id: nil, name: "Грозный", latitude: 55.75, longitude: 37.62)
        precondition(RegionalPrayerSource.match(distant, entries: catalog.cities) == nil)
        let times = ["05:37","06:52","12:30","14:37","16:32","18:02"]
        let names = ["fajr","sunrise","dhuhr","asr","maghrib","isha"]
        let gudermes = RegionalPrayerSource.sources["gudermes"]!
        let gudermesRows = gudermes.bundledTable(files: files)
        precondition(rows.count == 365 && gudermesRows == rows)
        precondition(source.url(for: date) == nil && gudermes.url(for: date) == nil)
        precondition(source.publisherURL(date) == gudermes.publisherURL(date))
        precondition(source.publisherURL(date)?.fragment == "page=4")
        let corrections = [
            "2026-03-16": "04:53 06:04 12:30 15:30 18:08 19:35",
            "2026-05-01": "03:23 04:46 12:30 16:02 19:02 20:35",
            "2026-06-12": "02:29 04:11 12:30 16:12 19:42 21:33",
            "2026-11-20": "05:38 06:54 12:30 14:36 16:32 18:01"
        ]
        for (day, value) in corrections {
            precondition(rows[day] == RegionalPrayerSource.parseRow(value.split(separator: " ").map(String.init)))
        }
        let remoteDate = LocalDay(year: 2027, month: 11, day: 19)
        precondition(source.url(for: remoteDate) != nil && gudermes.publisherURL(remoteDate) == nil)
        let month = (1...30).map { day -> [String:String] in
            var v = Dictionary(uniqueKeysWithValues: zip(names, times))
            v["date"] = LocalDay(year: 2027, month: 11, day: day).key
            return v
        }
        func response(_ city: String, _ value: [[String:String]]) throws -> Data {
            try JSONSerialization.data(withJSONObject: ["city": city, "year": 2027, "month": 11, "data": value])
        }
        let full = try response("grozny", month), partial = try response("grozny", Array(month.dropLast())), wrongCity = try response("kazan", month)
        precondition(source.parse(full, month: date) == nil)
        precondition(source.parse(full, month: remoteDate)?[remoteDate.key] == rows[date.key])
        precondition(source.parse(partial, month: remoteDate) == nil && source.parse(wrongCity, month: remoteDate) == nil)
        precondition(RegionalPrayerSource.parseRow(["23:00","01:30","12:00","16:00","23:05","00:35"]) == [1380,90,720,960,1385,35])
        precondition(RegionalPrayerSource.parseRow(["05:00","06:00","12:00","12:00","17:00","20:00"]) == nil)
        for month in [6, 12] {
            let polar = PrayerCalculator.calculation(day: LocalDay(year: 2026, month: month, day: 21),
                latitude: 69, longitude: 33, method: .russia, madhab: .standard, zone: source.zone)
            let times = Prayer.allCases.compactMap { polar.times[$0]?.timeIntervalSince1970 }
            precondition(polar.polar && times.count == 6 && times.allSatisfy(\.isFinite))
            precondition(zip(times, times.dropFirst()).allSatisfy { $0.0 < $0.1 })
        }

        let fm = FileManager.default
        let primary = try fm.contentsOfDirectory(at: assets.appendingPathComponent("prayer"), includingPropertiesForKeys: nil).filter { $0.pathExtension == "tsv" }
        let secondary = try fm.contentsOfDirectory(at: assets.appendingPathComponent("prayer/alternatives"), includingPropertiesForKeys: nil).filter { $0.pathExtension == "tsv" }
        let name = "test." + UUID().uuidString
        let d = UserDefaults(suiteName: name)!
        defer { d.removePersistentDomain(forName: name) }
        d.set("KARACHI", forKey: "method")
        d.set([1, 0, 0, -2, 0, 0], forKey: "adjustments")
        func profile(_ city: City) -> CityPrayerProfile {
            CityPrayerProfile.read(city, entries: catalog.cities, defaults: d, importLegacy: true)
        }
        let migrated = profile(.moscow)
        precondition(migrated.method == .karachi && !migrated.regional && migrated.adjustments[3] == -2)
        precondition(profile(gps).regional && profile(gps).adjustments.allSatisfy { $0 == 0 })
        let custom = CityPrayerProfile(method: .mwl, madhab: .hanafi, regional: true, secondary: true, adjustments: [40,0,0,0,-45,0])
        custom.save(.moscow, defaults: d)
        precondition(profile(.moscow) == custom && custom.adjustments == [30,0,0,0,-30,0])
        precondition(profile(gps).madhab == .standard && !profile(gps).secondary)
        precondition(LocalDay(key: "2027-02-29") == nil && LocalDay(key: "2028-02-29") != nil)
        precondition(LocalDay(key: "2027-13-01") == nil && LocalDay(key: "2026-01-00") == nil)
        precondition(RegionalPrayerSource.sources["kazan"]!.url(for: LocalDay(key: "2027-01-01")!) == nil)
        precondition(RegionalPrayerSource.sources["derbent"]!.url(for: LocalDay(key: "2027-01-01")!) == nil)
        precondition(RegionalPrayerSource.sources["jalal_abad"]!.parameter == "42")
        let dates = (2026...2027).flatMap { year in
            (0..<365).map { LocalDay(year: year, month: 1, day: 1).adding(days: $0) }
        } + (0..<3).map { LocalDay(year: 2028, month: 2, day: 28).adding(days: $0) }
        var publishedCount = 0, secondaryCount = 0, polarCount = 0
        let output = URL(fileURLWithPath: CommandLine.arguments[1]).appendingPathComponent("ci-out")
        try fm.createDirectory(at: output, withIntermediateDirectories: true)
        var csv = "city_id,date,source,zone,fajr,sunrise,dhuhr,asr,maghrib,isha,fajr_shift,sunrise_shift,dhuhr_shift,asr_shift,maghrib_shift,isha_shift,utc_offset_at_noon\n"
        var secondaryCSV = csv
        for e in catalog.cities {
            let city = e.city("ru")
            let pref = CityPrayerProfile.cityDefaults(city, entries: catalog.cities)
            let source = RegionalPrayerSource.match(city, entries: catalog.cities)
            let zone = source?.zone ?? RegionalPrayerSource.cityZone(e.id) ?? e.zone.flatMap { TimeZone(identifier: $0) }
            guard let zone else { fatalError("Missing timezone " + e.id) }
            let table = source?.bundledTable(files: primary) ?? [:]
            let alt = source?.alternative?.bundledTable(files: secondary) ?? [:]
            if !table.isEmpty { precondition(source?.publisherURL(date)?.scheme == "https") }
            var cal = Calendar(identifier: .gregorian)
            cal.timeZone = zone
            func line(_ date: LocalDay, _ kind: String, _ times: [Int], instants: [Date]? = nil) -> String {
                let formatted = times.map { String(format: "%02d:%02d", $0 / 60, $0 % 60) }.joined(separator: ",")
                var shifts = [0, 0, 0, 0, 0, 0]
                if let instants {
                    for (i, event) in instants.enumerated() {
                        let local = LocalDay(event, in: zone)
                        shifts[i] = local == date ? 0 : (local < date ? -1 : 1)
                    }
                } else {
                    if times[0] > times[1] { shifts[0] = -1 }
                    if times[4] > times[5] { shifts[5] = 1 }
                }
                let changes = shifts.map(String.init).joined(separator: ",")
                let offset = zone.secondsFromGMT(for: date.at(hour: 12, minute: 0, in: zone))
                return "\(e.id),\(date.key),\(kind),\(zone.identifier),\(formatted),\(changes),\(offset)\n"
            }
            var previous: Date?
            for date in dates {
                let calc = PrayerCalculator.calculation(day: date, latitude: city.latitude, longitude: city.longitude,
                                                      method: pref.method, madhab: pref.madhab, zone: zone)
                let instants = Prayer.allCases.compactMap { calc.times[$0] }
                precondition(instants.count == 6 && zip(instants, instants.dropFirst()).allSatisfy { $0.0 < $0.1 }, e.id + date.key)
                if let p = previous, p >= instants[0] { fatalError("Isha/Fajr overlap \(e.id) \(date.key)") }
                previous = instants[5]
                if let row = alt[date.key] {
                    secondaryCount += 1
                    secondaryCSV += line(date, "alternative", row)
                }
                if let row = table[date.key] {
                    publishedCount += 1
                    csv += line(date, "published", row)
                } else {
                    if calc.polar { polarCount += 1 }
                    let local = instants.map { cal.component(.hour, from: $0) * 60 + cal.component(.minute, from: $0) }
                    if e.id == "birobidzhan" && date.key == "2027-03-27" {
                        precondition(local.last == 20 * 60 + 59, "Half-minute precision at the catalog boundary")
                    }
                    csv += line(date, calc.polar ? "polar" : "calculated", local, instants: instants)
                }
            }
        }
        func rawRows(_ inputs: [URL]) throws -> Int {
            try inputs.reduce(0) { count, path in
                count + (try String(contentsOf: path, encoding: .utf8)).split(whereSeparator: \.isNewline).count
            }
        }
        try csv.write(to: output.appendingPathComponent("ios-sweep.csv"), atomically: true, encoding: .utf8)
        try secondaryCSV.write(to: output.appendingPathComponent("ios-alternatives.csv"), atomically: true, encoding: .utf8)
        let expected = try rawRows(primary), expectedSecondary = try rawRows(secondary)
        print("Swift sweep \(catalog.cities.count) cities x \(dates.count) days: \(publishedCount)/\(expected) primary, \(secondaryCount)/\(expectedSecondary) secondary, \(polarCount) polar.")
        precondition(publishedCount == expected && secondaryCount == expectedSecondary)
        print("Regional city matching, offline timetable, calendar boundaries and complete-month refresh passed.")
    }
}
