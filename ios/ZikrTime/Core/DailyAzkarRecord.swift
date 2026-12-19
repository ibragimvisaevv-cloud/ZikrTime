import Foundation

/// v1 stores counts by date + period + stable entry ID. A separate reserved key
/// in that same dictionary makes each position survive process restarts without
/// reusing yesterday's progress or touching the other period.
struct DailyAzkarRecord {
    private let dayPrefix: String
    private let prefix: String
    private var values: [String: Int]
    let damaged: Bool

    init(data: Data, day: String, period: String) {
        dayPrefix = day + "."
        prefix = day + "." + period + "."
        let decoded = try? JSONDecoder().decode([String: Int].self, from: data)
        damaged = decoded == nil && !data.isEmpty
        values = decoded ?? [:]
    }

    func position(size: Int) -> Int {
        min(max(0, values[prefix + "_position", default: 0]), max(0, size - 1))
    }

    func count(_ id: String, target: Int) -> Int {
        min(max(0, values[prefix + id, default: 0]), max(0, target))
    }

    mutating func move(_ index: Int, size: Int) {
        guard (0..<max(0, size)).contains(index) else { return }
        values[prefix + "_position"] = index
    }

    mutating func increment(_ id: String, target: Int) {
        let n = count(id, target: target)
        guard n < target else { return }
        values[prefix + id] = n + 1
    }

    func encoded() -> Data? {
        // Preserve the v1 retention rule. Both periods of the same day are kept.
        try? JSONEncoder().encode(values.filter { $0.key.hasPrefix(dayPrefix) })
    }
}
