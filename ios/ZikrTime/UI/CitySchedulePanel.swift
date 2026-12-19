import SwiftUI

struct CitySchedulePanel: View {
    @EnvironmentObject private var store: Store
    @EnvironmentObject private var online: OnlineTimes
    @State private var choosing = false
    @State private var refreshMessage = ""

    var body: some View {
        TimelineView(.periodic(from: .now, by: 60)) { context in
            let day = LocalDay(context.date, in: PrayerSchedule.zone)
            VStack(alignment: .leading, spacing: 12) {
                overview(day)
                Button(L("s_change")) { choosing = true }
                    .buttonStyle(.bordered)
                    .accessibilityIdentifier("schedule_change")
                    .sheet(isPresented: $choosing) { choices(day) }
                DisclosureGroup(L("s_advanced")) { advanced }
                    .accessibilityIdentifier("schedule_advanced")
            }
        }
    }

    private func overview(_ day: LocalDay) -> some View {
        let times = PrayerSchedule.times(for: day)
        let local = RegionalPrayer.shared.day(day) != nil
        return Card(padding: 16) {
            Text(CityCatalog.shared.displayName(store.city, lang: L10n.code))
                .font(.title2.bold()).accessibilityIdentifier("schedule_place")
            Text(Fmt.gregorian(day) + " · " + PrayerSchedule.zone.identifier)
                .font(.footnote).foregroundStyle(Brand.secondaryText)
            Divider().padding(.vertical, 8)
            ForEach(Prayer.allCases, id: \.self) { p in
                HStack {
                    Text(L(p.nameKey))
                    Spacer()
                    Text(times[p].map { Fmt.prayer($0, day: day) } ?? "—")
                        .font(.body.weight(.semibold).monospacedDigit())
                        .accessibilityIdentifier("schedule_" + p.nameKey)
                }.padding(.vertical, 2)
            }
            Divider().padding(.vertical, 8)
            Text(PrayerSchedule.sourceLabel(for: day))
                .font(.subheadline.weight(.semibold)).foregroundStyle(Brand.primary)
                .accessibilityIdentifier("schedule_source")
            if !local && store.preferRegional {
                Text(L("s_missing")).font(.caption).foregroundStyle(Brand.secondaryText).padding(.top, 4)
            }
            if let date = online.updatedAt {
                Text(stamp(date)).font(.caption).foregroundStyle(Brand.secondaryText)
            } else if local {
                Text(L("s_included", String(day.year))).font(.caption).foregroundStyle(Brand.secondaryText)
            }
            HStack(spacing: 20) {
                if local, let url = RegionalPrayer.shared.source?.publisherURL(day) {
                    Link(L("s_link"), destination: url).accessibilityIdentifier("schedule_link")
                } else if !local && OnlineTimes.shared.day(day) != nil, let url = URL(string: "https://aladhan.com/") {
                    Link("AlAdhan", destination: url)
                }
                if store.onlineTimes {
                    Button(online.loading ? L("prayer_source_loading") : L("s_refresh")) {
                        let stamp = online.updatedAt
                        Task {
                            _ = await online.refresh(force: true)
                            await Lifecycle.reschedule()
                            refreshMessage = stamp == online.updatedAt ? L("s_no_change") : ""
                        }
                    }
                    .disabled(online.loading)
                    .accessibilityIdentifier("schedule_refresh")
                }
            }.font(.subheadline).padding(.top, 8)
            if !refreshMessage.isEmpty { Text(refreshMessage).font(.caption) }
        }
    }

    private func stamp(_ at: Date) -> String {
        let f = DateFormatter()
        f.locale = L10n.locale
        f.timeZone = PrayerSchedule.zone
        f.dateStyle = .medium
        f.timeStyle = .short
        return L("prayer_source_updated", f.string(from: at))
    }

    private func choose(regional: Bool, alternate: Bool) {
        store.alternatePublisher = alternate
        store.preferRegional = regional
        choosing = false
        refreshMessage = ""
        Lifecycle.locationChanged()
    }

