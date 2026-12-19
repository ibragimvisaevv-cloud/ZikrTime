import Foundation

let decoder = JSONDecoder()
let day = "2026-12-19"
let first = "morning"
let last = "evening"
let legacy = ["\(day).morning.subhanallah_100": 37, "\(day).evening.ikhlas": 1]
var data = try JSONEncoder().encode(legacy)

func read(_ period: String, on date: String = day) -> DailyAzkarRecord {
    DailyAzkarRecord(data: data, day: date, period: period)
}
var startup = read(first)
precondition(!startup.damaged)
precondition(startup.position(size: 9) == 0)
startup.move(7, size: 9)
data = startup.encoded()!
precondition(read(first).position(size: 9) == 7)
precondition(read(first).count("subhanallah_100", target: 100) == 37)
precondition(read(last).position(size: 9) == 0)
precondition(read(last).count("ikhlas", target: 3) == 1)
for _ in 0..<90 {
    var fresh = read(first)
    fresh.increment("subhanallah_100", target: 100)
    data = fresh.encoded()!
}
precondition(read(first).count("subhanallah_100", target: 100) == 100)
precondition(read(last).count("ikhlas", target: 3) == 1)
precondition(read(first, on: "2026-12-20").position(size: 9) == 0)
precondition(read(first, on: "2026-12-20").count("subhanallah_100", target: 100) == 0)
data = try JSONEncoder().encode(["\(day).morning._position": Int.max, "\(day).morning.ikhlas": -2, "\(day).morning.subhanallah_100": Int.max])
var over = read(first)
precondition(over.position(size: 9) == 8)
precondition(over.position(size: 0) == 0)
precondition(over.count("ikhlas", target: 3) == 0)
over.increment("subhanallah_100", target: 100)
precondition(over.count("subhanallah_100", target: 100) == 100)
data = Data("invalid".utf8)
precondition(read(first).damaged)
data = Data()
precondition(!read(first).damaged)

struct Entry: Decodable {
    let id: String
    let repetitions: Int
    let wording: [String: [String: String]]
    let sourceUrl: URL
}
let bytes = try Data(contentsOf: URL(fileURLWithPath: "ios/ZikrTime/Resources/daily-azkar.json"))
let items = try decoder.decode([String: [Entry]].self, from: bytes)
for p in [first, last] {
    var total = 0
    precondition(items[p]!.count == 9)
    for (index, item) in items[p]!.enumerated() {
        precondition(item.wording.count == 6)
        var page = read(p)
        page.move(index, size: 9)
        data = page.encoded()!
        for n in 1...item.repetitions {
            var step = read(p)
            precondition(step.position(size: 9) == index)
            precondition(step.count(item.id, target: item.repetitions) == n - 1)
            step.increment(item.id, target: item.repetitions)
            data = step.encoded()!
            total += 1
        }
        precondition(read(p).count(item.id, target: item.repetitions) == item.repetitions)
    }
    precondition(total == 118)
    print("ZIKR-AZKAR-SWIFT", p, total, "restored, 9 entries, 6 added locales")
}
print("ZIKR-AZKAR-SWIFT OK")
