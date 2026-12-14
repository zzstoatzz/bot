const std = @import("std");
const z = @import("zeldi");
const m = @import("mcp");
const Str = []const u8;
const a = z.arena;
const eq = std.mem.eql;
const ev = m.events;
const Config = struct { token_hash: Str, test_hash: Str, writer_hash: Str };
var writer_hash: [32]u8 = undefined;
var test_hash: [32]u8 = undefined;
var hash: [32]u8 = undefined;
const name = "alert.fired";
const Entry = struct { id: Str, at: Str, category: Str, received: i64 };
export fn on_start(ptr: u32, len: u32) i32 {
    const c = std.json.parseFromSliceLeaky(Config, a, z.input(ptr, len), .{}) catch return 1;
    if (c.test_hash.len != 64 or c.writer_hash.len != 64 or c.token_hash.len != 64) return 1;
    _ = std.fmt.hexToBytes(&test_hash, c.test_hash) catch return 1;
    _ = std.fmt.hexToBytes(&hash, c.token_hash) catch return 1;
    _ = std.fmt.hexToBytes(&writer_hash, c.writer_hash) catch return 1;
    if (eq(u8, &hash, &writer_hash) or eq(u8, &hash, &test_hash) or eq(u8, &writer_hash, &test_hash)) return 1;
    return 0;
}
fn head() !u64 {
    return std.fmt.parseInt(u64, try z.get("head") orelse "0", 10);
}
fn number(n: u64) !Str {
    return std.fmt.allocPrint(a, "{d}", .{n});
}
const Category = enum { flow_failure, fleet_unhealthy, resource_pressure, monitor_error, service_health, delivery_check };
const Input = struct { id: Str, at_ms: i64, category: Category };

fn validId(id: Str) bool {
    if (id.len != 36) return false;
    for (id, 0..) |ch, i| switch (i) {
        8, 13, 18, 23 => if (ch != '-') return false,
        else => if (!std.ascii.isDigit(ch) and !(ch >= 'a' and ch <= 'f')) return false,
    };
    return true;
}
fn record(req: *m.Request, params: m.schema.CallToolParams) !m.schema.CallToolResult {
    if (!eq(u8, params.name, "record_alert")) return req.reject(.invalid_params, "Not authorized");
    const raw = try std.json.Stringify.valueAlloc(a, params.arguments, .{});
    const input = std.json.parseFromSliceLeaky(Input, a, raw, .{}) catch return req.reject(.invalid_params, "Invalid alert");
    const now = z.now();
    if (!validId(input.id) or input.at_ms <= 0 or input.at_ms > now + 30000) return req.reject(.invalid_params, "Invalid alert");
    const key = try std.mem.concat(a, u8, &.{ "seen:", input.id });
    if (try z.get(key) == null) {
        var buf: [40]u8 = undefined;
        const rec = Entry{ .id = input.id, .at = m.tasks.formatIso(&buf, input.at_ms), .category = @tagName(input.category), .received = now };
        const seq = try head() + 1;
        try z.put(try number(seq), try std.json.Stringify.valueAlloc(a, rec, .{}));
        try z.put("head", try number(seq));
        try z.put(key, try number(seq));
        try z.commit();
    }
    const content = try a.alloc(m.schema.Content, 1);
    content[0] = m.schema.Content.fromText(input.id);
    return .{ .content = content };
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
const registry: ev.Registry = .{ .types = &.{.{ .name = name, .description = "Personal infrastructure alert. Only the category is disclosed.", .check = check, .next_poll_ms = 30000, .payloadSchema = .{ .raw = "{\"type\":\"object\",\"properties\":{\"category\":{\"enum\":[\"flow_failure\",\"fleet_unhealthy\",\"resource_pressure\",\"monitor_error\",\"service_health\",\"delivery_check\"]}},\"required\":[\"category\"],\"additionalProperties\":false}" } }} };
fn begin(ptr: *anyopaque, _: m.Frame) std.Io.Writer.Error!*std.Io.Writer {
    return @ptrCast(@alignCast(ptr));
}
fn end(_: *anyopaque) std.Io.Writer.Error!void {}
const Handler = struct {
    tester: bool,
    writer: bool,
    pub fn listTools(self: *Handler, _: *m.Request, _: m.schema.ListParams) !m.schema.ListToolsResult {
        if (self.writer) return .{ .tools = &.{.{ .name = "record_alert", .description = "Append one sanitized alert once.", .inputSchema = .{ .raw =
        \\{"type":"object","additionalProperties":false,"properties":{"id":{"type":"string","format":"uuid"},"at_ms":{"type":"integer"},"category":{"type":"string","enum":["flow_failure","fleet_unhealthy","resource_pressure","monitor_error","service_health","delivery_check"]}},"required":["id","at_ms","category"]}
        } }} };
        if (!self.tester) return .{ .tools = &.{.{ .name = "get_delivery_check", .description = "Read whether a synthetic delivery check has been issued. No live alerts or delivery confirmation.", .inputSchema = .{ .raw =
        \\{"type":"object","properties":{},"additionalProperties":false}
        } }} };
        return .{ .tools = &.{.{ .name = "test_alert", .description = "Schedule a private synthetic delivery check with no external actions.", .inputSchema = .{ .raw =
        \\{"type":"object","additionalProperties":false,"properties":{"request_id":{"type":"string","pattern":"^[0-9a-f]{32}$"}},"required":["request_id"]}
        } }} };
    }
    pub fn callTool(self: *Handler, req: *m.Request, params: m.schema.CallToolParams) !m.schema.CallToolResult {
        if (self.writer) return record(req, params);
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
    if (req.body.len > 8192) return z.respond(413, "text/plain", "");
    const auth = req.header("authorization") orelse "";
    var got: [32]u8 = undefined;
    std.crypto.hash.sha2.Sha256.hash(auth, &got, .{});
    const tester = std.crypto.timing_safe.eql([32]u8, got, test_hash);
    const writer = std.crypto.timing_safe.eql([32]u8, got, writer_hash);
    if (!tester and !writer and !std.crypto.timing_safe.eql([32]u8, got, hash)) return z.respond(401, "text/plain", "");
    var key: [32]u8 = undefined;
    std.crypto.hash.sha2.Sha256.hash(try std.mem.concat(a, u8, &.{ "request-state:", auth }), &key, .{});
    var handler: Handler = .{ .tester = tester, .writer = writer };
    var srv = try m.Server(Handler).init(.failing, a, &handler, .{ .info = .{ .name = "platform", .version = "0.1" }, .extensions = if (tester or writer) &.{} else &.{registry.extension()}, .request_state_secrets = &.{&key} });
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