    private func choices(_ day: LocalDay) -> some View {
        NavigationStack {
            List {
                let primary = RegionalPrayer.shared.available(day, alternate: false)
                RadioLine(title: primary.map { L("s_city_plan", $0.publisherName(day)) } ?? L("regional_prefer"),
                          selected: store.preferRegional && !store.alternatePublisher) {
                    choose(regional: true, alternate: false)
                }.accessibilityIdentifier("select_primary")
                if primary == nil {
                    Text(L("s_missing")).font(.caption).foregroundStyle(Brand.secondaryText)
                }
                if let second = RegionalPrayer.shared.available(day, alternate: true) {
                    RadioLine(title: L("s_city_plan", second.publisherName(day)), selected: store.preferRegional && store.alternatePublisher) {
                        choose(regional: true, alternate: true)
                    }.accessibilityIdentifier("select_alternative")
                }
                RadioLine(title: L("s_calc_place", L(store.method.nameKey)), selected: !store.preferRegional) {
                    choose(regional: false, alternate: false)
                }.accessibilityIdentifier("select_calculated")
                Text(L("regional_prefer_hint")).font(.footnote).foregroundStyle(Brand.secondaryText)
            }
            .navigationTitle(L("s_change"))
            .navigationBarTitleDisplayMode(.inline)
            .toolbar { Button(L("action_done")) { choosing = false } }
        }
        .presentationDetents([.medium, .large])
    }

    private var advanced: some View {
        VStack(alignment: .leading, spacing: 12) {
            if store.preferRegional {
                Text(L("s_backup")).font(.footnote).foregroundStyle(Brand.secondaryText)
            }
            SectionLabel(text: L("regional_fallback"))
            Card(padding: 8) {
                ForEach(CalcMethod.allCases, id: \.self) { m in
                    Button {
                        store.method = m
                        Lifecycle.locationChanged()
                    } label: {
                        HStack(alignment: .top, spacing: 14) {
                            Image(systemName: store.method == m ? "largecircle.fill.circle" : "circle")
                                .font(.title3)
                                .foregroundStyle(store.method == m ? Brand.primary : Brand.secondaryText)
                            VStack(alignment: .leading, spacing: 2) {
                                Text(L(m.nameKey)).foregroundStyle(.primary)
                                Text(angles(m)).font(.caption).foregroundStyle(Brand.secondaryText)
                            }
                            Spacer()
                        }
                        .padding(10)
                        .contentShape(Rectangle())
                    }
                    .buttonStyle(.plain)
                }
            }
            Text(L("prayer_method_hint")).font(.caption).foregroundStyle(Brand.secondaryText)

            SectionLabel(text: L("prayer_asr_section"))
            Card(padding: 8) {
                ForEach(AsrMadhab.allCases, id: \.self) { m in
                    RadioLine(title: L(m.nameKey), selected: store.madhab == m) {
                        store.madhab = m
                        Lifecycle.locationChanged()
                    }
                }
            }

            SectionLabel(text: L("prayer_corrections"))
            Card {
                ForEach(Prayer.allCases, id: \.self) { p in
                    Stepper(value: Binding(
                        get: { store.adjustment(p) },
                        set: {
                            store.setAdjustment(p, $0)
                            Lifecycle.settingsChanged()
                        }
                    ), in: -30...30) {
                        HStack {
                            Text(L(p.nameKey))
                            Spacer()
                            Text(signed(store.adjustment(p))).font(.headline.monospacedDigit()).foregroundStyle(Brand.primary)
                        }
                    }
                    .accessibilityIdentifier("adjust_" + p.nameKey)
                    .padding(.vertical, 4)
                }
            }
            Text(L("prayer_corrections_hint")).font(.caption).foregroundStyle(Brand.secondaryText)
            if store.adjustments.contains(where: { $0 != 0 }) {
                Button(L("s_reset")) {
                    store.adjustments = Array(repeating: 0, count: Prayer.allCases.count)
                    Lifecycle.settingsChanged()
                }
                .accessibilityIdentifier("reset_adjustments")
            }
        }
    }

    private func angles(_ m: CalcMethod) -> String {
        let fajr = String(format: "%g", m.fajrAngle)
        if let minutes = m.ishaMinutes { return L("method_angles_minutes", fajr, minutes) }
        return L("method_angles", fajr, String(format: "%g", m.ishaAngle ?? 0))
    }

    private func signed(_ v: Int) -> String { v > 0 ? "+\(v)" : "\(v)" }
}
