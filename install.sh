#!/bin/sh
# Downloads the Claude Project Starter Kit into .starter-kit/ and adds the /setup-kit command:
#   curl -fsSL https://raw.githubusercontent.com/Anwex-Labs/claude-project-starter-kit/main/install.sh | sh
# It writes only .starter-kit/ and .claude/commands/setup-kit.md, and overwrites nothing. KIT_REF picks
# another branch or tag. Everything is in main(), so a download that is cut short runs nothing.
set -eu

fail() { echo "starter kit: $1" >&2; exit 1; }

main() {
  ref=${KIT_REF:-main}
  command -v tar >/dev/null 2>&1 || fail "tar is needed"
  [ ! -e .starter-kit ] || fail ".starter-kit already exists here. Delete it to download again."
  [ -e .git ] || fail "run this in the root of your git repo (run 'git init' first for a new project)."

  tmp=$(mktemp -d)
  trap 'rm -rf "$tmp"' EXIT
  curl -fsSL "https://github.com/Anwex-Labs/claude-project-starter-kit/archive/$ref.tar.gz" -o "$tmp/kit.tar.gz" \
    || fail "could not download '$ref'"
  mkdir "$tmp/kit"
  tar -xzf "$tmp/kit.tar.gz" -C "$tmp/kit" --strip-components=1 || fail "could not unpack the download"
  [ -f "$tmp/kit/.claude/commands/setup-kit.md" ] || fail "'$ref' has no /setup-kit command"

  mv "$tmp/kit" .starter-kit
  mkdir -p .claude/commands
  [ -e .claude/commands/setup-kit.md ] || cp .starter-kit/.claude/commands/setup-kit.md .claude/commands/

  echo "Starter kit downloaded. Now open Claude Code here and run:  /setup-kit quick"
}

main
