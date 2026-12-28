"""A Claude Code PreToolUse hook that keeps sessions and agents within a usage budget (CLAUDE.md §8).

Every tool call re-sends the agent's whole context, so the habits that cost most are the ones that add
context or calls for nothing. It refuses these tool calls, and tells the agent what to do instead:

- **A whole read of a big text file** (over `max_whole_read_bytes`), by Read with no offset or limit, or
  by a `cat` whose output is neither piped nor redirected. Read the lines you need (find them with
  `grep -n`), or read `docs/learnings/DIGEST.md` instead of the learnings log. Files with an
  `exempt_suffixes` suffix (images, PDFs) are allowed.
- **A slow test command run directly** (any `runner_only` regex matching a command), in the foreground
  or the background: a background run is then watched by polling its log. Run it through
  `tools/agent/runner.py start`, which waits in one call and prints a short summary. A command that
  invokes `runner.py` itself is allowed, though its arguments name the command.
- **Waiting with `sleep`** of `min_refused_sleep_seconds` or more in a foreground command. Use
  `runner.py wait`, or run the command with run_in_background.
- **Writing a check stamp by hand**: a writing command (or a redirection) aimed at a `check-passed` path.
  The pre-push hook skips the full suite for a stamped tree, so only `runner.py` may write one.
- **A git command that skips a safeguard**: a force push (`--force`, `-f`, `+ref`), `--no-verify` on a
  commit or push, or `git add --force`. The deny rules in `.claude/settings.json` match only the start of
  a command; this also catches the flag after other arguments. `--force-with-lease` is allowed.

The Bash rules look at each simple command of the line, found by `split_command`. It splits on `;`, `&&`,
`||`, `|`, `&`, parentheses and newlines, but not inside quotes or comments, and keeps heredoc bodies as
text. It also splits every script the line runs: a `bash -c` / `sh -c` / `eval` argument, a heredoc,
here-string or `echo` piped into a bare shell, and a `$(…)` or backquoted substitution, quoted or not.
Other quoted text and heredocs only *mention* a command, so the runner and sleep rules ignore them.

It is not a full shell parser. Known gaps, accepted for a usage guard: a script file (`bash x.sh`,
`cat x.sh | bash`), a script that is itself the output of a substitution (`bash -c "$(cat <<EOF …)"`),
a `$(…)` that an unquoted-delimiter heredoc body expands, a program that starts a test run itself
(`python -c "subprocess…"`), and a stamp path built where the line doesn't show it. On a line it can't read (an unclosed quote) every Bash rule
allows the call.

Configuration is `guard.json` beside this file (SETUP.md fills `runner_only` per project). Wiring:
`.claude/settings.json` runs `python3 -I "$CLAUDE_PROJECT_DIR/tools/agent/guard.py"` for Read and Bash.
The hook reads the tool call as JSON on stdin; exit code 2 blocks the call and shows stderr to the agent,
0 allows it. This is a usage guard, not a security control, so unreadable input, a broken config or a
bug here **fails open**: it must never block every tool call. Python 3.9+, standard library only.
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

HEREDOC_START = re.compile(r"<<(?!<)(-?)[ \t]*\\?(['\"]?)([^\s'\"<>;&|()]+)\2")
"""A heredoc operator and its delimiter (`<<'EOF'`, `<<-EOF`), as found inside a `$(…)`."""

QUOTE_ESCAPES_IN_DOUBLE = '"\\$`\n'
SHELLS = {"bash", "sh", "zsh", "dash"}
SHELL_OPTIONS_WITH_VALUE = {"--rcfile", "--init-file"}
KEYWORDS = {"!", "{", "}", "if", "then", "elif", "else", "while", "until", "do"}
WRAPPERS = {
    "env": ({"-u", "-C", "-S", "--unset", "--chdir", "--split-string"}, 0),
    "sudo": ({"-u", "-g", "-C", "-D", "-h", "-p", "-U", "-r", "-t", "-T"}, 0),
    "nice": ({"-n", "--adjustment"}, 0),
    "nohup": (set(), 0),
    "command": (set(), 0),
    "builtin": (set(), 0),
    "exec": ({"-a"}, 0),
    "time": ({"-f", "-o", "--format", "--output"}, 0),
    "timeout": ({"-s", "-k", "--signal", "--kill-after"}, 1),
    "xargs": ({"-n", "-I", "-L", "-P", "-d", "-E", "-s", "-a", "--max-args", "--replace", "--max-lines",
               "--max-procs", "--delimiter", "--eof", "--max-chars", "--arg-file"}, 0),
}
"""Commands that run another command: their options that take a value, and how many plain arguments
(`timeout`'s duration) come before the command."""
PIPE_FEEDERS = {"echo", "printf"}
"""Commands whose arguments are what they write to a pipe."""
ASSIGNMENT = re.compile(r"^[A-Za-z_]\w*=")
MAX_NESTING = 3

SLEEP_DURATION = re.compile(r"^(\d+(?:\.\d+)?)([smhd]?)$")
SLEEP_UNIT_SECONDS = {"": 1, "s": 1, "m": 60, "h": 3600, "d": 86400}
STAMP_DIR_NAME = "check-passed"
STAMP_WRITERS = {"touch", "cp", "mv", "tee", "ln", "mkdir", "install", "rsync", "dd", "python", "python3",
                 "perl", "ruby", "node"} | SHELLS
"""Programs that can write a file themselves; `echo` and `printf` only write through a redirection."""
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

GIT_OPTIONS_WITH_VALUE = {"-C", "-c", "--git-dir", "--work-tree", "--namespace", "--exec-path"}
"""git's own options, before the subcommand, that take the next word as their value."""
GIT_BYPASSES = {
    "push": ({"--force", "--no-verify"}, "f", "o"),
    "commit": ({"--no-verify"}, "n", "mFCctSu"),
    "add": ({"--force"}, "f", ""),
}
"""Per subcommand: the long flags refused, the short flag refused, and the short options whose value may
be attached (`-mfinal`), after which a cluster holds no more flags."""

GIT_MESSAGE = (
    "Refused: this git command skips a safeguard (force push, --no-verify, or adding an ignored file). "
    "Fix what the hook reports, or ask the user to run it themselves."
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
    """Its source text with quoted strings and comments emptied (`grep -n ""`): what it runs, not what
    it says."""
    words: List[str] = field(default_factory=list)
    """Its words with quotes removed, redirections and their targets left out."""
    word_shapes: List[str] = field(default_factory=list)
    """Each word's shape, as in `shape`."""
    redirects: List[Tuple[str, str]] = field(default_factory=list)
    """Each redirection as (operator, target), such as ("2>", "/dev/null") or ("<<", "EOF")."""
    heredoc: str = ""
    """The bodies of its heredocs."""
    substitutions: List[str] = field(default_factory=list)
    """The scripts of its `$(…)` and backquoted substitutions inside its words."""
    ends_with: str = ""
    """The separator after it (`|`, `&&`, a newline), or "" at the end of the line."""

    def command_index(self) -> Optional[int]:
        """Where the command name is in `words`, past assignments, keywords (`do`) and wrappers
        (`timeout 60`, `nice -n 10`); None if there is no command."""
        index = 0
        while index < len(self.words):
            word = self.words[index]
            if ASSIGNMENT.match(word) or word in KEYWORDS:
                index += 1
            elif word == "command" and self.words[index + 1:index + 2] in (["-v"], ["-V"]):
                return None  # `command -v pytest` looks a program up; it runs nothing
            elif word in WRAPPERS:
                options_with_value, plain_arguments = WRAPPERS[word]
                index += 1
                while index < len(self.words) and self.words[index].startswith("-"):  # `env -` too
                    index += 2 if self.words[index] in options_with_value else 1
                index += plain_arguments
            else:
                return index
        return None

    def command(self) -> str:
        """The command's name without its directory (`touch` for `/usr/bin/touch`), or ""."""
        index = self.command_index()
        return os.path.basename(self.words[index]) if index is not None else ""

    def command_shape(self) -> str:
        """The shape of its words from the command name on (`timeout 60 pytest` → `pytest`)."""
        index = self.command_index()
        return " ".join(self.word_shapes[index:]) if index is not None else ""

    def writes_to(self) -> List[str]:
        """The files its output redirections write (`>`, `>>`, `&>`, `2>`, `>&file`; not `2>&1`)."""
        return [target for operator, target in self.redirects
                if ">" in operator and not (operator.endswith(">&") and _is_descriptor(target))]

    def reads_from(self) -> List[str]:
        """The files its input redirections read (`< file`)."""
        return [target for operator, target in self.redirects if operator.lstrip("0123456789") == "<"]

    def here_strings(self) -> List[str]:
        return [target for operator, target in self.redirects if operator.endswith("<<<")]

    def prints_stdout(self) -> bool:
        """Whether its standard output reaches the screen: not piped, not redirected to a file."""
        if self.ends_with in ("|", "|&"):
            return False
        for operator, target in self.redirects:
            fd = operator.rstrip("<>&|-")
            if ">" in operator and fd in ("", "1", "&") and not (operator.endswith(">&") and _is_descriptor(target)):
                return False
        return True


def _is_descriptor(target: str) -> bool:
    return target.isdigit() or target == "-"


class Unparseable(ValueError):
    """The line is not one `split_command` can read (an unclosed quote or substitution)."""


class _Scanner:
    """Reads a Bash line character by character into Segments (see `split_command`)."""

    def __init__(self, command: str):
        self.command = command
        self.segments: List[Segment] = []
        self.current = Segment()
        self.start = 0
        self.shape: List[str] = []
        self.word: Optional[List[str]] = None
        self.word_shape: List[str] = []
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
            elif char == "$" and command[i + 1:i + 2] == "'":  # $'…': backslash escapes the quote
                end = i + 2
                while end < len(command) and command[end] != "'":
                    end += 2 if command[end] == "\\" else 1
                if end >= len(command):
                    raise Unparseable("unclosed $' quote")
                self._add(command[i + 2:end], "''")
                i = end + 1
            elif char == '"':
                i = self._double_quoted(i)
            elif char == "`":
                end = self._backquote_end(i)
                self.current.substitutions.append(command[i + 1:end])
                self._add(command[i:end + 1], command[i:end + 1])
                i = end + 1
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
        """Reads the double-quoted string opening at `i`, noting the substitutions in it; returns the
        index after its closing quote."""
        command, text, j = self.command, [], i + 1
        while j < len(command) and command[j] != '"':
            if command[j] == "\\" and command[j + 1:j + 2] and command[j + 1] in QUOTE_ESCAPES_IN_DOUBLE:
                text.append(command[j + 1] if command[j + 1] != "\n" else "")
                j += 2
            elif command.startswith("$(", j):
                end = self._paren_end(j + 1)
                self.current.substitutions.append(command[j + 2:end])
                text.append(command[j:end + 1])
                j = end + 1
            elif command[j] == "`":
                end = self._backquote_end(j)
                self.current.substitutions.append(command[j + 1:end])
                text.append(command[j:end + 1])
                j = end + 1
            else:
                text.append(command[j])
                j += 1
        if j >= len(command):
            raise Unparseable("unclosed double quote")
        self._add("".join(text), '""')
        return j + 1

    def _paren_end(self, opening: int) -> int:
        """The index of the `)` that closes the `(` at `opening`, past quotes and heredoc bodies inside
        (`"$(cat <<'EOF' … 1) … EOF )"`, the usual way to pass a commit or PR body)."""
        command, depth, j = self.command, 0, opening
        heredocs: List[Tuple[str, bool]] = []
        while j < len(command):
            char = command[j]
            heredoc = HEREDOC_START.match(command, j) if char == "<" else None
            if char == "\\":
                j += 2
            elif char in "'\"":
                end = _quote_end(command, j)
                if end == -1:
                    raise Unparseable("unclosed quote in $(")
                j = end + 1
            elif heredoc:
                heredocs.append((heredoc.group(3), heredoc.group(1) == "-"))
                j = heredoc.end()
            elif char == "\n" and heredocs:
                j += 1
                for delimiter, strip_tabs in heredocs:
                    _, j = _heredoc_body(command, j, delimiter, strip_tabs)
                heredocs = []
            else:
                depth += {"(": 1, ")": -1}.get(char, 0)
                if depth == 0:
                    return j
                j += 1
        raise Unparseable("unclosed $(")

    def _backquote_end(self, opening: int) -> int:
        end = self.command.find("`", opening + 1)
        if end == -1:
            raise Unparseable("unclosed backquote")
        return end

    def _add(self, text: str, shape: str) -> None:
        if self.word is None:
            self.word, self.word_shape = [], []
        self.word.append(text)
        self.word_shape.append(shape)
        self.shape.append(shape)

    def _end_word(self) -> None:
        if self.word is None:
            return
        word, shape, self.word = "".join(self.word), "".join(self.word_shape), None
        if self.pending_redirect is None:
            self.current.words.append(word)
            self.current.word_shapes.append(shape)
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
        for delimiter, strip_tabs, segment in self.pending_heredocs:
            body, i = _heredoc_body(self.command, i, delimiter, strip_tabs)
            segment.heredoc += body
        self.pending_heredocs = []
        return i


def _heredoc_body(command: str, start: int, delimiter: str, strip_tabs: bool) -> Tuple[str, int]:
    """The heredoc body starting at `start` and the index after its closing line. A body with no closing
    line runs to the end, as in Bash."""
    lines, i = [], start
    while i < len(command):
        end = command.find("\n", i)
        end = len(command) if end == -1 else end
        line, i = command[i:end], end + 1
        if (line.lstrip("\t") if strip_tabs else line) == delimiter:
            break
        lines.append(line)
    return "".join(line + "\n" for line in lines), min(i, len(command))


def _quote_end(command: str, opening: int) -> int:
    """The index of the quote that closes the one at `opening` (backslash escapes count only in
    double quotes), or -1."""
    if command[opening] == "'":
        return command.find("'", opening + 1)
    j = opening + 1
    while j < len(command) and command[j] != '"':
        j += 2 if command[j] == "\\" else 1
    return j if j < len(command) else -1


def split_command(command: str, nesting: int = 0) -> List[Segment]:
    """The simple commands of a Bash line (see the module docstring), each followed by the commands of
    the scripts it runs. Raises Unparseable on an unclosed quote or substitution."""
    segments: List[Segment] = []
    previous: Optional[Segment] = None
    for segment in _Scanner(command).scan():
        segments.append(segment)
        if nesting < MAX_NESTING:
            for script in _scripts_run_by(segment, previous):
                try:
                    segments.extend(split_command(script, nesting + 1))
                except Unparseable:
                    pass  # the outer segment is still checked
        previous = segment
    return segments


def _scripts_run_by(segment: Segment, previous: Optional[Segment]) -> List[str]:
    """The scripts a segment runs from strings: its substitutions, `eval`'s words, a shell's `-c`
    argument, and what a bare shell reads on stdin. None for a `runner.py` call: it runs them itself."""
    if RUNNER_CALL.search(segment.shape):
        return []
    scripts = list(segment.substitutions)
    index = segment.command_index()
    if index is None:
        return scripts
    if segment.command() == "eval":
        scripts.append(" ".join(segment.words[index + 1:]))
    for position in range(index, len(segment.words)):
        if os.path.basename(segment.words[position]) not in SHELLS:
            continue
        mode, script = _shell_invocation(segment.words, position + 1)
        if mode == "c" and script is not None:
            scripts.append(script)
        elif mode == "stdin" and position == index:
            scripts.extend(_stdin_scripts(segment, previous))
    return scripts


def _shell_invocation(words: List[str], start: int) -> Tuple[str, Optional[str]]:
    """How a shell whose options start at `words[start]` gets its script: ("c", the `-c` string),
    ("stdin", None) or ("file", None)."""
    c_flag = s_flag = False
    j = start
    while j < len(words):
        word = words[j]
        if word == "--":
            j += 1
            break
        if word in SHELL_OPTIONS_WITH_VALUE:
            j += 2
        elif word.startswith("--"):
            j += 1
        elif len(word) > 1 and word[0] in "-+":
            if word[0] == "-":
                c_flag = c_flag or "c" in word[1:]
                s_flag = s_flag or "s" in word[1:]
            j += 2 if word[-1] in "oO" else 1  # `-o pipefail`, `-euo pipefail`
        else:
            break
    if c_flag:
        return "c", words[j] if j < len(words) else None
    if j >= len(words) or s_flag:
        return "stdin", None
    return "file", None


def _stdin_scripts(segment: Segment, previous: Optional[Segment]) -> List[str]:
    """What a bare shell reads on stdin, where the line shows it: its heredoc or here-string, or the
    heredoc, here-string or `echo` words of the command piped into it."""
    feeds = [segment.heredoc] + segment.here_strings()
    if previous is not None and previous.ends_with in ("|", "|&"):
        feeds += [previous.heredoc] + previous.here_strings()
        index = previous.command_index()
        if index is not None and previous.command() in PIPE_FEEDERS:
            feeds.append(" ".join(previous.words[index + 1:]))
    return [feed for feed in feeds if feed.strip()]


def decide(payload, config: dict) -> Optional[str]:
    """Why this tool call is refused, or None to allow it."""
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
            or _git_bypass(segments)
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
    """A command that names a stamp path (in its words, redirections or heredoc; not a comment) and can
    write it: an unquoted writing program anywhere in its words (`timeout 5 touch`, `find -exec touch`),
    or an output redirection into the stamp folder. A `cd`, `export` or assignment that names the folder
    makes every later write in the line count. `ls`, `grep "touch"` or `gh … --body "…"` only mention it."""
    aimed = False
    for segment in segments:
        named = segment.words + [target for _, target in segment.redirects] + [segment.heredoc]
        mentions = any(STAMP_DIR_NAME in text for text in named)
        if mentions or aimed:
            if any(os.path.basename(shape) in STAMP_WRITERS for shape in segment.word_shapes):
                return STAMP_MESSAGE
            targets = segment.writes_to()
            if any(STAMP_DIR_NAME in target for target in targets) or (aimed and targets):
                return STAMP_MESSAGE
        if mentions and (segment.command() in ("cd", "pushd", "export") or segment.command_index() is None):
            aimed = True
    return None


def _git_bypass(segments: List[Segment]) -> Optional[str]:
    """A git push, commit or add with a flag from GIT_BYPASSES, or a push of a `+ref`, anywhere in its
    arguments. A quoted message is one word, so text that only mentions a flag is allowed."""
    for segment in segments:
        if segment.command() != "git":
            continue
        words = segment.words[segment.command_index() + 1:]
        while words and words[0].startswith("-"):
            words = words[2 if words[0] in GIT_OPTIONS_WITH_VALUE else 1:]
        if not words or words[0] not in GIT_BYPASSES:
            continue
        long_flags, short_flag, value_options = GIT_BYPASSES[words[0]]
        options_ended = False
        for word in words[1:]:
            if words[0] == "push" and word.startswith("+"):
                return GIT_MESSAGE
            if options_ended or not word.startswith("-"):
                continue
            if word == "--":
                options_ended = True
            elif word.startswith("--"):
                if word in long_flags:
                    return GIT_MESSAGE
            else:
                for letter in word[1:]:
                    if letter == short_flag:
                        return GIT_MESSAGE
                    if letter in value_options:
                        break
    return None


def _direct_slow_command(segments: List[Segment], config: dict) -> Optional[str]:
    """A command whose shape (quoted text emptied), or whose shape from the command name on, matches a
    `runner_only` pattern."""
    patterns = config.get("runner_only") or []
    for segment in segments:
        if RUNNER_CALL.search(segment.shape):
            continue
        shapes = (segment.shape, segment.command_shape())
        if any(re.search(pattern, shape) for pattern in patterns for shape in shapes):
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
    """A `cat` that prints a big file into the context, named as an argument or by `<`. `cd` in the same
    command moves the base for relative paths; a pipe or a stdout redirection means it isn't printed."""
    base = Path(cwd) if cwd else Path.cwd()
    for segment in segments:
        words = segment.words
        if len(words) == 2 and words[0] == "cd":
            try:
                base = base / Path(words[1]).expanduser()
            except RuntimeError:  # `~nosuchuser`
                base = base / words[1]
            continue
        if not words or words[0] != "cat" or not segment.prints_stdout():
            continue
        for name in [word for word in words[1:] if not word.startswith("-")] + segment.reads_from():
            reason = _too_big(base / name, config)
            if reason:
                return reason
    return None


def main(stdin=sys.stdin, stderr=sys.stderr, config: Optional[dict] = None) -> int:
    """Hook entry point: 2 (with the reason on stderr) blocks the call, 0 allows it."""
    try:
        payload = json.load(stdin)
    except ValueError:
        return 0
    try:
        reason = decide(payload, config if config is not None else load_config())
    except Exception:  # noqa: BLE001 — a bug here must fail open, never break every tool call
        return 0
    if reason is None:
        return 0
    stderr.write(reason + "\n")
    return 2


if __name__ == "__main__":
    sys.exit(main())
