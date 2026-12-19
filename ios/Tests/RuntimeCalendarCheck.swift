import Foundation

/// Runs against a disposable macOS app bundle, using the same Store, resources,
/// cache readers, schedule and city switches as the iPhone app.
@main
struct RuntimeCalendarCheck {
    @MainActor static func main() throws {
        precondition(Bundle.main.bundleIdentifier == "com.zikrtime.audit.runtime")
        let d = UserDefaults.standard
        d.removePersistentDomain(forName: "com.zikrtime.audit.runtime")
        defer { d.removePersistentDomain(forName: "com.zikrtime.audit.runtime") }
        let catalog = CityCatalog.shared
        precondition(catalog.cities.count == 146)
        let lookup = Dictionary(uniqueKeysWithValues: catalog.cities.map { ($0.id, $0.city("ru")) })

        // Migrating an older install repairs stale coordinates only for catalog selections.
        var old = lookup["jalal_abad"]!
        old.latitude += 0.1
        d.set(try JSONEncoder().encode(old), forKey: "city")
        d.set("KARACHI", forKey: "method")
        let s = Store.shared
        precondition(s.city.id == "jalal_abad" && s.city.latitude == lookup["jalal_abad"]!.latitude)
        precondition(s.method == .karachi && !s.preferRegional)
        let gps = City(id: nil, name: "GPS", latitude: 55.7604, longitude: 37.6007)
        s.city = gps
        precondition(Store(defaults: d).city == gps)
        s.city = lookup["jalal_abad"]!
        s.preferRegional = true
        s.method = .mwl
        s.madhab = .hanafi
        s.onlineTimes = false
        let bad = ["2026-12-19": [0, 60, 120, 180, 240, 300]]
        d.set(try JSONEncoder().encode(bad), forKey: "regional2_grozny_2026-12")
        let december = LocalDay(key: "2026-12-19")!
        s.city = lookup["grozny"]!
        let original = PrayerSchedule.times(for: december)
        precondition(RegionalPrayer.shared.day(december) != nil && RegionalPrayer.shared.loadedAt(december) == nil)
        s.setAdjustment(.asr, 3)
        s.city = .moscow
        precondition(s.adjustment(.asr) == 0 && RegionalPrayer.shared.day(december) == nil)
        s.alternatePublisher = true
        precondition(RegionalPrayer.shared.day(december) != nil)
        precondition(RegionalPrayer.shared.day(LocalDay(key: "2027-01-01")!) == nil)
        s.city = lookup["grozny"]!
        precondition(!s.alternatePublisher && s.adjustment(.asr) == 3)
        precondition(PrayerSchedule.times(for: december)[.asr] == original[.asr]?.addingTimeInterval(180))
        s.setAdjustment(.asr, 0)
        s.city = .moscow
        precondition(s.alternatePublisher)
        s.alternatePublisher = false

        let anchors = ["2026-03-16", "2026-05-01", "2026-06-12", "2026-11-20",
                       "2026-03-08", "2026-03-29", "2026-06-21", "2026-10-25", "2026-11-01",
                       "2026-12-19", "2026-12-31", "2027-01-01", "2027-03-27", "2027-06-21", "2028-02-29"]
        let selected = Set(anchors)
        let url = URL(fileURLWithPath: CommandLine.arguments[1])
        var expected: [String: [String]] = [:]
        for line in try String(contentsOf: url, encoding: .utf8).split(separator: "\n").dropFirst() {
            let f = line.split(separator: ",")
            if selected.contains(String(f[1])) { expected[String(f[0]) + String(f[1])] = f.dropFirst(4).prefix(6).map(String.init) }
        }
        var events = 0, midnights = 0
        for e in catalog.cities {
            s.city = e.city("ru")
            var cal = Calendar(identifier: .gregorian)
            cal.timeZone = PrayerSchedule.zone
            for key in anchors {
                let date = LocalDay(key: key)!
                let midnight = date.start(in: cal.timeZone)
                let day = PrayerSchedule.times(for: date)
                let values = Prayer.allCases.compactMap { day[$0] }
                let actual = values.map { at in
                    String(format: "%02d:%02d", cal.component(.hour, from: at), cal.component(.minute, from: at))
                }
                precondition(actual == expected[e.id + key], "Actual schedule differs from Swift export " + e.id + key)
                let candidates = (-2...2).flatMap { offset -> [Date] in
                    let times = PrayerSchedule.times(for: date.adding(days: offset))
                    return Prayer.obligatory.compactMap { times[$0] }
                }.sorted()
                for delta in [-1, 0, 1] {
                    let clock = midnight.addingTimeInterval(Double(delta))
                    precondition(PrayerSchedule.next(after: clock).time == candidates.first { $0 > clock })
                    precondition(PrayerSchedule.previousStart(before: clock) == candidates.last { $0 <= clock })
                    midnights += 1
                }
                for p in Prayer.obligatory {
                    let event = day[p]!
                    let utc = PrayerSchedule.triggerComponents(event)
                    precondition(utc.date == event && utc.timeZone?.secondsFromGMT() == 0)
                    for delta in [-1, 0, 1] {
                        let clock = event.addingTimeInterval(Double(delta))
                        let upcoming = PrayerSchedule.next(after: clock).time
                        precondition(upcoming == candidates.first { $0 > clock }, "Boundary \(e.id) \(key) \(p)")
                        events += 1
                    }
                }
            }
        }
        print("Runtime calendar: \(catalog.cities.count) catalog selections, \(midnights) midnight checks, \(events) exact-event checks.")
    }
}
