const std = @import("std");
const z = @import("zeldi");
const m = @import("mcp");
const Str = []const u8;
const a = z.arena;
const eq = std.mem.eql;
const ev = m.events;
const Config = struct { token_hash: Str, test_hash: Str, origin: Str, since_ms: i64 };
var test_hash: [32]u8 = undefined;
var hash: [32]u8 = undefined;
const name = "alert.fired";
const Entry = struct { id: Str, at: Str, category: Str, received: i64 };
const Source = struct {
    eventId: Str,
    name: Str,
    timestamp: Str,
    data: struct { event: Str, key: Str, at: Str },
};
const Page = struct { events: []const Source, truncated: bool, hasMore: bool, cursor: Str };

export fn on_start(ptr: u32, len: u32) i32 {
    const c = std.json.parseFromSliceLeaky(Config, a, z.input(ptr, len), .{}) catch return 1;
    if (c.test_hash.len != 64 or eq(u8, c.test_hash, c.token_hash)) return 1;
    _ = std.fmt.hexToBytes(&test_hash, c.test_hash) catch return 1;
    if (c.token_hash.len != 64 or c.since_ms <= 0 or c.since_ms > z.now()) return 1;
    _ = std.fmt.hexToBytes(&hash, c.token_hash) catch return 1;
    z.put("url", std.mem.concat(a, u8, &.{ c.origin, "/mcp" }) catch return 1) catch return 1;
    if ((z.get("since") catch return 1) == null) z.put("since", std.mem.asBytes(&c.since_ms)) catch return 1;
    z.setAlarm(z.now() + 12000);
    return 0;
}
fn header(n: Str, v: Str) z.Header {
    return .{ .name = n, .value = v };
}
fn head() !u64 {
    return std.fmt.parseInt(u64, try z.get("head") orelse "0", 10);
}
fn number(n: u64) !Str {
    return std.fmt.allocPrint(a, "{d}", .{n});
}
fn kind(s: Source) ?Str {
    if (!eq(u8, s.name, name) or s.eventId.len != 36) return null;
    if (eq(u8, s.data.event, "prefect.flow-run.Failed") and std.mem.startsWith(u8, s.data.key, "flow-run-failure/")) return "flow_failure";
    if (eq(u8, s.data.event, "fleet-health.unhealthy") and std.mem.startsWith(u8, s.data.key, "fleet-unhealthy/")) return "fleet_unhealthy";
    return null;
}
fn fetchPage(since: i64) !Page {
    var buf: [40]u8 = undefined;
    const version = "2026-07-28";
    const meta = .{ .@"io.modelcontextprotocol/clientInfo" = .{ .name = "alerts-cell", .version = "0.1" }, .@"io.modelcontextprotocol/protocolVersion" = version, .@"io.modelcontextprotocol/clientCapabilities" = .{ .extensions = .{ .@"io.modelcontextprotocol/events" = struct {}{} } } };
    const body = try std.json.Stringify.valueAlloc(a, .{ .jsonrpc = "2.0", .id = "cell", .method = "events/poll", .params = .{ .name = name, .cursor = m.tasks.formatIso(&buf, since), .max_events = 64, ._meta = meta } }, .{});
    const res = try z.fetch(.{ .url = (try z.get("url")).?, .method = "POST", .headers = &.{ header("accept", "application/json, text/event-stream"), header("content-type", "application/json"), header("mcp-method", "events/poll"), header("mcp-name", name), header("mcp-protocol-version", version) }, .body = body });
    if (res.status != 200) return error.FeedUnavailable;
    const reply = try std.json.parseFromSliceLeaky(struct { result: Page, id: Str, jsonrpc: Str }, a, res.body, .{ .ignore_unknown_fields = true });
    if (!eq(u8, reply.id, "cell") or !eq(u8, reply.jsonrpc, "2.0") or reply.result.truncated or reply.result.hasMore or reply.result.events.len >= 64) return error.FeedGap;
    return reply.result;
}
fn ingest() !void {
    const since = std.mem.readInt(i64, (try z.get("since")).?[0..8], .little);
    const page = try fetchPage(since);
    var seq = try head();
    for (page.events) |s| {
        const category = kind(s) orelse continue;
        const seen = try std.mem.concat(a, u8, &.{ "seen:", s.eventId });
        if (try z.get(seen) != null) continue;
        seq += 1;
        const rec = Entry{ .id = s.eventId, .at = s.timestamp, .category = category, .received = z.now() };
        try z.put(try number(seq), try std.json.Stringify.valueAlloc(a, rec, .{}));
        try z.put(seen, "1");
    }
    try z.put("head", try number(seq));
    const overlap = @max(since, z.now() - 300000);
    try z.put("since", std.mem.asBytes(&overlap));
    try z.put("last", std.mem.asBytes(&z.now()));
    try z.commit();
    z.logf("alerts synced, cursor {d}", .{seq});
}
const Project = struct { id: Str, project_name: Str, organization_name: Str };
const Rule = struct { id: Str, name: Str, active: bool, snoozed_until: ?Str = null, last_run: ?Str = null, has_matches: ?bool = null, has_errors: ?bool = null };
fn fetchJson(comptime T: type, path: Str) !T {
    const res = try z.fetch(.{ .url = try std.mem.concat(a, u8, &.{ "https://api-us.pydantic.dev/api/v1/", path }), .headers = &.{header("accept-encoding", "gzip")} });
    if (res.status != 200) return error.SnapshotUnavailable;
    return std.json.parseFromSliceLeaky(T, a, res.body, .{ .ignore_unknown_fields = true });
}
fn matches(text: Str, choices: []const Str) bool {
    for (choices) |s| if (eq(u8, text, s)) return true;
    return false;
}
fn snapshot() !void {
    const projects = try fetchJson([]const Project, "projects/");
    var seq = try head();
    var checked: usize = 0;
    var project_count: usize = 0;
    for (projects) |p| {
        if (!eq(u8, p.organization_name, "waow") or !matches(p.project_name, &.{ "apps", "infra", "plyr-fm" })) continue;
        project_count += 1;
        const rules = try fetchJson([]const Rule, try std.fmt.allocPrint(a, "projects/{s}/alerts/", .{p.id}));
        for (rules) |r| {
            if (!r.active or r.snoozed_until != null) continue;
            checked += 1;
            const at = r.last_run orelse continue;
            const key = try std.mem.concat(a, u8, &.{ "open:", r.id });
            if (!(r.has_matches orelse false) and !(r.has_errors orelse false)) {
                if (try z.get(key) != null) try z.del(key);
                continue;
            }
            if (try z.get(key) != null) continue;
            const category: Str = if (r.has_errors orelse false) "monitor_error" else if (eq(u8, r.name, "flow run failed")) "flow_failure" else if (eq(u8, r.name, "fleet health findings")) "fleet_unhealthy" else if (std.mem.indexOf(u8, r.name, "memory") != null or std.mem.indexOf(u8, r.name, "disk space") != null) "resource_pressure" else "service_health";
            var digest: [32]u8 = undefined;
            std.crypto.hash.sha2.Sha256.hash(try std.mem.concat(a, u8, &.{ r.id, ":", at }), &digest, .{});
            digest[6] = (digest[6] & 0x0f) | 0x80;
            digest[8] = (digest[8] & 0x3f) | 0x80;
            const h = std.fmt.bytesToHex(digest[0..16].*, .lower);
            const id = try std.fmt.allocPrint(a, "{s}-{s}-{s}-{s}-{s}", .{ h[0..8], h[8..12], h[12..16], h[16..20], h[20..32] });
            seq += 1;
            const rec = Entry{ .id = id, .at = at, .category = category, .received = z.now() };
            try z.put(try number(seq), try std.json.Stringify.valueAlloc(a, rec, .{}));
            try z.put(key, "1");
        }
    }
    if (project_count != 3 or checked == 0) return error.NoRules;
    try z.put("head", try number(seq));
    try z.put("snapshot_at", std.mem.asBytes(&z.now()));
    try z.del("snapshot_backoff");
    try z.commit();
    z.logf("snapshot rules {d}, cursor {d}", .{ checked, seq });
}
export fn on_alarm() i32 {
    z.resetArena();
    z.setAlarm(z.now() + 30000);

    ingest() catch |err| {
        z.logf("alerts ingestion failed: {s}", .{@errorName(err)});
    };
    const previous = z.get("snapshot_attempt") catch return 1;
    const backoff = z.get("snapshot_backoff") catch return 1;
    const delay: i64 = if (backoff) |b| std.mem.readInt(i64, b[0..8], .little) else 300000;
    if (previous == null or z.now() - std.mem.readInt(i64, previous.?[0..8], .little) >= delay) {
        z.put("snapshot_attempt", std.mem.asBytes(&z.now())) catch return 1;
        z.commit() catch return 1;
        snapshot() catch |err| {
            const next: i64 = @min(delay * 2, 3600000);
            z.put("snapshot_backoff", std.mem.asBytes(&next)) catch return 1;
            z.logf("snapshot failed: {s}", .{@errorName(err)});
            return 0;
        };
    }
    return 0;
}
fn check(ctx: *ev.Context, _: ?std.json.ObjectMap, cursor: ?Str) anyerror!ev.Batch {
    const latest = try head();
    var seq = if (cursor) |c| try std.fmt.parseInt(u64, c, 10) else latest;
    if (seq > latest) return ctx.req.reject(.invalid_params, "cursor above head");
    const items = try a.alloc(ev.Occurrence, @intCast(@min(ctx.max_events orelse 32, latest - seq, 32)));
    var n: usize = 0;
    var truncated = false;
    while (seq < latest and n < items.len) {
        seq += 1;
        const e = try std.json.parseFromSliceLeaky(Entry, a, (try z.get(try number(seq))).?, .{});
        if (ctx.max_age_ms) |age| if (z.now() - e.received > age) {
            truncated = true;
            continue;
        };
        items[n] = .{ .event_id = e.id, .timestamp = e.at, .data = .{ .raw = try std.json.Stringify.valueAlloc(a, .{ .category = e.category }, .{}) } };
        n += 1;
    }
    return .{ .cursor = try number(seq), .events = items[0..n], .has_more = seq < latest, .truncated = truncated };
}
const registry: ev.Registry = .{ .types = &.{.{ .name = name, .description = "Personal infrastructure alert. Only the category is disclosed.", .check = check, .next_poll_ms = 5000, .payloadSchema = .{ .raw = "{\"type\":\"object\",\"properties\":{\"category\":{\"enum\":[\"flow_failure\",\"fleet_unhealthy\",\"resource_pressure\",\"monitor_error\",\"service_health\",\"delivery_check\"]}},\"required\":[\"category\"],\"additionalProperties\":false}" } }} };
fn begin(ptr: *anyopaque, _: m.Frame) std.Io.Writer.Error!*std.Io.Writer {
    return @ptrCast(@alignCast(ptr));
}
fn end(_: *anyopaque) std.Io.Writer.Error!void {}
const Handler = struct {
    tester: bool,
    pub fn listTools(self: *Handler, _: *m.Request, _: m.schema.ListParams) !m.schema.ListToolsResult {
        if (!self.tester) return .{ .tools = &.{.{ .name = "get_delivery_check", .description = "Read whether a synthetic delivery check has been issued. No live alerts or delivery confirmation.", .inputSchema = .{ .raw =
        \\{"type":"object","properties":{},"additionalProperties":false}
        } }} };
        return .{ .tools = &.{.{ .name = "test_alert", .description = "Schedule a private synthetic delivery check with no external actions.", .inputSchema = .{ .raw =
        \\{"type":"object","additionalProperties":false,"properties":{"request_id":{"type":"string","pattern":"^[0-9a-f]{32}$"}},"required":["request_id"]}
        } }} };
    }
    pub fn callTool(self: *Handler, req: *m.Request, params: m.schema.CallToolParams) !m.schema.CallToolResult {
        if (!self.tester and eq(u8, params.name, "get_delivery_check")) {
            const content = try a.alloc(m.schema.Content, 1);
            content[0] = m.schema.Content.fromText(if (try z.get("last-test") != null) "Synthetic check issued. Receipt by the subscriber is verified separately." else "No synthetic check issued.");
            return .{ .content = content };
        }
        if (!self.tester or !eq(u8, params.name, "test_alert")) return req.reject(.invalid_params, "Not authorized");
        const args = params.arguments orelse return error.NoArguments;
        if (args != .object or args.object.count() != 1) return error.InvalidArguments;
        const raw = args.object.get("request_id") orelse return error.InvalidArguments;
        if (raw != .string or raw.string.len != 32 or std.mem.indexOfNone(u8, raw.string, "0123456789abcdef") != null) return error.InvalidArguments;
        const key = try std.mem.concat(a, u8, &.{ "test:", raw.string });
        const id = if (try z.get(key)) |prior| prior else blk: {
            const now = z.now();
            if (try z.get("last-test")) |b| if (now - std.mem.readInt(i64, b[0..8], .little) < 300000) return req.reject(.invalid_params, "Test rate limited");
            var digest: [32]u8 = undefined;
            std.crypto.hash.sha2.Sha256.hash(key, &digest, .{});
            const h = std.fmt.bytesToHex(digest[0..16].*, .lower);
            const ref = try std.fmt.allocPrint(a, "{s}-{s}-{s}-{s}-{s}", .{ h[0..8], h[8..12], h[12..16], h[16..20], h[20..32] });
            var buf: [40]u8 = undefined;
            const rec = Entry{ .id = ref, .at = m.tasks.formatIso(&buf, now), .category = "delivery_check", .received = now };
            const seq = try head() + 1;
            try z.put(try number(seq), try std.json.Stringify.valueAlloc(a, rec, .{}));
            try z.put("head", try number(seq));
            try z.put(key, ref);
            try z.put("last-test", std.mem.asBytes(&now));
            try z.commit();
            break :blk ref;
        };
        const content = try a.alloc(m.schema.Content, 1);
        content[0] = m.schema.Content.fromText(id);
        return .{ .content = content };
    }
};

