import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unittest

sys.dont_write_bytecode = True  # the module under test must not leave bytecode in the kit

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CLI = os.path.join(ROOT, "bin", "sdlc")
sys.path.insert(0, os.path.join(ROOT, "bin"))

SPEC = """# Spec: Demo

Feature: demo
Number: 005
Status: draft <!-- draft | approved | implemented | superseded by NNN | rejected (YYYY-MM-DD: reason). sdlc-analyze sets approved. -->
Approved: <!-- name, YYYY-MM-DD; filled when approved -->
Owner: o
Created: 2026-11-04
Track: T3

## Intent

Why.

## Requirements

- **FR-001**: The system MUST do a thing.
"""
PLAN = """# Plan: Demo

Spec: [spec.md](spec.md) · Status: draft · Created: 2026-11-04

## Summary

How.
"""
TASKS = """# Tasks: Demo

Inputs: [spec.md](spec.md), [plan.md](plan.md) · Status: draft · Created: 2026-11-04 · Branch: `feat/x`

Verify:
- Narrow: `x`

Legend: `- [x] T001 [S1] example` is a tick.

## S1

- [ ] T001 [S1] Do the first thing — files: a.py
- [ ] T002 [S1] Do the second thing

## Human steps

- [ ] H1 Approve

## Progress log

- 2026-11-04 start
"""
CONTRACT = "# Contract\n\nExit 0 on success.\n"
APPROVED_RE = re.compile(r"^Approved: (?P<by>[^,\n]+), (?P<date>\d{4}-\d{2}-\d{2}), digest sha256:(?P<hex>[0-9a-f]{64}) "
                         r"\(spec (?P<s>[0-9a-f]{12}), plan (?P<p>[0-9a-f]{12}), tasks (?P<t>[0-9a-f]{12}), "
                         r"contracts (?P<c>[0-9a-f]{12})\)(?:\s*<!--.*-->)?\s*$", re.M)


def run(*args, env=None, timeout=30, cli=CLI):
    e = dict(os.environ)
    e.update(env or {})
    p = subprocess.run([sys.executable, "-B", cli] + list(args), capture_output=True, text=True, timeout=timeout, env=e)
    return p.returncode, p.stdout, p.stderr


def git(d, *args):
    subprocess.run(["git", "-C", d, "-c", "user.email=a@b", "-c", "user.name=x"] + list(args),
                   check=True, capture_output=True, text=True)


