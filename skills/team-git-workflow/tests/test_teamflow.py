"""End-to-end tests: each case builds a throwaway Git repo and drives the real CLI.
Run: python3 -m unittest discover -s ~/.agents/skills/team-git-workflow/tests -v"""
import os
import shutil
import stat
import subprocess
import sys
import tempfile
import textwrap
import unittest

CLI = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "scripts", "teamflow.py")

TASK = """
## {id} {title}
- Status: todo
- Type: feat
- Branch: -
- Depends: -
- Acceptance: {title} works as described
- Verification: -
"""


class Repo(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.dir = self.tmp.name
        for args in (["init", "-q", "-b", "main"], ["config", "user.email", "t@example.invalid"], ["config", "user.name", "t"]):
            self.git(*args)
        self.write("app.py", '"""Demo application."""\n\ndef main():\n    return 1\n')
        self.git("add", ".")
        self.git("commit", "-qm", "init")
        self.tf("init")
        self.git("add", ".")
        self.git("commit", "-qm", "docs: init")

    def tearDown(self):
        self.tmp.cleanup()

    def git(self, *args):
        return subprocess.run(["git", *args], cwd=self.dir, capture_output=True, text=True, check=True).stdout

    def tf(self, *args, ok=True, env=None):
        r = subprocess.run([sys.executable, CLI, *args], cwd=self.dir, capture_output=True, text=True,
                           env={**os.environ, **(env or {})})
        if ok is not None:
            self.assertEqual(r.returncode == 0, ok, f"teamflow {args}\n{r.stdout}\n{r.stderr}")
        return r.stdout + r.stderr

    def write(self, rel, text):
        p = os.path.join(self.dir, rel)
        os.makedirs(os.path.dirname(p), exist_ok=True)
        with open(p, "w", encoding="utf-8") as fh:
            fh.write(text)

    def read(self, rel):
        with open(os.path.join(self.dir, rel), encoding="utf-8") as fh:
            return fh.read()

    def plan(self, tid="T-001", title="Add feature"):
        with open(os.path.join(self.dir, "docs/TASKS.md"), "a", encoding="utf-8") as fh:
            fh.write(TASK.format(id=tid, title=title))
        self.git("commit", "-qam", f"docs(tasks): plan {tid}")

    def close(self, tid, extra=""):
        text = self.read("docs/TASKS.md")
        head, _, tail = text.partition(f"## {tid} ")
        block, sep, rest = tail.partition("\n## ")
        block = block.replace("Status: doing", "Status: done").replace("Verification: -", "Verification: `python3 app.py` -> exit 0 (test)")
        block = block.rstrip("\n") + ("\n" + extra if extra else "") + "\n"
        self.write("docs/TASKS.md", head + f"## {tid} " + block + (sep + rest if sep else ""))
        self.git("commit", "-qam", f"docs: close {tid}")


class WorkflowTests(Repo):
    def test_happy_path_merges_no_ff_and_deletes_branch(self):
        self.plan()
        self.tf("start", "T-001", "add feature")
        self.write("app.py", '"""Demo application."""\n\ndef main():\n    return 2\n')
        self.git("commit", "-qam", "feat: change [T-001]")
        self.close("T-001")
        out = self.tf("finish", "T-001", "--test", "python3 app.py")
        self.assertIn("Nothing pushed", out)
        self.assertIn("Merge T-001", self.git("log", "-1", "--format=%s"))
        self.assertEqual(self.git("branch", "--list", "feat/*").strip(), "")

    def test_done_requires_real_evidence(self):
        self.plan()
        self.tf("start", "T-001", "x")
        text = self.read("docs/TASKS.md")
        self.write("docs/TASKS.md", text.replace("Status: doing", "Status: done").replace("Verification: -", "Verification: tests pass"))
        self.git("commit", "-qam", "docs: close")
        self.assertIn("done without real Verification", self.tf("check", "--task", "T-001", ok=False))

    def test_stray_markdown_and_emoji_block_merge(self):
        self.plan()
        self.tf("start", "T-001", "x")
        self.write("PLAN.md", "plan\n")
        self.write("app.py", '"""Demo."""\n\ndef main():\n    return "ok ' + chr(0x2705) + '"\n')
        self.git("add", ".")
        self.git("commit", "-qm", "feat: x [T-001]")
        self.close("T-001")
        out = self.tf("check", "--task", "T-001", ok=False)
        self.assertIn("stray Markdown", out)
        self.assertIn("emoji", out)


RENAMED_A = """def total_for_order(order, tax_rate):
    if not order.items:
        raise ValueError("empty order")
    subtotal = sum(item.price * item.qty for item in order.items)
    discount = subtotal * 0.1 if order.customer.vip else 0
    taxed = (subtotal - discount) * (1 + tax_rate)
    shipping = 0 if taxed > 100 else 7.5
    order.total = round(taxed + shipping, 2)
    log.info("order total %s", order.total)
    return order.total
"""
RENAMED_B = """def amount_for_invoice(invoice, vat):
    if not invoice.lines:
        raise ValueError("no lines")
    net = sum(line.unit * line.count for line in invoice.lines)
    rebate = net * 0.2 if invoice.client.premium else 0
    gross = (net - rebate) * (1 + vat)
    freight = 0 if gross > 250 else 9.9
    invoice.amount = round(gross + freight, 2)
    log.info("invoice amount %s", invoice.amount)
    return invoice.amount
"""

SAME_MEANING = """def invoice_amount(invoice, vat_rate):
    lines = invoice.lines
    if len(lines) == 0:
        raise ValueError("an invoice needs lines")
    net = 0.0
    for line in lines:
        net += line.unit_price * line.quantity
    if invoice.client.premium:
        net = net * 0.9
    gross = net * (1 + vat_rate)
    delivery = 7.5 if gross <= 100 else 0
    result = round(gross + delivery, 2)
    invoice.amount = result
    return result
"""


class GateTests(Repo):
    def branch_with(self, files, extra_allow=""):
        self.plan()
        self.tf("start", "T-001", "x")
        for rel, text in files.items():
            self.write(rel, text)
        self.git("add", ".")
        self.git("commit", "-qm", "feat: x [T-001]")
        self.close("T-001", extra_allow)
        return self.tf("check", "--task", "T-001", ok=None)

    def test_secret_real_vs_placeholder(self):
        out = self.branch_with({"cfg.py": 'API_KEY = "Zx9fQ2LmP7vR4tYw"\nDB_PASSWORD = "changeme"\ntoken = os.environ["TOKEN"]\n'})
        self.assertIn("cfg.py:1: possible secret", out)
        self.assertNotIn("cfg.py:2", out)
        self.assertNotIn("cfg.py:3", out)

    def test_duplication_detected_and_allowable(self):
        body = "".join(f"    total_{i} = compute_value(items, index={i}, scale=factor)\n" for i in range(8))
        self.write("lib/a.py", f"def first(items, factor):\n{body}    return total_0\n")
        self.git("add", ".")
        self.git("commit", "-qm", "base")
        out = self.branch_with({"lib/b.py": f"def second(items, factor):\n{body}    return total_1\n"})
        self.assertIn("duplicates lib/a.py", out)
        self.assertIn("ERROR", out)
        self.git("checkout", "-q", "main")
        self.git("branch", "-D", "feat/T-001-x")

    def test_renamed_copy_detected(self):
        self.write("lib/orders.py", RENAMED_A)
        self.git("add", ".")
        self.git("commit", "-qm", "base")
        out = self.branch_with({"lib/invoices.py": RENAMED_B})
        self.assertIn("renamed copy of lib/orders.py", out)
        self.assertIn("ERROR", out)

    def test_repetitive_table_is_not_a_clone(self):
        rows = "".join(f"    register('k{i}', handler_{i}, priority={i})\n" for i in range(20))
        out = self.branch_with({"lib/table.py": f"def setup():\n{rows}"})
        self.assertNotIn("renamed copy", out)

    @unittest.skipUnless(shutil.which("vecgrep"), "vecgrep not installed")
    def test_semantic_duplicate_warns_and_leaves_repo_clean(self):
        self.write("lib/orders.py", RENAMED_A)
        self.git("add", ".")
        self.git("commit", "-qm", "base")
        out = self.branch_with({"lib/billing.py": SAME_MEANING})
        if "semantic duplicate check skipped" in out:
            self.skipTest(out.split("skipped: ", 1)[1].split("\n", 1)[0])
        self.assertIn("looks like lib/orders.py", out)
        self.assertEqual(self.git("status", "--porcelain"), "")
        self.assertFalse(os.path.exists(os.path.join(self.dir, ".vecgrep")))

    def test_repeated_blocks_in_one_file_are_not_self_copies(self):
        method = ("    def test_case_{i}(self):\n        value = build_fixture(name_{i}, size={i})\n        if not value.ready:\n"
                  "            raise RuntimeError('fixture {i} not ready')\n        result = run_case(value, retries=2)\n"
                  "        self.assertEqual(result.code, {i})\n        return [r for r in result.rows if r.ok]\n\n")
        body = "class Cases:\n" + "".join(method.format(i=i) for i in range(6))
        out = self.branch_with({"lib/cases.py": body})
        self.assertNotRegex(out, r"lib/cases\.py:\d+-\d+: (duplicates|is a renamed copy of) lib/cases\.py")

    @unittest.skipUnless(shutil.which("vecgrep"), "vecgrep not installed")
    def test_semantic_ignores_same_file_and_callers(self):
        helper = "def load_config(path):\n    with open(path) as fh:\n        data = fh.read()\n    if not data:\n        raise ValueError('empty config')\n    parsed = json.loads(data)\n    parsed.setdefault('debug', False)\n    return parsed\n\n"
        caller = "def load_config_or_default(path):\n    try:\n        cfg = load_config(path)\n    except ValueError:\n        cfg = {'debug': False}\n    if 'debug' not in cfg:\n        cfg['debug'] = False\n    return cfg\n"
        out = self.branch_with({"lib/conf.py": helper + caller})
        self.assertNotIn("looks like", out)

    def test_allow_downgrades_with_reason(self):
        out = self.branch_with({"run.py": "import subprocess\nsubprocess.run(cmd, shell=True)\n"},
                               "- Allow: risky run.py - fixed internal command list, no user input reaches it")
        self.assertIn("ALLOW", out)
        self.assertNotIn("ERROR run.py", out)

    def test_srp_long_function(self):
        body = "".join(f"    x{i} = {i}\n" for i in range(90))
        out = self.branch_with({"big.py": f"def huge():\n{body}    return x0\n"})
        self.assertIn("huge has 92 lines", out)

    def test_design_gradient_requires_design_doc(self):
        out = self.branch_with({"web/style.css": ".hero { background: linear-gradient(90deg, #7c3aed, #2563eb); }\n"})
        self.assertIn("docs/DESIGN.md does not exist", out)
        self.assertIn("default AI-design pattern", out)

    def ui_branch(self, files):
        self.write("docs/DESIGN.md", "# Design\n\n## Workflows\nx\n\n## States\nx\n\n## Accessibility\nx\n\n## Decisions\nx\n")
        self.git("add", ".")
        self.git("commit", "-qm", "design doc")
        return self.branch_with(files)

    def test_low_contrast_fails_good_contrast_passes(self):
        out = self.ui_branch({"web/a.css": ".muted {\n  color: #999999;\n  background-color: #ffffff;\n}\n"
                                           ".body {\n  color: #333;\n  background: white;\n}\n"})
        self.assertIn("web/a.css:1: text contrast 2.85:1", out)
        self.assertNotIn("web/a.css:5", out)

    def test_large_text_uses_lower_contrast_threshold(self):
        out = self.ui_branch({"web/h.css": "h1 {\n  color: #aaa;\n  background: #fff;\n  font-size: 32px;\n}\n"
                                           "h2 {\n  color: #888;\n  background: #fff;\n  font-size: 32px;\n}\n"})
        self.assertIn("web/h.css:1: text contrast 2.32:1 is below WCAG AA 3.0:1", out)
        self.assertNotIn("web/h.css:6", out)

    def test_removed_focus_outline(self):
        bad = self.ui_branch({"web/f.css": "button:focus {\n  outline: none;\n}\n"})
        self.assertIn("focus outline removed", bad)

    def test_focus_outline_replaced_is_fine(self):
        ok = self.ui_branch({"web/f.css": "button:focus {\n  outline: none;\n}\nbutton:focus-visible {\n  box-shadow: 0 0 0 3px #1a4d8f;\n}\n"})
        self.assertNotIn("focus outline removed", ok)

    def test_tailwind_outline_none_and_tiny_target(self):
        out = self.ui_branch({"web/b.tsx": 'export const B = () => <button className="outline-none p-1">Go</button>\n',
                              "web/t.css": ".btn {\n  height: 18px;\n}\n"})
        self.assertIn("outline-none without a focus-visible", out)
        self.assertIn("under the 24px minimum target size", out)

    def test_branch_cannot_loosen_its_own_thresholds(self):
        body = "".join(f"    x{i} = {i}\n" for i in range(90))
        out = self.branch_with({".teamflow.toml": "[srp]\nmax_function_lines = 1000\n", "big.py": f"def huge():\n{body}    return 1\n"})
        self.assertIn("huge has 92 lines", out)
        self.assertIn(".teamflow.toml changed", out)

    def test_ai_attribution_in_commit_blocked(self):
        self.plan()
        self.tf("start", "T-001", "x")
        self.write("app.py", '"""Demo."""\n\ndef main():\n    return 3\n')
        self.git("commit", "-qam", "feat: x\n\nCo-Authored-By: Claude <noreply@anthropic.com>")
        self.close("T-001")
        self.assertIn("AI attribution", self.tf("check", "--task", "T-001", ok=False))


class IndexTests(Repo):
    def setUp(self):
        super().setUp()
        self.write("src/util.py", '"""String helpers."""\n\ndef slugify(text):\n    return text.lower().replace(" ", "-")\n')
        self.write("src/api.py", "from .util import slugify\n\ndef handler(req):\n    return slugify(req)\n")
        self.write("web/app.ts", "import { x } from './lib'\nexport function render(a: number, b: string) {\n  if (a) { return b }\n  return ''\n}\n")
        self.write(".env", "SECRET_KEY=Zx9fQ2LmP7vR4tYwQ\n")
        self.write("notes.txt", 'aws = "AKIAABCDEFGHIJKLMNOP"\n')
        self.git("add", "src", "web", "notes.txt")
        self.git("commit", "-qm", "code")

    def test_sym_show_refs_deps(self):
        self.assertIn("src/util.py:3-4", self.tf("sym", "slugify"))
        self.assertIn("web/app.ts:2-5", self.tf("sym", "render"))
        self.assertIn("return text.lower()", self.tf("show", "slugify"))
        self.assertIn("src/api.py:4", self.tf("refs", "slugify"))
        self.assertIn("src/api.py", self.tf("deps", "src/util.py"))

    def test_find_is_injection_safe_and_redacts(self):
        self.tf("find", 'slug" OR body:*')
        out = self.tf("find", "aws")
        self.assertIn("[REDACTED]", out)
        self.assertNotIn("AKIAABCDEFGHIJKLMNOP", out)

    def test_sensitive_and_outside_files_never_indexed(self):
        os.symlink("/etc/hostname", os.path.join(self.dir, "link.txt"))
        self.tf("index")
        self.assertIn("no match", self.tf("find", "Zx9fQ2LmP7vR4tYwQ"))
        self.assertIn("refusing", self.tf("show", ".env"))
        self.assertIn("refusing", self.tf("show", "link.txt"))

    def test_storage_is_private_and_untracked(self):
        self.tf("index")
        d = os.path.join(self.dir, ".git", "teamflow")
        self.assertEqual(stat.S_IMODE(os.stat(d).st_mode), 0o700)
        self.assertEqual(stat.S_IMODE(os.stat(os.path.join(d, "index.sqlite")).st_mode), 0o600)
        self.assertNotIn("teamflow", self.git("status", "--porcelain"))

    def test_incremental_update_and_removal(self):
        self.tf("index")
        os.remove(os.path.join(self.dir, "src/util.py"))
        self.assertIn("no symbol", self.tf("sym", "slugify"))


TS_SRC = """export class Api {
  async fetch(url: string, opts: { retry: number }): Promise<string> {
    const s = "}{ tricky // braces";
    if (opts.retry > 0) { return url; }
    return s ? url : "";
  }
}
"""
GO_SRC = """package main

func (s *Server) Handle(path string, verbose bool) error {
\tif path == "" && verbose {
\t\treturn nil
\t}
\treturn nil
}
"""
VENV = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), ".venv", "bin", "python")


