#!/bin/sh
# Downloads the Claude Project Starter Kit into .starter-kit/ and adds the /setup-kit and /update-kit commands:
#   curl -fsSL https://raw.githubusercontent.com/imagh/claude-project-starter-kit/main/install.sh | sh
# It writes only .starter-kit/ and those two files in .claude/commands/, and overwrites nothing. KIT_REF
# picks another branch or tag. Everything is in main(), so a download that is cut short runs nothing.
set -eu

fail() { echo "starter kit: $1" >&2; exit 1; }

main() {
  ref=${KIT_REF:-main}
  command -v tar >/dev/null 2>&1 || fail "tar is needed"
  [ ! -e .starter-kit ] || fail ".starter-kit already exists here. Delete it to download again."
  [ -e .git ] || fail "run this in the root of your git repo (run 'git init' first for a new project)."

  tmp=$(mktemp -d)
  trap 'rm -rf "$tmp"' EXIT
  curl -fsSL "https://github.com/imagh/claude-project-starter-kit/archive/$ref.tar.gz" -o "$tmp/kit.tar.gz" \
    || fail "could not download '$ref'"
  mkdir "$tmp/kit"
  tar -xzf "$tmp/kit.tar.gz" -C "$tmp/kit" --strip-components=1 || fail "could not unpack the download"
  [ -f "$tmp/kit/.claude/commands/setup-kit.md" ] || fail "'$ref' has no /setup-kit command"

  mv "$tmp/kit" .starter-kit
  mkdir -p .claude/commands
  for command in setup-kit update-kit; do
    # Tags before 1.8.0 have no update-kit.md.
    if [ -e ".starter-kit/.claude/commands/$command.md" ] && [ ! -e ".claude/commands/$command.md" ]; then
      cp ".starter-kit/.claude/commands/$command.md" .claude/commands/
    fi
  done

  echo "Starter kit downloaded. Now open Claude Code here and run:"
  echo "  /setup-kit quick   to set up this project"
  echo "  /update-kit        if this project already uses the kit"
}

main
