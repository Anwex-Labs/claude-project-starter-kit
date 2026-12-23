"""A Claude Code PreToolUse hook that keeps sessions and agents within a usage budget (CLAUDE.md §8).

Every tool call re-sends the agent's whole context, so the habits that cost most are the ones that add
context or calls for nothing. It refuses these tool calls, and tells the agent what to do instead:

- **A whole read of a big text file** (over `max_whole_read_bytes`), by Read with no offset or limit, or
  by a `cat` whose output is neither piped nor redirected. Read the lines you need (find them with
  `grep -n`), or read `docs/learnings/DIGEST.md` instead of the learnings log. Files with an
  `exempt_suffixes` suffix (images, PDFs) are allowed.
- **A slow test command run directly** (any `runner_only` regex matching a command segment), in the
  foreground or the background: a background run is then watched by polling its log. Run it through
  `tools/agent/runner.py start`, which waits in one call and prints a short summary. A segment that
  invokes `runner.py` itself is allowed, though its arguments name the command.
- **Waiting with `sleep`** of `min_refused_sleep_seconds` or more in a foreground command. Use
  `runner.py wait`, or run the command with run_in_background.
- **Writing a check stamp by hand** (a `check-passed` path with a writing command, or redirected into):
  the pre-push hook skips the full suite for a stamped tree, so only `runner.py` may write one.

The Bash rules look at each simple command of the line, found by `split_command`: it splits on `;`, `&&`,
`||`, `|`, `&`, parentheses and newlines, but not inside quotes; it treats heredoc bodies as text; and
it also splits the script of a `bash -c` / `sh -c` / `eval`. Quoted text and heredocs only *mention* a
command, so the runner and sleep rules ignore them. It is not a full shell parser: on a line it cannot
read (an unclosed quote) every Bash rule allows the call.

Configuration is `guard.json` beside this file (SETUP.md fills `runner_only` per project). Wiring:
`.claude/settings.json` runs `python3 -I "$CLAUDE_PROJECT_DIR/tools/agent/guard.py"` for Read and Bash.
The hook reads the tool call as JSON on stdin; exit code 2 blocks the call and shows stderr to the agent,
0 allows it. This is a usage guard, not a security control, so unreadable input or a broken config
**fails open**: a bug here must never block every tool call. Python 3.9+, standard library only.
"""
import json
import os
import re
import sys
from dataclasses import dataclass, field
from pathlib import Path
from typing import List, Optional, Tuple

CONFIG_PATH = Path(__file__).resolve().parent / "guard.json"

DEFAULTS = {
    "max_whole_read_bytes": 48000,
    "exempt_suffixes": [".png", ".jpg", ".jpeg", ".gif", ".webp", ".pdf"],
    "runner_only": [],
    "min_refused_sleep_seconds": 5,
}

SEPARATORS = ("&&", "||", "|&", ";;", ";", "&", "|", "(", ")", "\n")
"""What ends a simple command, longest first."""

REDIRECT = re.compile(r"(?:\d+|&)?(?:>>|>&|>\||<<<|<<-|<<|<>|<&|>|<)")
"""A redirection operator with its optional file descriptor (`2>`, `&>>`, `<<-`)."""

QUOTE_ESCAPES_IN_DOUBLE = '"\\$`\n'
SHELLS = {"bash", "sh", "zsh", "dash"}
KEYWORDS = {"!", "{", "}", "if", "then", "elif", "else", "while", "until", "do", "time"}
WRAPPERS = {"env", "sudo", "command", "builtin", "exec", "nohup", "nice", "xargs"}
ASSIGNMENT = re.compile(r"^[A-Za-z_]\w*=")
MAX_NESTING = 3

SLEEP_DURATION = re.compile(r"^(\d+(?:\.\d+)?)([smhd]?)$")
SLEEP_UNIT_SECONDS = {"": 1, "s": 1, "m": 60, "h": 3600, "d": 86400}
STAMP_DIR_NAME = "check-passed"
STAMP_WRITERS = {"touch", "cp", "mv", "tee", "ln", "mkdir", "install", "rsync", "dd", "python", "python3",
                 "perl"} | SHELLS
"""Commands that can write a file themselves; `echo` and `printf` only write through a redirection."""
RUNNER_CALL = re.compile(r"(?:^|[\s/])runner\.py\s")

READ_MESSAGE = (
    "{name} is {kb} KB, too big to read whole (usage budget, CLAUDE.md §8). Find the lines you need with "
    "`grep -n`, then Read with offset/limit. For the learnings log, read docs/learnings/DIGEST.md instead."
)

