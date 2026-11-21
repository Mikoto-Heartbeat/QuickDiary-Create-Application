// macOS calendar adapter for the app bundle planned for the next step.
// The app must include NSCalendarsFullAccessUsageDescription in Info.plist.
import EventKit
import Foundation

@available(macOS 14.0, *)
final class EventKitCalendar {
    private let store = EKEventStore()

    func requestAccess() async throws -> Bool {
        try await store.requestFullAccessToEvents()
    }

    func events(from start: Date, to end: Date) -> [EKEvent] {
        let predicate = store.predicateForEvents(withStart: start, end: end, calendars: nil)
        return store.events(matching: predicate).sorted { $0.startDate < $1.startDate }
    }
}
