#!/bin/sh
# Compare by content. --apply updates managed files and keeps local extras.
set -eu
root=$(CDPATH='' cd "$(dirname "$0")/.." && pwd)
source_dir="$root/plugins/nicetool/skills/nicetool"
target="$HOME/.agents/skills/nicetool"
cmp "$root/design.md" "$source_dir/references/design.md" || {
    echo "请先合并项目与仓库 Skill 的 design.md 差异" >&2
    exit 1
}
case "${1:---check}" in
    --apply) rsync -rc --exclude=__pycache__ "$source_dir/" "$target/" ;;
    --check) ;;
    *) echo "Usage: sh scripts/sync-nicetool-skill.sh [--check|--apply]" >&2; exit 2 ;;
esac
changes=$(rsync -rcni --exclude=__pycache__ "$source_dir/" "$target/")
changes=$(printf "%s\n" "$changes" | sed "/^\\.f..T/d")
if [ -n "$changes" ]; then
    printf '%s\n' "$changes"
    exit 1
fi
echo "NiceTool Skill 同步校验通过"
