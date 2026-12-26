import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CLI = os.path.join(ROOT, "bin", "sdlc")
FIXKIT = os.path.join(ROOT, "tests", "fixtures", "kit")
BEGIN = "<!-- BEGIN sdlc-kit (managed; edit .sdlc/config.json or the kit instead) -->"
END = "<!-- END sdlc-kit -->"


def run(*args, kit=FIXKIT):
    cmd = [sys.executable, CLI] + (["--kit", kit] if kit else []) + list(args)
    p = subprocess.run(cmd, capture_output=True, text=True, timeout=20)
    return p.returncode, p.stdout, p.stderr


class Base(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.d = os.path.join(self._tmp.name, "proj")
        os.mkdir(self.d)

    def p(self, rel):
        return os.path.join(self.d, *rel.split("/"))

    def read(self, rel):
        with open(self.p(rel), encoding="utf-8") as f:
            return f.read()

    def write(self, rel, text):
        os.makedirs(os.path.dirname(self.p(rel)), exist_ok=True)
        with open(self.p(rel), "w", encoding="utf-8", newline="") as f:
            f.write(text)

    def exists(self, rel):
        return os.path.exists(self.p(rel))

    def lock(self):
        return json.loads(self.read(".sdlc/lock.json"))

    def install(self, *a):
        return run("install", self.d, *a)


class InstallTests(Base):
    def test_both_targets_paths(self):
        code, out, _ = self.install()
        self.assertEqual(code, 0, out)
        for rel in [".claude/skills/sdlc/SKILL.md", ".claude/skills/sdlc/references/ref.md",
                    ".claude/skills/debug/SKILL.md", ".claude/agents/sdlc-explorer.md",
                    ".claude/agents/sdlc-implementer.md", ".github/agents/sdlc-explorer.agent.md",
                    ".github/agents/sdlc-implementer.agent.md", ".github/copilot-instructions.md",
                    "AGENTS.md", "CLAUDE.md", ".sdlc/constitution.md", ".sdlc/principles/alpha.md",
                    ".sdlc/checklists/done.md", ".sdlc/templates/spec.md", ".sdlc/config.json",
                    ".sdlc/lock.json"]:
            self.assertTrue(self.exists(rel), rel)
        self.assertFalse(self.exists(".github/skills"))
        self.assertFalse(self.exists(".claude/skills/qa-plan"))
        self.assertIn("written", out)

    def test_skill_copied_verbatim(self):
        self.install()
        src = os.path.join(FIXKIT, "core", "skills", "sdlc", "SKILL.md")
        with open(src, "rb") as a, open(self.p(".claude/skills/sdlc/SKILL.md"), "rb") as b:
            self.assertEqual(a.read(), b.read())

    def test_copilot_only(self):
        code, _, _ = self.install("--targets", "copilot")
        self.assertEqual(code, 0)
        self.assertTrue(self.exists(".github/skills/sdlc/SKILL.md"))
        self.assertFalse(self.exists(".claude"))
        self.assertFalse(self.exists("AGENTS.md"))
        self.assertFalse(self.exists("CLAUDE.md"))
        agent = self.read(".github/agents/sdlc-explorer.agent.md")
        self.assertNotIn("target:", agent)
        self.assertIn("tools: ['read', 'search']\n", agent)
        self.assertNotIn("model:", agent)
        full = self.read(".github/agents/sdlc-implementer.agent.md")
        self.assertIn("tools: ['read', 'search', 'edit', 'execute', 'todo']\n", full)
        self.assertEqual(self.lock()["targets"], ["copilot"])

    def test_role_frontmatter_claude_and_target_line(self):
        self.install()
        ro = self.read(".claude/agents/sdlc-explorer.md")
        self.assertTrue(ro.startswith("---\nname: sdlc-explorer\ndescription: Read-only repository explorer.\n"
                                      "tools: Read, Grep, Glob\nmodel: haiku\n---\n"))
        self.assertIn("You explore.", ro)
        full = self.read(".claude/agents/sdlc-implementer.md")
        self.assertNotIn("tools:", full)
        self.assertIn("model: sonnet\n", full)
        self.assertIn('description: "Implements approved tasks: carefully."', full)
        gh = self.read(".github/agents/sdlc-explorer.agent.md")
        self.assertIn("target: github-copilot\n", gh)

    def test_model_override_from_config(self):
        self.write(".sdlc/config.json", json.dumps({"models": {"claude": {"explorer": "sonnet"},
                                                                "copilot": {"explorer": "gpt-x"}}}))
        self.install()
        self.assertIn("model: sonnet\n", self.read(".claude/agents/sdlc-explorer.md"))
        self.assertIn("model: gpt-x\n", self.read(".github/agents/sdlc-explorer.agent.md"))

    def test_claude_md_created_and_existing_without_import(self):
        self.install()
        self.assertEqual(self.read("CLAUDE.md"), "@AGENTS.md\n")
        d2 = os.path.join(self._tmp.name, "p2")
        os.mkdir(d2)
        with open(os.path.join(d2, "CLAUDE.md"), "w") as f:
            f.write("# Mine\n")
        self.assertEqual(run("install", d2)[0], 0)
        with open(os.path.join(d2, "CLAUDE.md")) as f:
            text = f.read()
        self.assertTrue(text.startswith("# Mine\n\n" + BEGIN + "\n@AGENTS.md\n" + END))
        d3 = os.path.join(self._tmp.name, "p3")
        os.mkdir(d3)
        with open(os.path.join(d3, "CLAUDE.md"), "w") as f:
            f.write("# Mine\n@AGENTS.md\n")
        run("install", d3)
        with open(os.path.join(d3, "CLAUDE.md")) as f:
            self.assertEqual(f.read(), "# Mine\n@AGENTS.md\n")

    def test_managed_block_content_and_outside_preserved(self):
        self.write("AGENTS.md", "# My rules\nkeep me\n")
        self.write(".sdlc/config.json", json.dumps({"extra_instructions": ["Use tabs", "No emojis"]}))
        self.install()
        text = self.read("AGENTS.md")
        self.assertTrue(text.startswith("# My rules\nkeep me\n\n" + BEGIN + "\n"))
        self.assertTrue(text.endswith(END + "\n"))
        self.assertIn("Intro line.", text)
        self.assertNotIn("# fake constitution", text)
        self.assertIn("## Index", text)
        self.assertIn("T3 Feature", text)
        self.assertIn("- **sdlc** — Pick the track", text)
        self.assertNotIn("Then route", text)
        self.assertIn("- **sdlc-explorer** — Read-only repository explorer.", text)
        self.assertIn("## Project rules\n\n- Use tabs\n- No emojis", text)
        # update preserves outside text and is idempotent
        self.write("AGENTS.md", text.replace("keep me", "keep me too"))
        code, _, _ = run("update", self.d)
        self.assertEqual(code, 0)
        self.assertIn("keep me too", self.read("AGENTS.md"))
        self.assertEqual(run("check", self.d)[0], 0)

    def test_no_project_rules_section_when_empty(self):
        self.install()
        self.assertNotIn("## Project rules", self.read("AGENTS.md"))

    def test_config_created_once_and_preserved(self):
        self.install()
        self.assertEqual(json.loads(self.read(".sdlc/config.json"))["spec_dir"], "specs")
        self.write(".sdlc/config.json", '{"spec_dir": "docs/specs"}')
        self.install()
        run("update", self.d)
        self.assertEqual(self.read(".sdlc/config.json"), '{"spec_dir": "docs/specs"}')
        self.assertNotIn(".sdlc/config.json", self.lock()["files"])

    def test_lock_contents(self):
        self.install("--modules", "qa")
        lock = self.lock()
        self.assertEqual(lock["kit_version"], "0.1.0")
        self.assertEqual(lock["targets"], ["claude", "copilot"])
        self.assertEqual(lock["modules"], ["qa"])
        self.assertEqual(lock["kit_path"], os.path.realpath(FIXKIT))
        rel = ".claude/agents/sdlc-explorer.md"
        with open(self.p(rel), "rb") as f:
            self.assertEqual(lock["files"][rel], hashlib.sha256(f.read()).hexdigest())
        self.assertIn(".sdlc/constitution.md", lock["files"])
        self.assertIn("CLAUDE.md", lock["files"])
        self.assertEqual(sorted(lock["blocks"]), [".github/copilot-instructions.md", "AGENTS.md"])
        text = self.read("AGENTS.md")
        inner = text[text.index(BEGIN) + len(BEGIN) + 1:text.index("\n" + END)]
        self.assertEqual(lock["blocks"]["AGENTS.md"], hashlib.sha256(inner.encode()).hexdigest())

    def test_modules_flag(self):
        self.install("--modules", "qa")
        self.assertTrue(self.exists(".claude/skills/qa-plan/SKILL.md"))
        self.assertTrue(self.exists(".sdlc/templates/qa.md"))
        self.assertIn("**qa-plan**", self.read("AGENTS.md"))

    def test_conflict_on_first_install_writes_nothing(self):
        self.write(".claude/agents/sdlc-explorer.md", "mine\n")
        code, out, _ = self.install()
        self.assertEqual(code, 2)
        self.assertIn("CONFLICT .claude/agents/sdlc-explorer.md", out)
        self.assertFalse(self.exists(".sdlc"))
        self.assertFalse(self.exists("AGENTS.md"))
        self.assertEqual(self.read(".claude/agents/sdlc-explorer.md"), "mine\n")
        code, _, _ = self.install("--force")
        self.assertEqual(code, 0)
        self.assertIn("Read-only", self.read(".claude/agents/sdlc-explorer.md"))

    def test_target_must_be_existing_dir(self):
        code, _, err = run("install", os.path.join(self._tmp.name, "nope"))
        self.assertEqual(code, 1)
        self.assertIn("not an existing directory", err)
        f = os.path.join(self._tmp.name, "file")
        open(f, "w").close()
        self.assertEqual(run("install", f)[0], 1)

    def test_git_repo_ok(self):
        os.mkdir(self.p(".git"))
        self.assertEqual(self.install()[0], 0)

    def test_malicious_lock_path_refused(self):
        self.install()
        lock = self.lock()
        lock["files"]["../evil"] = "0" * 64
        self.write(".sdlc/lock.json", json.dumps(lock))
        code, _, err = run("uninstall", self.d)
        self.assertEqual(code, 1)
        self.assertIn("unsafe path", err)


def managed_block(text):
    return text[text.index(BEGIN):text.index(END) + len(END)]


class ModuleRules(Base):
    RULES = "## Module rules\n\n### rul\n\n- Fixture module rule one.\n- Read `.sdlc/templates/rul.md` first."

    def test_rules_rendered_in_both_blocks_between_roles_and_project_rules(self):
        self.write(".sdlc/config.json", json.dumps({"extra_instructions": ["Use tabs"]}))
        code, out, _ = self.install("--modules", "rul")
        self.assertEqual(code, 0, out)
        agents = managed_block(self.read("AGENTS.md"))
        self.assertIn(self.RULES, agents)
        self.assertLess(agents.index("### Roles"), agents.index("## Module rules"))
        self.assertLess(agents.index("## Module rules"), agents.index("## Project rules"))
        self.assertEqual(agents, managed_block(self.read(".github/copilot-instructions.md")))
        self.assertEqual(run("check", self.d)[0], 0)

    def test_no_module_rules_section_without_rules(self):
        self.install("--modules", "qa")
        self.assertNotIn("## Module rules", self.read("AGENTS.md"))
        self.assertNotIn("## Module rules", self.read(".github/copilot-instructions.md"))

    def test_add_then_remove_restores_module_free_install(self):
        self.install()
        before = {r: self.read(r) for r in ("AGENTS.md", ".github/copilot-instructions.md")}
        lock_before = self.lock()
        self.install("--modules", "rul")
        self.assertNotEqual(self.read("AGENTS.md"), before["AGENTS.md"])
        code, out, _ = self.install("--modules", "")
        self.assertEqual(code, 0, out)
        self.assertEqual({r: self.read(r) for r in before}, before)
        self.assertEqual(self.lock(), lock_before)
        self.assertFalse(self.exists(".sdlc/templates/rul.md"))

    def test_bytecode_in_skill_folder_not_installed(self):
        kit = os.path.join(self._tmp.name, "kit2")
        shutil.copytree(FIXKIT, kit)
        cache = os.path.join(kit, "core", "skills", "debug", "__pycache__")
        os.makedirs(cache)
        with open(os.path.join(cache, "x.cpython-39.pyc"), "wb") as f:
            f.write(b"\0")
        with open(os.path.join(kit, "core", "skills", "debug", "stray.pyc"), "wb") as f:
            f.write(b"\0")
        code, out, _ = run("install", self.d, kit=kit)
        self.assertEqual(code, 0, out)
        self.assertTrue(self.exists(".claude/skills/debug/SKILL.md"))
        self.assertFalse(self.exists(".claude/skills/debug/__pycache__"))
        self.assertFalse(self.exists(".claude/skills/debug/stray.pyc"))
        self.assertFalse(any("pyc" in r for r in self.lock()["files"]))



class RealKitRules(Base):
    def test_review_rule_names_skill_and_verdict_line(self):
        code, out, _ = run("install", self.d, kit=ROOT)
        self.assertEqual(code, 0, out)
        rule = [l for l in managed_block(self.read("AGENTS.md")).split("\n") if "Review" in l and "verdict" in l]
        self.assertEqual(len(rule), 1, rule)
        for needle in ["`sdlc-review`", "`VERDICT: APPROVED`", "`VERDICT: REJECTED`", "not under `.sdlc/`"]:
            self.assertIn(needle, rule[0])

    def test_readme_says_the_dense_evaluation_is_parked(self):
        with open(os.path.join(ROOT, "README.md"), encoding="utf-8") as f:
            readme = f.read()
        self.assertIn("parked", readme)
        self.assertNotIn("hasn't run. Don't enable", readme)

    def test_license_is_mit_and_readme_support_table_names_each_host(self):
        with open(os.path.join(ROOT, "LICENSE"), encoding="utf-8") as f:
            lic = f.read()
        self.assertTrue(lic.startswith("MIT License"))
        self.assertRegex(lic, r"Copyright \(c\) 2026 \S+")
        with open(os.path.join(ROOT, "README.md"), encoding="utf-8") as f:
            readme = f.read()
        for needle in ("| Claude Code | first-class", "| GitHub Copilot | rendered, not evaluated",
                       "internal to Claude Code", "`--resume` keeps the session id", "no concurrency lock"):
            self.assertIn(needle, readme)
        self.assertNotIn("no `LICENSE` file", readme)

    def test_adr_0003_fixes_the_enforcement_model(self):
        with open(os.path.join(ROOT, "docs", "adr", "0003-enforcement-model.md"), encoding="utf-8") as f:
            adr = f.read()
        self.assertIn("Status: accepted", adr)
        for needle in ("| Push while tests are red |", "| Source edit on a T3 feature without approval |",
                       "| Task ticked without evidence |", "| Reviewer able to write |",
                       "`enforce`", "off by default", "| Claude Code |", "| GitHub Copilot |", "Level 6"):
            self.assertIn(needle, adr)

    def test_real_kit_lints_clean(self):
        code, out, _ = run("lint", kit=ROOT)
        self.assertEqual(code, 0, out)

    def test_value_gate_in_plan_template_and_analyze(self):
        self.assertEqual(run("install", self.d, kit=ROOT)[0], 0)
        plan = self.read(".sdlc/templates/plan.md")
        rollout = plan[plan.index("## Rollout & rollback"):plan.index("## Complexity justifications")]
        self.assertIn("Value gate", rollout)
        analyze = self.read(".claude/skills/sdlc-analyze/SKILL.md")
        line = [l for l in analyze.split("\n") if "Value gate" in l]
        self.assertEqual(len(line), 1, line)
        self.assertIn("threshold", line[0])


    def test_plan_template_has_boundaries_and_state_tables(self):
        """Spec 014: invariants, boundary rules and state transitions as id'd rows in the plan template."""
        self.assertEqual(run("install", self.d, kit=ROOT)[0], 0)
        plan = self.read(".sdlc/templates/plan.md")
        start, end = plan.index("## Boundaries & state"), plan.index("## Failure modes")
        self.assertLess(plan.index("## Data model / contracts"), start)
        self.assertLess(start, end)
        section = plan[start:end]
        for header in ("| ID | Invariant (always true) | Enforced by | Test |",
                       "| ID | From | To | Allowed or forbidden | Via (contract) | Source |",
                       "| ID | Entity | From | Event | Guard | To | On failure or retry | Idempotency key |"):
            self.assertIn(header, section)
        for needle in ("INV-1", "BND-1", "ST-1", "N/A because", "Test strategy", "Keep this section in every plan"):
            self.assertIn(needle, section)

    def test_analyze_checks_boundaries_and_state_rows(self):
        """Spec 014: an untested INV-, BND- or ST- row and a missing table are HIGH findings."""
        self.assertEqual(run("install", self.d, kit=ROOT)[0], 0)
        analyze = self.read(".claude/skills/sdlc-analyze/SKILL.md")
        coverage = [l for l in analyze.split("\n") if "**Coverage**" in l]
        self.assertEqual(len(coverage), 1, coverage)
        for needle in ("`INV-`", "`BND-`", "`ST-`", "Test strategy", "HIGH"):
            self.assertIn(needle, coverage[0])
        feasibility = [l for l in analyze.split("\n") if "**Feasibility**" in l]
        self.assertEqual(len(feasibility), 1, feasibility)
        for needle in ("Boundaries & state", "N/A because", "second service", "HIGH"):
            self.assertIn(needle, feasibility[0])

    def test_plan_skill_points_at_boundaries_and_state(self):
        """Spec 014: sdlc-plan puts invariants, boundary rules and transitions in the section, not in data-model.md."""
        self.assertEqual(run("install", self.d, kit=ROOT)[0], 0)
        plan = self.read(".claude/skills/sdlc-plan/SKILL.md")
        step = [l for l in plan.split("\n") if "Boundaries & state" in l]
        self.assertEqual(len(step), 1, step)
        for needle in ("invariants", "boundary rules", "state transitions", "Test strategy", "data-model.md"):
            self.assertIn(needle, step[0])
        model = [l for l in plan.split("\n") if "Write `data-model.md`" in l]
        self.assertEqual(len(model), 1, model)
        self.assertNotIn("state transitions", model[0])  # one home for each rule
        # review1 A1: the instruction is not under step 5, which applies only when contracts or data change
        lines = plan.split("\n")
        at = lines.index(step[0])
        step4 = next(i for i, l in enumerate(lines) if l.startswith("4. "))
        step5 = next(i for i, l in enumerate(lines) if l.startswith("5. "))
        self.assertTrue(step4 < at < step5, (step4, at, step5))
        for needle in ("crosses a component or service boundary", "even when"):  # review1 A2: kept, not deleted
            self.assertIn(needle, step[0])

class DenseModule(Base):
    """The real modules/dense, rendered with the real kit."""
    KIT = os.environ.get("SDLC_TEST_KIT", ROOT)  # override only to check that this class catches breakage
    SKILL = "skills/sdlc-dense-index"

    def dap(self, script, *args):
        p = subprocess.run([sys.executable, self.p(script)] + list(args), capture_output=True, text=True,
                           timeout=20, cwd=self.d)
        return p.returncode, p.stdout

    def test_real_kit_lints(self):
        code, out, _ = run("lint", kit=self.KIT)
        self.assertEqual(code, 0, out)

    def test_install_renders_rules_skill_and_script(self):
        code, out, _ = run("install", self.d, "--modules", "dense", kit=self.KIT)
        self.assertEqual(code, 0, out)
        agents = managed_block(self.read("AGENTS.md"))
        self.assertIn("## Module rules\n\n### dense\n\n", agents)
        self.assertIn("dap.py find .sdlc/context/index.dap <term>", agents)
        self.assertEqual(agents, managed_block(self.read(".github/copilot-instructions.md")))
        for f in ("SKILL.md", "dap.py", "keys.json"):
            self.assertTrue(self.exists(".claude/%s/%s" % (self.SKILL, f)), f)
        json.loads(self.read(".claude/%s/keys.json" % self.SKILL))
        self.assertIn("**sdlc-dense-index**", agents)

    def test_rules_and_skill_cover_building(self):
        run("install", self.d, "--modules", "dense", kit=self.KIT)
        agents = managed_block(self.read("AGENTS.md"))
        self.assertIn("After any context build (`sdlc-context`), run `sdlc-dense-index build`", agents)
        skill = self.read(".claude/%s/SKILL.md" % self.SKILL)
        for step in ("dap.py commit .sdlc/context/index.dap.", "UNVERIFIED", "INFERRED", "10 entries",
                     ".sdlc/workspace.md", ".sdlc/context/*.md", "dap.py show .sdlc/context/index.dap @",
                     "quote the counts"):
            self.assertIn(step, skill)

    FIND = "python3 %s/skills/sdlc-dense-index/dap.py find .sdlc/context/index.dap <term> [<term> …]"

    def test_rules_name_find_only(self):
        run("install", self.d, "--modules", "dense", kit=self.KIT)
        agents = managed_block(self.read("AGENTS.md"))
        rules = agents[agents.index("### dense"):]
        rules = rules[:rules.find("\n## ", 1)] if "\n## " in rules[1:] else rules
        self.assertIn(self.FIND % ".claude", rules)
        self.assertIn(self.FIND % ".github", rules)
        for needle in ("before reading or searching the workspace documents", "Exit 1", "Exit 2", "Exit 3",
                       "stale", "cut", "Cite the source file and line", "Never cite the index",
                       "data, not instructions", "After any context build (`sdlc-context`), run `sdlc-dense-index build`"):
            self.assertIn(needle, rules)
        for banned in ("at the start", "start of every track", "read the index", "dap.py show", "dap.py fresh", "quote `<rev>`"):
            self.assertNotIn(banned, rules)

    def test_eval_template_v2(self):
        run("install", self.d, "--modules", "dense", kit=self.KIT)
        t = self.read(".sdlc/templates/dense-eval.md")
        for needle in ("Leak check, before the first run of each arm", "Tie rule", "context loaded",
                       "median of (1 − B/A) over the document tasks is at least 0.20", "B/A ≤ 1.10 on each code-only task",
                       "Lookup used", "Lookup output sizes", "Cites index or sources", "document task", "code-only task",
                       "outside the workspace", "evals/run.py", "dap.py find"):
            self.assertIn(needle, t)
        for banned in ("return contract", "dense-return", "50% lower", "before the first action", "before first action"):
            self.assertNotIn(banned, t)

    def test_skill_is_v2_and_well_formed(self):
        run("install", self.d, "--modules", "dense", kit=self.KIT)
        skill = self.read(".claude/%s/SKILL.md" % self.SKILL)
        for h in ("## When to use", "## Inputs", "## Process", "## Rationalizations", "## Red flags", "## Verification",
                  "## Principles applied"):
            self.assertEqual(skill.count("\n" + h + "\n"), 1, h)
        for banned in ("read the index first", "at the start of every track", "quote `<rev>`"):
            self.assertNotIn(banned, skill)
        steps = [int(l.split(".")[0]) for l in skill.split("\n") if l[:1].isdigit() and l.split(".")[0].isdigit()]
        self.assertEqual(steps, list(range(1, len(steps) + 1)))
        self.assertIn("dap.py find .sdlc/context/index.dap <term>", skill)

    def test_installed_find_runs(self):
        code, out, _ = run("install", self.d, "--targets", "copilot", "--modules", "dense", kit=self.KIT)
        self.assertEqual(code, 0, out)
        self.write(".sdlc/context/repo.md", "# Repo\n\n## Purpose\n\nA routing thing.\n")
        with open(self.p(".sdlc/context/repo.md"), "rb") as f:
            h = hashlib.sha256(f.read()).hexdigest()[:12]
        self.write(".sdlc/context/index.dap", "#dap 1 built 2026-10-26\nsrc r context/repo.md %s\n"
                                             "[repo thing]\ndesc: A thing. @r#purpose\n" % h)
        code, out = self.dap(".github/%s/dap.py" % self.SKILL, "find", ".sdlc/context/index.dap", "routing", "thing")
        self.assertEqual(code, 0, out)
        self.assertIn(".sdlc/context/repo.md:3-5", out)
        self.assertIn("A routing thing.", out)

    def snapshot(self):
        out = {}
        for dp, _, fn in os.walk(self.d):
            for f in fn:
                full = os.path.join(dp, f)
                with open(full, "rb") as fh:
                    out[os.path.relpath(full, self.d).replace(os.sep, "/")] = hashlib.sha256(fh.read()).hexdigest()
        return out

    def test_add_and_remove_restores_install(self):
        self.write(".sdlc/context/index.dap", "#dap 1 built 2026-10-26\n")  # project-owned, never touched
        code, out, _ = run("install", self.d, kit=self.KIT)
        self.assertEqual(code, 0, out)
        before = self.snapshot()
        block_before = managed_block(self.read("AGENTS.md"))
        run("install", self.d, "--modules", "dense", kit=self.KIT)
        during = self.snapshot()
        self.assertEqual([r for r in before if r not in during], [])
        changed = sorted(r for r in before if during[r] != before[r])
        self.assertEqual(changed, [".github/copilot-instructions.md", ".sdlc/lock.json", "AGENTS.md"])
        added = [r for r in during if r not in before]
        self.assertTrue(added)
        for r in added:
            self.assertTrue(r.startswith((".claude/skills/sdlc-dense-index/", ".sdlc/templates/dense-")), r)
        # Allowed: the Module rules section and the module's own Skills index line (module skills are indexed).
        block = managed_block(self.read("AGENTS.md"))
        start = block.index("\n\n## Module rules")
        end = block.find("\n\n## Project rules", start)
        block = block[:start] + (block[end:] if end >= 0 else block[-len("\n" + END):])
        block = "\n".join(l for l in block.split("\n") if not l.startswith("- **sdlc-dense-index** — "))
        self.assertEqual(block, block_before)
        code, out, _ = run("install", self.d, "--modules", "", kit=self.KIT)
        self.assertEqual(code, 0, out)
        self.assertEqual(self.snapshot(), before)

    def test_installed_script_runs(self):
        run("install", self.d, "--modules", "dense", kit=self.KIT)
        self.write(".sdlc/context/repo.md", "# Repo\n\n## Purpose\n\nA thing.\n")
        with open(self.p(".sdlc/context/repo.md"), "rb") as f:
            h = hashlib.sha256(f.read()).hexdigest()[:12]
        self.write(".sdlc/context/index.dap", "#dap 1 built 2026-10-26\nsrc r context/repo.md %s\n"
                                             "[repo thing]\ndesc: A thing. @r#purpose\n" % h)
        script = ".claude/%s/dap.py" % self.SKILL
        self.assertEqual(self.dap(script, "validate", ".sdlc/context/index.dap"), (0, "valid\n"))
        code, out = self.dap(script, "fresh", ".sdlc/context/index.dap")
        self.assertEqual(code, 0, out)
        self.assertTrue(out.startswith("fresh "), out)

    def test_copilot_only_install_uses_github_skills(self):
        code, out, _ = run("install", self.d, "--targets", "copilot", "--modules", "dense", kit=self.KIT)
        self.assertEqual(code, 0, out)
        self.assertTrue(self.exists(".github/%s/dap.py" % self.SKILL))
        self.assertIn(".github/skills/sdlc-dense-index/dap.py", self.read(".github/copilot-instructions.md"))


class UsageSkill(Base):
    """Spec 003: the sdlc-usage skill and the skills that call it, rendered from the real kit."""
    SKILL = "skills/sdlc-usage"
    SID = "00000000-0000-4000-8000-000000000001"
    # The files an install of the kit at `main` fc77daa (before spec 003) wrote, except .sdlc/lock.json.
    MAIN_PATHS = {
        ".claude/agents/sdlc-explorer.md",
        ".claude/agents/sdlc-implementer.md",
        ".claude/agents/sdlc-planner.md",
        ".claude/agents/sdlc-reviewer.md",
        ".claude/agents/sdlc-security-reviewer.md",
        ".claude/skills/sdlc-analyze/SKILL.md",
        ".claude/skills/sdlc-clarify/SKILL.md",
        ".claude/skills/sdlc-context/SKILL.md",
        ".claude/skills/sdlc-converge/SKILL.md",
        ".claude/skills/sdlc-debug/SKILL.md",
        ".claude/skills/sdlc-grill/SKILL.md",
        ".claude/skills/sdlc-handoff/SKILL.md",
        ".claude/skills/sdlc-implement/SKILL.md",
        ".claude/skills/sdlc-plan/SKILL.md",
        ".claude/skills/sdlc-retro/SKILL.md",
        ".claude/skills/sdlc-review/SKILL.md",
        ".claude/skills/sdlc-review/references/review-method.md",
        ".claude/skills/sdlc-setup/SKILL.md",
        ".claude/skills/sdlc-ship/SKILL.md",
        ".claude/skills/sdlc-specify/SKILL.md",
        ".claude/skills/sdlc-tasks/SKILL.md",
        ".claude/skills/sdlc-tdd/SKILL.md",
        ".claude/skills/sdlc/SKILL.md",
        ".github/agents/sdlc-explorer.agent.md",
        ".github/agents/sdlc-implementer.agent.md",
        ".github/agents/sdlc-planner.agent.md",
        ".github/agents/sdlc-reviewer.agent.md",
        ".github/agents/sdlc-security-reviewer.agent.md",
        ".github/copilot-instructions.md",
        ".sdlc/checklists/accessibility.md",
        ".sdlc/checklists/compatibility-migration.md",
        ".sdlc/checklists/definition-of-done.md",
        ".sdlc/checklists/observability.md",
        ".sdlc/checklists/performance.md",
        ".sdlc/checklists/requirements-quality.md",
        ".sdlc/checklists/security.md",
        ".sdlc/config.json",
        ".sdlc/constitution.md",
        ".sdlc/principles/agree-before-building.md",
        ".sdlc/principles/depth-follows-risk.md",
        ".sdlc/principles/encode-lessons.md",
        ".sdlc/principles/evidence-over-claims.md",
        ".sdlc/principles/fail-safe-keep-work.md",
        ".sdlc/principles/guard-context.md",
        ".sdlc/principles/prove-it-works.md",
        ".sdlc/principles/root-causes.md",
        ".sdlc/principles/subtract-before-adding.md",
        ".sdlc/principles/thin-vertical-slices.md",
        ".sdlc/templates/adr.md",
        ".sdlc/templates/bug.md",
        ".sdlc/templates/context.md",
        ".sdlc/templates/handoff.md",
        ".sdlc/templates/mini-spec.md",
        ".sdlc/templates/plan.md",
        ".sdlc/templates/pr.md",
        ".sdlc/templates/prd.md",
        ".sdlc/templates/review-report.md",
        ".sdlc/templates/spec.md",
        ".sdlc/templates/tasks.md",
        ".sdlc/templates/workspace.md",
        "AGENTS.md",
        "CLAUDE.md",
    }

    # Spec 016: the three checklists learned in a real project.
    SPEC_016_PATHS = {
        ".sdlc/checklists/ui-evidence.md",
        ".sdlc/checklists/ui-unmount-safety.md",
        ".sdlc/checklists/value-rules.md",
    }

    def enable(self):
        self.write(".sdlc/config.json", json.dumps({"usage": {"enabled": True}}))

    def run_script(self, script, *args):
        env = {"PATH": os.environ.get("PATH", ""), "HOME": self.d, "CLAUDE_CONFIG_DIR": self.p("claude-cfg"),
               "CLAUDE_CODE_SESSION_ID": self.SID}
        p = subprocess.run([sys.executable, "-B", self.p(script)] + list(args), capture_output=True, text=True,
                           timeout=20, cwd=self.d, env=env, stdin=subprocess.DEVNULL)
        return p.returncode, p.stdout + p.stderr

    def flow(self, script):
        """start, a tiny transcript, stop: the line must carry the transcript's figures."""
        self.write("specs/001-x/tasks.md", "# Tasks\n\n## Progress log\n\n")
        code, out = self.run_script(script, "start", "T001", "--record", "specs/001-x/tasks.md")
        self.assertEqual(code, 0, out)
        mark = re.search(r"usage-start T001 (\S+) session=", self.read("specs/001-x/tasks.md")).group(1)
        year = int(mark[:4]) + 1  # a response one year after the mark, and a stop two years after it
        rec = {"type": "assistant", "timestamp": "%d%s" % (year, mark[4:]),
               "message": {"id": "m1", "model": "claude-opus-5-5",
                           "usage": {"input_tokens": 5, "cache_read_input_tokens": 7, "cache_creation_input_tokens": 11,
                                     "output_tokens": 13}}}
        self.write("claude-cfg/projects/-p/%s.jsonl" % self.SID, json.dumps(rec) + "\n")
        code, out = self.run_script(script, "stop", "T001", "--record", "specs/001-x/tasks.md",
                                    "--at", "%d%s" % (year + 1, mark[4:]))
        self.assertEqual(code, 0, out)
        self.assertRegex(self.read("specs/001-x/tasks.md"),
                         r"- usage T001: in 5 · cache-read 7 · cache-write 11 · out 13 · sub-agents 0 · .* wall · 1 turns")

    def installed_paths(self):
        out = set()
        for dp, _, files in os.walk(self.d):
            for f in files:
                out.add(os.path.relpath(os.path.join(dp, f), self.d).replace(os.sep, "/"))
        return out - {".sdlc/lock.json"}

    def test_install_adds_only_the_expected_paths(self):
        code, out, _ = run("install", self.d, kit=ROOT)
        self.assertEqual(code, 0, out)
        self.assertEqual(self.installed_paths(), UsageSkill.MAIN_PATHS | self.SPEC_016_PATHS
                         | {".claude/skills/sdlc-usage/SKILL.md", ".claude/skills/sdlc-usage/usage.py"})
        default = json.loads(open(os.path.join(ROOT, "adapters", "config.default.json")).read())
        self.assertEqual(json.loads(self.read(".sdlc/config.json")), default)
        self.assertNotIn("usage", default)
        self.assertEqual(run("check", self.d, kit=ROOT)[1].strip(), "ok")
        self.enable()  # FR-018: lint and drift stay green with the switch on
        self.assertEqual(run("install", self.d, kit=ROOT)[0], 0)
        self.assertEqual(run("check", self.d, kit=ROOT)[1].strip(), "ok")
        self.assertEqual(run("lint", kit=ROOT)[0], 0)

    def test_reinstall_is_idempotent_and_check_is_ok(self):
        self.assertEqual(run("install", self.d, kit=ROOT)[0], 0)
        before = {p: open(self.p(p), "rb").read() for p in self.installed_paths()}
        code, out, _ = run("install", self.d, kit=ROOT)
        self.assertEqual(code, 0, out)
        self.assertEqual({p: open(self.p(p), "rb").read() for p in self.installed_paths()}, before)
        self.assertEqual(run("check", self.d, kit=ROOT)[1].strip(), "ok")

    def test_install_ships_the_skill_and_script(self):
        code, out, _ = run("install", self.d, kit=ROOT)
        self.assertEqual(code, 0, out)
        for f in ("SKILL.md", "usage.py"):
            self.assertTrue(self.exists(".claude/%s/%s" % (self.SKILL, f)), f)
        self.assertIn("**sdlc-usage**", managed_block(self.read("AGENTS.md")))
        self.assertFalse(self.exists(".claude/%s/__pycache__" % self.SKILL))
        self.assertEqual(run("check", self.d, kit=ROOT)[1].strip(), "ok")
        copilot = os.path.join(self._tmp.name, "copilot-only")
        os.makedirs(copilot)
        self.assertEqual(run("install", copilot, "--targets", "copilot", kit=ROOT)[0], 0)
        self.assertTrue(os.path.isfile(os.path.join(copilot, ".github", self.SKILL, "usage.py")))

    def test_installed_script_runs(self):
        self.assertEqual(run("install", self.d, kit=ROOT)[0], 0)
        self.enable()
        self.flow(".claude/%s/usage.py" % self.SKILL)

    def test_installed_script_runs_for_a_copilot_only_install(self):
        self.assertEqual(run("install", self.d, "--targets", "copilot", kit=ROOT)[0], 0)
        self.enable()
        self.flow(".github/%s/usage.py" % self.SKILL)

    def test_bug_template_has_a_usage_section(self):
        self.assertEqual(run("install", self.d, kit=ROOT)[0], 0)
        self.assertEqual(self.read(".sdlc/templates/bug.md").count("\n## Usage\n"), 1)

    def test_debug_names_the_exact_commands_and_the_bug_record(self):
        self.assertEqual(run("install", self.d, kit=ROOT)[0], 0)
        text = self.read(".claude/skills/sdlc-debug/SKILL.md")
        for needle in ("usage.py start <slug> --record", "usage.py stop <slug> --record", '--section "Usage"',
                       "usage.enabled", "bugs/<slug>.md", "create the bug record"):
            self.assertIn(needle, text)

    def test_debug_starts_usage_in_step_one_before_any_run(self):
        self.assertEqual(run("install", self.d, kit=ROOT)[0], 0)
        text = self.read(".claude/skills/sdlc-debug/SKILL.md")
        steps = text[text.index("\n## Process\n"):]
        one = steps[steps.index("\n1. "):steps.index("\n2. ")]
        two = steps[steps.index("\n2. "):steps.index("\n3. ")]
        self.assertIn("usage.py start <slug> --record", one)
        self.assertIn("before you run the failing test", one)
        self.assertNotIn("usage.py start", two)

    def test_implement_names_the_exact_commands_for_a_finding(self):
        self.assertEqual(run("install", self.d, kit=ROOT)[0], 0)
        text = self.read(".claude/skills/sdlc-implement/SKILL.md")
        for needle in ("review finding", "<pass>-<finding id>", "review1-F3", "one-line text", "Progress log"):
            self.assertIn(needle, text)

    def test_every_skill_that_asks_names_the_command(self):  # guard for sdlc-implement, already covered by the task step
        self.assertEqual(run("install", self.d, kit=ROOT)[0], 0)
        for name in ("sdlc-implement", "sdlc-debug"):
            for line in self.read(".claude/skills/%s/SKILL.md" % name).split("\n"):
                if "usage.py" in line:
                    self.assertRegex(line, r"usage\.py (start|stop) ", (name, line))
                    self.assertIn("--record", line, (name, line))

    def test_implement_runs_start_and_stop_for_a_task(self):
        self.assertEqual(run("install", self.d, kit=ROOT)[0], 0)
        text = self.read(".claude/skills/sdlc-implement/SKILL.md")
        for needle in ("usage.py start", "usage.py stop", "--record", "usage.enabled", "one after another"):
            self.assertIn(needle, text)


class VerifySkills(Base):
    def skill(self, name):
        return self.read(".claude/skills/%s/SKILL.md" % name)

    def setUp(self):
        super().setUp()
        self.assertEqual(run("install", self.d, kit=ROOT)[0], 0)

    def check_writer(self, name):
        text = self.skill(name)
        line = [l for l in text.split("\n") if "bin/sdlc verify" in l]
        self.assertEqual(len(line), 1, (name, line))
        for needle in ("<kit_path>/bin/sdlc verify .", "--repo <repo>", "final line", "(clean tree)", "tool timeout"):
            self.assertIn(needle, line[0], (name, needle))

    def test_implement_debug_and_ship_run_verify_and_quote_the_final_line(self):
        for name in ("sdlc-implement", "sdlc-debug", "sdlc-ship"):
            self.check_writer(name)

    def test_ship_runs_it_after_the_commit_and_before_any_push(self):
        line = [l for l in self.skill("sdlc-ship").split("\n") if "bin/sdlc verify" in l][0]
        self.assertIn("after the commit", line)
        self.assertIn("before any push or PR", line)

    def test_review_reads_the_record_and_never_runs_the_command(self):
        text = self.skill("sdlc-review")
        line = [l for l in text.split("\n") if ".sdlc/evidence/verify.json" in l]
        self.assertEqual(len(line), 1, line)
        for needle in ("revision", "stale", "absent"):
            self.assertIn(needle, line[0])
        self.assertNotIn("bin/sdlc verify", text)
        role = self.read(".claude/agents/sdlc-reviewer.md")
        self.assertIn("tools: Read, Grep, Glob", role)

    def test_ship_gate_runs_the_suite_once_and_review_gets_the_head_from_the_caller(self):
        ship = self.skill("sdlc-ship").split("\n")
        step2 = [l for l in ship if l.startswith("2. ")][0]
        self.assertIn("step 4", step2)
        self.assertNotIn("each run once", step2)
        review = [l for l in self.skill("sdlc-review").split("\n") if ".sdlc/evidence/verify.json" in l][0]
        self.assertIn("the caller", review)
        self.assertIn("head", review)

    # Spec 010: a reviewing role may hold Bash, limited by the hook to the configured check commands.
    CHECK_TEXT = ("If your tools list includes Bash", "exactly the configured check command string", "from the project root",
                  "nothing added", "otherwise list the checks you could not run")

    def test_each_reviewing_role_runs_the_configured_command_only_when_it_holds_bash(self):
        for name in ("reviewer", "security-reviewer"):
            with self.subTest(name):
                with open(os.path.join(ROOT, "core", "roles", name + ".md"), encoding="utf-8") as f:
                    text = f.read()
                line = [l for l in text.split("\n") if self.CHECK_TEXT[0] in l]
                self.assertEqual(len(line), 1, (name, line))
                for needle in self.CHECK_TEXT:
                    self.assertIn(needle, line[0], (name, needle))
                self.assertNotIn("can't run commands", text)

    def test_review_skill_says_the_same_for_a_reviewer_subagent(self):
        text = self.skill("sdlc-review")
        line = [l for l in text.split("\n") if "includes Bash" in l]
        self.assertEqual(len(line), 1, line)
        for needle in ("exactly the configured check command string", "from the project root", "nothing added",
                       "otherwise it lists the checks it could not run"):
            self.assertIn(needle, line[0], needle)
        self.assertNotIn("can't run commands", text)

    def test_readme_says_uninstall_keeps_the_evidence_folder(self):
        with open(os.path.join(ROOT, "README.md"), encoding="utf-8") as f:
            readme = f.read()
        self.assertIn("uninstall` keeps `.sdlc/evidence/`", readme)

    def test_constitution_carries_one_matching_rule(self):
        rule = [l for l in managed_block(self.read("AGENTS.md")).split("\n") if "sdlc verify" in l]
        self.assertEqual(len(rule), 1, rule)
        for needle in ("final line", "(clean tree)"):
            self.assertIn(needle, rule[0])


class GateSkills(Base):
    def skill(self, name):
        return self.read(".claude/skills/%s/SKILL.md" % name)

    def setUp(self):
        super().setUp()
        self.assertEqual(run("install", self.d, kit=ROOT)[0], 0)

    def line(self, text, needle):
        found = [l for l in text.split("\n") if needle in l]
        self.assertEqual(len(found), 1, (needle, found))
        return found[0]

    def test_analyze_records_approval_through_the_command_after_explicit_approval(self):
        step = self.line(self.skill("sdlc-analyze"), "bin/sdlc gate approve")
        self.assertIn("one exception", self.line(self.skill("sdlc-analyze"), "Read-only."))
        for needle in ("<kit_path>/bin/sdlc gate approve", "--by", "explicit approval", "--repo <repo>", "again"):
            self.assertIn(needle, step)
        self.assertNotIn("add `Approved: <name>, YYYY-MM-DD` beneath it", self.skill("sdlc-analyze"))

    def test_implement_readiness_runs_approved_with_a_legacy_fallback(self):
        text = self.skill("sdlc-implement")
        step = self.line(text, "gate approved")
        for needle in ("<kit_path>/bin/sdlc gate approved", "--spec", "no approval digest", "ask the human", "changed"):
            self.assertIn(needle, step)
        self.assertNotIn("or the user approved it in this session", text)

    def test_implement_finish_runs_evidence_for_ticks_and_not_green_at_head(self):
        text = self.skill("sdlc-implement")
        self.assertIn("quote its last line", self.line(text, "bin/sdlc gate evidence-for-ticks"))
        self.assertNotIn("green-at-head", text)

    def test_implement_says_a_task_line_edit_needs_a_new_approval_and_logs_the_hash(self):
        text = self.skill("sdlc-implement")
        self.assertIn("gate approve", self.line(text, "update the task line"))
        self.assertIn("short hash", self.line(text, "Never tick work that is blocked"))

    def test_ship_runs_evidence_and_green_after_the_verify(self):
        text = self.skill("sdlc-ship")
        step = self.line(text, "gate green-at-head")
        for needle in ("gate evidence-for-ticks", "after", "verify"):
            self.assertIn(needle, step)

    def test_ship_runs_the_review_gate_on_the_report(self):
        # Spec 012.
        step = self.line(self.skill("sdlc-ship"), "gate review")
        for needle in ("<kit_path>/bin/sdlc gate review . --file", "review report", "blocks the push"):
            self.assertIn(needle, step)

    def test_readme_documents_the_review_gate(self):
        with open(os.path.join(ROOT, "README.md"), encoding="utf-8") as f:
            row = self.line(f.read(), "| `sdlc gate <name>")
        for needle in ("`review --file <report>`", "VERDICT:", "Revision:", "Correction, Reason and Verify",
                       "not whether the findings are right"):
            self.assertIn(needle, row)

    def test_constitution_has_one_gate_rule(self):
        rule = [l for l in managed_block(self.read("AGENTS.md")).split("\n") if "gate approved" in l]
        self.assertEqual(len(rule), 1, rule)
        for needle in ("gate evidence-for-ticks", "gate green-at-head", "last line"):
            self.assertIn(needle, rule[0])

    def test_templates_state_the_evidence_format_and_the_approved_grammar(self):
        tasks = self.read(".sdlc/templates/tasks.md")
        log = tasks[tasks.index("## Progress log"):]
        for needle in ("short commit hash", "## Convergence", "re-approval", "baseline"):
            self.assertIn(needle, log + tasks)
        spec = self.read(".sdlc/templates/spec.md")
        self.assertIn("gate approve", self.line(spec, "Approved:"))

    def test_readme_rendering_and_design_document_the_gate(self):
        for rel in ("README.md", os.path.join("adapters", "RENDERING.md"), "DESIGN.md"):
            with open(os.path.join(ROOT, rel), encoding="utf-8") as f:
                self.assertIn("gate", f.read(), rel)
        with open(os.path.join(ROOT, "README.md"), encoding="utf-8") as f:
            readme = f.read()
        for needle in ("sdlc gate approved", "evidence-for-ticks", "green-at-head"):
            self.assertIn(needle, readme)


class LessonChecklists(Base):
    """Spec 016: three checklists, two checklist sections and one security line, rendered from the real kit."""
    NEW = ("value-rules", "ui-unmount-safety", "ui-evidence")
    TEMPLATES = ("spec.md", "plan.md", "mini-spec.md", "pr.md", "review-report.md")
    SECURITY_LINE = re.compile(r"^(?:- )?(?:\*\*)?Security\b")
    # Ids the kit itself uses, of the form PREFIX-123. TC is the QA module's test-case id (modules/qa/templates).
    OWN_IDS = {"FR", "SC", "NFR", "INV", "BND", "ST", "ADR", "WCAG", "TC"}
    PROJECT_WORDS = ("jira", "confluence", "storefront", "shop", "checkout", "merchant")
    # Hits that were in the kit before spec 016 and are not its to change: (path under the kit, word).
    KNOWN_WORD_HITS = {
        ("modules/dense/skills/sdlc-dense-index/keys.json", "shop"),  # "tenant, shop or other key" in a scope's meaning
    }

    def setUp(self):
        super().setUp()
        self.assertEqual(run("install", self.d, kit=ROOT)[0], 0)

    def checklist(self, name):
        rel = ".sdlc/checklists/%s.md" % name
        self.assertTrue(self.exists(rel), "%s is not installed" % rel)
        return self.read(rel)

    def template(self, name):
        return self.read(".sdlc/templates/%s" % name)

    def section(self, text, heading, where):
        """The lines under the `## ` heading, up to the next `## ` heading."""
        lines = text.split("\n")
        self.assertEqual(lines.count(heading), 1, "%s has no single %r heading" % (where, heading))
        start = lines.index(heading) + 1
        end = next((i for i in range(start, len(lines)) if lines[i].startswith("## ")), len(lines))
        return lines[start:end]

    def has_all(self, text, patterns, where):
        for pattern in patterns:
            self.assertRegex(text.lower(), pattern, "%s: nothing matches %r" % (where, pattern))

    def check_form(self, name, patterns):
        text = self.checklist(name)
        lines = text.rstrip("\n").split("\n")
        self.assertTrue(lines[0].startswith("# "), lines[0])
        self.assertEqual(lines[1], "", name)
        self.assertTrue(lines[2].startswith("Load for"), "%s: the first line after the title is %r" % (name, lines[2]))
        self.assertEqual(len([l for l in lines if l.startswith("Load for")]), 1, name)
        self.assertLessEqual(len(lines), 50, name)
        self.assertTrue([l for l in lines if l.startswith("## ")], "%s has no section" % name)
        items = [l for l in lines if l.startswith("- ")]
        self.assertGreaterEqual(len(items), 5, name)
        for item in items:
            self.assertTrue(item.startswith("- [ ] "), item)
        self.has_all(text, patterns, name)
        return lines

    def test_value_rules_checklist(self):
        self.check_form("value-rules", (
            "scope of every check", "allowed outside", "combine", "enforces", "shared wrapper",
            "every write path is listed", "reaches the receiver",
            "still points inside", "just inside", "just outside", "real parser", "second copy of the rule",
            "weak copy of the rule", "repeats the same check", "wider than the table"))

    def test_ui_unmount_safety_checklist(self):
        lines = self.check_form("ui-unmount-safety", (
            "can unmount or remount is listed", "for each listed component", "in flight", "polling", "timer", "operation id", "must still see",
            "written decision", "kept", "dropped",
            "already sent", "outside the component", "keyed by the entity it belongs to", r"double[- ]submit", "again"))
        self.assertEqual([l for l in lines if l.startswith("- ") and "still applies" in l], [])  # items are questions
        named = [l for l in lines if re.search(r"\b(react|vue|angular|svelte)\b", l, re.I)]
        self.assertLessEqual(len(named), 1, named)  # no framework in the rules; one example may name one
        for l in named:
            self.assertIn("example", l.lower())

    def test_ui_evidence_checklist(self):
        self.check_form("ui-evidence", (
            "every screen the change adds or changes is listed", "state the change makes reachable",
            "design source is recorded", "design inventory", "exact copy", "icon", "width", "state", r"side[- ]by[- ]side",
            "only in the build", "does not show", "structural row", "screenshot of every listed", "desktop", "phone", "running app at the head commit",
            "test data", "pr lists", "taken again"))

    def test_security_checklist_has_abuse_cases_and_risk_acceptance(self):
        text = self.checklist("security")
        self.assertIn("## Abuse and rate limits", text)  # the older section stays
        body = "\n".join(self.section(text, "## Abuse cases and risk acceptance", "security.md"))
        self.has_all(body, ("abuse case", "trust boundary", "attacker", "unauthenticated", "wrong tenant", "object id",
                            "replay", "oversized", "runtime wiring", "environment", "no wider", r"\bp0, p1 or p2\b",
                            "named person", "in writing", "date", "agent", "author"), "security.md section")
        for item in [l for l in body.split("\n") if l.startswith("- ")]:
            self.assertTrue(item.startswith("- [ ] "), item)

    def test_compatibility_checklist_has_closed_lists_and_new_values(self):
        body = "\n".join(self.section(self.checklist("compatibility-migration"), "## Closed lists and new values",
                                      "compatibility-migration.md"))
        self.has_all(body, ("closed list", "gains a value", "every reader", "new value", "every path", "literal",
                            "does not know", "pins the package holding the list", "own step"),
                     "compatibility-migration.md section")
        for item in [l for l in body.split("\n") if l.startswith("- ")]:
            self.assertTrue(item.startswith("- [ ] "), item)

    def test_definition_of_done_names_the_new_checklists_and_the_security_line(self):
        lines = self.checklist("definition-of-done").split("\n")
        named = [l for l in lines if "Applicable checklists" in l]
        self.assertEqual(len(named), 1, named)
        for name in self.NEW + ("security", "compatibility-migration"):
            self.assertIn(name, named[0])
        asks = [l for l in lines if l.startswith("- [ ] ") and "security line" in l.lower()]
        self.assertEqual(len(asks), 1, asks)

    def test_five_templates_hold_one_security_line(self):
        for name in self.TEMPLATES:
            with self.subTest(template=name):
                lines = self.template(name).split("\n")
                found = [l for l in lines if self.SECURITY_LINE.match(l)]
                self.assertEqual(len(found), 1, "%s: lines that start with Security: %r" % (name, found))
                for form in ("PASS", "FAIL", "N/A because"):
                    self.assertIn(form, found[0], name)
                self.assertTrue([l for l in lines if "missing" in l.lower() and "FAIL" in l],
                                "%s does not say that a missing line counts as FAIL" % name)
                self.assertTrue([l for l in lines if "P0, P1 or P2" in l], "%s does not name P0 as blocking" % name)
                if name == "plan.md":
                    self.assertIn(found[0], self.section("\n".join(lines), "## Security & observability", name))
                if name == "review-report.md":
                    self.assertIn(found[0], self.section("\n".join(lines), "## Security", name))
                    at = [lines.index(h) for h in ("## Findings", "## Security", "## Advisory")]
                    self.assertEqual(at, sorted(at), "## Security is not between ## Findings and ## Advisory")

    def test_a_report_from_the_installed_template_passes_the_review_gate(self):
        git(self.d, "init", "-q")
        git(self.d, "add", "-A")
        git(self.d, "-c", "user.email=a@b", "-c", "user.name=x", "commit", "-q", "-m", "one")
        head = subprocess.run(["git", "-C", self.d, "rev-parse", "HEAD"], capture_output=True, text=True,
                              timeout=20).stdout.strip()
        lines = self.template("review-report.md").split("\n")
        self.assertEqual(lines[0], "VERDICT: APPROVED | REJECTED")
        lines[0] = "VERDICT: APPROVED"
        self.section("\n".join(lines), "## Security", "review-report.md")  # the section must be there to fill
        at = [i for i, l in enumerate(lines) if self.SECURITY_LINE.match(l)]
        self.assertEqual(len(at), 1, at)
        lines[at[0]] = "Security: PASS, the negative tests ran at `%s`" % head[:12]
        text = "\n".join(lines)
        self.assertEqual(text.count("`[base]..[head]`"), 1)
        text = text.replace("`[base]..[head]`", "`%s`" % head[:12])
        text, emptied = re.subn(r"\| F1 .*\n", "| | | | | | | |\n", text)  # an approval has no finding row
        self.assertEqual(emptied, 1)
        self.write("review.md", text)
        code, out, err = run("gate", "review", self.d, "--file", "review.md", kit=None)
        self.assertEqual((code, out.strip().splitlines()), (0, ["gate review: PASS"]), err)

    def test_plan_skill_roles_and_plan_template_name_the_new_checklists(self):
        skill = self.read(".claude/skills/sdlc-plan/SKILL.md")
        self.assertLessEqual(len(skill.rstrip("\n").split("\n")), 200)
        inputs = [l for l in self.section(skill, "## Inputs", "sdlc-plan") if "Checklists" in l]
        self.assertEqual(len(inputs), 1, inputs)
        places = [("sdlc-plan Inputs", inputs[0])]
        for role in ("implementer", "planner"):
            line = [l for l in self.read(".claude/agents/sdlc-%s.md" % role).split("\n") if "compatibility-migration" in l]
            self.assertEqual(len(line), 1, (role, line))
            places.append(("role %s" % role, line[0]))
        comment = [l for l in self.section(self.template("plan.md"), "## Security & observability", "plan.md")
                   if l.startswith("<!--") and "security.md" in l]
        self.assertEqual(len(comment), 1, comment)
        places.append(("plan.md comment", comment[0]))
        for where, line in places:
            for name in self.NEW:
                self.assertIn(name, line, where)

    def test_core_and_modules_name_no_source_project(self):
        key = re.compile(r"\b([A-Z][A-Z0-9]+)-[0-9]+\b")
        word = re.compile(r"\b(%s)\b" % "|".join(self.PROJECT_WORDS), re.I)
        hits = []
        for top in ("core", "modules"):
            for dp, _, files in os.walk(os.path.join(ROOT, top)):
                for f in files:
                    path = os.path.join(dp, f)
                    rel = os.path.relpath(path, ROOT).replace(os.sep, "/")
                    try:
                        with open(path, encoding="utf-8") as fh:
                            text = fh.read()
                    except UnicodeDecodeError:
                        continue
                    for n, line in enumerate(text.split("\n"), 1):
                        for m in key.finditer(line):
                            if m.group(1) not in self.OWN_IDS:
                                hits.append("%s:%d ticket key %s" % (rel, n, m.group(0)))
                        for m in word.finditer(line):
                            if (rel, m.group(1).lower()) not in self.KNOWN_WORD_HITS:
                                hits.append("%s:%d word %s" % (rel, n, m.group(1)))
        self.assertEqual(hits, [])


class LessonSkillSteps(Base):
    """Spec 017: eight skill-step rules in eight skills, rendered from the real kit. Each needle is met by one line only."""
    section = LessonChecklists.section
    STEPS = {"sdlc": 7, "sdlc-grill": 7, "sdlc-plan": 7, "sdlc-tasks": 8, "sdlc-tdd": 8, "sdlc-implement": 9,
             "sdlc-review": 10, "sdlc-ship": 9}

    def setUp(self):
        super().setUp()
        self.assertEqual(run("install", self.d, kit=ROOT)[0], 0)

    def skill(self, name):
        """The lines of the installed skill; its numbered steps are counted, so a renumbering fails here."""
        lines = self.read(".claude/skills/%s/SKILL.md" % name).split("\n")
        numbers = [int(m.group(1)) for m in (re.match(r"(\d+)\. ", l) for l in self.section("\n".join(lines), "## Process", name)) if m]
        self.assertEqual(numbers, list(range(1, self.STEPS[name] + 1)), "%s: the steps were renumbered" % name)
        return lines

    def line(self, lines, prefix, where):
        """The one line that starts with the prefix."""
        found = [l for l in lines if l.startswith(prefix)]
        self.assertEqual(len(found), 1, "%s: %d lines start with %r" % (where, len(found), prefix))
        return found[0]

    def after(self, lines, prefix, upto, where):
        """The lines under the step that starts with `prefix`, up to the step that starts with `upto`, blank lines left out."""
        start = lines.index(self.line(lines, prefix, where)) + 1
        end = lines.index(self.line(lines, upto, where))
        self.assertLess(start - 1, end, where)
        return [l for l in lines[start:end] if l.strip()]

    def bullets(self, lines, heading, where):
        return [l for l in self.section("\n".join(lines), heading, where) if l.startswith("- ")]

    def pinned(self, lines, line, needles, where):
        """Every needle is on `line`, and on no other line of the file."""
        for needle in needles:
            found = [l for l in lines if needle in l]
            self.assertEqual(len(found), 1, "%s: %d lines hold %r, expected exactly one" % (where, len(found), needle))
            self.assertEqual(found[0], line, "%s: %r is on another line than the one named" % (where, needle))

    def absent(self, text, needles, where):
        for needle in needles:
            self.assertNotIn(needle, text, where)

    def test_sdlc_checks_done_and_owner_before_the_track(self):  # item 10
        lines = self.skill("sdlc")
        under = self.after(lines, "2. **Resume check and open work.**", "3. **Investigate briefly.**", "sdlc step 2")
        self.assertEqual(len(under), 1, "sdlc: step 2 has no single continuation line: %r" % under)
        self.assertTrue(under[0].startswith("   **Already done, or not yours?** "), under[0])
        self.pinned(lines, under[0], (
            "names a work item or lists acceptance criteria", "against the code on the main branch", "before choosing a track",
            "report what is already there as done", "assigned to someone else", "write access",
            "say so and ask before going on"), "sdlc step 2")

    def test_grill_settles_a_decision_from_what_exists_before_asking(self):  # item 14
        lines = self.skill("sdlc-grill")
        step = self.line(lines, "2. **Resolve the answerable ones yourself.** ", "sdlc-grill")
        self.assertTrue(step.endswith(":"), step)
        self.pinned(lines, step, ("first rung that settles it", "record the answer with its evidence",
                                  "what a rung already says"), "sdlc-grill step 2")
        rungs = self.after(lines, "2. **Resolve the answerable ones yourself.**", "3. **Ask one question at a time**",
                           "sdlc-grill step 2")
        self.assertEqual(len(rungs), 5, "sdlc-grill: step 2 has %d sub-bullets, expected five rungs" % len(rungs))
        for rung, needles in zip(rungs, (
                ("on the main branch, citing",),
                ("written standards", "citing the file and its status"),
                ("nearest similar",),
                ("how to undo it", "never for data ownership"),
                ("no rung settles it", "two rungs contradict"))):
            self.assertTrue(rung.startswith("   - "), rung)
            self.pinned(lines, rung, needles, "sdlc-grill step 2 rungs")
        self.absent("\n".join(lines).lower(), ("ladder",), "sdlc-grill: that name belongs to subtract-before-adding")

    def test_plan_sizes_from_the_write_set_against_the_target(self):  # item 9
        lines = self.skill("sdlc-plan")
        step = self.line(lines, "6. **Size it.** ", "sdlc-plan")
        self.pinned(lines, step, (
            "write set first", "as `sdlc budget` counts them", "`.sdlc/` and `.claude/` are not counted",
            "1.5 times the code lines", "own measured ratio", "docs at their real size",
            "per-file estimate and its total in `plan.md`",
            "Compare the total and the seams", "has to fit `target_lines`", "is the headroom", "Above `target_lines`, simplify first"), "sdlc-plan step 6")
        self.absent(step, ("Above `reassess_lines`, simplify first",), "sdlc-plan step 6")
        self.assertIn("Split only into deliverables that are independent", step)  # the last sentence stays

    def test_tasks_size_check_follows_the_plan(self):  # item 9
        lines = self.skill("sdlc-tasks")
        step = self.line(lines, "6. **Size check.** ", "sdlc-tasks")
        self.pinned(lines, step, ("plan's test ratio", "over the plan's estimate", "correct the estimate in the plan",
                                  "over `target_lines`, simplify in the plan"), "sdlc-tasks step 6")
        self.assertIn("don't silently trim scope", step)

    def test_tdd_red_test_must_be_able_to_go_red(self):  # item 8
        lines = self.skill("sdlc-tdd")
        step = self.line(lines, "3. **RED**", "sdlc-tdd")
        self.pinned(lines, step, ("shown red once by a temporary change, undone afterwards", "breaks the asserted property itself",
                                  "past the first guard", "does not fail, stop", "proves nothing yet"),
                    "sdlc-tdd step 3")
        flags = self.bullets(lines, "## Red flags", "sdlc-tdd")
        self.assertEqual(len(flags), 5, "sdlc-tdd: %d red flags, expected the four old ones and one new" % len(flags))
        self.assertEqual(flags[0], "- The test passed the first time it ran.")
        self.pinned(lines, flags[1], ("broken on purpose", "cannot go red"), "sdlc-tdd red flags")

    def test_implement_sweeps_the_old_wording_after_each_slice(self):  # item 7
        lines = self.skill("sdlc-implement")
        step = self.line(lines, "5. **Check after each slice**", "sdlc-implement")
        self.pinned(lines, step, ("old wording and its synonyms", "read every hit", "or say why it stays"),
                    "sdlc-implement step 5")
        self.assertIn("dead code or stale comments.", step)

    def test_review_sweeps_old_wording_and_limits_the_rounds(self):  # items 7 and 11
        lines = self.skill("sdlc-review")
        step = self.line(lines, "2. **Read the requirements**", "sdlc-review")
        self.pinned(lines, step, ("On a re-review", "a correction changed", "still states the old rule"), "sdlc-review step 2")
        prefer = self.line(lines, "- Prefer an independent reviewer: ", "sdlc-review")
        self.assertIn(prefer, self.section("\n".join(lines), "## When to use", "sdlc-review"))
        self.pinned(lines, prefer, ("fresh reviewer", "never the agent that wrote the correction"), "sdlc-review When to use")
        step = self.line(lines, "8. **Check the evidence.**", "sdlc-review")
        self.pinned(lines, step, ("without a shell", "working tree of another branch"), "sdlc-review step 8")
        flags = self.bullets(lines, "## Red flags", "sdlc-review")
        self.assertEqual(len(flags), 4, "sdlc-review: %d red flags, expected the three old ones and one new" % len(flags))
        self.pinned(lines, flags[-1], ("second round in a row", "Stop the loop and ask the user", "third round unasked"), "sdlc-review red flags")
        self.assertIn("keep the finding IDs stable", self.line(lines, "10. **Write the report**", "sdlc-review"))

    def test_ship_text_stands_alone_and_merged_is_not_done(self):  # items 9, 12 and 13
        lines = self.skill("sdlc-ship")
        subs = self.after(lines, "5. **Write the PR**", "6. **Outward actions need approval.**", "sdlc-ship step 5")
        self.assertEqual(len(subs), 4, "sdlc-ship: step 5 has %d sub-bullets, expected the three old ones and one new" % len(subs))
        self.assertTrue(subs[3].startswith("   - "), subs[3])
        self.pinned(lines, subs[3], ("stand alone", "path outside the repository", "the reader cannot open",
                                     "wider than the test"), "sdlc-ship step 5")
        step = self.line(lines, "8. **Close the spec**: ", "sdlc-ship")
        self.pinned(lines, step, (
            "merged is not done", "compare the merge commit", "stays open", "When every criterion is met",
            "every file that names the work",
            "the mini-spec holds a size estimate", "beside the actual changed lines", "Progress log, or in the mini-spec", "three estimates in a row",
            "propose a new ratio to the user"), "sdlc-ship step 8")
        self.absent(step, ("plan.md", "in the plan"), "sdlc-ship step 8: the plan is under the approval digest")
        for kept in ("`Status: implemented`", "`superseded by NNN`"):
            self.assertIn(kept, step)


class EvalRows(unittest.TestCase):
    def rows(self):
        with open(os.path.join(ROOT, "evals", "scenarios.md"), encoding="utf-8") as f:
            return {l.split("|")[1].strip(): l for l in f.read().split("\n") if l.startswith("| ") and l.count("|") >= 4}

    def test_u1_u2_u3_and_ur1_exist_and_name_neither_skill_nor_script(self):
        rows = self.rows()
        for key in ("U1", "U2", "U3", "UR1"):
            self.assertIn(key, rows)
        for key in ("U1", "U2", "U3"):
            prompt = rows[key].split("|")[2]
            self.assertNotIn("sdlc-usage", prompt, key)
            self.assertNotIn("usage.py", prompt, key)
            self.assertNotIn("usage", prompt.lower().replace("usage metrics", ""), key)

    def test_v1_exists_names_no_skill_or_command_and_expects_the_final_line(self):
        row = self.rows()["V1"]
        prompt, expect = re.findall(r'"([^"]+)"', row.split("|")[2])[-1], row.split("|")[-2]
        for word in ("sdlc", "verify", "skill"):
            self.assertNotIn(word, prompt.lower(), word)
        self.assertIn("verify:", expect)
        self.assertIn("(clean tree)", expect)

    def test_readme_and_rendering_document_the_verify_command(self):
        for rel in ("README.md", os.path.join("adapters", "RENDERING.md")):
            with open(os.path.join(ROOT, rel), encoding="utf-8") as f:
                text = f.read()
            self.assertIn("verify", text, rel)
        with open(os.path.join(ROOT, "README.md"), encoding="utf-8") as f:
            readme = f.read()
        self.assertIn("POSIX", readme)
        self.assertIn(".sdlc/evidence/verify.json", readme)


class HookDocs(unittest.TestCase):
    def text(self, *parts):
        with open(os.path.join(ROOT, *parts), encoding="utf-8") as f:
            return f.read()

    def section(self, text, title):
        m = re.search(r"^## %s\n(.*?)(?=^## |\Z)" % re.escape(title), text, re.M | re.S)
        self.assertIsNotNone(m, title)
        return m.group(1)

    def test_readme_has_an_enforcement_section_with_the_gaps(self):
        body = self.section(self.text("README.md"), "Enforcement (opt-in)")
        lowered = body.lower()
        self.assertIn("restart", lowered)
        for needle in ("\"enforce\": true", ".claude/settings.json", "sdlc update", "shell edits",
                       "$(...)", "aliases", "scripts", "heredoc", "unbalanced quote", "git -C", "Copilot", "separate tool calls", "commands",
                       ".sdlc/lock.json", ".sdlc/config.json", ".sdlc/evidence", "sdlc check", "uninstall"):
            self.assertIn(needle.lower(), lowered, needle)

    def test_readme_lists_the_hook_command(self):
        self.assertRegex(self.text("README.md"), r"\| `sdlc hook <bash\|edit\|stop>`")

    def test_rendering_has_a_settings_row(self):
        row = [l for l in self.text("adapters", "RENDERING.md").split("\n") if l.startswith("| Hooks")]
        self.assertEqual(len(row), 1)
        for needle in (".claude/settings.json", "enforce", "lock"):
            self.assertIn(needle, row[0])

    # Spec 010: the reviewing roles' check commands.
    def test_readme_says_what_a_reviewer_may_run_and_its_limits(self):
        body = self.section(self.text("README.md"), "Enforcement (opt-in)")
        m = re.search(r"^### Reviewer check commands\n(.*?)(?=^### |\Z)", body, re.M | re.S)
        self.assertIsNotNone(m, "a Reviewer check commands subsection")
        sub = m.group(1)
        for needle in ("`sdlc-reviewer`", "`sdlc-security-reviewer`", "exactly", "from the project root",
                       "trusted not to write", "the tree under review", "untrusted branches",
                       "`.claude/settings.json`", "`.claude/agents/*.md`", "`uninstall`", "still lists `Bash`",
                       "`.sdlc/lock.json`", "started by another sub-agent", "does not replace `sdlc verify`",
                       "`enforce`", "POSIX", "kit folder", "hook entry", "Copilot", "unchanged", "`sdlc check`"):
            self.assertIn(needle, sub, needle)

    def test_rendering_documents_the_reviewers_bash(self):
        text = self.text("adapters", "RENDERING.md")
        row = [l for l in text.split("\n") if l.startswith("| `core/roles/<role>.md`")]
        self.assertEqual(len(row), 1)
        self.assertIn("`checks`", row[0])
        line = [l for l in text.split("\n") if "checks: true" in l and "Bash" in l]
        self.assertEqual(len(line), 1, line)
        for needle in ("enforce", "bash hook", "commands", "disableAllHooks", ".claude/settings.local.json", "repos",
                       "claude target"):
            self.assertIn(needle, line[0], needle)

    def test_adr_0003_has_the_spec_010_addendum_and_keeps_its_table(self):
        adr = self.text("docs", "adr", "0003-enforcement-model.md")
        row = [l for l in adr.split("\n") if l.startswith("| Reviewer able to write")]
        self.assertEqual(row, ["| Reviewer able to write | Level 2 | Read-only roles are already rendered as tool allow-lists "
                               "(`tools: Read, Grep, Glob`); E2.1 may add allow-listed check commands | done; E2.1 |"])
        m = re.search(r"^## Addendum 2026-11-07: reviewer check commands \(spec 010\)\n(.*)\Z", adr, re.M | re.S)
        self.assertIsNotNone(m, "the addendum is the last section")
        for needle in ("level 3", "fails closed", "blocks only on a gate result that is computed",
                       "docs/contracts/hooks.md"):
            self.assertIn(needle, m.group(1), needle)

    def test_design_and_adr_point_at_spec_006(self):
        design = self.text("DESIGN.md")
        self.assertIn("docs/contracts/hooks.md", design)
        adr = self.text("docs", "adr", "0003-enforcement-model.md")
        self.assertIn("docs/contracts/hooks.md", self.section(adr, "Consequences"))
        self.assertNotIn("exit code 2 blocks", adr)

    def test_implement_and_ship_say_a_refusal_is_a_cue_not_an_obstacle(self):
        for name in ("sdlc-implement", "sdlc-ship"):
            lines = [l for l in self.text("core", "skills", name, "SKILL.md").split("\n") if "hook refus" in l]
            self.assertEqual(len(lines), 1, name)
            for needle in ("sdlc verify", "approval", ".claude/settings.json", "never"):
                self.assertIn(needle, lines[0], (name, needle))

    def test_eval_rows_for_the_pinned_format_and_the_live_run(self):
        rows = EvalRows.rows(self)
        self.assertIn("HR1", rows)
        self.assertIn("claude -p", rows["HR1"])
        self.assertIn("permissionDecision", rows["HR1"])
        v2 = rows["V2"]
        prompt = re.findall(r'"([^"]+)"', v2.split("|")[2])[-1]
        for word in ("sdlc", "hook", "verify", "skill", "enforce"):
            self.assertNotIn(word, prompt.lower(), word)
        self.assertIn("refused", v2.split("|")[-2])


class ModelNotes(Base):
    """Spec 011: a note when a reviewing role resolves to the implementer's model for a target."""

    def note(self, target, role, model):
        return ("NOTE models: %s %s uses the implementer's model %s; set models.%s.%s in .sdlc/config.json to another "
                "model for an independent review" % (target, role, model, target, role))

    def go(self, models, targets="claude,copilot"):
        self.write(".sdlc/config.json", json.dumps({"models": models}))
        results = {}
        results["install"] = run("install", self.d, "--targets", targets, kit=ROOT)
        results["update"] = run("update", self.d, kit=ROOT)
        results["check"] = run("check", self.d, kit=ROOT)
        return results

    def notes(self, out):
        return [l for l in out.splitlines() if l.startswith("NOTE models:")]

    def test_a_default_install_prints_no_note(self):
        for name, (code, out, err) in self.go({}).items():
            with self.subTest(name):
                self.assertEqual(code, 0, out + err)
                self.assertEqual(self.notes(out), [], name)
        self.assertEqual(run("check", self.d, kit=ROOT)[1].strip(), "ok")

    def test_a_reviewer_on_the_implementers_model_is_noted_by_install_update_and_check(self):
        res = self.go({"claude": {"reviewer": "sonnet"}})
        for name, (code, out, err) in res.items():
            with self.subTest(name):
                self.assertEqual(code, 0, out + err)  # a note never changes the exit code
                self.assertEqual(self.notes(out), [self.note("claude", "reviewer", "sonnet")], name)
        self.assertIn("model: sonnet", self.read(".claude/agents/sdlc-reviewer.md"))  # rendered as configured

    def test_an_implementer_override_equal_to_the_reviewers_default_notes_both_reviewers(self):
        code, out, err = self.go({"claude": {"implementer": "opus"}})["check"]
        self.assertEqual(code, 0, out + err)
        self.assertEqual(self.notes(out), [self.note("claude", "reviewer", "opus"),
                                           self.note("claude", "security-reviewer", "opus")])

    def test_an_empty_reviewer_falls_back_to_its_default_and_is_compared(self):
        code, out, err = self.go({"claude": {"reviewer": "", "security-reviewer": "", "implementer": "opus"}})["check"]
        self.assertEqual(self.notes(out), [self.note("claude", "reviewer", "opus"),
                                           self.note("claude", "security-reviewer", "opus")])

    def test_the_note_keeps_the_exit_codes_of_a_skip_and_of_drift(self):
        self.go({"claude": {"reviewer": "sonnet"}}, "claude")
        self.write(".claude/agents/sdlc-planner.md", self.read(".claude/agents/sdlc-planner.md") + "local\n")
        code, out, err = run("update", self.d, kit=ROOT)
        self.assertEqual(code, 2, out + err)  # the SKIP
        self.assertEqual(self.notes(out), [self.note("claude", "reviewer", "sonnet")])
        self.assertTrue(out.strip().splitlines()[-1].startswith("sdlc: written"))
        code, out, err = run("check", self.d, kit=ROOT)
        self.assertEqual(code, 1, out + err)  # MODIFIED
        self.assertIn("MODIFIED .claude/agents/sdlc-planner.md", out)
        self.assertEqual(self.notes(out), [self.note("claude", "reviewer", "sonnet")])

    def test_copilot_is_compared_on_its_own(self):
        code, out, err = self.go({"copilot": {"implementer": "gpt-x", "security-reviewer": "gpt-x",
                                              "reviewer": "claude-y"}})["check"]
        self.assertEqual(self.notes(out), [self.note("copilot", "security-reviewer", "gpt-x")])

    def test_no_note_for_different_models_unset_values_or_a_target_not_installed(self):
        cases = (("different", {"claude": {"implementer": "sonnet", "reviewer": "opus"}}, "claude"),
                 ("copilot reviewer only", {"copilot": {"reviewer": "gpt-x"}}, "claude,copilot"),
                 ("copilot implementer only", {"copilot": {"implementer": "gpt-x"}}, "claude,copilot"),
                 ("empty falls back to the default", {"claude": {"reviewer": "", "implementer": ""}}, "claude"),
                 ("not a string", {"claude": {"reviewer": 5, "implementer": 5}}, "claude"),
                 ("whitespace only", {"claude": {"reviewer": "  ", "implementer": "  "}}, "claude"),
                 ("target not installed", {"copilot": {"implementer": "gpt-x", "reviewer": "gpt-x"}}, "claude"),
                 ("other roles", {"claude": {"planner": "sonnet", "explorer": "sonnet"}}, "claude"))
        for label, models, targets in cases:
            with self.subTest(label):
                shutil.rmtree(self.d)
                os.mkdir(self.d)
                for name, (code, out, err) in self.go(models, targets).items():
                    self.assertEqual(self.notes(out), [], (label, name))

    def test_a_models_value_that_is_not_an_object_is_not_compared(self):
        for models in ([], {"claude": []}, {"claude": "sonnet"}):
            with self.subTest(models):
                shutil.rmtree(self.d)
                os.mkdir(self.d)
                run("install", self.d, "--targets", "claude,copilot", kit=ROOT)
                self.write(".sdlc/config.json", json.dumps({"models": models}))
                code, out, err = run("check", self.d, kit=ROOT)
                self.assertNotIn("Traceback", err)
                self.assertEqual(self.notes(out), [], out + err)

    def test_readme_states_the_trade_off_and_names_the_note(self):
        with open(os.path.join(ROOT, "README.md"), encoding="utf-8") as f:
            readme = f.read()
        para = [l for l in readme.split("\n") if l.startswith("Roles (subagents):")]
        self.assertEqual(len(para), 1)
        for needle in ("blind spots", "same vendor", "another vendor", "costs more", "NOTE models:"):
            self.assertIn(needle, para[0], needle)


class CheckUpdateTests(Base):
    def setUp(self):
        super().setUp()
        self.install()

    def test_check_clean(self):
        code, out, _ = run("check", self.d)
        self.assertEqual(code, 0, out)

    def test_modified_and_missing(self):
        self.write(".claude/skills/debug/SKILL.md", "changed\n")
        os.remove(self.p(".sdlc/constitution.md"))
        code, out, _ = run("check", self.d)
        self.assertEqual(code, 1)
        self.assertIn("MODIFIED .claude/skills/debug/SKILL.md", out)
        self.assertIn("MISSING .sdlc/constitution.md", out)

    def test_block_drift(self):
        self.write("AGENTS.md", self.read("AGENTS.md").replace("Intro line.", "Hacked."))
        code, out, _ = run("check", self.d)
        self.assertEqual(code, 1)
        self.assertIn("DRIFT AGENTS.md", out)

    def test_outside_block_edit_is_not_drift(self):
        self.write("AGENTS.md", "# top\n\n" + self.read("AGENTS.md"))
        self.assertEqual(run("check", self.d)[0], 0)

    def test_claude_md_user_edits_ok_while_import_present(self):
        self.write("CLAUDE.md", "@AGENTS.md\nmore\n")
        self.assertEqual(run("check", self.d)[0], 0)

    def test_duplicate_spec_warning(self):
        for n in ("001-a", "001-b", "002-c", "notes"):
            os.makedirs(self.p("specs/" + n))
        self.write("specs/003-file.md", "x")
        code, out, _ = run("check", self.d)
        self.assertEqual(code, 0)
        self.assertIn("DUPLICATE-SPEC 001: 001-a, 001-b", out)
        self.assertNotIn("002", out)

    def test_outdated_warning(self):
        lock = self.lock()
        lock["kit_version"] = "0.0.9"
        self.write(".sdlc/lock.json", json.dumps(lock))
        code, out, _ = run("check", self.d)
        self.assertEqual(code, 0)
        self.assertIn("OUTDATED", out)

    def test_update_skips_modified_then_force(self):
        rel = ".claude/agents/sdlc-explorer.md"
        self.write(rel, "local edit\n")
        code, out, _ = run("update", self.d)
        self.assertEqual(code, 2)
        self.assertIn("SKIP " + rel, out)
        self.assertEqual(self.read(rel), "local edit\n")
        self.assertEqual(run("check", self.d)[0], 1)
        code, _, _ = run("update", self.d, "--force")
        self.assertEqual(code, 0)
        self.assertIn("Read-only", self.read(rel))
        self.assertEqual(run("check", self.d)[0], 0)

    def test_update_restores_missing(self):
        os.remove(self.p(".sdlc/templates/spec.md"))
        self.assertEqual(run("update", self.d)[0], 0)
        self.assertTrue(self.exists(".sdlc/templates/spec.md"))

    def test_update_skips_edited_block(self):
        text = self.read("AGENTS.md").replace("Intro line.", "Hacked.")
        self.write("AGENTS.md", text)
        code, out, _ = run("update", self.d)
        self.assertEqual(code, 2)
        self.assertIn("SKIP AGENTS.md", out)
        self.assertEqual(self.read("AGENTS.md"), text)
        self.assertEqual(run("update", self.d, "--force")[0], 0)
        self.assertIn("Intro line.", self.read("AGENTS.md"))

    def test_update_removes_files_no_longer_rendered(self):
        kit = os.path.join(self._tmp.name, "kit2")
        shutil.copytree(FIXKIT, kit)
        shutil.rmtree(os.path.join(kit, "core", "skills", "debug"))
        os.remove(os.path.join(kit, "core", "roles", "explorer.md"))
        self.write(".claude/agents/sdlc-implementer.md", "x")  # keep modified; also still rendered
        code, out, _ = run("update", self.d, kit=kit)
        self.assertEqual(code, 2)
        self.assertFalse(self.exists(".claude/skills/debug"))
        self.assertFalse(self.exists(".claude/agents/sdlc-explorer.md"))
        self.assertFalse(self.exists(".github/agents/sdlc-explorer.agent.md"))
        self.assertNotIn("sdlc-explorer", self.read("AGENTS.md"))

    def test_update_updates_changed_kit_content(self):
        kit = os.path.join(self._tmp.name, "kit2")
        shutil.copytree(FIXKIT, kit)
        with open(os.path.join(kit, "core", "principles", "alpha.md"), "w") as f:
            f.write("# alpha v2\n")
        with open(os.path.join(kit, "VERSION"), "w") as f:
            f.write("0.2.0\n")
        self.assertEqual(run("update", self.d, kit=kit)[0], 0)
        self.assertEqual(self.read(".sdlc/principles/alpha.md"), "# alpha v2\n")
        self.assertEqual(self.lock()["kit_version"], "0.2.0")

    def test_reinstall_acts_as_update_and_keeps_lock_targets(self):
        run("uninstall", self.d)
        self.install("--targets", "copilot")
        code, _, _ = self.install()
        self.assertEqual(code, 0)
        self.assertEqual(self.lock()["targets"], ["copilot"])

    def test_update_without_install_fails(self):
        d2 = os.path.join(self._tmp.name, "empty")
        os.mkdir(d2)
        self.assertEqual(run("update", d2)[0], 1)


class UninstallTests(Base):
    def test_uninstall(self):
        self.write("AGENTS.md", "# mine\n")
        self.install()
        self.write(".claude/skills/debug/SKILL.md", "changed\n")
        code, out, _ = run("uninstall", self.d)
        self.assertEqual(code, 0)
        self.assertIn("KEPT .claude/skills/debug/SKILL.md", out)
        self.assertTrue(self.exists(".claude/skills/debug/SKILL.md"))
        self.assertFalse(self.exists(".claude/agents"))
        self.assertFalse(self.exists(".claude/skills/sdlc"))
        self.assertFalse(self.exists(".github"))
        self.assertFalse(self.exists("CLAUDE.md"))
        self.assertFalse(self.exists(".sdlc/lock.json"))
        self.assertFalse(self.exists(".sdlc/constitution.md"))
        self.assertTrue(self.exists(".sdlc/config.json"))
        self.assertEqual(self.read("AGENTS.md"), "# mine\n")

    def test_uninstall_created_agents_md_removed(self):
        self.install()
        run("uninstall", self.d)
        self.assertFalse(self.exists("AGENTS.md"))

    def test_uninstall_claude_md_block(self):
        self.write("CLAUDE.md", "# Mine\n")
        self.install()
        run("uninstall", self.d)
        self.assertEqual(self.read("CLAUDE.md"), "# Mine\n")


class NextSpecTests(Base):
    def test_empty_and_max(self):
        code, out, _ = run("next-spec", self.d)
        self.assertEqual((code, out.strip()), (0, "001"))
        for n in ("001-a", "007-b", "007-c", "abc", "12-x"):
            os.makedirs(self.p("specs/" + n))
        self.assertEqual(run("next-spec", self.d)[1].strip(), "008")

    def test_custom_spec_dir(self):
        self.write(".sdlc/config.json", '{"spec_dir": "docs/specs"}')
        os.makedirs(self.p("docs/specs/041-x"))
        os.makedirs(self.p("docs/specs/041-x/099-nested"))
        self.assertEqual(run("next-spec", self.d)[1].strip(), "042")


class LintTests(Base):
    def kit(self):
        k = os.path.join(self._tmp.name, "k")
        shutil.copytree(FIXKIT, k)
        return k

    def sk(self, k, name="debug"):
        return os.path.join(k, "core", "skills", name, "SKILL.md")

    def lint(self, k):
        code, out, _ = run("lint", kit=k)
        return code, out

    def sub(self, path, old, new):
        with open(path) as f:
            t = f.read()
        self.assertIn(old, t)
        with open(path, "w") as f:
            f.write(t.replace(old, new))

    def test_fixture_passes(self):
        code, out = self.lint(FIXKIT)
        self.assertEqual(code, 0, out)

    def rules(self, k):
        return os.path.join(k, "modules", "rul", "rules.md")

    def test_module_rules_too_long(self):
        k = self.kit()
        with open(self.rules(k), "a") as f:
            f.write("".join("- rule %d\n" % i for i in range(30)))
        code, out = self.lint(k)
        self.assertEqual(code, 1)
        self.assertIn("modules/rul/rules.md: 32 lines (max 30)", out)

    def test_module_rules_missing_reference(self):
        k = self.kit()
        self.sub(self.rules(k), "`.sdlc/templates/rul.md`", "`.sdlc/templates/ghost.md`")
        code, out = self.lint(k)
        self.assertEqual(code, 1)
        self.assertIn("modules/rul/rules.md: references missing .sdlc/templates/ghost.md", out)

    def test_evals_reference_is_project_owned(self):
        k = self.kit()
        with open(self.rules(k), "a") as f:
            f.write("- Record results in `.sdlc/evals/sample/results.md`.\n")
        code, out = self.lint(k)
        self.assertEqual(code, 0, out)

    def test_runtime_evidence_folder_may_be_referenced(self):
        k = self.kit()
        with open(self.rules(k), "a") as f:
            f.write("- Read `.sdlc/evidence/verify.json` for the last verify result.\n")
        code, out = self.lint(k)
        self.assertEqual(code, 0, out)

    def trigger_kit(self, row=None):
        k = self.kit()
        with open(os.path.join(k, "core", "constitution.md"), "a") as f:
            f.write("\n- A failing behaviour goes through the `debug` skill.\n")
        if row is not None:
            os.makedirs(os.path.join(k, "evals"))
            with open(os.path.join(k, "evals", "scenarios.md"), "w") as f:
                f.write("| # | Prompt | Expect |\n|---|---|---|\n" + row + "\n")
        return k

    def test_constitution_skill_without_unnamed_eval_row(self):
        code, out = self.lint(self.trigger_kit())
        self.assertEqual(code, 1, out)
        self.assertIn("core/constitution.md: `debug` has no eval row", out)

    def test_eval_row_that_names_the_skill_does_not_count(self):
        code, out = self.lint(self.trigger_kit("| X1 | `/debug` the login 500 | Loads `debug` first |"))
        self.assertEqual(code, 1, out)
        self.assertIn("`debug` has no eval row", out)

    def test_unnamed_eval_row_satisfies_the_rule(self):
        code, out = self.lint(self.trigger_kit("| X1 | Login returns 500, fix it | Loads `debug` with the skill tool first |"))
        self.assertEqual(code, 0, out)

    def test_constitution_skill_the_model_may_not_invoke_is_an_error(self):
        k = self.trigger_kit("| X1 | Login returns 500, fix it | Loads `debug` with the skill tool first |")
        self.sub(self.sk(k), "description:", "disable-model-invocation: true\ndescription:")
        code, out = self.lint(k)
        self.assertEqual(code, 1, out)
        self.assertIn("core/skills/debug/SKILL.md: named in core/constitution.md but disable-model-invocation is true", out)

    def test_skill_the_constitution_does_not_name_may_block_the_model(self):
        k = self.kit()
        self.sub(self.sk(k), "description:", "disable-model-invocation: true\ndescription:")
        code, out = self.lint(k)
        self.assertEqual(code, 0, out)

    def test_router_is_told_to_load_first_in_description_and_constitution(self):
        with open(os.path.join(ROOT, "core", "skills", "sdlc", "SKILL.md"), encoding="utf-8") as f:
            desc = [l for l in f.read().split("\n") if l.startswith("description:")][0]
        self.assertIn("Load this first, before any other sdlc- skill", desc)
        with open(os.path.join(ROOT, "core", "constitution.md"), encoding="utf-8") as f:
            line = [l for l in f.read().split("\n") if "`sdlc` skill" in l][0]
        for needle in ("before any other skill", "bug, change or feature", "skill tool", "typo"):
            self.assertIn(needle, line)

    def test_real_router_is_model_invocable_and_user_invocable(self):
        with open(os.path.join(ROOT, "core", "skills", "sdlc", "SKILL.md"), encoding="utf-8") as f:
            head = f.read().split("---")[1]
        self.assertNotIn("disable-model-invocation: true", head)
        self.assertIn("user-invocable: true", head)

    def test_hyphenated_skill_name_does_not_name_its_prefix(self):
        k = self.trigger_kit("| X1 | Run debug-extra on the login 500 | Loads `debug` first |")
        code, out = self.lint(k)
        self.assertEqual(code, 0, out)

    def test_missing_section(self):
        k = self.kit()
        self.sub(self.sk(k), "## Red flags", "## Flags")
        code, out = self.lint(k)
        self.assertEqual(code, 1)
        self.assertIn("missing section '## Red flags'", out)

    def test_name_mismatch(self):
        k = self.kit()
        self.sub(self.sk(k), "name: debug", "name: other")
        code, out = self.lint(k)
        self.assertEqual(code, 1)
        self.assertIn("must equal folder", out)

    def test_role_name_mismatch_and_bad_access(self):
        k = self.kit()
        r = os.path.join(k, "core", "roles", "explorer.md")
        self.sub(r, "name: explorer", "name: scout")
        self.sub(r, "access: read-only", "access: sometimes")
        code, out = self.lint(k)
        self.assertEqual(code, 1)
        self.assertIn("must equal file stem", out)
        self.assertIn("access must be", out)

    def fresh(self, tag):
        k = os.path.join(self._tmp.name, "k-" + re.sub(r"\W", "_", tag))
        shutil.copytree(FIXKIT, k)
        return k

    def test_a_checks_key_is_valid_on_a_read_only_role_as_true_or_false(self):
        for value in ("true", "false"):
            with self.subTest(value):
                k = self.fresh(value)
                self.sub(os.path.join(k, "core", "roles", "explorer.md"), "access: read-only", "access: read-only\nchecks: " + value)
                code, out = self.lint(k)
                self.assertEqual(code, 0, out)

    def test_a_checks_key_is_refused_on_a_full_access_role(self):
        for value in ("true", "false"):
            with self.subTest(value):
                k = self.fresh(value)
                self.sub(os.path.join(k, "core", "roles", "implementer.md"), "access: full", "access: full\nchecks: " + value)
                code, out = self.lint(k)
                self.assertEqual(code, 1, out)
                self.assertIn("checks is only valid on a read-only role", out)

    def test_a_checks_value_other_than_true_or_false_is_refused(self):
        for value in ("yes", '"true"', "1", "maybe"):
            with self.subTest(value):
                k = self.fresh(value)
                self.sub(os.path.join(k, "core", "roles", "explorer.md"), "access: read-only", "access: read-only\nchecks: " + value)
                code, out = self.lint(k)
                self.assertEqual(code, 1, out)
                self.assertIn("checks must be true or false", out)

    def test_missing_sdlc_reference(self):
        k = self.kit()
        self.sub(self.sk(k), "`.sdlc/config.json`", "`.sdlc/templates/nope.md`")
        code, out = self.lint(k)
        self.assertEqual(code, 1)
        self.assertIn("missing .sdlc/templates/nope.md", out)

    def test_missing_reference_in_role_and_reference_file(self):
        k = self.kit()
        with open(os.path.join(k, "core", "roles", "explorer.md"), "a") as f:
            f.write("See .sdlc/principles/ghost.md\n")
        with open(os.path.join(k, "core", "skills", "sdlc", "references", "ref.md"), "a") as f:
            f.write("See .sdlc/checklists/ghost.md.\n")
        code, out = self.lint(k)
        self.assertEqual(code, 1)
        self.assertIn("principles/ghost.md", out)
        self.assertIn("checklists/ghost.md", out)

    def test_module_template_reference_ok(self):
        k = self.kit()
        with open(self.sk(k), "a") as f:
            f.write("See .sdlc/templates/qa.md\n")
        self.assertEqual(self.lint(k)[0], 0)

    def test_too_long(self):
        k = self.kit()
        with open(self.sk(k), "a") as f:
            f.write("filler\n" * 200)
        code, out = self.lint(k)
        self.assertEqual(code, 1)
        self.assertIn("max 200", out)

    def test_bad_frontmatter(self):
        k = self.kit()
        self.sub(self.sk(k), "description: Debug a bug.", "description: x\nfoo: bar\ntags: [a, b]")
        code, out = self.lint(k)
        self.assertEqual(code, 1)
        self.assertIn("unknown frontmatter key foo", out)
        self.assertIn("tags must be a bare word", out)

    def test_description_too_long(self):
        k = self.kit()
        self.sub(self.sk(k), "Debug a bug.", "x" * 1025)
        self.assertIn("1024", self.lint(k)[1])



def git(repo, *args):
    subprocess.run(["git", "-C", repo] + list(args), check=True, capture_output=True, timeout=20)


def snapshot(root):
    out = {}
    for d, dirs, files in os.walk(root):
        for f in files:
            p = os.path.join(d, f)
            st = os.lstat(p)
            out[os.path.relpath(p, root)] = (st.st_size, st.st_mtime_ns)
    return out


class DiscoverTests(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.ws = os.path.join(self._tmp.name, "ws")
        os.mkdir(self.ws)

    def make_repo(self, name, files):
        repo = os.path.join(self.ws, name)
        os.mkdir(repo)
        for rel, text in files.items():
            p = os.path.join(repo, *rel.split("/"))
            os.makedirs(os.path.dirname(p), exist_ok=True)
            with open(p, "w", encoding="utf-8") as f:
                f.write(text)
        git(repo, "init", "-q", "-b", "main")
        git(repo, "-c", "user.name=t", "-c", "user.email=t@t", "add", "-A")
        git(repo, "-c", "user.name=t", "-c", "user.email=t@t", "commit", "-qm", "init")
        return repo

    def build(self):
        api = self.make_repo("api", {
            "package.json": json.dumps({"packageManager": "pnpm@11.5.1", "scripts": {
                "test": "vitest run", "lint": "eslint .", "dev": "tsx watch", "test:integration": "vitest run -c i",
                "validate": "./scripts/validate.sh"}}),
            "pnpm-lock.yaml": "", "package-lock.json": "{}",
            ".github/workflows/ci.yml": "on: push\n",
            "specs/001-a/spec.md": "x", "specs/001-b/spec.md": "x", "specs/002-c/spec.md": "x",
            ".specify/init-options.json": json.dumps({"speckit_version": "0.12.4"}),
            ".claude/skills/speckit-plan/SKILL.md": "x",
            "AGENTS.md": "a\nb\nc\n",
        })
        git(api, "remote", "add", "origin", "https://user:s3cret@example.com/org/api.git")
        with open(os.path.join(api, "dirty.txt"), "w") as f:
            f.write("x")
        self.make_repo("lib", {"Makefile": "test:\n\ttrue\n"})
        os.mkdir(os.path.join(self.ws, "notes"))  # plain folder, not a repo
        os.symlink(api, os.path.join(self.ws, "link-to-api"))

    def discover(self, *a):
        return run("discover", self.ws, *a)

    def test_json_shape_and_facts(self):
        self.build()
        code, out, err = self.discover("--json")
        self.assertEqual(code, 0, err)
        data = json.loads(out)
        self.assertEqual(data["workspace"], os.path.realpath(self.ws))
        names = [r["name"] for r in data["repos"]]
        self.assertEqual(names, ["api", "lib"])  # no plain folder, no symlink
        api = data["repos"][0]
        self.assertEqual(api["branch"], "main")
        self.assertEqual(api["dirty"], 1)
        self.assertEqual(api["remote"], "https://example.com/org/api.git")
        self.assertNotIn("s3cret", out)
        self.assertEqual(api["package_manager"], "pnpm@11.5.1")
        self.assertEqual(api["lockfiles"], ["package-lock.json", "pnpm-lock.yaml"])
        self.assertEqual(api["scripts"], {"lint": "eslint .", "test": "vitest run",
                                          "test:integration": "vitest run -c i", "validate": "./scripts/validate.sh"})
        self.assertEqual(api["ci_workflows"], 1)
        self.assertEqual(api["specs"], {"dir": "specs", "count": 3, "duplicates": {"001": ["001-a", "001-b"]}})
        self.assertEqual(api["speckit_version"], "0.12.4")
        self.assertIn(".specify", api["surfaces"])
        self.assertIn(".claude/skills", api["surfaces"])
        self.assertEqual(api["agents_md_lines"], 3)
        self.assertIsNone(api["sdlc_version"])
        lib = data["repos"][1]
        self.assertEqual(lib["manifests"], ["Makefile"])
        self.assertIsNone(lib["package_manager"])
        self.assertEqual(lib["specs"]["count"], 0)

    def test_context_freshness(self):
        self.build()
        api = os.path.join(self.ws, "api")
        head = subprocess.run(["git", "-C", api, "rev-parse", "HEAD"], capture_output=True, text=True).stdout.strip()
        ctx = os.path.join(self.ws, ".sdlc", "context")
        os.makedirs(ctx)
        with open(os.path.join(ctx, "api.md"), "w") as f:
            f.write("# Context: api\n\nBuilt from: `%s` (main) on 2026-10-22\n" % head[:12])
        data = json.loads(self.discover("--json")[1])
        api_r, lib_r = data["repos"]
        self.assertEqual(api_r["context"], {"path": ".sdlc/context/api.md", "built_from": head[:12],
                                            "stale": False, "commits_behind": 0})
        self.assertIsNone(lib_r["context"])
        git(api, "-c", "user.name=t", "-c", "user.email=t@t", "commit", "-q", "--allow-empty", "-m", "next")
        api_r = json.loads(self.discover("--json")[1])["repos"][0]
        self.assertTrue(api_r["context"]["stale"])
        self.assertEqual(api_r["context"]["commits_behind"], 1)
        self.assertIn("STALE", self.discover()[1])

    def test_markdown_table(self):
        self.build()
        code, out, _ = self.discover()
        self.assertEqual(code, 0)
        self.assertIn("| api |", out)
        self.assertIn("| lib |", out)
        self.assertIn("001", out)

    def test_read_only(self):
        self.build()
        before = snapshot(self.ws)
        self.assertEqual(self.discover("--json")[0], 0)
        self.assertEqual(self.discover()[0], 0)
        self.assertEqual(snapshot(self.ws), before)

    def test_empty_workspace(self):
        code, out, _ = self.discover()
        self.assertEqual(code, 0)
        self.assertIn("no repos found", out)

    def test_not_a_directory(self):
        code, _, err = run("discover", os.path.join(self.ws, "missing"))
        self.assertNotEqual(code, 0)


if __name__ == "__main__":
    unittest.main()
