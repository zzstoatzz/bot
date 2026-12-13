#!/bin/bash
set -eu
base=${BASE:-$HOME/tangled.org/zzstoatzz.io}
deps=$base/noti/mcp-zig/zig-pkg
out=$PWD
cd "$base/noti/mcp-zig"
sdk=$(mktemp -d)
trap 'rm -rf "$sdk"' EXIT
cp -R "$deps"/mcp-*/src "$sdk/"
sed -i.bak 's/= @fieldParentPtr("node", node);/= @alignCast(@fieldParentPtr("node", node));/' "$sdk/src/server.zig"
sed -i.bak -e "/warned_tool_names:/s/Value(u64)/Value(usize)/" -e "s/const hash = std.hash.Wyhash.hash(0, t.name) | 1;/const hash: usize = @truncate(std.hash.Wyhash.hash(0, t.name) | 1);/" "$sdk/src/server.zig"
zig build-exe -freference-trace=24 -target wasm32-freestanding -mcpu=mvp+bulk_memory+sign_ext+mutable_globals+nontrapping_fptoint -OReleaseSmall -fno-entry -rdynamic --stack 262144 --dep zeldi --dep mcp -Mroot="$out/cell.zig" -Mzeldi="$base/zeldi/sdk/zeldi.zig" --dep zschema -Mmcp="$sdk/src/root.zig" --dep regex -Mzschema=$(echo "$deps"/zschema-*/src/root.zig) -Mregex=$(echo "$deps"/zig_regex-*/src/root.zig) -femit-bin="$out/raw.wasm"
"$base/zeldi/zig-out/bin/stamp" "$out/raw.wasm" "$out/cell.wasm"