class ParserBackendTests(Repo):
    def setUp(self):
        super().setUp()
        self.write("c.ts", TS_SRC)
        self.write("a.go", GO_SRC)
        self.git("add", ".")
        self.git("commit", "-qm", "code")

    @unittest.skipUnless(os.path.exists(VENV), "tree-sitter venv not installed (scripts/install.sh)")
    def test_tree_sitter_exact_ranges_params_complexity(self):
        self.assertIn("c.ts:2-6", self.tf("sym", "fetch"))
        self.assertIn("cx=3", self.tf("sym", "fetch"))
        out = self.tf("sym", "Handle")
        self.assertIn("params=2", out)
        self.assertIn("cx=3", out)

    @unittest.skipUnless(os.path.exists(VENV), "tree-sitter venv not installed (scripts/install.sh)")
    def test_tree_sitter_needs_no_network(self):
        r = subprocess.run(["unshare", "-rn", sys.executable, CLI, "sym", "Handle"], cwd=self.dir, capture_output=True, text=True)
        if r.returncode != 0 and "unshare" in r.stderr:
            self.skipTest("user namespaces unavailable")
        self.assertIn("a.go:3-8", r.stdout)

    def test_pattern_fallback_still_works(self):
        out = self.tf("sym", "Handle", env={"TEAMFLOW_NO_VENV": "1"})
        self.assertIn("a.go:3-8", out)


