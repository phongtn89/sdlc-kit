#!/usr/bin/env python3
"""Mutation check for the "must never happen" tests (spec 009).

Copies the kit to a temporary folder, removes one enforcement mechanism at a time (an exact text replacement) and runs
`tests.test_never` in the copy; every mutation must make it fail. The real kit is never written. Takes about a minute
and a half, so it is not part of the unit suite: run it by hand before a release and quote the result.

A mutation counts as caught only when a test FAILS. A run that only errors (an import error, a flaky teardown) or times
out is reported as not caught, because an error can hide a mutation the assertions miss.

Exit 0: every mutation was caught. 1: at least one was not. 2: the script itself is out of date (the baseline does not
pass, or a text to replace is not found exactly once).
"""
import os
import re
import shutil
import subprocess
import sys
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
IGNORE = shutil.ignore_patterns(".git", "__pycache__", ".worktrees", ".sdlc", "specs", "evals", "*.pyc")
TEST_COMMAND = [sys.executable, "-B", "-m", "unittest", "tests.test_never"]

HOOKS = "bin/sdlc_hooks.py"
GATE = "bin/sdlc_gate.py"
VERIFY = "bin/sdlc_verify.py"
CLI = "bin/sdlc"

# (label, [(file, text that occurs exactly once, replacement), ...])
MUTATIONS = [
    ("push on red: the bash hook never refuses", [(HOOKS, "    return deny(reason)\n", '    return ""\n')]),
    ("push on red: the bash hook sees no push", [(HOOKS, "    found = pushes(cmd)", "    found = False")]),
    ("push on red: a failed command in the record passes",
     [(GATE, "    reason = sdlc_verify.green_reason(record, out.strip())", "    reason = None")]),
    ("push on red: a record for another revision is accepted", [(VERIFY, "        if rev != head:", "        if False:")]),
    ("push on red: a dirty record is accepted", [(VERIFY, "        if dirty:\n", "        if False:\n")]),
    ("push on red: the clean-tree check is dropped",
     [(GATE, '    return ["tree changed since the record"] if out.strip() else []', "    return []")]),
    ("opt-in: enforce is not read at run time", [(HOOKS, 'if cfg.get("enforce") is not True:', "if False:")]),
    ("opt-in: any truthy enforce counts", [(HOOKS, 'if cfg.get("enforce") is not True:', 'if not cfg.get("enforce"):')]),
    ("hooks: one of the three entries is not rendered",
     [(HOOKS, "    for name in NAMES:\n        out.setdefault", "    for name in NAMES[:2]:\n        out.setdefault")]),
    ("source edit: the edit hook never refuses",
     [(HOOKS, '    return deny("sdlc: refused: %s is source', '    return "" and deny("sdlc: refused: %s is source')]),
    ("source edit: every file counts as a document", [(HOOKS, "if not source_path(root, cfg, path, cwd):", "if True:")]),
    ("source edit: no active spec is ever found",
     [(HOOKS, 'm = BRANCH_RE.match(out.strip()) if status == "ok" else None', "m = None")]),
    ("source edit: a draft status counts as approved", [(GATE, "    if word not in (\"approved\", \"implemented\"):", "    if False:")]),
    ("source edit: the digest comparison is dropped",
     [(GATE, '    problems = ["%s changed since approval" % p for p in PARTS if h[p][:12] != m.group(p)]', "    problems = []"),
      (GATE, '    if not problems and h["combined"] != m.group("hex"):', "    if False:")]),
    ("tick: any tick passes the gate",
     [(GATE, "        if not any(names_id(l, tid) and any(h in commits for h in HASH_RE.findall(l)) for l in log):",
       "        if False:")]),
    ("tick: a made-up commit counts as evidence", [(GATE, "commits = {tok for tok, a in zip(tokens, answers) if COMMIT_LINE.match(a)}",
                                                    "commits = set(tokens)")]),
    ("tick: the stop hook never warns", [(HOOKS, '    if code != 1:\n        return ""\n    problems = out[:-1]',
                                          '    if True:\n        return ""\n    problems = out[:-1]')]),
    ("tick: the stop hook refuses", [(HOOKS, '    return note("spec %s has ticked tasks', '    return deny("spec %s has ticked tasks')]),
    ("reviewer: the Claude role keeps every tool", [(CLI, '        if ro:\n            lines.append("tools: Read, Grep, Glob" + (", Bash" if bash else ""))',
                                                      '        if False:\n            lines.append("tools: Read, Grep, Glob" + (", Bash" if bash else ""))')]),
    ("reviewer: the Copilot role keeps every tool",
     [(CLI, "lines.append(\"tools: ['read', 'search']\" if ro else", "lines.append(\"tools: ['read', 'search']\" if False else")]),
    ("reviewer: the read-only flag is never read", [(CLI, '    ro = fm.get("access") == "read-only"', "    ro = False")]),
    # Added after review pass 1 of spec 009: each of these survived the first version of tests/test_never.py.
    ("hooks: Write, MultiEdit and NotebookEdit are not routed to the edit hook",
     [(HOOKS, '"edit": "Edit|Write|MultiEdit|NotebookEdit"', '"edit": "Edit"')]),
    ("hooks: the bash hook matches no tool", [(HOOKS, 'MATCHERS = {"bash": "Bash",', 'MATCHERS = {"bash": "Shell",')]),
    ("hooks: the bash hook runs after the tool", [(HOOKS, 'EVENTS = {"bash": "PreToolUse",', 'EVENTS = {"bash": "PostToolUse",')]),
    ("hooks: the edit hook runs after the tool", [(HOOKS, '"edit": "PreToolUse", "stop"', '"edit": "PostToolUse", "stop"')]),
    ("push on red: `git -C <dir> push` is not seen",
     [(HOOKS, 'GIT_WITH_ARG = {"-C", "-c",', 'GIT_WITH_ARG = {"-c",')]),
    ("push on red: wrappers such as sudo hide the push", [(HOOKS, "        elif base in WRAPPERS:", "        elif False:")]),
    ("push on red: `bash -c` hides the push", [(HOOKS, "    if prog in SHELLS and depth < 2:", "    if False:")]),
    ("push on red: a full path to git hides the push",
     [(HOOKS, "    prog, rest = os.path.basename(words[0]), words[1:]", "    prog, rest = words[0], words[1:]")]),
    ("source edit: the digest leaves out spec.md",
     [(GATE, '        "spec": sha(normalise("spec", read_doc(os.path.join(folder, "spec.md"), "spec.md"))),', '        "spec": sha(""),')]),
    ("source edit: the digest leaves out tasks.md",
     [(GATE, '        "tasks": sha(normalise("tasks", read_doc(os.path.join(folder, "tasks.md"), "tasks.md"))),', '        "tasks": sha(""),')]),
    ("source edit: the digest leaves out the contracts", [(GATE, '        "contracts": sha(contracts_text(folder)),', '        "contracts": sha(""),')]),
    ("tick: another task's log line counts as evidence",
     [(GATE, "        if not any(names_id(l, tid) and any(", "        if not any(True and any(")]),
    ("reviewer: the Claude role may delegate to an agent",
     [(CLI, '            lines.append("tools: Read, Grep, Glob" + (", Bash" if bash else ""))',
       '            lines.append("tools: Read, Grep, Glob, Agent" + (", Bash" if bash else ""))')]),
    ("hooks: the kit path is not quoted in the entry", [(HOOKS, "    k = shlex.quote(cli)\n", "    k = cli\n")]),
    ("reviewer: the Claude tools line is rendered after the front matter",
     [(CLI, '        if ro:\n            lines.append("tools: Read, Grep, Glob" + (", Bash" if bash else ""))', "        if False:\n            pass"),
      (CLI, '    lines.append("---")\n    return ("\\n".join(lines) + "\\n" + body)',
       '    lines.append("---")\n    return ("\\n".join(lines) + "\\n" + ("tools: Read, Grep, Glob\\n" if ro and target == "claude" else "") + body)')]),
    ("reviewer: a second Copilot tools line carries write tools",
     [(CLI, '        if both:\n            lines.append("target: github-copilot")',
       '        lines.append("tools: [\'read\', \'search\', \'edit\', \'execute\']")\n        if both:\n            lines.append("target: github-copilot")')]),
    ("opt-in: only the bash hook honours enforce off",
     [(HOOKS, 'if cfg.get("enforce") is not True:', 'if cfg.get("enforce") is not True and name == "bash":')]),
    ("hooks: the deny names the wrong event", [(HOOKS, '"hookEventName": "PreToolUse", "permissionDecision"', '"hookEventName": "PostToolUse", "permissionDecision"')]),
    ("hooks: the deny carries no reason under the host's key", [(HOOKS, '"permissionDecisionReason": reason', '"reason": reason')]),
    ("push on red: `bash -lc` hides the push", [(HOOKS, 'SHELL_C = re.compile(r"^-[A-Za-z]*c[A-Za-z]*$")', 'SHELL_C = re.compile(r"^-c$")')]),
    ("push on red: shell keywords hide the push",
     [(HOOKS, 'KEYWORDS = {"{", "!", "if", "then", "else", "elif", "do", "while", "until"}', "KEYWORDS = set()")]),
    ("push on red: a pipe does not end a command", [(HOOKS, 'PUNCT = ";&|()<>\\n"', 'PUNCT = ";&()<>\\n"')]),
    ("push on red: sudo options hide the push", [(HOOKS, 'WRAPPERS = {"sudo": {"-u", "-g"},', 'WRAPPERS = {"sudo": set(),')]),
    ("push on red: nohup hides the push", [(HOOKS, '"nohup": set(), ', "")]),
    ("reviewer: the Copilot role may run a shell",
     [(CLI, "lines.append(\"tools: ['read', 'search']\" if ro else", "lines.append(\"tools: ['read', 'search', 'shell']\" if ro else")]),
    # Spec 010: the reviewing roles' Bash, limited by the bash hook to the configured check commands.
    ("reviewer checks: the role gate is removed",
     [(HOOKS, "        if role:  # before the gates below", "        if False:  # before the gates below")]),
    ("reviewer checks: a prefix match instead of the exact command",
     [(HOOKS, 'cmd.strip(" \\t\\r\\n") in allowed.values():', 'any(cmd.strip().startswith(v) for v in allowed.values()):')]),
    ("reviewer checks: the role gate sits after the enforce gate",
     [(HOOKS, "        if role:  # before the gates below, which return early, so a role file's Bash is never left unchecked\n"
              "            return role_gate(root, data, role, read_config, safe_path)\n", ""),
      (HOOKS, '            return ""\n        if "repos" in cfg:  # the stop hook fires every turn: silent',
       '            return ""\n        if role:\n            return role_gate(root, data, role, read_config, safe_path)\n'
       '        if "repos" in cfg:  # the stop hook fires every turn: silent')]),
    ("reviewer checks: the sandbox flag is not read", [(HOOKS, 'tool_input.get("dangerouslyDisableSandbox")', "False")]),
    ("reviewer checks: silence instead of the explicit allow",
     [(HOOKS, 'return decision("allow", "sdlc: a configured check command")', 'return ""')]),
    ("reviewer checks: an unreadable config fails open",
     [(HOOKS, "    except Exception:\n        return refuse_role(role, unread)", '    except Exception:\n        return ""')]),
    ("reviewer checks: a workspace config is not refused",
     [(HOOKS, '        if "repos" in cfg:\n            return refuse_role(role, " in a workspace config; run sdlc update")\n', "")]),
    ("reviewer checks: enforce off is not refused",
     [(HOOKS, '        if not enforced:\n            return refuse_role(role, " while enforce is off; run sdlc update")\n', "")]),
    ("reviewer checks: no project or lock lets the role through",
     [(HOOKS, """            return refuse_role(role, ": the project's config or lock could not be read") if role else \"\"""",
       '            return ""')]),
    ("reviewer checks: a bash entry under another event counts",
     [(HOOKS, 'return event == "PreToolUse" and group_hash(g)', "return group_hash(g)")]),
    ("reviewer checks: Bash rendered without enforce",
     [(HOOKS, '    if config.get("enforce") is not True or "claude" not in targets or "repos" in config:\n        return False\n',
       '    if "claude" not in targets or "repos" in config:\n        return False\n')]),
    ("reviewer checks: Bash rendered with a skipped bash entry",
     [(HOOKS, "        return False\n    return bash_entry_ok(text, cli, local)", "        return False\n    return True")]),
    ("reviewer checks: a write tool added to the reviewing roles",
     [(CLI, '"tools: Read, Grep, Glob" + (", Bash" if bash else "")', '"tools: Read, Grep, Glob" + (", Bash, Edit" if bash else "")')]),
    # Added after review pass 1 of spec 010 (B1, B2, A1, A4).
    ("reviewer checks: the hook input is cut at the cap",
     [(CLI, "        raw = sys.stdin.buffer.read().decode(", "        raw = sys.stdin.buffer.read(sdlc_hooks.INPUT_CAP + 1).decode(")]),
    ("reviewer checks: hooks switched off locally are ignored",
     [(CLI, "    local = local_settings_text(target)\n    entry_ok", "    local = None\n    entry_ok")]),
    ("reviewer checks: the settings file always goes first",
     [(CLI, "    if entry_ok:\n        w, r = settings_write(", "    if True:\n        w, r = settings_write("),
      (CLI, "    if not entry_ok:\n        w, r = settings_write(", "    if False:\n        w, r = settings_write(")]),
    ("reviewer checks: an escaped role name in a large input is not parsed",
     [(HOOKS, "                data = json.loads(raw)\n                role = check_role(data)", "                data = None\n                role = check_role(data)")]),
    ("reviewer checks: the role list is empty",
     [(HOOKS, 'CHECK_ROLES = ("sdlc-reviewer", "sdlc-security-reviewer")', "CHECK_ROLES = ()")]),
]


