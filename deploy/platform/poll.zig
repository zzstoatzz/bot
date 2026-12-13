const std = @import("std");

// A stale pooled POST isn't retried by the host. events/poll at the same cursor is idempotent.
pub fn read(comptime fetch: anytype, since: i64) @typeInfo(@TypeOf(fetch)).@"fn".return_type.? {
    return fetch(since) catch |err| switch (err) {
        error.FetchFailed => fetch(since),
        else => err,
    };
}

test "only a failed transport is retried, once at the original cursor" {
    const Probe = struct {
        var calls: usize = 0;
        fn fetch(cursor: i64) !i64 {
            calls += 1;
            if (cursor == 7) return error.FeedGap;
            if (calls == 1 or cursor == 9) return error.FetchFailed;
            return cursor;
        }
    };
    try std.testing.expectEqual(8, try read(Probe.fetch, 8));
    try std.testing.expectEqual(2, Probe.calls);
    try std.testing.expectError(error.FeedGap, read(Probe.fetch, 7));
    try std.testing.expectEqual(3, Probe.calls);
    try std.testing.expectError(error.FetchFailed, read(Probe.fetch, 9));
    try std.testing.expectEqual(5, Probe.calls);
}