fn serve(req: z.Request) !u64 {
    if (!eq(u8, req.path, "/mcp") or !eq(u8, req.method, "POST")) return z.respond(404, "text/plain", "");
    const auth = req.header("authorization") orelse "";
    var got: [32]u8 = undefined;
    std.crypto.hash.sha2.Sha256.hash(auth, &got, .{});
    const tester = std.crypto.timing_safe.eql([32]u8, got, test_hash);
    if (!tester and !std.crypto.timing_safe.eql([32]u8, got, hash)) return z.respond(401, "text/plain", "");
    var key: [32]u8 = undefined;
    std.crypto.hash.sha2.Sha256.hash(try std.mem.concat(a, u8, &.{ "request-state:", auth }), &key, .{});
    var handler: Handler = .{ .tester = tester };
    var srv = try m.Server(Handler).init(.failing, a, &handler, .{ .info = .{ .name = "platform", .version = "0.1" }, .extensions = if (tester) &.{} else &.{registry.extension()}, .request_state_secrets = &.{&key} });
    var out: std.Io.Writer.Allocating = .init(a);
    const headers = try std.mem.replaceOwned(u8, a, req.headers, "\n", "\r\n");
    var ex: m.Exchange = .{ .io = .failing, .arena = a, .outlet = &out, .sink = .{ .ptr = &out.writer, .vtable = &.{ .begin = begin, .end = end } }, .headers = .{ .raw = try std.fmt.allocPrint(a, "POST /mcp HTTP/1.1\r\n{s}\r\n\r\n", .{headers}) } };
    const result = try srv.handle(&ex, req.body);
    if (result == .accepted) return z.respond(202, "text/plain", "");
    return z.respond(200, "application/json", out.written());
}
export fn on_fetch(ptr: u32, len: u32) u64 {
    return serve(z.Request.parse(z.input(ptr, len))) catch |err| z.respond(500, "text/plain", @errorName(err));
}
pub const std_options: std.Options = .{ .logFn = log };
fn log(comptime _: std.log.Level, comptime _: @TypeOf(.enum_literal), comptime fmt: Str, args: anytype) void {
    z.logf(fmt, args);
}