class MutationError(Exception):
    """The script is out of date: a text to replace is not in the file exactly once."""


def apply(work, edits):
    for rel, old, new in edits:
        path = os.path.join(work, *rel.split("/"))
        with open(path, encoding="utf-8") as f:
            text = f.read()
        if text.count(old) != 1:
            raise MutationError("%s: expected exactly one occurrence, found %d of: %s" % (rel, text.count(old), old.strip()[:70]))
        with open(path, "w", encoding="utf-8") as f:
            f.write(text.replace(old, new))


TIMEOUT = 600


def outcome(work, command):
    """`pass`, `fail` (at least one assertion failed), `error` (it broke without a failure) or `timeout`."""
    try:
        p = subprocess.run(command, cwd=work, capture_output=True, text=True, timeout=TIMEOUT)
    except subprocess.TimeoutExpired:
        return "timeout"
    if p.returncode == 0:
        return "pass"
    tail = (p.stdout + p.stderr).strip().splitlines()[-1:] or [""]
    # "(failures=2, errors=1)" or "(errors=1, failures=2)", not "expected failures=1" on its own
    return "fail" if re.search(r"[(,] ?failures=[1-9]", tail[0]) else "error"


def run(kit, mutations, command=TEST_COMMAND, say=print):
    """The labels of the mutations no test failed on. Raises MutationError."""
    survivors = []
    with tempfile.TemporaryDirectory() as tmp:
        # Paths with a space: an unquoted kit path in a hook command works anywhere else and fails here.
        base = os.path.join(tmp, "base kit")
        shutil.copytree(kit, base, ignore=IGNORE)
        if outcome(base, command) != "pass":
            raise MutationError("the tests do not pass on the unmutated copy")
        for n, (label, edits) in enumerate(mutations):
            work = os.path.join(tmp, "m %d" % n)
            shutil.copytree(base, work)
            apply(work, edits)
            result = outcome(work, command)
            if result == "fail":
                say("killed   %s" % label)
            else:
                survivors.append(label)
                say("%s %s" % ({"pass": "SURVIVED", "error": "ERRORED ", "timeout": "TIMEOUT "}[result], label))
            shutil.rmtree(work)
    return survivors


def main(argv=None):
    """Optional arguments select mutations whose label contains one of them (to re-run a few)."""
    only = argv if argv is not None else sys.argv[1:]
    chosen = [m for m in MUTATIONS if not only or any(w in m[0] for w in only)]
    if not chosen:
        print("mutate_never: no mutation matches %s" % ", ".join(only))
        return 2
    try:
        survivors = run(ROOT, chosen)
    except MutationError as e:
        print("mutate_never: %s" % e)
        return 2
    print("mutate_never: %d of %d mutations caught by a failing test" % (len(chosen) - len(survivors), len(chosen)))
    return 1 if survivors else 0


if __name__ == "__main__":
    sys.exit(main())