RUNNER_MESSAGE = (
    "Run slow test commands through the runner, not directly (usage budget, CLAUDE.md §8): "
    "`python3 -I tools/agent/runner.py start <worktree> <tag> -- <command>` with the Bash timeout set to "
    "600000 (or `runner.py check <worktree> <tag>` for the full suite). It runs the command detached, "
    "waits up to 9 minutes in this one call and prints a short summary, so there is no log to watch. If it "
    "says still running, call `runner.py wait <tag>`. For a mutation, use `runner.py mutate`."
)

SLEEP_MESSAGE = (
    "Don't wait with sleep: every check after it re-sends your whole context. For a test run, call "
    "`python3 -I tools/agent/runner.py wait <tag>` (one call that blocks up to 9 minutes; Bash timeout "
    "600000). For anything else, run it with run_in_background and carry on: you are told when it ends."
)

STAMP_MESSAGE = (
    "Only tools/agent/runner.py writes check stamps (after a passing, unfiltered full suite on the exact "
    "tree). A hand-written stamp would let a push skip its tests."
)


def load_config(path: Path = CONFIG_PATH) -> dict:
    """`guard.json` over the defaults; the defaults alone if the file is missing or broken."""
    try:
        loaded = json.loads(path.read_text())
    except (OSError, ValueError):
        return dict(DEFAULTS)
    if not isinstance(loaded, dict):
        return dict(DEFAULTS)
    return dict(DEFAULTS, **loaded)


@dataclass
class Segment:
    """One simple command of a Bash line, as much of it as the rules need."""

    text: str = ""
    """Its source text, quotes kept, heredoc bodies left out."""
    shape: str = ""
    """Its source text with every quoted string emptied (`grep -n ""`): what it runs, not what it says."""
    words: List[str] = field(default_factory=list)
    """Its words with quotes removed, redirections and their targets left out."""
    redirects: List[Tuple[str, str]] = field(default_factory=list)
    """Each redirection as (operator, target), such as ("2>", "/dev/null") or ("<<", "EOF")."""
    heredoc: str = ""
    """The bodies of its heredocs."""
    ends_with: str = ""
    """The separator after it (`|`, `&&`, a newline), or "" at the end of the line."""

    def command_index(self) -> Optional[int]:
        """Where the command name is in `words`, past assignments, keywords (`do`) and wrappers
        (`env`, `xargs`) with their options; None if there is no command."""
        index, after_wrapper = 0, False
        while index < len(self.words):
            word = self.words[index]
            if (ASSIGNMENT.match(word) or word in KEYWORDS or word in WRAPPERS
                    or (after_wrapper and word.startswith("-"))):
                after_wrapper = after_wrapper or word in WRAPPERS
                index += 1
                continue
            return index
        return None

    def command(self) -> str:
        """The command's name without its directory (`touch` for `/usr/bin/touch`), or ""."""
        index = self.command_index()
        return os.path.basename(self.words[index]) if index is not None else ""

    def writes_to(self) -> List[str]:
        """The targets of its output redirections (`>`, `>>`, `&>`, `2>`)."""
        return [target for operator, target in self.redirects if ">" in operator and not operator.endswith(">&")]

    def prints_stdout(self) -> bool:
        """Whether its standard output reaches the screen: not piped, not redirected to a file."""
        if self.ends_with in ("|", "|&"):
            return False
        for operator, target in self.redirects:
            fd = operator.rstrip("<>&|-")
            if ">" in operator and fd in ("", "1", "&") and not (operator.endswith(">&") and target.isdigit()):
                return False
        return True


class Unparseable(ValueError):
    """The line is not one `split_command` can read (an unclosed quote)."""


