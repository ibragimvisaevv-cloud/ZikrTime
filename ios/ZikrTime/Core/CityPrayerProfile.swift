import Foundation

/// A profile is a single write. Explicit choices survive city switches and app updates.
struct CityPrayerProfile: Codable, Equatable {
    let methodName: String
    let asrName: String
    let regional: Bool
    let secondary: Bool
    let adjustments: [Int]

    var method: CalcMethod { CalcMethod(rawValue: methodName) ?? .mwl }
    var madhab: AsrMadhab { AsrMadhab(rawValue: asrName) ?? .standard }

    init(method: CalcMethod, madhab: AsrMadhab, regional: Bool, secondary: Bool, adjustments: [Int]) {
        self.methodName = method.rawValue
        self.asrName = madhab.rawValue
        self.regional = regional
        self.secondary = secondary
        self.adjustments = adjustments.count == Prayer.allCases.count
            ? adjustments.map { max(-30, min(30, $0)) }
            : Array(repeating: 0, count: Prayer.allCases.count)
    }

    static func key(_ city: City) -> String {
        let place = city.id ?? String(format: "gps_%.4f_%.4f", locale: Locale(identifier: "en_US_POSIX"), city.latitude, city.longitude)
        return "prayer_profile_v1_" + place
    }

    func save(_ city: City, defaults: UserDefaults) {
        if let data = try? JSONEncoder().encode(self) { defaults.set(data, forKey: Self.key(city)) }
    }

    static func cityDefaults(_ city: City, entries: [CityCatalog.Entry]) -> Self {
        let entry = RegionalPrayerSource.entry(city, entries: entries)
        let id = entry?.id ?? city.id
        let method: CalcMethod
        switch id {
        case "cairo": method = .egypt
        case "mecca", "medina": method = .makkah
        case "new_york": method = .isna
        default:
            if entry?.group == "turkey" { method = .turkey }
            else if entry?.group == "russia" || id == "moscow" { method = .russia }
            else { method = .mwl }
        }
        let hanafi = ["kazakhstan", "uzbekistan", "kyrgyzstan", "tajikistan"].contains(entry?.group ?? "") ||
            id.flatMap { RegionalPrayerSource.sources[$0] }?.feed == .bashkortostan
        return Self(method: method, madhab: hanafi ? .hanafi : .standard, regional: true, secondary: false, adjustments: [])
    }

    static func read(_ city: City, entries: [CityCatalog.Entry], defaults d: UserDefaults, importLegacy: Bool = false) -> Self {
        let fallback = cityDefaults(city, entries: entries)
        let marker = "prayer_profile_imported_v1"
        if let data = d.data(forKey: key(city)), let profile = try? JSONDecoder().decode(Self.self, from: data),
           let method = CalcMethod(rawValue: profile.methodName), let madhab = AsrMadhab(rawValue: profile.asrName) {
            return Self(method: method, madhab: madhab, regional: profile.regional, secondary: profile.secondary, adjustments: profile.adjustments)
        }
        guard importLegacy, !d.bool(forKey: marker) else { return fallback }
        let oldMethod = d.string(forKey: "method").flatMap(CalcMethod.init(rawValue:))
        let oldSchool = d.string(forKey: "madhab").flatMap(AsrMadhab.init(rawValue:))
        let oldLocal = d.object(forKey: "regional_prayers_preferred") as? Bool
        let oldOffsets = d.array(forKey: "adjustments") as? [Int]
        let profile = Self(method: oldMethod ?? fallback.method, madhab: oldSchool ?? fallback.madhab,
                           regional: oldLocal ?? (oldMethod == nil), secondary: false, adjustments: oldOffsets ?? [])
        if oldMethod != nil || oldSchool != nil || oldLocal != nil || oldOffsets != nil {
            profile.save(city, defaults: d)
        }
        d.set(true, forKey: marker)
        return profile
    }
}
