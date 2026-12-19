import Foundation

@MainActor
final class RegionalPrayer {
    static let shared = RegionalPrayer()
    private var lastCity: City?
    private var matched: RegionalPrayerSource?
    private var bundled: [String: RegionalPrayerSource.Month] = [:]
    private let defaults = UserDefaults.standard
    private func files(alternate: Bool) -> [URL] {
        let directory = alternate ? "prayer/alternatives" : "prayer"
        return (Bundle.main.urls(forResourcesWithExtension: "tsv", subdirectory: directory) ?? [])
            .map { $0 as URL }.filter { url in
                let base = url.deletingPathExtension().lastPathComponent
                if alternate { return base.hasPrefix("second-") }
                return base == "regional" || base.hasPrefix("published-") || base.hasPrefix("regional-")
            }
    }
    private var months: [String: RegionalPrayerSource.Month] = [:]

    var primary: RegionalPrayerSource? {
        let city = Store.shared.city
        if lastCity != city {
            lastCity = city
            matched = RegionalPrayerSource.match(city, entries: CityCatalog.shared.cities)
        }
        return matched
    }

    var source: RegionalPrayerSource? {
        Store.shared.alternatePublisher ? primary?.alternative : primary
    }

    private func key(_ source: RegionalPrayerSource, _ day: LocalDay) -> String {
        "regional2_\(source.city)_" + String(format: "%04d-%02d", day.year, day.month)
    }

    private func cached(_ source: RegionalPrayerSource, _ day: LocalDay) -> [Int]? {
        // A yearly feed without a date must never be reused after its published year.
        guard source.url(for: day) != nil else { return nil }
        let k = key(source, day)
        if months[k] == nil {
            if let data = defaults.data(forKey: k),
               let month = try? JSONDecoder().decode(RegionalPrayerSource.Month.self, from: data),
               month.count == day.daysInMonth, month.allSatisfy({ date, row in
                   guard let d = LocalDay(key: date), d.year == day.year, d.month == day.month else { return false }
                   return RegionalPrayerSource.valid(row)
               }) {
                months[k] = month
            } else {
                months[k] = [:]
            }
        }
        return months[k]?[day.key]
    }

    private func values(_ source: RegionalPrayerSource, _ day: LocalDay, alternate: Bool) -> [Int]? {
        if !alternate, let value = cached(source, day) { return value }
        let id = (alternate ? "alt_" : "main_") + source.city
        if bundled[id] == nil {
            bundled = bundled.filter { $0.key.hasSuffix("_" + source.city) }
            bundled[id] = source.bundledTable(files: files(alternate: alternate))
        }
        return bundled[id]?[day.key]
    }

    func available(_ day: LocalDay, alternate: Bool) -> RegionalPrayerSource? {
        guard let source = alternate ? primary?.alternative : primary else { return nil }
        if !alternate, source.city == "moscow", DumrfLive.official(day) != nil { return source }
        return values(source, day, alternate: alternate) != nil ? source : nil
    }

    func loadedAt(_ day: LocalDay) -> Date? {
        guard Store.shared.preferRegional, !Store.shared.alternatePublisher, let source else { return nil }
        if source.city == "moscow", DumrfLive.official(day) != nil { return DumrfLive.updatedAt }
        guard cached(source, day) != nil else { return nil }
        return defaults.object(forKey: key(source, day) + "_at") as? Date
    }

    func day(_ day: LocalDay) -> OnlineTimes.Day? {
        guard Store.shared.preferRegional, let source else { return nil }
        if !Store.shared.alternatePublisher, source.city == "moscow", let official = DumrfLive.official(day) {
            return OnlineTimes.Day(zone: source.zone, times: official)
        }
        guard let minutes = values(source, day, alternate: Store.shared.alternatePublisher) else { return nil }
        let times = Dictionary(uniqueKeysWithValues: zip(Prayer.allCases, minutes).map { ($0.0, (hour: $0.1 / 60, minute: $0.1 % 60)) })
        return OnlineTimes.Day(zone: source.zone, times: times)
    }

    func refresh(source: RegionalPrayerSource, force: Bool, isCurrent: () -> Bool) async -> Bool {
        let today = LocalDay.today(in: source.zone)
        if Store.shared.alternatePublisher { return day(today) != nil }
        if source.city == "moscow" {
            _ = await DumrfLive.refresh(force: force, isCurrent: isCurrent)
            return isCurrent() && day(today) != nil
        }
        let first = LocalDay(year: today.year, month: today.month, day: 1)
        let dates = [first, first.adding(days: first.daysInMonth)]
        for d in dates {
            let k = key(source, d)
            if !force, let updated = defaults.object(forKey: k + "_at") as? Date,
               (0..<86400).contains(Date().timeIntervalSince(updated)), cached(source, d) != nil { continue }
            guard let url = source.url(for: d) else { continue }
            var request = URLRequest(url: url)
            request.timeoutInterval = 8
            guard let (data, response) = try? await URLSession.shared.data(for: request), isCurrent(),
                  (response as? HTTPURLResponse)?.statusCode == 200, let month = source.parse(data, month: d),
                  let encoded = try? JSONEncoder().encode(month) else {
                if !isCurrent() { return false }
                continue
            }
            months[k] = month
            defaults.set(encoded, forKey: k)
            defaults.set(Date(), forKey: k + "_at")
        }
        guard isCurrent() else { return false }
        let kept = ([first.adding(days: -1)] + dates).map { key(source, $0) }
        let keep = Set(kept + kept.map { $0 + "_at" })
        for k in defaults.dictionaryRepresentation().keys where k.hasPrefix("regional2_\(source.city)_") && !keep.contains(k) {
            defaults.removeObject(forKey: k)
            months.removeValue(forKey: k)
        }
        return day(today) != nil
    }
}