class _Scanner:
    """Reads a Bash line character by character into Segments (see `split_command`)."""

    def __init__(self, command: str):
        self.command = command
        self.segments: List[Segment] = []
        self.current = Segment()
        self.start = 0
        self.shape: List[str] = []
        self.word: Optional[List[str]] = None
        self.pending_redirect: Optional[str] = None
        self.pending_heredocs: List[Tuple[str, bool, Segment]] = []

    def scan(self) -> List[Segment]:
        command, i = self.command, 0
        while i < len(command):
            char = command[i]
            if char == "\\":
                if command[i + 1:i + 2] == "\n":  # a line continuation
                    i += 2
                    continue
                self._add(command[i + 1:i + 2], command[i:i + 2])
                i += 2
            elif char == "'":
                end = command.find("'", i + 1)
                if end == -1:
                    raise Unparseable("unclosed single quote")
                self._add(command[i + 1:end], "''")
                i = end + 1
            elif char == '"':
                i = self._double_quoted(i)
            elif char == "#" and self.word is None:  # a comment, to the end of the line
                end = command.find("\n", i)
                i = len(command) if end == -1 else end
            elif char in " \t":
                self._end_word()
                self.shape.append(char)
                i += 1
            else:
                redirect = REDIRECT.match(command, i) if self.word is None or char in "<>" else None
                separator = next((s for s in SEPARATORS if command.startswith(s, i)), None)
                if redirect:
                    self._end_word()
                    self.pending_redirect = redirect.group(0)
                    self.shape.append(redirect.group(0))
                    i = redirect.end()
                elif separator:
                    self._end_segment(separator, i)
                    i += len(separator)
                    self.start = i
                    if separator == "\n":
                        i = self._read_heredoc_bodies(i)
                        self.start = i
                else:
                    self._add(char, char)
                    i += 1
        self._end_segment("", len(command))
        return self.segments

    def _double_quoted(self, i: int) -> int:
        """Reads the double-quoted string opening at `i`; returns the index after its closing quote."""
        command, text, j = self.command, [], i + 1
        while j < len(command) and command[j] != '"':
            if command[j] == "\\" and command[j + 1:j + 2] and command[j + 1] in QUOTE_ESCAPES_IN_DOUBLE:
                text.append(command[j + 1] if command[j + 1] != "\n" else "")
                j += 2
            else:
                text.append(command[j])
                j += 1
        if j >= len(command):
            raise Unparseable("unclosed double quote")
        self._add("".join(text), '""')
        return j + 1

    def _add(self, text: str, shape: str) -> None:
        if self.word is None:
            self.word = []
        self.word.append(text)
        self.shape.append(shape)

    def _end_word(self) -> None:
        if self.word is None:
            return
        word, self.word = "".join(self.word), None
        if self.pending_redirect is None:
            self.current.words.append(word)
            return
        self.current.redirects.append((self.pending_redirect, word))
        if self.pending_redirect in ("<<", "<<-"):
            self.pending_heredocs.append((word, self.pending_redirect == "<<-", self.current))
        self.pending_redirect = None

    def _end_segment(self, separator: str, end: int) -> None:
        self._end_word()
        self.pending_redirect = None  # `<(…)`: a process substitution has no target word
        segment = self.current
        segment.text = self.command[self.start:end].strip()
        segment.shape = "".join(self.shape).strip()
        segment.ends_with = separator
        if segment.words or segment.redirects:
            self.segments.append(segment)
        self.current, self.shape = Segment(), []

    def _read_heredoc_bodies(self, i: int) -> int:
        """Skips the bodies of the heredocs opened on the line just ended, giving each to its segment, and
        returns where the next command starts. A body with no closing line runs to the end, as in Bash."""
        command = self.command
        for delimiter, strip_tabs, segment in self.pending_heredocs:
            lines = []
            while i < len(command):
                end = command.find("\n", i)
                end = len(command) if end == -1 else end
                line, i = command[i:end], end + 1
                if (line.lstrip("\t") if strip_tabs else line) == delimiter:
                    break
                lines.append(line)
            segment.heredoc += "".join(line + "\n" for line in lines)
        self.pending_heredocs = []
        return min(i, len(command))


def split_command(command: str, nesting: int = 0) -> List[Segment]:
    """The simple commands of a Bash line (see the module docstring), each followed by the commands of
    the script it runs through `bash -c`, `sh -c` or `eval`. Raises Unparseable on an unclosed quote."""
    segments = []
    for segment in _Scanner(command).scan():
        segments.append(segment)
        script = _inline_script(segment)
        if script is not None and nesting < MAX_NESTING:
            try:
                segments.extend(split_command(script, nesting + 1))
            except Unparseable:
                pass  # the outer segment is still checked
    return segments


def _inline_script(segment: Segment) -> Optional[str]:
    """The script a segment runs as a string: the argument of `bash -c` (or `-ec`…), or `eval`'s words."""
    index = segment.command_index()
    if index is None:
        return None
    name, rest = segment.command(), segment.words[index + 1:]
    if name == "eval":
        return " ".join(rest)
    if name not in SHELLS:
        return None
    for position, word in enumerate(rest):
        if not word.startswith("-") or word == "--":
            return None
        if "c" in word[1:] and not word.startswith("--") and position + 1 < len(rest):
            return rest[position + 1]
    return None


