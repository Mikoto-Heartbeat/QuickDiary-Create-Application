// EventKit bridge. Run as a small app bundle so macOS can attribute Calendar access.
import EventKit
import Foundation

private struct CalendarEvent: Codable {
    let title: String
    let start: String
    let end: String
    let allDay: Bool
}

private struct CalendarReply: Codable {
    let status: String
    let events: [CalendarEvent]
    let message: String
}

@available(macOS 14.0, *)
@main
private struct CalendarHelper {
    static func main() async {
        guard CommandLine.arguments.count == 3 else { return }
        let dateText = CommandLine.arguments[1]
        let outputURL = URL(fileURLWithPath: CommandLine.arguments[2])
        let store = EKEventStore()

        do {
            let authorization = EKEventStore.authorizationStatus(for: .event)
            if authorization == .restricted {
                try write(CalendarReply(
                    status: "restricted", events: [],
                    message: "このMacの設定によりカレンダーへのアクセスが制限されています。"
                ), to: outputURL)
                return
            }
            let allowed: Bool
            if authorization == .fullAccess {
                allowed = true
            } else if authorization == .notDetermined {
                allowed = try await store.requestFullAccessToEvents()
            } else {
                allowed = false
            }
            guard allowed else {
                try write(CalendarReply(
                    status: "denied", events: [],
                    message: "カレンダーへのアクセスが許可されていません。"
                ), to: outputURL)
                return
            }

            var calendar = Calendar(identifier: .gregorian)
            guard let japanTime = TimeZone(identifier: "Asia/Tokyo") else {
                throw CalendarError.timeZoneUnavailable
            }
            calendar.timeZone = japanTime
            let formatter = DateFormatter()
            formatter.calendar = calendar
            formatter.timeZone = japanTime
            formatter.dateFormat = "yyyy-MM-dd"
            guard let day = formatter.date(from: dateText),
                  let nextDay = calendar.date(byAdding: .day, value: 1, to: day) else {
                throw CalendarError.invalidDate
            }

            let predicate = store.predicateForEvents(
                withStart: day, end: nextDay, calendars: nil
            )
            let timeFormatter = DateFormatter()
            timeFormatter.calendar = calendar
            timeFormatter.timeZone = japanTime
            timeFormatter.dateFormat = "HH:mm"
            let events = store.events(matching: predicate)
                .sorted { $0.startDate < $1.startDate }
                .map {
                    CalendarEvent(
                        title: $0.title ?? "（タイトルなし）",
                        start: timeFormatter.string(from: $0.startDate),
                        end: timeFormatter.string(from: $0.endDate),
                        allDay: $0.isAllDay
                    )
                }

            try write(CalendarReply(
                status: events.isEmpty ? "no_events" : "authorized",
                events: events,
                message: ""
            ), to: outputURL)
        } catch {
            try? write(CalendarReply(
                status: "error", events: [], message: error.localizedDescription
            ), to: outputURL)
        }
    }

    private static func write(_ reply: CalendarReply, to url: URL) throws {
        let data = try JSONEncoder().encode(reply)
        try data.write(to: url, options: .atomic)
    }
}

private enum CalendarError: LocalizedError {
    case invalidDate
    case timeZoneUnavailable

    var errorDescription: String? {
        switch self {
        case .invalidDate: return "日付を読み取れませんでした。"
        case .timeZoneUnavailable: return "日本時間を設定できませんでした。"
        }
    }
}
