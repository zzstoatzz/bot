const std = @import("std");

pub fn build(b: *std.Build) void {
    const target = b.standardTargetOptions(.{});
    const zeldi = b.dependency("zeldi", .{ .target = target, .optimize = .ReleaseSafe });
    const wasm = buildPlatform(b, zeldi);
    b.getInstallStep().dependOn(&b.addInstallFileWithDir(wasm, .{ .custom = "cells" }, "platform.wasm").step);
}

fn buildPlatform(b: *std.Build, zeldi: *std.Build.Dependency) std.Build.LazyPath {
    const cell = b.addExecutable(.{
        .name = "platform",
        .root_module = b.createModule(.{
            .root_source_file = b.path("cell.zig"),
            .target = b.resolveTargetQuery(.{
                .cpu_arch = .wasm32,
                .os_tag = .freestanding,
                .cpu_model = .{ .explicit = &std.Target.wasm.cpu.mvp },
                .cpu_features_add = std.Target.wasm.featureSet(&.{ .bulk_memory, .sign_ext, .mutable_globals, .nontrapping_fptoint }),
            }),
            .optimize = .ReleaseSmall,
            .strip = true,
            .imports = &.{.{ .name = "zeldi", .module = zeldi.module("zeldi") }},
        }),
    });
    const sdk = b.dependency("mcp", .{ .target = cell.root_module.resolved_target.?, .optimize = .ReleaseSmall });
    const patch = b.addSystemCommand(&.{"bash"});
    patch.addFileArg(b.path("patch-sdk.sh"));
    patch.addDirectoryArg(sdk.path("src"));
    const patched = patch.addOutputDirectoryArg("src");
    const mcp = b.createModule(.{ .root_source_file = patched.path(b, "root.zig") });
    mcp.addImport("zschema", sdk.module("mcp").import_table.get("zschema").?);
    cell.root_module.addImport("mcp", mcp);
    cell.entry = .disabled;
    cell.rdynamic = true;
    cell.stack_size = 256 * 1024;
    const stamp = b.addRunArtifact(zeldi.artifact("stamp"));
    stamp.addFileArg(cell.getEmittedBin());
    return stamp.addOutputFileArg("platform.wasm");
}