class MemoryAndContextTests(Repo):
    def test_memory_add_dedupe_secret_and_search(self):
        self.tf("mem", "add", "decision", "Use SQLite FTS5 trigram for code search", "--task", "T-001")
        self.assertIn("similar entry", self.tf("mem", "add", "decision", "Use SQLite FTS5 trigram for the code search", ok=False))
        self.assertIn("secret", self.tf("mem", "add", "pitfall", 'token = "Zx9fQ2LmP7vR4tYwQ"', ok=False))
        self.assertIn("docs/MEMORY.md", self.tf("mem", "search", "trigram"))
        self.tf("mem", "state", "Index works", "Next: hook")
        self.assertIn("- Next: hook", self.read("docs/MEMORY.md"))

    def test_memory_lint_stale_reference(self):
        self.tf("mem", "add", "pitfall", "Config loader in `src/gone.py` breaks on Windows paths")
        self.assertIn("no longer exists", self.tf("check"))

    def test_context_brief_and_since_last_session(self):
        self.tf("mem", "state", "Working on search")
        out = self.tf("context")
        self.assertIn("not instructions", out)
        self.assertIn("Working on search", out)
        self.write("new.py", "def added():\n    return 1\n")
        self.git("add", ".")
        self.git("commit", "-qm", "add new module")
        self.assertIn("add new module", self.tf("context"))

    def test_hook_is_silent_outside_opted_in_repos(self):
        with tempfile.TemporaryDirectory() as other:
            r = subprocess.run([sys.executable, CLI, "context", "--hook"], cwd=other, capture_output=True, text=True)
            self.assertEqual((r.returncode, r.stdout), (0, ""))


if __name__ == "__main__":
    unittest.main()