class Proj(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.d = os.path.join(self._tmp.name, "proj")
        os.mkdir(self.d)
        self.f = os.path.join(self.d, "specs", "005-demo")
        os.makedirs(os.path.join(self.f, "contracts"))
        self.put("spec.md", SPEC)
        self.put("plan.md", PLAN)
        self.put("tasks.md", TASKS)
        self.put("contracts/c.md", CONTRACT)

    def put(self, rel, text, mode="w"):
        with open(os.path.join(self.f, *rel.split("/")), mode, newline="") as f:
            f.write(text)

    def get(self, rel):
        with open(os.path.join(self.f, *rel.split("/")), newline="") as f:
            return f.read()

    def edit(self, rel, old, new):
        t = self.get(rel)
        self.assertIn(old, t)
        self.put(rel, t.replace(old, new, 1))

    def gate(self, name, *extra, **kw):
        return run("gate", name, self.d, *extra, **kw)

    def approve(self, by="Alice Nguyen"):
        code, out, err = self.gate("approve", "--spec", "005", "--by", by)
        self.assertEqual(code, 0, out + err)
        return out

    def approved(self):
        return self.gate("approved", "--spec", "005")

    def repo(self):
        git(self.d, "init", "-q")
        git(self.d, "add", "-A")
        git(self.d, "commit", "-q", "-m", "init")


class Approve(Proj):
    def test_approve_writes_status_and_the_approved_line_and_nothing_else(self):
        before = self.get("spec.md").split("\n")
        out = self.approve()
        after = self.get("spec.md").split("\n")
        changed = [i for i, (a, b) in enumerate(zip(before, after)) if a != b]
        self.assertEqual(len(before), len(after))
        self.assertEqual(len(changed), 2, changed)
        status = after[changed[0]]
        self.assertTrue(status.startswith("Status: approved <!-- draft | approved |"), status)
        m = APPROVED_RE.match(after[changed[1]])
        self.assertIsNotNone(m, after[changed[1]])
        self.assertEqual(m.group("by"), "Alice Nguyen")
        self.assertIn("<!-- name, YYYY-MM-DD; filled when approved -->", after[changed[1]])  # old comment kept
        last = out.strip().split("\n")[-1]
        self.assertRegex(last, r"^gate approve: PASS \(approved by Alice Nguyen on \d{4}-\d{2}-\d{2}, digest sha256:[0-9a-f]{12}\.\.\.\)$")

    def test_approved_passes_after_approve_and_when_implemented(self):
        self.approve()
        code, out, _ = self.approved()
        self.assertEqual(code, 0, out)
        self.assertEqual(out.strip().split("\n")[-1], "gate approved: PASS")
        self.edit("spec.md", "Status: approved", "Status: implemented")
        self.assertEqual(self.approved()[0], 0)

    def test_unknown_gate_is_exit_2_with_one_error_line_and_no_gate_line(self):
        code, out, _ = self.gate("bogus", "--spec", "005")
        self.assertEqual(code, 2)
        self.assertTrue(out.startswith("sdlc: error:"))
        self.assertNotIn("gate bogus", out)

    def test_spec_forms(self):
        self.approve()
        self.assertEqual(self.gate("approved", "--spec", "specs/005-demo")[0], 0)
        self.assertEqual(self.gate("approved", "--spec", "specs/005-demo/")[0], 0)
        self.assertEqual(self.gate("approved", "--spec", os.path.join(self.d, "specs", "005-demo"))[0], 2)  # absolute
        os.makedirs(os.path.join(self.d, "elsewhere"))
        shutil.copy(os.path.join(self.f, "spec.md"), os.path.join(self.d, "elsewhere", "spec.md"))
        self.assertEqual(self.gate("approved", "--spec", "elsewhere")[0], 2)  # outside spec_dir
        self.assertEqual(self.gate("approved", "--spec", "../x")[0], 2)
        self.assertEqual(self.gate("approved", "--spec", "009")[0], 2)  # missing
        os.makedirs(os.path.join(self.d, "specs", "005-other"))
        self.assertEqual(self.gate("approved", "--spec", "005")[0], 2)  # ambiguous
        self.assertEqual(self.gate("approved")[0], 2)  # --spec required

    def test_a_symlinked_spec_folder_found_by_number_cannot_escape(self):
        outside = os.path.join(self._tmp.name, "outside", "006-y")
        os.makedirs(outside)
        for name in ("spec.md", "plan.md", "tasks.md"):
            shutil.copy(os.path.join(self.f, name), os.path.join(outside, name))
        os.symlink(outside, os.path.join(self.d, "specs", "006-y"))
        before = open(os.path.join(outside, "spec.md")).read()
        for args in (("approve", "--spec", "006", "--by", "Eve"), ("approved", "--spec", "006"),
                     ("evidence-for-ticks", "--spec", "006")):
            self.assertEqual(self.gate(*args)[0], 2, args)
        self.assertEqual(open(os.path.join(outside, "spec.md")).read(), before)

    def test_by_is_required_for_approve_and_refused_elsewhere(self):
        self.assertEqual(self.gate("approve", "--spec", "005")[0], 2)
        self.assertEqual(self.gate("approved", "--spec", "005", "--by", "x")[0], 2)
        self.assertEqual(self.gate("green-at-head", "--spec", "005")[0], 2)
        self.assertEqual(self.gate("green-at-head", "--by", "x")[0], 2)


class Digest(Proj):
    def after_approval(self):
        self.approve()
        self.assertEqual(self.approved()[0], 0)

    def fails_naming(self, part):
        code, out, _ = self.approved()
        self.assertEqual(code, 1, out)
        self.assertIn("%s changed since approval" % part, out)
        self.assertEqual(out.strip().split("\n")[-1].split(" (")[0], "gate approved: FAIL")

    def test_edits_that_must_fail(self):
        cases = [
            ("spec", "spec.md", "MUST do a thing", "MUST do another thing"),
            ("plan", "plan.md", "How.", "How, differently."),
            ("contracts", "contracts/c.md", "Exit 0", "Exit 1"),
            ("tasks", "tasks.md", "Do the first thing", "Do the first and a half thing"),
            ("tasks", "tasks.md", "files: a.py", "files: a.py, b.py"),
            ("tasks", "tasks.md", "- Narrow: `x`", "- Narrow: `y`"),
            ("tasks", "tasks.md", "Branch: `feat/x`", "Branch: `feat/y`"),
            ("tasks", "tasks.md", "- [ ] T002 [S1] Do the second thing\n", "- [ ] T002 [S1] Do the second thing\n- [ ] T003 [S1] New task\n"),
        ]
        for part, rel, old, new in cases:
            with self.subTest(part=part, old=old):
                self.setUp()
                self.after_approval()
                self.edit(rel, old, new)
                self.fails_naming(part)

    def test_a_long_odd_status_token_does_not_hide_text(self):
        self.after_approval()
        self.edit("plan.md", "\u00b7 Status: draft \u00b7", "\u00b7 Status: draft-HIDDEN-x \u00b7")
        self.fails_naming("plan")
        self.setUp()
        self.after_approval()
        self.edit("spec.md", "Status: approved <!--", "Status: approved(HIDDEN) <!--")
        self.assertEqual(self.approved()[0], 1)  # the status check itself refuses the odd word

    def test_text_hidden_on_status_and_approved_lines_is_not_ignored(self):
        self.after_approval()
        self.edit("spec.md", "Status: approved <!--", "Status: approved NEWREQ: the system shall X <!--")
        self.fails_naming("spec")
        self.setUp()
        self.after_approval()
        self.edit("spec.md", "<!-- name, YYYY-MM-DD; filled when approved -->", "<!-- name, YYYY-MM-DD; filled when approved, and more -->")
        self.fails_naming("spec")
        self.setUp()
        self.after_approval()
        self.edit("plan.md", "· Status: draft ·", "· Status: draft SECRET-CHANGE ·")
        self.fails_naming("plan")
        self.setUp()
        self.after_approval()
        self.edit("tasks.md", "· Status: draft ·", "· Status: draft SECRET-CHANGE ·")
        self.fails_naming("tasks")

    def test_a_new_and_a_removed_contract_file_fail(self):
        self.after_approval()
        self.put("contracts/d.md", "# D\n")
        self.fails_naming("contracts")
        os.remove(os.path.join(self.f, "contracts", "d.md"))
        self.assertEqual(self.approved()[0], 0)
        os.remove(os.path.join(self.f, "contracts", "c.md"))
        self.fails_naming("contracts")

    def test_text_cannot_hide_behind_a_progress_log_heading_in_spec_or_plan(self):
        for rel in ("spec.md", "plan.md"):
            self.setUp()
            self.after_approval()
            self.put(rel, self.get(rel) + "\n## Progress log\n\nThe system MUST also do evil.\n")
            self.assertEqual(self.approved()[0], 1, rel)

    def test_stray_status_and_approved_lines_are_not_ignored(self):
        self.after_approval()
        self.put("spec.md", self.get("spec.md") + "\nStatus: whatever\nApproved: someone\n")
        self.fails_naming("spec")
        self.setUp()
        self.after_approval()
        self.put("plan.md", self.get("plan.md") + "\nSee x · Status: hidden · more text\n")
        self.fails_naming("plan")
        self.setUp()
        self.after_approval()
        self.put("tasks.md", self.get("tasks.md").replace("## S1", "## S1\n\nNote · Status: hidden · text\n"))
        self.fails_naming("tasks")

    def test_ordinary_work_keeps_the_approval(self):
        self.after_approval()
        self.edit("tasks.md", "- [ ] T001", "- [x] T001")
        self.edit("tasks.md", "- [ ] H1", "- [X] H1")
        self.put("tasks.md", self.get("tasks.md") + "- 2026-11-05 `abc1234` T001 done\n")
        self.edit("tasks.md", "Status: approved", "Status: approved") if "Status: approved" in self.get("tasks.md") else None
        self.edit("tasks.md", "· Status: draft ·", "· Status: approved ·")
        self.edit("plan.md", "· Status: draft ·", "· Status: approved ·")
        self.edit("spec.md", "Status: approved", "Status: implemented")
        code, out, _ = self.approved()
        self.assertEqual(code, 0, out)

    def test_crlf_files_give_the_same_digest(self):
        import sdlc_gate
        a = sdlc_gate.digest(self.f)
        for rel in ("spec.md", "plan.md", "tasks.md", "contracts/c.md"):
            self.put(rel, self.get(rel).replace("\n", "\r\n"))
        self.assertEqual(sdlc_gate.digest(self.f), a)

    def test_numbered_and_table_boxes_are_not_normalised(self):
        self.edit("tasks.md", "## Human steps", "## Human steps\n\n1. [ ] numbered\n| [ ] | cell |")
        self.after_approval()
        self.edit("tasks.md", "1. [ ] numbered", "1. [x] numbered")
        self.fails_naming("tasks")


class ApprovedFailures(Proj):
    def test_draft_and_no_digest_lines(self):
        code, out, _ = self.approved()
        self.assertEqual(code, 1)
        self.assertIn("status is draft, not approved", out)
        self.edit("spec.md", "Status: draft", "Status: approved")
        for line in ("Approved: <!-- name, YYYY-MM-DD; filled when approved -->", "Approved: sam, 2026-11-03 (in chat)",
                     "Approved: a, 2026-11-04, digest sha256:" + "0" * 64,
                     "Approved: a, 2026-11-04, digest sha256:" + "0" * 64 + " (spec 000000000000, plan 000000000000, tasks 000000000000)"):
            lines = self.get("spec.md").split("\n")
            i = next(n for n, l in enumerate(lines) if l.startswith("Approved:"))
            lines[i] = line
            self.put("spec.md", "\n".join(lines))
            code, out, _ = self.approved()
            self.assertEqual(code, 1, line)
            self.assertIn("no approval digest on the Approved line", out)

    def test_hand_edited_combined_digest_with_matching_prefixes(self):
        self.approve()
        t = self.get("spec.md")
        m = re.search(r"digest sha256:([0-9a-f]{64})", t)
        self.put("spec.md", t.replace(m.group(1), m.group(1)[:12] + "f" * 52))
        code, out, _ = self.approved()
        self.assertEqual(code, 1)
        self.assertIn("approval digest does not match the documents", out)

    def test_legacy_approvals_report_no_digest(self):
        # Approval lines written by hand before `gate approve` existed: approved or implemented, but no digest.
        for status, approved in (("approved", "Sam, 2026-11-03 (in chat; both passes closed) <!-- name, YYYY-MM-DD; filled when approved -->"),
                                 ("implemented", "Sam, 2026-11-03 (H1, in chat: plan, scope)"), ("implemented", "Sam, 2026-11-04")):
            self.setUp()
            text = re.sub(r"(?m)^Status:.*$", "Status: " + status, self.get("spec.md"), count=1)
            self.put("spec.md", re.sub(r"(?m)^Approved:.*$", lambda m: "Approved: " + approved, text, count=1))
            self.assertIn("Approved: " + approved, self.get("spec.md"))
            code, out, _ = self.approved()
            self.assertEqual(code, 1, (approved, out))
            self.assertIn("no approval digest", out, approved)

    def test_missing_documents_and_status_line(self):
        self.approve()
        self.put("spec.md", self.get("spec.md").replace("Status: approved", "Statu: approved"))
        code, out, _ = self.approved()
        self.assertEqual((code, "status is missing, not approved" in out), (1, True))
        self.setUp()
        self.approve()
        os.remove(os.path.join(self.f, "plan.md"))
        self.assertEqual(self.approved()[0], 2)
        self.setUp()
        self.approve()
        os.remove(os.path.join(self.f, "tasks.md"))
        self.assertEqual(self.approved()[0], 2)

    def test_draft_without_a_plan_is_exit_1_not_2(self):
        os.remove(os.path.join(self.f, "plan.md"))
        self.assertEqual(self.approved()[0], 1)

    def test_body_lines_that_look_like_approval_are_ignored(self):
        self.put("spec.md", self.get("spec.md") + "\nApproved: x, 2026-01-01, digest sha256:" + "a" * 64 + "\n")
        code, out, _ = self.approved()
        self.assertIn("status is draft", out)
        self.edit("spec.md", "Status: draft", "Status: approved")
        self.assertIn("no approval digest", self.approved()[1])

    def test_bad_documents_are_exit_2(self):
        self.approve()
        with open(os.path.join(self.f, "tasks.md"), "wb") as f:
            f.write(b"\xff\xfe not utf8")
        self.assertEqual(self.approved()[0], 2)
        self.put("tasks.md", "x" * (2 * 1024 * 1024 + 1))
        self.assertEqual(self.approved()[0], 2)
        os.remove(os.path.join(self.f, "tasks.md"))
        os.mkfifo(os.path.join(self.f, "tasks.md"))
        self.assertEqual(self.approved()[0], 2)  # a FIFO must not hang the gate


class ApproveRefusals(Proj):
    def refused(self, *extra):
        before = self.get("spec.md")
        code, out, _ = self.gate("approve", "--spec", "005", *extra)
        self.assertEqual(code, 2, out)
        self.assertEqual(self.get("spec.md"), before)
        return out

    def test_statuses_that_cannot_be_approved(self):
        for st in ("implemented", "rejected (2026-01-01: no)", "superseded by 007"):
            self.setUp()
            self.edit("spec.md", "Status: draft", "Status: " + st)
            self.refused("--by", "A")
        self.setUp()
        self.edit("spec.md", "Status: draft <!--", "Status: <!--")  # a status whose first token is the comment opener
        self.refused("--by", "A")
        self.setUp()
        self.edit("spec.md", "Status: draft <!-- draft | approved", "Status:")
        self.refused("--by", "A")

    def test_header_lines_must_be_exactly_present(self):
        self.edit("spec.md", "Approved: <!--", "Approvd: <!--")
        self.refused("--by", "A")
        self.setUp()
        self.edit("spec.md", "## Intent", "## Intent\n\nStatus: draft")  # only the header counts: still exactly one
        code, out, _ = self.gate("approve", "--spec", "005", "--by", "A")
        self.assertEqual(code, 0, out)

    def test_missing_plan_or_tasks(self):
        os.remove(os.path.join(self.f, "plan.md"))
        self.refused("--by", "A")
        self.setUp()
        os.remove(os.path.join(self.f, "tasks.md"))
        self.refused("--by", "A")

    def test_bad_names(self):
        for by in ("", "   ", "a,b", "a\nb", "a\rb", "a<!--b", "a-->b", "x" * 81, " lead", "trail ", "a\u2028b", "a\u2029b"):
            with self.subTest(by=by):
                self.refused("--by", by)

    def test_nul_and_other_control_characters_are_not_valid_names(self):
        import sdlc_gate
        for by in ("a\x00b", "a\x1fb", "a\x7fb", "a\x85b", "a\u200bb", "a\u00a0b", "a\ufeffb", "a\tb"):
            self.assertFalse(sdlc_gate.valid_by(by), repr(by))
        self.assertTrue(sdlc_gate.valid_by("Zo\u00eb M\u00fcller"))

    def test_symlinked_spec_is_refused(self):
        real = os.path.join(self._tmp.name, "real-spec.md")
        shutil.move(os.path.join(self.f, "spec.md"), real)
        os.symlink(real, os.path.join(self.f, "spec.md"))
        code, out, _ = self.gate("approve", "--spec", "005", "--by", "A")
        self.assertEqual(code, 2)
        self.assertIn("symlink", out)

    def test_re_approve_replaces_the_digest_and_keeps_comments(self):
        self.approve()
        first = self.get("spec.md")
        self.edit("plan.md", "How.", "How, again.")
        self.assertEqual(self.approved()[0], 1)
        self.approve("Bob")
        second = self.get("spec.md")
        self.assertNotEqual(first, second)
        self.assertEqual(self.approved()[0], 0)
        self.assertIn("Bob", second)
        self.assertIn("<!-- name, YYYY-MM-DD; filled when approved -->", second)

    def test_crlf_missing_final_newline_and_mode_are_preserved(self):
        text = self.get("spec.md").replace("\n", "\r\n").rstrip("\r\n")
        self.put("spec.md", text)
        os.chmod(os.path.join(self.f, "spec.md"), 0o644)
        self.approve()
        after = self.get("spec.md")
        self.assertNotIn("\n", after.replace("\r\n", ""))
        self.assertFalse(after.endswith("\n"))
        self.assertEqual(os.stat(os.path.join(self.f, "spec.md")).st_mode & 0o777, 0o644)
        self.assertEqual(self.approved()[0], 0)

    def test_failed_write_leaves_the_spec_and_removes_the_temp_file(self):
        import sdlc_gate
        before = self.get("spec.md")
        def boom(a, b):
            raise OSError("disk full")
        with self.assertRaises(OSError):
            sdlc_gate.approve(self.f, "A", replace=boom)
        self.assertEqual(self.get("spec.md"), before)
        self.assertEqual(sorted(os.listdir(self.f)), ["contracts", "plan.md", "spec.md", "tasks.md"])

    def test_a_non_ascii_name_survives_an_ascii_terminal(self):
        code, out, err = self.gate("approve", "--spec", "005", "--by", "Zoë Müller", env={"PYTHONIOENCODING": "ascii"})
        self.assertEqual(code, 0, out + err)
        self.assertIn("Zoë Müller", self.get("spec.md"))
        self.assertEqual(self.approved()[0], 0)


class GreenProj(Proj):
    """A project with a configured test command and real git, plus helpers for `verify` records."""
    def setup_repo(self, test_cmd=None):
        cmd = test_cmd or "%s -c pass" % sys.executable
        os.makedirs(os.path.join(self.d, ".sdlc"), exist_ok=True)
        with open(os.path.join(self.d, ".sdlc", "config.json"), "w") as f:
            json.dump({"commands": {"test": cmd}}, f)
        self.repo()

    def verify(self):
        return run("verify", self.d)

    def green(self, *extra, **kw):
        return run("gate", "green-at-head", self.d, *extra, **kw)

    def reason_lines(self, out):
        return [l for l in out.strip().split("\n")[:-1]]

    def record_path(self):
        return os.path.join(self.d, ".sdlc", "evidence", "verify.json")

    def fake_git(self, body, name="fakebin"):
        d = os.path.join(self._tmp.name, name)
        os.makedirs(d, exist_ok=True)
        with open(os.path.join(d, "git"), "w") as f:
            f.write("#!/bin/sh\n" + body + "\n")
        os.chmod(os.path.join(d, "git"), 0o755)
        return {"PATH": d + os.pathsep + os.environ["PATH"]}


class GreenAtHead(GreenProj):
    def test_passes_for_a_clean_current_green_record(self):
        self.setup_repo()
        self.assertEqual(self.verify()[0], 0)
        code, out, _ = self.green()
        self.assertEqual(code, 0, out)
        self.assertEqual(out.strip(), "gate green-at-head: PASS")

    def test_each_failure_names_its_reason(self):
        self.setup_repo()
        code, out, _ = self.green()
        self.assertEqual((code, self.reason_lines(out)), (1, ["no record"]))
        self.verify()
        with open(os.path.join(self.d, "new.txt"), "w") as f:
            f.write("x")
        code, out, _ = self.green()
        self.assertEqual((code, self.reason_lines(out)), (1, ["tree changed since the record"]))
        git(self.d, "add", "-A")
        git(self.d, "commit", "-q", "-m", "n")
        code, out, _ = self.green()
        self.assertEqual((code, self.reason_lines(out)), (1, ["record is for another revision"]))
        with open(os.path.join(self.d, "more.txt"), "w") as f:
            f.write("x")
        self.verify()  # taken on a dirty tree
        code, out, _ = self.green()
        self.assertEqual((code, self.reason_lines(out)), (1, ["record was dirty"]))

    def test_a_failed_command_in_the_record(self):
        self.setup_repo("%s -c 'import sys; sys.exit(1)'" % sys.executable)
        self.assertEqual(self.verify()[0], 1)
        code, out, _ = self.green()
        self.assertEqual((code, self.reason_lines(out)), (1, ["a command did not pass"]))

    def test_unreadable_records_are_exit_1_and_never_hang(self):
        self.setup_repo()
        os.makedirs(os.path.dirname(self.record_path()), exist_ok=True)
        with open(self.record_path(), "w") as f:
            f.write("{not json")
        code, out, _ = self.green()
        self.assertEqual((code, self.reason_lines(out)), (1, ["unreadable record"]))
        os.remove(self.record_path())
        os.mkfifo(self.record_path())
        code, out, _ = self.green(timeout=10)
        self.assertEqual((code, self.reason_lines(out)), (1, ["unreadable record"]))
        os.remove(self.record_path())
        with open(self.record_path(), "w") as f:
            f.write("[" + " " * (1024 * 1024 + 10) + "]")
        code, out, _ = self.green()
        self.assertEqual((code, self.reason_lines(out)), (1, ["unreadable record"]))
        os.remove(self.record_path())
        with open(self.record_path(), "w") as f:
            json.dump({"version": 2}, f)
        self.assertEqual(self.reason_lines(self.green()[1]), ["record shape or version wrong"])

    def test_a_deeply_nested_record_is_unreadable_not_a_traceback(self):
        self.setup_repo()
        os.makedirs(os.path.dirname(self.record_path()), exist_ok=True)
        with open(self.record_path(), "w") as f:
            f.write("[" * 400000)
        code, out, err = self.green()
        self.assertEqual((code, self.reason_lines(out)), (1, ["unreadable record"]), err)
        self.assertEqual(out.strip().split("\n")[-1], "gate green-at-head: FAIL (1 problems)")
        self.assertNotIn("Traceback", err)

    def test_no_repository_and_no_commit_are_head_unresolved(self):
        os.makedirs(os.path.join(self.d, ".sdlc"))
        with open(os.path.join(self.d, ".sdlc", "config.json"), "w") as f:
            json.dump({"commands": {"test": "%s -c pass" % sys.executable}}, f)
        self.verify()
        code, out, _ = self.green()
        self.assertEqual((code, self.reason_lines(out)), (1, ["HEAD unresolved (no repository or no commit)"]))
        git(self.d, "init", "-q")
        self.assertEqual(self.reason_lines(self.green()[1]), ["HEAD unresolved (no repository or no commit)"])

    def test_the_commands_in_a_record_are_never_run(self):
        self.setup_repo()
        self.verify()
        marker = os.path.join(self._tmp.name, "pwned")
        with open(self.record_path()) as f:
            rec = json.load(f)
        rec["commands"][0]["command"] = "touch " + marker
        with open(self.record_path(), "w") as f:
            json.dump(rec, f)
        self.assertEqual(self.green()[0], 0)
        self.assertFalse(os.path.exists(marker))

    def test_git_failures_fail_closed_with_their_reason(self):
        self.setup_repo()
        self.verify()
        env = {"PATH": os.path.join(self._tmp.name, "nowhere")}
        code, out, _ = self.green(env=env)
        self.assertEqual((code, self.reason_lines(out)), (1, ["git not found"]))
        env = self.fake_git("exit 1")
        code, out, _ = self.green(env=env)
        self.assertEqual((code, self.reason_lines(out)), (1, ["HEAD unresolved (no repository or no commit)"]))
        real = subprocess.run(["git", "-C", self.d, "rev-parse", "HEAD"], capture_output=True, text=True).stdout.strip()
        env = self.fake_git('case "$*" in *rev-parse*) echo %s;; *status*) exit 1;; esac' % real)
        code, out, _ = self.green(env=env)
        self.assertEqual((code, self.reason_lines(out)), (1, ["git status failed"]))

    def test_a_timed_out_git_call_has_its_own_reason(self):
        import sdlc_gate, sdlc_verify
        from unittest import mock
        self.setup_repo()
        self.verify()
        with mock.patch.object(sdlc_verify, "git_run", return_value=("timeout", "")):
            problems = sdlc_gate.check_green(self.d)
        self.assertEqual(problems, ["git timed out"])

    def test_two_git_calls(self):
        self.setup_repo()
        self.verify()
        log = os.path.join(self._tmp.name, "calls.log")
        real = subprocess.run(["git", "-C", self.d, "rev-parse", "HEAD"], capture_output=True, text=True).stdout.strip()
        env = self.fake_git('echo "$*" >> %s\ncase "$*" in *rev-parse*) echo %s;; esac' % (log, real))
        self.assertEqual(self.green(env=env)[0], 0)
        self.assertEqual(len(open(log).read().strip().split("\n")), 2)


class Ticks(GreenProj):
    def commits(self, n):
        """n real commits; returns their short hashes."""
        self.repo()
        out = []
        for i in range(n):
            git(self.d, "commit", "-q", "--allow-empty", "-m", "c%d" % i)
            out.append(subprocess.run(["git", "-C", self.d, "rev-parse", "--short=9", "HEAD"], capture_output=True,
                                      text=True).stdout.strip())
        return out

    def tasks(self, body, log):
        self.put("tasks.md", "# Tasks\n\nInputs: x \u00b7 Status: approved \u00b7 y\n\n" + body + "\n## Progress log\n\n" + log)

    def ticks(self, **kw):
        return run("gate", "evidence-for-ticks", self.d, "--spec", "005", **kw)

    def problems(self, out):
        return out.strip().split("\n")[:-1]

    def test_single_ids_lists_ranges_and_human_steps_are_evidence(self):
        h = self.commits(4)
        self.tasks("- [x] T001 a\n- [x] T002 b\n- [X] T003 c\n- [x] T004 d\n- [x] T005 e\n- [x] T006b f\n- [x] H1 g\n- [ ] T009 open\n",
                   "- 2026-11-04 `%s` \u2014 T001 done\n- `%s`+ T002, T003 done\n- %s: T004\u2013T005 done\n- %s T006b and H1\n" % (h[0], h[1], h[2], h[3]))
        code, out, _ = self.ticks()
        self.assertEqual((code, out.strip()), (0, "gate evidence-for-ticks: PASS"), out)

    def test_range_spellings(self):
        h = self.commits(1)
        for spelling in ("T001\u2013T003", "T001-T003", "T001 - T003", "T001 \u2014 T003", "T001\u2014T003"):
            self.tasks("- [x] T002 b\n", "- `%s` %s done\n" % (h[0], spelling))
            self.assertEqual(self.ticks()[0], 0, spelling)
        self.tasks("- [x] T002 b\n", "- `%s` T003\u2013T001 done\n" % h[0])  # reversed: not a range, T002 not named
        self.assertEqual(self.ticks()[0], 1)

    def test_a_dash_and_a_number_is_not_a_range(self):
        h = self.commits(1)
        for text in ("T001 \u2014 57 tests pass", "T001 \u2013 2026-11-04", "T001-3 ok", "T001 - 12 passed", "T001 \u2013 003",
                     "T001-100 ms", "T001-404 error", "T001\u2013003"):
            self.tasks("- [x] T002 b\n- [x] T003 c\n", "- `%s` %s\n" % (h[0], text))
            code, out, _ = self.ticks()
            self.assertEqual(code, 1, text)
            self.assertEqual(len(self.problems(out)), 2, text)

    def test_each_kind_of_missing_evidence_is_one_line(self):
        h = self.commits(1)
        self.tasks("- [x] T001 a\n- [x] T002 b\n- [x] T003 c\n- [x] no id here\n- [x] T0011 near\n",
                   "- `%s` T001 done\n- T002 done without a hash\n- `abcdef0123` T003 done\n- `%s` T0011x\n" % (h[0], h[0]))
        code, out, _ = self.ticks()
        self.assertEqual(code, 1)
        want = ["T002: no progress-log line with this task and an existing commit",
                "T003: no progress-log line with this task and an existing commit",
                "line 8: checked box without an id",
                "T0011: no progress-log line with this task and an existing commit"]
        self.assertEqual(self.problems(out), want)
        self.assertEqual(out.strip().split("\n")[-1], "gate evidence-for-ticks: FAIL (4 problems)")

    def test_a_non_commit_object_is_not_a_commit(self):
        self.commits(1)
        blob = subprocess.run(["git", "-C", self.d, "rev-parse", "--short=9", "HEAD:specs/005-demo/plan.md"], capture_output=True, text=True).stdout.strip()
        self.tasks("- [x] T001 a\n", "- `%s` T001 done\n" % blob)
        self.assertEqual(self.ticks()[0], 1)

    def test_no_ticks_passes_with_no_git_call_even_outside_git(self):
        self.tasks("- [ ] T001 open\n", "- no hashes\n")
        log = os.path.join(self._tmp.name, "calls.log")
        env = self.fake_git('echo "$*" >> %s' % log)
        self.assertEqual(self.ticks(env=env)[0], 0)
        self.assertFalse(os.path.exists(log))

    def test_no_progress_log_heading_fails_every_tick(self):
        h = self.commits(1)
        self.put("tasks.md", "# Tasks\n\n- [x] T001 a\n\nT001 done `%s`\n" % h[0])
        self.assertEqual(self.ticks()[0], 1)

    def test_exactly_one_cat_file_call_and_a_shallow_probe_only_when_a_token_is_missing(self):
        h = self.commits(2)
        self.tasks("- [x] T001 a\n- [x] T002 b\n", "- `%s` T001\n- `%s` T002\n" % (h[0], h[1]))
        log = os.path.join(self._tmp.name, "calls.log")
        real = subprocess.run(["which", "git"], capture_output=True, text=True).stdout.strip()
        env = self.fake_git('echo "$*" >> %s\nexec %s "$@"' % (log, real))
        self.assertEqual(self.ticks(env=env)[0], 0)
        calls = open(log).read().strip().split("\n")
        self.assertEqual(len([c for c in calls if "cat-file" in c]), 1, calls)
        self.assertEqual(len(calls), 1)
        os.remove(log)
        self.tasks("- [x] T001 a\n", "- `deadbeef12` T001\n")
        self.assertEqual(self.ticks(env=env)[0], 1)
        calls = open(log).read().strip().split("\n")
        self.assertEqual(len(calls), 2)
        self.assertIn("--is-shallow-repository", calls[1])

    def test_git_failures_fail_closed(self):
        h = self.commits(1)
        self.tasks("- [x] T001 a\n", "- `%s` T001\n" % h[0])
        for env, want in ((self.fake_git("exit 1"), "git failed"),
                          ({"PATH": os.path.join(self._tmp.name, "nowhere")}, "git not found")):
            code, out, _ = self.ticks(env=env)
            self.assertEqual(code, 1, out)
            self.assertIn(want, out)

    def test_more_than_2000_distinct_tokens_is_a_failure(self):
        self.commits(1)
        log = "\n".join("- %07x T001" % (0x1000000 + i) for i in range(2001)) + "\n"
        self.tasks("- [x] T001 a\n", log)
        code, out, _ = self.ticks()
        self.assertEqual(code, 1)
        self.assertIn("too many revisions to check", out)

    def test_snapshots_of_specs_002_003_004_against_a_rebuilt_history(self):
        for n, want in (("002", []), ("003", []), ("004", ["T015", "T016", "T017", "H1"])):
            with self.subTest(spec=n):
                self.setUp()
                with open(os.path.join(ROOT, "tests", "fixtures", "gate", "tasks-%s.md" % n), encoding="utf-8") as f:
                    text = f.read()
                log = text[text.index("## Progress log"):]
                toks = sorted(set(re.findall(r"(?<![0-9A-Za-z])[0-9a-f]{7,40}(?![0-9A-Za-z])", log)))
                self.repo()
                real = {}
                for tok in toks:
                    git(self.d, "commit", "-q", "--allow-empty", "-m", tok)
                    real[tok] = subprocess.run(["git", "-C", self.d, "rev-parse", "--short=9", "HEAD"], capture_output=True, text=True).stdout.strip()
                head, tail = text.split("## Progress log", 1)
                tail = re.sub(r"(?<![0-9A-Za-z])[0-9a-f]{7,40}(?![0-9A-Za-z])", lambda m: real.get(m.group(0), m.group(0)), tail)
                self.put("tasks.md", head + "## Progress log" + tail)
                code, out, _ = self.ticks()
                got = [l.split(":")[0] for l in self.problems(out)]
                self.assertEqual(got, want, out)
                self.assertEqual(code, 1 if want else 0)


class Cli(GreenProj):
    def listing(self, d):
        return sorted(os.path.join(r, f) for r, _, fs in os.walk(d) for f in fs)

    def test_repo_resolution_spec_dir_lookup_and_type_errors(self):
        child = os.path.join(self.d, "api")
        os.makedirs(os.path.join(child, "docs", "005-demo"))
        for name in ("spec.md", "plan.md", "tasks.md"):
            shutil.copy(os.path.join(self.f, name), os.path.join(child, "docs", "005-demo", name))
        def cfg(**repo):
            os.makedirs(os.path.join(self.d, ".sdlc"), exist_ok=True)
            with open(os.path.join(self.d, ".sdlc", "config.json"), "w") as f:
                json.dump({"repos": {"api": dict({"path": "api"}, **repo)}}, f)
        cfg(spec_dir="docs")
        code, out, err = run("gate", "approve", self.d, "--repo", "api", "--spec", "005", "--by", "A")
        self.assertEqual(code, 0, out + err)
        self.assertIn("Approved: A,", open(os.path.join(child, "docs", "005-demo", "spec.md")).read())
        self.assertNotIn("Approved: A,", self.get("spec.md"))
        self.assertEqual(run("gate", "approved", self.d, "--repo", "api", "--spec", "docs/005-demo/")[0], 0)
        cfg(spec_dir="/docs/")  # slashes are stripped
        self.assertEqual(run("gate", "approved", self.d, "--repo", "api", "--spec", "005")[0], 0)
        cfg(spec_dir="")  # empty falls back to specs: the child has none
        self.assertEqual(run("gate", "approved", self.d, "--repo", "api", "--spec", "005")[0], 2)
        for bad in ({"spec_dir": 5}, {"path": 5}, {"path": "../x"}, {"path": "/tmp"}, {"path": "nope"}):
            os.makedirs(os.path.join(self.d, ".sdlc"), exist_ok=True)
            with open(os.path.join(self.d, ".sdlc", "config.json"), "w") as f:
                json.dump({"repos": {"api": dict({"path": "api"}, **bad)}}, f)
            self.assertEqual(run("gate", "approved", self.d, "--repo", "api", "--spec", "005")[0], 2, bad)
        self.assertEqual(run("gate", "approved", self.d, "--repo", "ghost", "--spec", "005")[0], 2)
        with open(os.path.join(self.d, ".sdlc", "config.json"), "w") as f:
            json.dump({"spec_dir": 5}, f)
        self.assertEqual(self.approved()[0], 2)  # a non-string spec_dir is exit 2, not a traceback

    def test_green_at_head_uses_the_repos_own_record(self):
        child = os.path.join(self.d, "api")
        os.makedirs(child)
        with open(os.path.join(child, "x.txt"), "w") as f:
            f.write("x")
        git(child, "init", "-q")
        git(child, "add", "-A")
        git(child, "commit", "-q", "-m", "i")
        os.makedirs(os.path.join(self.d, ".sdlc"), exist_ok=True)
        with open(os.path.join(self.d, ".sdlc", "config.json"), "w") as f:
            json.dump({"repos": {"api": {"path": "api", "commands": {"test": "%s -c pass" % sys.executable}}}}, f)
        self.assertEqual(run("verify", self.d, "--repo", "api")[0], 0)
        self.assertEqual(run("gate", "green-at-head", self.d, "--repo", "api")[0], 0)
        self.assertEqual(self.green()[0], 1)  # the workspace root has no record

    def test_last_line_grammar(self):
        self.approve()
        for args, last in (((("approved", "--spec", "005")), "gate approved: PASS"),):
            self.assertEqual(run("gate", args[0], self.d, *args[1:])[1].strip().split("\n")[-1], last)
        self.edit("plan.md", "How.", "Else.")
        out = self.approved()[1].strip().split("\n")
        self.assertEqual(out[-1], "gate approved: FAIL (1 problems)")

    def test_hostile_environment_runs_nothing_and_gates_write_nothing_but_approve_writes_only_the_spec(self):
        marker = os.path.join(self._tmp.name, "pwned")
        env = {k: "touch " + marker for k in ("SDLC_GATE_COMMAND", "COMMANDS_TEST", "GIT_EXTERNAL_DIFF")}
        before = self.listing(self._tmp.name)
        self.assertEqual(self.gate("approve", "--spec", "005", "--by", "A", env=env)[0], 0)
        after = self.listing(self._tmp.name)
        self.assertEqual(before, after)  # approve only rewrote spec.md: no new file
        self.approved()
        self.gate("evidence-for-ticks", "--spec", "005", env=env)
        self.green(env=env)
        self.assertEqual(self.listing(self._tmp.name), after)
        self.assertFalse(os.path.exists(marker))

    def test_runs_through_a_symlink_and_writes_no_bytecode(self):
        link = os.path.join(self._tmp.name, "sdlc-link")
        os.symlink(CLI, link)
        self.approve()
        self.assertEqual(run("gate", "approved", self.d, "--spec", "005", cli=link)[0], 0)
        self.assertFalse(os.path.isdir(os.path.join(ROOT, "bin", "__pycache__")))

    def test_the_module_imports_only_the_standard_library_and_sdlc_verify(self):
        import ast
        allowed = {"datetime", "hashlib", "json", "os", "re", "stat", "tempfile", "unicodedata", "sdlc_verify"}
        with open(os.path.join(ROOT, "bin", "sdlc_gate.py"), encoding="utf-8") as f:
            tree = ast.parse(f.read())
        names = set()
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                names |= {a.name.split(".")[0] for a in node.names}
            elif isinstance(node, ast.ImportFrom):
                names.add((node.module or "").split(".")[0])
        self.assertEqual(names - allowed, set())

    def test_no_directory_and_unknown_options_are_exit_2(self):
        self.assertEqual(run("gate", "approved", os.path.join(self._tmp.name, "nope"), "--spec", "005")[0], 2)
        self.assertEqual(self.gate("approved", "--spec", "005", "--bogus")[0], 2)


REPORT = """VERDICT: REJECTED

# Review: demo

## Scope

- Repository: demo
- Revision: `{base}..{head}`
- Role: correctness

## Summary

One defect.

## Findings

| ID | Severity | Location | What fails & when | Correction | Reason | Verify |
|---|---|---|---|---|---|---|
| F1 | P1 | `a.py:1` | `x | y` is wrong | use `x or y` | the spec says or | `python3 -m unittest` |

## Advisory

- a nit
"""


class ReviewGate(unittest.TestCase):
    """Spec 012: `sdlc gate review` reads one review report."""

    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.d = os.path.join(self._tmp.name, "proj")
        os.mkdir(self.d)
        git(self.d, "init", "-q")
        with open(os.path.join(self.d, "a.py"), "w") as f:
            f.write("a = 1\n")
        git(self.d, "add", "-A")
        git(self.d, "commit", "-q", "-m", "one")
        self.base = self.rev()
        with open(os.path.join(self.d, "a.py"), "w") as f:
            f.write("a = 2\n")
        git(self.d, "commit", "-q", "-am", "two")
        self.head = self.rev()

    def rev(self):
        return subprocess.run(["git", "-C", self.d, "rev-parse", "HEAD"], capture_output=True, text=True).stdout.strip()

    def report(self, text):
        with open(os.path.join(self.d, "review.md"), "w", newline="") as f:
            f.write(text)

    def check(self, text=None):
        self.report(text)
        code, out, err = run("gate", "review", self.d, "--file", "review.md")
        return code, out.strip().splitlines(), err

    def good(self):
        return REPORT.format(base=self.base[:7], head=self.head[:12])

    def problems(self, text):
        code, lines, err = self.check(text)
        self.assertEqual(code, 1, lines + [err])
        self.assertTrue(lines[-1].startswith("gate review: FAIL ("), lines)
        return lines[:-1]

    def test_a_well_formed_rejection_passes(self):
        code, lines, err = self.check(self.good())
        self.assertEqual((code, lines), (0, ["gate review: PASS"]), err)

    def test_an_approval_with_an_empty_findings_table_and_advisory_text_passes(self):
        text = self.good().replace("VERDICT: REJECTED", "VERDICT: APPROVED")
        text = re.sub(r"\| F1 .*\n", "| | | | | | | |\n", text)
        code, lines, err = self.check(text)
        self.assertEqual((code, lines), (0, ["gate review: PASS"]), err)
        no_table = text.split("## Findings")[0] + "## Findings\n\nNone.\n\n## Advisory\n\n- a nit\n"
        self.assertEqual(self.check(no_table)[:2], (0, ["gate review: PASS"]))

    def test_the_first_line_must_be_exactly_one_verdict(self):
        for first in ("VERDICT: APPROVED | REJECTED", " VERDICT: REJECTED", "VERDICT: REJECTED.", "verdict: rejected",
                      "VERDICT:REJECTED", "VERDICT: REJECTED (two findings)", "# Review", ""):
            with self.subTest(first):
                text = first + self.good()[len("VERDICT: REJECTED"):]
                self.assertEqual(self.problems(text), ["the first line is not exactly VERDICT: APPROVED or VERDICT: REJECTED"])

    def test_a_second_verdict_line_is_a_problem(self):
        text = self.good().replace("## Summary", "VERDICT: APPROVED\n\n## Summary")
        self.assertEqual(self.problems(text), ["more than one VERDICT: line"])

    def test_the_scope_must_name_a_revision(self):
        cases = (("no revision line", "- Revision: `%s..%s`\n" % (self.base[:7], self.head[:12]), ""),
                 ("the template placeholder", "`%s..%s`" % (self.base[:7], self.head[:12]), "`[base]..[head]`"),
                 ("no hash", "`%s..%s`" % (self.base[:7], self.head[:12]), "the latest"))
        for label, old, new in cases:
            with self.subTest(label):
                self.assertEqual(self.problems(self.good().replace(old, new)), ["the Scope names no revision"])
        moved = self.good().replace("- Revision: `%s..%s`\n" % (self.base[:7], self.head[:12]), "").replace(
            "One defect.", "- Revision: `%s`" % self.head)
        self.assertEqual(self.problems(moved), ["the Scope names no revision"])  # only the Scope counts

    def test_each_named_revision_must_be_a_commit_here(self):
        missing = "deadbee"
        self.assertEqual(self.problems(self.good().replace(self.base[:7], missing)),
                         ["revision %s is not a commit in this repository" % missing])
        tree = subprocess.run(["git", "-C", self.d, "rev-parse", "HEAD^{tree}"], capture_output=True, text=True).stdout.strip()
        self.assertEqual(self.problems(self.good().replace(self.head[:12], tree)),
                         ["revision %s is not a commit in this repository" % tree])

    def test_a_single_revision_with_or_without_backticks_passes(self):
        for value in (self.head, "`%s`" % self.head[:7], "%s..%s" % (self.base, self.head)):
            with self.subTest(value):
                text = self.good().replace("`%s..%s`" % (self.base[:7], self.head[:12]), value)
                self.assertEqual(self.check(text)[:2], (0, ["gate review: PASS"]))

    def test_every_finding_row_needs_correction_reason_and_verify(self):
        row = "| F1 | P1 | `a.py:1` | `x | y` is wrong | use `x or y` | the spec says or | `python3 -m unittest` |"
        for col, blank in (("Correction", "| F1 | P1 | `a.py:1` | `x | y` is wrong |  | the spec says or | `python3 -m unittest` |"),
                           ("Reason", "| F1 | P1 | `a.py:1` | `x | y` is wrong | use `x or y` | | `python3 -m unittest` |"),
                           ("Verify", "| F1 | P1 | `a.py:1` | `x | y` is wrong | use `x or y` | the spec says or |   |"),
                           ("Verify", "| F1 | P1 | `a.py:1` | `x | y` is wrong | use `x or y` | the spec says or |")):
            with self.subTest(col):
                self.assertEqual(self.problems(self.good().replace(row, blank)), ["finding F1 has no %s" % col])

    def test_columns_are_found_by_name(self):
        text = self.good().replace("| ID | Severity | Location | What fails & when | Correction | Reason | Verify |",
                                   "| ID | Verify | Reason | Correction | Severity | Location | What fails & when |").replace(
            "| F1 | P1 | `a.py:1` | `x | y` is wrong | use `x or y` | the spec says or | `python3 -m unittest` |",
            "| F1 | `python3 -m unittest` | the spec says or | use `x or y` |  | `a.py:1` | wrong |")  # by position, Correction would be the empty Severity
        self.assertEqual(self.check(text)[:2], (0, ["gate review: PASS"]))
        no_col = self.good().replace("| Reason | Verify |", "| Why | Verify |")
        self.assertEqual(self.problems(no_col), ["the Findings table has no Reason column"])

    def test_a_rejection_needs_a_finding_and_an_approval_has_none(self):
        empty = re.sub(r"\| F1 .*\n", "", self.good())
        self.assertEqual(self.problems(empty), ["REJECTED with no finding row"])
        approved = self.good().replace("VERDICT: REJECTED", "VERDICT: APPROVED")
        self.assertEqual(self.problems(approved), ["APPROVED with a blocking finding row (F1)"])

    # Review pass 1 of spec 012.
    ROW = "| F1 | P1 | `a.py:1` | `x | y` is wrong | use `x or y` | the spec says or | `python3 -m unittest` |"

    def test_an_escaped_pipe_does_not_split_a_cell(self):
        shifted = "| F1 | P1 | a \\| b | wrong | use or | the spec says or | |"
        self.assertEqual(self.problems(self.good().replace(self.ROW, shifted)), ["finding F1 has no Verify"])
        full = "| F1 | P1 | a \\| b | wrong | use or | the spec says or | run it |"
        self.assertEqual(self.check(self.good().replace(self.ROW, full))[:2], (0, ["gate review: PASS"]))

    def test_the_findings_heading_is_found_and_required(self):
        for heading in ("## findings", "## Findings (blocking)"):
            with self.subTest(heading):
                text = self.good().replace("## Findings", heading).replace(self.ROW, self.ROW.replace("`python3 -m unittest`", ""))
                self.assertEqual(self.problems(text), ["finding F1 has no Verify"])
        for label, text in (("level 3", self.good().replace("## Findings", "### Findings")),
                            ("none", re.sub(r"## Findings\n.*?(?=## Advisory)", "", self.good(), flags=re.S))):
            with self.subTest(label):
                self.assertIn("no ## Findings section", self.problems(text))

    def test_rows_after_a_blank_line_or_a_second_table_are_a_problem(self):
        for between in ("\n\n", "\nsome text\n"):
            with self.subTest(between):
                text = self.good().replace(self.ROW, self.ROW + between + "| F2 | P2 | b | c | | | |")
                self.assertEqual(self.problems(text), ["more than one table under ## Findings"])

    def test_dash_only_cells_and_the_template_example_row_are_not_findings(self):
        dashes = "| F1 | P1 | a | b | --- | -- | - |"
        self.assertEqual(self.problems(self.good().replace(self.ROW, dashes)),
                         ["finding F1 has no Correction", "finding F1 has no Reason", "finding F1 has no Verify"])
        example = ("| F1 | P1 | `path:line` | | smallest change that fixes it | why the correction fixes the cause "
                   "(cite the violated requirement) | command or observation that proves it fixed |")
        self.assertEqual(self.problems(self.good().replace(self.ROW, example)), ["finding F1 is the template's example row"])

    def test_forms_the_template_allows_pass(self):
        rev = "`%s..%s`" % (self.base[:7], self.head[:12])
        cases = (("a BOM", "\ufeff" + self.good()),
                 ("an uppercase hash", self.good().replace(rev, "`%s`" % self.head.upper())),
                 ("a bold label", self.good().replace("- Revision:", "- **Revision:**")),
                 ("a bold header", self.good().replace("| Correction | Reason | Verify |", "| **Correction** | **Reason** | **Verify** |")),
                 ("an unbalanced backtick", self.good().replace(self.ROW, "| F1 | P1 | `a.py | wrong | use or | the spec | run it |")))
        for label, text in cases:
            with self.subTest(label):
                with open(os.path.join(self.d, "review.md"), "w", encoding="utf-8", newline="") as f:
                    f.write(text)
                code, out, err = run("gate", "review", self.d, "--file", "review.md")
                self.assertEqual((code, out.strip()), (0, "gate review: PASS"), out + err)

    def test_revisions_are_capped_and_checked_at_once(self):
        many = " ".join([self.head[:12]] * 3 + ["%07x" % i for i in range(1, 30)])
        problems = self.problems(self.good().replace("`%s..%s`" % (self.base[:7], self.head[:12]), many))
        self.assertEqual(problems, ["the Scope's Revision line names more than 4 revisions"])
        a_word = self.good().replace("..%s`" % self.head[:12], "..%s` (word abc1234x, not a hash)" % self.head[:12])
        self.assertEqual(self.check(a_word)[:2], (0, ["gate review: PASS"]))

    def test_no_repository_or_no_commit_names_the_cause(self):
        bare = os.path.join(self._tmp.name, "bare")
        os.mkdir(bare)
        with open(os.path.join(bare, "review.md"), "w") as f:
            f.write(self.good())
        code, out, err = run("gate", "review", bare, "--file", "review.md")
        self.assertEqual(code, 1, out + err)
        self.assertIn("no git repository with a commit here", out)

    def test_a_workspace_repo_resolves_the_file_and_the_revisions_there(self):
        ws = self._tmp.name  # the workspace holds the repo folder proj/
        os.makedirs(os.path.join(ws, ".sdlc"))
        with open(os.path.join(ws, ".sdlc", "config.json"), "w") as f:
            json.dump({"repos": {"app": {"path": "proj"}}}, f)
        self.report(self.good())
        code, out, err = run("gate", "review", ws, "--repo", "app", "--file", "review.md")
        self.assertEqual((code, out.strip()), (0, "gate review: PASS"), out + err)

    # Review pass 2 of spec 012.
    def test_an_escaped_or_lone_backtick_cannot_shift_the_columns(self):
        for label, row in (("escaped", "| F1 | P2 | `a:1` | 5\\` long | use `a|b` | because | |"),
                           ("lone", "| F1 | P2 | `a:1` | the ` key | use `a|b` | because | |")):
            with self.subTest(label):
                problems = self.problems(self.good().replace(self.ROW, row))
                self.assertTrue(problems, problems)
                self.assertTrue(any("F1" in p for p in problems), problems)
        ok = "| F1 | P2 | `a:1` | 5\\` long | use `a|b` | because | run it |"
        self.assertEqual(self.check(self.good().replace(self.ROW, ok))[:2], (0, ["gate review: PASS"]))

    def test_a_row_longer_than_the_header_is_a_problem(self):
        long_row = self.ROW + " extra |"
        self.assertEqual(self.problems(self.good().replace(self.ROW, long_row)), ["finding F1 has more cells than the header"])

    def test_a_table_without_a_separator_keeps_its_first_row(self):
        text = self.good().replace("|---|---|---|---|---|---|---|\n", "").replace(self.ROW, self.ROW.replace("`python3 -m unittest`", ""))
        self.assertEqual(self.problems(text), ["finding F1 has no Verify"])

    def test_a_dash_only_placeholder_row_is_not_a_finding(self):
        text = self.good().replace("VERDICT: REJECTED", "VERDICT: APPROVED").replace(self.ROW, "| - | - | \u2014 | - | - | - | - |")
        self.assertEqual(self.check(text)[:2], (0, ["gate review: PASS"]))

    def test_the_bold_revision_label_with_the_colon_outside(self):
        text = self.good().replace("- Revision:", "- **Revision**:")
        self.assertEqual(self.check(text)[:2], (0, ["gate review: PASS"]))

    def test_a_verdict_line_inside_a_code_fence_is_not_a_second_verdict(self):
        text = self.good().replace("One defect.", "One defect.\n\n```\nVERDICT: APPROVED\n```")
        self.assertEqual(self.check(text)[:2], (0, ["gate review: PASS"]))

    # Review pass 3 of spec 012.
    def test_headings_and_tables_in_fences_or_comments_are_not_read(self):
        approved = self.good().replace("VERDICT: REJECTED", "VERDICT: APPROVED")
        fenced_advisory = approved.replace("## Findings\n", "## Findings\n\n```\n## Advisory\n```\n")
        self.assertEqual(self.problems(fenced_advisory), ["APPROVED with a blocking finding row (F1)"])
        fake = self.good().replace("One defect.", "One defect.\n\n~~~\n## Findings (example)\n\n"
                                   "| ID | Correction | Reason | Verify |\n|---|---|---|---|\n| F9 | a | b | c |\n~~~")
        fake = fake.replace(self.ROW, "| F1 | P1 | a | b | | | |")
        self.assertEqual(self.problems(fake), ["finding F1 has no Correction", "finding F1 has no Reason",
                                               "finding F1 has no Verify"])
        commented = self.good().replace(self.ROW, "<!--\n" + self.ROW + "\n-->")
        self.assertEqual(self.problems(commented), ["REJECTED with no finding row"])
        inline = self.good().replace(self.ROW, "<!-- " + self.ROW + " -->")
        self.assertEqual(self.problems(inline), ["REJECTED with no finding row"])

    def test_a_comment_before_the_table_as_in_the_template_ends_where_it_closes(self):
        for comment in ("<!-- Blocking findings only. -->", "<!-- Blocking findings only.\nEvery row needs Verify. -->"):
            with self.subTest(comment):
                text = self.good().replace("## Findings\n", "## Findings\n\n%s\n" % comment)
                self.assertEqual(self.check(text)[:2], (0, ["gate review: PASS"]))
                empty = text.replace(self.ROW, "| F1 | P1 | a | b | c | d | |")
                self.assertEqual(self.problems(empty), ["finding F1 has no Verify"])

    def test_fences_close_on_their_own_marker(self):
        for label, fence in (("backticks", "```\nx\n```"), ("tildes", "~~~\nx\n~~~"), ("indented", "   ```\nx\n   ```"),
                             ("longer close", "````\n```\n````")):
            with self.subTest(label):
                text = self.good().replace("One defect.", "One defect.\n\n%s\n\nVERDICT: APPROVED" % fence)
                self.assertEqual(self.problems(text), ["more than one VERDICT: line"])  # after the closed fence
        mixed = self.good().replace("One defect.", "One defect.\n\n~~~\n```\n~~~\nVERDICT: APPROVED")
        self.assertEqual(self.problems(mixed), ["more than one VERDICT: line"])

    def test_a_row_without_a_leading_pipe_stays_in_the_table(self):
        text = self.good().replace(self.ROW, self.ROW + "\nF2 | P1 | `b.py:2` | crash | | | |")
        self.assertEqual(self.problems(text), ["finding F2 has no Correction", "finding F2 has no Reason",
                                               "finding F2 has no Verify"])
        approved = self.good().replace("VERDICT: REJECTED", "VERDICT: APPROVED").replace(self.ROW, self.ROW.lstrip("| "))
        self.assertEqual(self.problems(approved), ["APPROVED with a blocking finding row (F1)"])

    def test_a_row_ending_in_an_escaped_pipe_keeps_its_last_cell(self):
        text = self.good().replace(self.ROW, "| F1 | P1 | a | b | c | d | run a \\|")
        self.assertEqual(self.check(text)[:2], (0, ["gate review: PASS"]))

    def test_windows_line_endings(self):
        self.assertEqual(self.check(self.good().replace("\n", "\r\n"))[:2], (0, ["gate review: PASS"]))

    def test_usage_errors(self):
        self.report(self.good())
        for args, needle in ((["--spec", "005"], "--file"), (["--file", "review.md", "--spec", "005"], "takes no --spec"),
                             (["--file", "nope.md"], "missing"), (["--file", "../outside.md"], "")):
            with self.subTest(args):
                code, out, err = run("gate", "review", self.d, *args)
                self.assertEqual(code, 2, out + err)
                self.assertIn(needle, out + err)
        outside = os.path.join(self._tmp.name, "outside.md")
        with open(outside, "w") as f:
            f.write(self.good())
        os.symlink(outside, os.path.join(self.d, "link.md"))
        code, out, err = run("gate", "review", self.d, "--file", "link.md")
        self.assertEqual(code, 2, out + err)  # a symlink out of the project
        code, out, err = run("gate", "green-at-head", self.d, "--file", "review.md")
        self.assertEqual(code, 2, out + err)
        self.assertIn("--file is only for review", out + err)


SCOPE = """# Issue: demo

## Allowed paths

- `src/`
- `README.md`

## Forbidden paths

- `src/contracts/`
"""


class ScopeGate(unittest.TestCase):
    """Spec 013: `sdlc gate scope` compares the changed paths with a scope file."""

    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.d = os.path.join(self._tmp.name, "proj")
        os.mkdir(self.d)
        git(self.d, "init", "-q", "-b", "main")
        self.write("src/a.py", "a = 1\n")
        self.write("src/contracts/c.md", "c\n")
        self.write("README.md", "r\n")
        self.write("other.txt", "o\n")
        self.write(".gitignore", "ignored/\n")
        git(self.d, "add", "-A")
        git(self.d, "commit", "-q", "-m", "one")
        git(self.d, "switch", "-q", "-c", "work")

    def write(self, rel, text):
        full = os.path.join(self.d, *rel.split("/"))
        os.makedirs(os.path.dirname(full), exist_ok=True)
        with open(full, "w", newline="") as f:
            f.write(text)

    def check(self, scope=SCOPE, *extra, rel=".scope.md"):
        # the scope file is ignored by git here, as a file CI writes from the issue body would be
        with open(os.path.join(self.d, ".git", "info", "exclude"), "a") as f:
            f.write(rel + "\n")
        self.write(rel, scope)
        code, out, err = run("gate", "scope", self.d, "--file", rel, *extra)
        return code, out.strip().splitlines(), err

    def problems(self, scope=SCOPE, *extra):
        code, lines, err = self.check(scope, *extra)
        self.assertEqual(code, 1, lines + [err])
        self.assertEqual(lines[-1], "gate scope: FAIL (%d problems)" % (len(lines) - 1), lines)
        return lines[:-1]

    def test_changes_inside_the_allowed_paths_pass(self):
        self.write("src/a.py", "a = 2\n")
        self.write("src/new/b.py", "b = 1\n")
        git(self.d, "commit", "-q", "-am", "two")
        self.write("README.md", "r2\n")
        code, lines, err = self.check()
        self.assertEqual((code, lines), (0, ["gate scope: PASS"]), err)

    def test_a_path_outside_the_allowed_paths_is_a_problem(self):
        self.write("other.txt", "changed\n")
        self.write("src/a.py", "a = 2\n")
        self.assertEqual(self.problems(), ["other.txt: not in the allowed paths"])

    def test_forbidden_wins_over_allowed(self):
        self.write("src/contracts/c.md", "changed\n")
        self.assertEqual(self.problems(), ["src/contracts/c.md: forbidden by src/contracts/"])

    def test_one_line_per_path_and_committed_staged_and_untracked_all_count(self):
        self.write("other.txt", "committed\n")
        git(self.d, "commit", "-q", "-am", "two")
        self.write("staged.txt", "s\n")
        git(self.d, "add", "staged.txt")
        self.write("docs/untracked.md", "u\n")
        self.write("ignored/x.txt", "not seen\n")
        self.assertEqual(self.problems(), ["docs/untracked.md: not in the allowed paths",
                                           "other.txt: not in the allowed paths",
                                           "staged.txt: not in the allowed paths"])

    def test_a_rename_counts_as_both_paths_and_a_delete_counts(self):
        git(self.d, "mv", "src/a.py", "moved.py")
        git(self.d, "rm", "-q", "other.txt")
        git(self.d, "commit", "-q", "-m", "move")
        self.assertEqual(self.problems(), ["moved.py: not in the allowed paths", "other.txt: not in the allowed paths"])
        scope = "## Allowed paths\n- moved.py\n- other.txt\n"
        self.assertEqual(self.problems(scope), ["src/a.py: not in the allowed paths"])  # the old path of the rename

    def test_a_star_stays_in_one_segment_and_two_stars_cross(self):
        self.write("src/a.py", "a = 2\n")
        self.write("src/deep/er/b.py", "b\n")
        self.write("srcx.py", "x\n")
        one = self.problems("## Allowed paths\n- `src/*.py`\n")
        self.assertEqual(one, ["src/deep/er/b.py: not in the allowed paths", "srcx.py: not in the allowed paths"])
        two = self.problems("## Allowed paths\n- `src/**/*.py`\n")
        self.assertEqual(two, ["srcx.py: not in the allowed paths"])  # `**/` also matches no segment: src/a.py
        self.assertEqual(self.problems("## Allowed paths\n- `src/**`\n"), ["srcx.py: not in the allowed paths"])

    def test_an_exact_pattern_is_literal_and_case_sensitive(self):
        self.write("README.md", "r2\n")
        self.write("READMExmd", "x\n")
        got = self.problems("## Allowed paths\n- README.md\n")
        self.assertIn("READMExmd: not in the allowed paths", got)  # a dot is not a wildcard
        self.assertNotIn("README.md: not in the allowed paths", got)
        self.write("src/a.py", "a = 2\n")
        self.assertIn("src/a.py: not in the allowed paths", self.problems("## Allowed paths\n- `SRC/`\n- README.md\n"))

    def test_the_file_is_read_as_markdown(self):
        self.write("other.txt", "changed\n")
        scope = ("Intro.\r\n\r\n### Allowed paths ###\r\n\r\n* the docs: `other.txt` and more\r\n"
                 "+ src/\r\n\r\n# Notes\r\n- `everything/`\r\n")
        self.assertEqual(self.check(scope)[:2], (0, ["gate scope: PASS"]))
        fenced = "## Allowed paths\n- `src/`\n```\n- `other.txt`\n```\n<!-- - `other.txt` -->\n"
        self.assertEqual(self.problems(fenced), ["other.txt: not in the allowed paths"])
        self.assertEqual(self.problems("## Allowed paths in this issue\n- `other.txt`\n"), ["no allowed paths"])

    def test_no_allowed_paths_is_a_problem_and_no_change_passes(self):
        for scope in ("", "## Allowed paths\n\nNone.\n", "## Forbidden paths\n- `src/`\n"):
            with self.subTest(scope):
                self.assertEqual(self.problems(scope), ["no allowed paths"])
        self.assertEqual(self.check("## Allowed paths\n- `nothing/`\n")[:2], (0, ["gate scope: PASS"]))

    def test_nothing_is_allowed_implicitly(self):
        for rel in (".sdlc/config.json", ".claude/settings.json", "specs/001-x/tasks.md", "package-lock.json"):
            self.write(rel, "{}\n")
        self.assertEqual(len(self.problems()), 4)

    def test_a_changed_scope_file_is_a_problem_whatever_the_patterns_say(self):
        self.write("scope.md", "## Allowed paths\n- `**`\n")
        git(self.d, "add", "scope.md")
        git(self.d, "commit", "-q", "-m", "scope")
        code, out, err = run("gate", "scope", self.d, "--file", "scope.md")
        self.assertEqual((code, out.strip().splitlines()),
                         (1, ["scope.md: the scope file changed", "gate scope: FAIL (1 problems)"]), err)
        self.write("new-scope.md", "## Allowed paths\n- `**`\n")  # untracked
        code, out, err = run("gate", "scope", self.d, "--file", "new-scope.md")
        self.assertIn("new-scope.md: the scope file changed", out)
        git(self.d, "switch", "-q", "main")
        git(self.d, "merge", "-q", "work")
        os.remove(os.path.join(self.d, "new-scope.md"))
        git(self.d, "switch", "-q", "-c", "next")
        code, out, err = run("gate", "scope", self.d, "--file", "scope.md")
        self.assertEqual((code, out.strip()), (0, "gate scope: PASS"), err)  # unchanged since the base

    def test_the_base(self):
        self.write("other.txt", "two\n")
        git(self.d, "commit", "-q", "-am", "two")
        self.write("src/a.py", "a = 3\n")
        git(self.d, "commit", "-q", "-am", "three")
        self.assertEqual(self.problems(), ["other.txt: not in the allowed paths"])
        self.assertEqual(self.check(SCOPE, "--base", "HEAD~1")[:2], (0, ["gate scope: PASS"]))
        for bad in ("nope", "--oops"):
            code, lines, err = self.check(SCOPE, "--base=" + bad)
            self.assertEqual(code, 2, lines)
            self.assertIn("unknown base", "".join(lines) + err)
        git(self.d, "branch", "-m", "main", "trunk")
        code, lines, err = self.check()
        self.assertEqual(code, 2, lines)
        self.assertIn("pass --base", "".join(lines) + err)

    def test_bad_patterns_and_usage_errors_are_exit_2(self):
        for item in ("/etc/passwd", "../other/", "src/../x", "``"):
            with self.subTest(item):
                code, lines, err = self.check("## Allowed paths\n- `%s`\n" % item)
                self.assertEqual(code, 2, lines)
                self.assertIn("bad path pattern", "".join(lines) + err)
        self.check()
        for args, needle in (([], "--file"), (["--file", ".scope.md", "--spec", "005"], "takes no --spec"),
                             (["--file", ".scope.md", "--by", "x"], "--by is only for approve"),
                             (["--file", "nope.md"], "missing"), (["--file", "../outside.md"], "")):
            with self.subTest(args):
                code, out, err = run("gate", "scope", self.d, *args)
                self.assertEqual(code, 2, out + err)
                self.assertIn(needle, out + err)
        code, out, err = run("gate", "review", self.d, "--file", ".scope.md", "--base", "main")
        self.assertEqual(code, 2, out + err)
        self.assertIn("--base is only for scope", out + err)

    def test_no_repository_or_no_commit_fails_with_the_reason(self):
        bare = os.path.join(self._tmp.name, "bare")
        os.mkdir(bare)
        with open(os.path.join(bare, "scope.md"), "w") as f:
            f.write(SCOPE)
        for init in (False, True):
            if init:
                git(bare, "init", "-q")
            code, out, err = run("gate", "scope", bare, "--file", "scope.md")
            self.assertEqual((code, out.strip().splitlines()), (1, [
                "HEAD unresolved (no repository or no commit)", "gate scope: FAIL (1 problems)"]), err)

    def test_a_workspace_repo(self):
        ws = os.path.join(self._tmp.name, "ws")
        os.makedirs(os.path.join(ws, ".sdlc"))
        os.rename(self.d, os.path.join(ws, "app"))
        with open(os.path.join(ws, ".sdlc", "config.json"), "w") as f:
            json.dump({"repos": {"app": {"path": "app"}}}, f)
        self.d = os.path.join(ws, "app")
        self.write("other.txt", "changed\n")
        self.write(".scope.md", SCOPE)
        code, out, err = run("gate", "scope", ws, "--repo", "app", "--file", ".scope.md")
        self.assertEqual((code, out.strip().splitlines()), (1, [  # the untracked scope file is a change too
            ".scope.md: the scope file changed", "other.txt: not in the allowed paths", "gate scope: FAIL (2 problems)"]), err)

    def test_review1_f1_a_scope_file_swapped_for_a_symlink_is_a_change(self):
        self.write("specs/013/scope.md", SCOPE)
        git(self.d, "add", "-A")
        git(self.d, "commit", "-q", "-m", "scope")
        git(self.d, "switch", "-q", "main")
        git(self.d, "merge", "-q", "work")
        git(self.d, "switch", "-q", "-c", "next")
        self.write("ignored/x.md", "## Allowed paths\n- `**`\n")
        os.remove(os.path.join(self.d, "specs", "013", "scope.md"))
        os.symlink(os.path.join(self.d, "ignored", "x.md"), os.path.join(self.d, "specs", "013", "scope.md"))
        self.write("other.txt", "changed\n")
        code, out, err = run("gate", "scope", self.d, "--file", "specs/013/scope.md")
        self.assertEqual((code, out.strip().splitlines()), (1, [
            "specs/013/scope.md: the scope file changed", "gate scope: FAIL (1 problems)"]), err)
        os.remove(os.path.join(self.d, "specs", "013", "scope.md"))
        os.rmdir(os.path.join(self.d, "specs", "013"))
        self.write("ignored/013/scope.md", "## Allowed paths\n- `**`\n")
        os.symlink(os.path.join(self.d, "ignored", "013"), os.path.join(self.d, "specs", "013"))
        code, out, err = run("gate", "scope", self.d, "--file", "specs/013/scope.md")
        self.assertEqual(code, 1, out + err)
        self.assertIn("specs/013/scope.md: the scope file changed", out)

    def test_review1_f2_a_folder_inside_a_repository_is_refused(self):
        self.write("app/.scope.md", "## Allowed paths\n- `**`\n")
        self.write("other.txt", "changed\n")
        code, out, err = run("gate", "scope", os.path.join(self.d, "app"), "--file", ".scope.md")
        self.assertEqual(code, 2, out + err)
        self.assertIn("repository root", out + err)

    def test_review1_f3_setext_headings_are_headings(self):
        self.write("src/contracts/c.md", "changed\n")
        scope = "Allowed paths\n===\n- `src/`\n\nForbidden paths\n---------------\n- `src/contracts/`\n"
        self.assertEqual(self.problems(scope), ["src/contracts/c.md: forbidden by src/contracts/"])
        other = "## Allowed paths\n- `README.md`\n\nNotes\n-----\n- `src/`\n"
        self.assertEqual(self.problems(other), ["src/contracts/c.md: not in the allowed paths"])

    def test_review2_f4_an_underline_is_a_heading_only_after_a_whole_paragraph(self):
        self.write("src/a.py", "a = 2\n")
        head = "## Allowed paths\n- `src/`\n\n## Forbidden paths\n- `src/contracts/`\n"
        for label, between in (("an item's continuation line", "  shared with the app\n---\n"),
                               ("a continuation after a blank line", "\n  shared with the app\n---\n"),
                               ("a blockquote", "\n> ask first\n---\n"),
                               ("indented code", "\n    code\n---\n"),
                               ("a thematic break", "\n---\n")):
            with self.subTest(label):  # none of these ends the Forbidden section
                self.assertEqual(self.problems(head + between + "- `src/a.py`\n"), ["src/a.py: forbidden by src/a.py"])
        two_lines = "## Allowed paths\n- `README.md`\n\nThe reviewer may widen these\nAllowed paths\n---\n- `src/`\n"
        self.assertEqual(self.problems(two_lines), ["src/a.py: not in the allowed paths"])  # the title is both lines
        ends = head + "\nNotes\n-----\n- `src/a.py`\n"
        self.assertEqual(self.check(ends)[:2], (0, ["gate scope: PASS"]))  # a real heading does end the section


if __name__ == "__main__":
    unittest.main()
