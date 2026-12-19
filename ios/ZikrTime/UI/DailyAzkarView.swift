import SwiftUI
import Combine

private struct DailyDhikr: Identifiable, Decodable {
    struct Wording: Decodable { let title, meaning: String }
    let id, arabic, titleRu, titleEn, meaningRu, meaningEn, sourceLabel: String
    let transliterationRu, transliterationEn: String
    let sourceUrl: URL
    let repetitions: Int
    let countIsPrescribed: Bool?
    let wording: [String: Wording]?

    func text(for language: String) -> Wording {
        if language == "ru" { return Wording(title: titleRu, meaning: meaningRu) }
        return wording?[language] ?? Wording(title: titleEn, meaning: meaningEn)
    }
}

struct DailyAzkarView: View {
    let evening: Bool
    @Environment(\.dismiss) private var dismiss
    @Environment(\.scenePhase) private var phase
    @State private var date = LocalDay.today().key
    @AppStorage("dailyAzkar.v1") private var record = Data()
    @AppStorage("dailyAzkar.recovery.v1") private var recovery = Data()

    private static let items: [String: [DailyDhikr]] = {
        guard let url = Bundle.main.url(forResource: "daily-azkar", withExtension: "json"),
              let bytes = try? Data(contentsOf: url) else { return [:] }
        return (try? JSONDecoder().decode([String: [DailyDhikr]].self, from: bytes)) ?? [:]
    }()

    private var period: String { evening ? "evening" : "morning" }

    private func change(_ day: String, at index: Int, size: Int, apply: (inout DailyAzkarRecord) -> Void) {
        let today = LocalDay.today().key
        guard today == day else { date = today; return }
        // Read again on every tap. SwiftUI can deliver several before the next render.
        var latest = DailyAzkarRecord(data: record, day: today, period: period)
        guard latest.position(size: size) == index else { return }
        if latest.damaged && recovery.isEmpty { recovery = record }
        apply(&latest)
        if let updated = latest.encoded() { record = updated }
    }

    var body: some View {
        let day = date
        let items = Self.items[period] ?? []
        let saved = DailyAzkarRecord(data: record, day: day, period: period)
        let index = saved.position(size: items.count)
        Page {
            if items.indices.contains(index) {
                let entry = items[index]
                let wording = entry.text(for: L10n.code)
                let progress = saved.count(entry.id, target: entry.repetitions)
                let missing = items.indices.filter { saved.count(items[$0].id, target: items[$0].repetitions) < items[$0].repetitions }
                let marked = items.count - missing.count
                VStack(alignment: .leading) {
                    Text(L("azkar_position", index + 1, items.count)).accessibilityIdentifier("azkar_position")
                    Text(L("azkar_marked", marked, items.count)).accessibilityIdentifier("azkar_marked")
                    ProgressView(value: Double(marked), total: Double(items.count))
                }
                .font(.subheadline)
                .foregroundStyle(Brand.secondaryText)
                Card {
                    Text(wording.title).font(.headline).accessibilityIdentifier("azkar_title")
                    Text(entry.arabic)
                        .font(Brand.arabic(28))
                        .lineSpacing(10)
                        .frame(maxWidth: .infinity, alignment: .leading)
                        .environment(\.layoutDirection, .rightToLeft)
                        .padding(.vertical)
                    Text(["ru", "tg", "kk", "ky"].contains(L10n.code) ? entry.transliterationRu : entry.transliterationEn)
                        .foregroundStyle(Brand.secondaryText)
                    Text(wording.meaning)
                    DisclosureGroup(L("azkar_source_button")) {
                        VStack(alignment: .leading, spacing: 10) {
                            Text(L("azkar_sources_note"))
                            if entry.countIsPrescribed == false { Text(L("azkar_single_read_note")) }
                            Text(L("azkar_meaning_note"))
                            Link(entry.sourceLabel, destination: entry.sourceUrl)
                        }
                        .font(.footnote)
                    }
                }
                PrimaryButton(title: progress == entry.repetitions
                              ? L("azkar_read_done")
                              : entry.countIsPrescribed == false
                                  ? L("azkar_mark_read")
                                  : L("azkar_repetitions", progress, entry.repetitions)) {
                    change(day, at: index, size: items.count) { $0.increment(entry.id, target: entry.repetitions) }
                }
                .disabled(progress == entry.repetitions)
                .accessibilityIdentifier("azkar_count")
                VStack(spacing: 10) {
                    if missing.isEmpty {
                        Button(L("azkar_complete")) {
                            change(day, at: index, size: items.count) { $0.move(0, size: items.count) }
                            dismiss()
                        }
                    } else if index + 1 < items.count {
                        Button(L("azkar_next")) {
                            change(day, at: index, size: items.count) { $0.move(index + 1, size: items.count) }
                        }
                        .accessibilityIdentifier("azkar_next")
                    } else if let first = missing.first, first != index {
                        Button(L("azkar_missing")) {
                            change(day, at: index, size: items.count) { $0.move(first, size: items.count) }
                        }
                    }
                    Button(L("azkar_previous")) {
                        change(day, at: index, size: items.count) { $0.move(index - 1, size: items.count) }
                    }.disabled(index == 0).accessibilityIdentifier("azkar_previous")
                }
                .frame(maxWidth: .infinity)
                .buttonStyle(.bordered)
            } else {
                ContentUnavailableView(L("azkar_" + period), systemImage: "book.closed")
            }
        }
        .id(day + period + String(index))
        .onAppear { date = LocalDay.today().key }
        .onChange(of: phase) { _, value in
            if value == .active { date = LocalDay.today().key }
        }
        .onReceive(NotificationCenter.default.publisher(for: UIApplication.significantTimeChangeNotification)) { _ in
            date = LocalDay.today().key
        }
        .navigationTitle(L("azkar_" + period))
        .navigationBarTitleDisplayMode(.inline)
    }
}
