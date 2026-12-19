import Foundation

/// Разбор расписания Московской Соборной мечети с главной страницы dumrf.ru
/// (блок «Время намазов на сегодня … (Москва)»). Та же логика, что в Android-версии.
enum DumrfParser {
    static let moscowZone = TimeZone(identifier: "Europe/Moscow")!

    /// Москва и ближнее Подмосковье (до 60 км от центра).
    static func isMoscow(latitude: Double, longitude: Double) -> Bool {
        let dLat = (latitude - 55.7558) * 111.0
        let dLon = (longitude - 37.6173) * 111.0 * cos(55.7558 * .pi / 180)
        return (dLat * dLat + dLon * dLon).squareRoot() < 60.0
    }

    private static let names: [(Prayer, String)] = [
        (.fajr, "Фаджр"), (.sunrise, "(?:Шурук|Восход)"), (.dhuhr, "Зухр"),
        (.asr, "Аср"), (.maghrib, "Магриб"), (.isha, "Иша"),
    ]

    private static func replace(_ text: String, _ pattern: String, with template: String, options: NSRegularExpression.Options = []) -> String {
        guard let re = try? NSRegularExpression(pattern: pattern, options: options) else { return text }
        return re.stringByReplacingMatches(in: text, range: NSRange(text.startIndex..., in: text), withTemplate: template)
    }

    static func sameDay(_ header: String?, _ day: LocalDay) -> Bool {
        guard let header else { return false }
        let http = DateFormatter()
        http.locale = Locale(identifier: "en_US_POSIX")
        http.timeZone = TimeZone(secondsFromGMT: 0)
        http.dateFormat = "EEE, dd MMM yyyy HH:mm:ss zzz"
        http.isLenient = false
        guard let stamp = http.date(from: header) else { return false }
        return LocalDay(stamp, in: moscowZone) == day
    }

    /// Шесть времён «час, минута» по порядку или nil, если страница не похожа на расписание.
    static func parse(_ html: String) -> [Prayer: (hour: Int, minute: Int)]? {
        var text = replace(html, "<(script|style)[^>]*>.*?</\\1>", with: " ", options: [.caseInsensitive, .dotMatchesLineSeparators])
        text = replace(text, "<[^>]+>", with: " ")
        text = replace(text, "&(?:nbsp|#160|#xA0);", with: " ", options: [.caseInsensitive])
        text = replace(text, "\\s+", with: " ")
        guard let start = text.range(of: #"Время намазов на сегодня[^()]{0,120}\(Москва\)"#,
                                     options: [.regularExpression, .caseInsensitive]) else { return nil }
        let block = String(text[start.upperBound...].prefix(600)).components(separatedBy: "Время намаз")[0]
        var previous = -1
        var result: [Prayer: (hour: Int, minute: Int)] = [:]
        for (prayer, name) in names {
            guard let re = try? NSRegularExpression(pattern: name + "\\s*:?\\s*(\\d{1,2}):(\\d{2})(?![\\d:])"),
                  re.numberOfMatches(in: block, range: NSRange(block.startIndex..., in: block)) == 1,
                  let m = re.firstMatch(in: block, range: NSRange(block.startIndex..., in: block)), m.range.location > previous,
                  let hr = Range(m.range(at: 1), in: block), let mr = Range(m.range(at: 2), in: block),
                  let h = Int(block[hr]), let mm = Int(block[mr]), h <= 23, mm <= 59 else { return nil }
            previous = m.range.location
            result[prayer] = (h, mm)
        }
        // Проверка здравого смысла: время идёт по порядку.
        let minutes = Prayer.allCases.map { result[$0]!.hour * 60 + result[$0]!.minute }
        guard zip(minutes, minutes.dropFirst()).allSatisfy({ $0 < $1 }) else { return nil }
        return result
    }
}