def decide(payload, config: dict) -> Optional[str]:
    """Why this tool call is refused, or None to allow it. Never raises on odd input."""
    if not isinstance(payload, dict) or not isinstance(payload.get("tool_input"), dict):
        return None
    tool_input = payload["tool_input"]
    if payload.get("tool_name") == "Read":
        return _whole_read_of_big_file(tool_input, config)
    if payload.get("tool_name") == "Bash":
        command = tool_input.get("command")
        if not isinstance(command, str):
            return None
        try:
            segments = split_command(command)
        except Unparseable:
            return None
        cwd = payload.get("cwd") if isinstance(payload.get("cwd"), str) else None
        background = tool_input.get("run_in_background") is True
        return (
            _hand_written_stamp(segments)
            or _direct_slow_command(segments, config)
            or (None if background else _waiting_with_sleep(segments, config))
            or _cat_of_big_file(segments, cwd, config)
        )
    return None


def _whole_read_of_big_file(tool_input: dict, config: dict) -> Optional[str]:
    path = tool_input.get("file_path")
    if not isinstance(path, str) or "offset" in tool_input or "limit" in tool_input:
        return None
    return _too_big(Path(path), config)


def _too_big(file: Path, config: dict) -> Optional[str]:
    exempt = {suffix.lower() for suffix in config["exempt_suffixes"]}
    if file.suffix.lower() in exempt or not file.is_file():
        return None
    size = file.stat().st_size
    if size <= config["max_whole_read_bytes"]:
        return None
    return READ_MESSAGE.format(name=file.name, kb=size // 1000)


def _hand_written_stamp(segments: List[Segment]) -> Optional[str]:
    """A command that names a stamp path (in its text or its heredoc) and can write it: a writing
    command, or an output redirection into the stamp folder. `ls` or `gh … --body "…"` only mention it."""
    for segment in segments:
        if STAMP_DIR_NAME not in segment.text and STAMP_DIR_NAME not in segment.heredoc:
            continue
        if segment.command() in STAMP_WRITERS or any(STAMP_DIR_NAME in t for t in segment.writes_to()):
            return STAMP_MESSAGE
    return None


def _direct_slow_command(segments: List[Segment], config: dict) -> Optional[str]:
    """A segment whose shape (quoted text emptied) matches a `runner_only` pattern."""
    patterns = config["runner_only"]
    for segment in segments:
        if RUNNER_CALL.search(segment.shape):
            continue
        if any(re.search(pattern, segment.shape) for pattern in patterns):
            return RUNNER_MESSAGE
    return None


def _waiting_with_sleep(segments: List[Segment], config: dict) -> Optional[str]:
    for segment in segments:
        index = segment.command_index()
        if index is None or segment.command() != "sleep" or index + 1 >= len(segment.words):
            continue
        duration = SLEEP_DURATION.match(segment.words[index + 1])
        if not duration:
            continue
        seconds = float(duration.group(1)) * SLEEP_UNIT_SECONDS[duration.group(2)]
        if seconds >= config["min_refused_sleep_seconds"]:
            return SLEEP_MESSAGE
    return None


def _cat_of_big_file(segments: List[Segment], cwd: Optional[str], config: dict) -> Optional[str]:
    """A `cat` that prints a big file into the context. `cd` in the same command moves the base for
    relative paths; a pipe, a stdout redirection or an input redirection means no file is printed whole."""
    base = Path(cwd) if cwd else Path.cwd()
    for segment in segments:
        words = segment.words
        if len(words) == 2 and words[0] == "cd":
            base = base / Path(words[1]).expanduser()
            continue
        if not words or words[0] != "cat" or not segment.prints_stdout():
            continue
        if any(operator.lstrip("0123456789").startswith("<") for operator, _ in segment.redirects):
            continue
        for word in words[1:]:
            if not word.startswith("-"):
                reason = _too_big(base / word, config)
                if reason:
                    return reason
    return None


def main(stdin=sys.stdin, stderr=sys.stderr, config: Optional[dict] = None) -> int:
    """Hook entry point: 2 (with the reason on stderr) blocks the call, 0 allows it."""
    try:
        payload = json.load(stdin)
    except ValueError:
        return 0
    reason = decide(payload, config if config is not None else load_config())
    if reason is None:
        return 0
    stderr.write(reason + "\n")
    return 2


if __name__ == "__main__":
    sys.exit(main())
