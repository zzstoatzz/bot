set -eu
mkdir -p "$2"
cp -R "$1/." "$2/"
sed -i.bak 's/= @fieldParentPtr("node", node);/= @alignCast(@fieldParentPtr("node", node));/' "$2/server.zig"
sed -i.bak -e "/warned_tool_names:/s/Value(u64)/Value(usize)/" -e "s/const hash = std.hash.Wyhash.hash(0, t.name) | 1;/const hash: usize = @truncate(std.hash.Wyhash.hash(0, t.name) | 1);/" "$2/server.zig"
