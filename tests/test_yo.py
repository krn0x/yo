"""End-to-end: install into a temp git project and drive the hooks like Claude Code does."""
import datetime, json, os, re, shutil, subprocess, sys, tempfile, unittest
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
BIN = REPO / "bin" / "yo"


class Flow(unittest.TestCase):
    IS_YO_REPO = True
    def setUp(self):
        self.d = Path(tempfile.mkdtemp())
        sh = lambda *a: subprocess.run(a, cwd=self.d, check=True, capture_output=True)
        sh("git", "init", "-q", "-b", "main")
        sh("git", "config", "user.email", "t@t"); sh("git", "config", "user.name", "t")
        subprocess.run([sys.executable, str(BIN), "init", str(self.d)], check=True, capture_output=True)
        sh("git", "add", "-A"); sh("git", "commit", "-qm", "init")
        self.cl = self.d / "scripts" / "yo"
        if self.IS_YO_REPO:   # building, trying and shipping are only for the Yo repo (bin/yo + template/)
            (self.d / "bin").mkdir(); (self.d / "bin" / "yo").write_text("")
            (self.d / "template").mkdir(); (self.d / "template" / ".keep").write_text("")
            sh("git", "add", "-A"); sh("git", "commit", "-qm", "yo repo")

    def hook(self, ev, **data):
        data.setdefault("cwd", str(self.d)); data.setdefault("session_id", "s1")
        r = subprocess.run([sys.executable, str(self.cl), "hook", ev], input=json.dumps(data),
                           capture_output=True, text=True, cwd=self.d)
        self.assertEqual(r.returncode, 0, r.stderr)
        o = json.loads(r.stdout) if r.stdout.strip() else None
        return self.unbanner(o)

    @staticmethod
    def unbanner(o):
        """Tests read the message itself: take the text right of the banner's `\u2502`, rejoined on one line."""
        def plain(t):
            return " ".join(l.split("\u2502", 1)[1].strip() for l in t.splitlines() if "\u2502" in l).strip()
        if o and "reason" in o:
            o["raw"], o["reason"] = o["reason"], plain(o["reason"])
        h = (o or {}).get("hookSpecificOutput") or {}
        if "permissionDecisionReason" in h:
            h["raw"], h["permissionDecisionReason"] = h["permissionDecisionReason"], plain(h["permissionDecisionReason"])
        return o

    def prompt(self, text): return self.hook("prompt", prompt=text)
    def run_cl(self, *a):
        r = subprocess.run([sys.executable, str(self.cl), *a], cwd=self.d, capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stderr + r.stdout)
        return r.stdout
    def newp(self, title, notes=""):
        """What Claude does under /yo-propose: the hook opens the command, then `new P` is allowed."""
        if self.state()["current"]:
            self.hook("stop")
        o = self.prompt(("/yo-propose " + notes).strip()); self.assertIn("additionalContext", json.dumps(o))
        return self.run_cl("new", "C", "--from", self.state()["thread"], "--title", title)
    def nm(self, text):
        """The name a thread, experiment or parked item gets: the first words of its title, no date."""
        return "-".join(re.findall(r"[a-z0-9]+", text.lower().replace("'", ""))[:5])
    def state(self): return json.loads((self.d / "work/state.json").read_text())
    def blocked(self, out): return out and out.get("decision") == "block"
    def deny(self, path):
        o = self.hook("pretool", tool_name="Write", tool_input={"file_path": str(self.d / path)})
        return bool(o and o["hookSpecificOutput"]["permissionDecision"] == "deny")

    def test_write_denials_are_plain_and_say_what_is_allowed(self):
        def why(path):
            o = self.hook("pretool", tool_name="Write", tool_input={"file_path": str(self.d / path)})
            return o["hookSpecificOutput"]["permissionDecisionReason"]
        r = why("SPEC.md")                                         # no command active
        self.assertTrue(r.startswith("\u2717 I held back a write to SPEC.md")); self.assertIn("/yo", r)
        self.prompt("/yo x"); t = self.state()["thread"]
        r = why("SPEC.md")
        self.assertIn("only work/talk-to-me/%s/ may change" % t, r); self.assertIn("/yo-approved", r)
        self.assertIn("hook manages", why("work/state.json")); self.assertNotIn("Pending:", r)

    def test_every_hook_message_carries_the_banner(self):
        MARK = ["\u2577 \u2577\u256d\u2500\u256e", "\u2570\u2500\u2524\u2570\u2500\u256f", "\u2570\u2500\u256f   "]
        raw = self.prompt("hello")["raw"].splitlines()
        self.assertTrue(raw[0].startswith(MARK[0] + " \u2502 \u2717"), raw)
        for i in range(3): self.assertTrue(raw[i].startswith(MARK[i] + " \u2502"), raw)
        self.assertTrue(all(l.startswith("       \u2502") or "\u2502" in l for l in raw))
        d = self.hook("pretool", tool_name="Write", tool_input={"file_path": str(self.d / "SPEC.md")})
        self.assertTrue(d["hookSpecificOutput"]["raw"].startswith(MARK[0]))

    def test_self_update_pulls_the_checkout_and_says_what_to_do_next(self):
        home = Path(tempfile.mkdtemp()) / "yohome"
        (home / "bin").mkdir(parents=True); (home / "template").mkdir()
        shutil.copy(self.cl, home / "bin/yo")
        def sh(*a, cwd=home): return subprocess.run(a, cwd=cwd, capture_output=True, text=True)
        sh("git", "init", "-q"); sh("git", "-c", "user.email=a@b", "-c", "user.name=t", "commit", "-q", "--allow-empty", "-m", "x")
        r = sh(sys.executable, str(home / "bin/yo"), "self-update", cwd=self.d)
        self.assertNotEqual(r.returncode, 0); self.assertIn("no git remote", r.stderr)      # nothing to pull from
        up = home.parent / "upstream"; sh("git", "clone", "-q", "--bare", str(home), str(up), cwd=home.parent)
        sh("git", "remote", "add", "origin", str(up)); sh("git", "fetch", "-q", "origin"); sh("git", "branch", "-q", "-u", "origin/" + sh("git", "branch", "--show-current").stdout.strip())
        r = sh(sys.executable, str(home / "bin/yo"), "self-update", cwd=self.d)
        self.assertEqual(r.returncode, 0, r.stderr); self.assertIn("yo init --update", r.stdout)
        shutil.rmtree(self.d / "template")
        r = sh(sys.executable, str(self.cl), "self-update", cwd=self.d)                     # a project's copy has no template/
        self.assertNotEqual(r.returncode, 0); self.assertIn("not a Yo checkout", r.stderr)

    def test_now_txt_mirrors_the_open_thread_after_each_turn(self):
        now = self.d / "work" / "NOW.txt"
        self.hook("stop")
        self.assertIn("No thread is open", now.read_text())
        self.prompt("/yo what is the plan")
        t = self.state()["thread"]
        f = self.d / "work" / "talk-to-me" / t / f"{t}.md"
        f.write_text(f.read_text() + "\n## Claude\nthe full answer\n")
        self.hook("stop")
        self.assertEqual(now.read_text(), f.read_text())
        self.assertIn("work/NOW.txt", (self.d / ".gitignore").read_text())
        self.assertTrue(self.deny("work/NOW.txt"))

    def test_watch_prints_now_txt(self):
        (self.d / "work" / "NOW.txt").write_text("hello from the thread\n")
        p = subprocess.Popen([sys.executable, str(self.cl), "watch"], cwd=self.d, stdout=subprocess.PIPE, text=True)
        try:
            import select
            self.assertTrue(select.select([p.stdout], [], [], 5)[0])
            self.assertIn("hello from the thread", p.stdout.readline())
        finally:
            p.terminate(); p.wait(); p.stdout.close()

    def test_full_loop(self):
        # free text and unknown commands are rejected; builtins pass
        self.assertTrue(self.blocked(self.prompt("hello")))
        self.assertTrue(self.blocked(self.prompt("/whatever")))
        self.assertIsNone(self.prompt("/clear"))
        # illegal moves
        self.assertTrue(self.blocked(self.prompt("/yo-approved")))
        self.assertTrue(self.blocked(self.prompt("/yo-build")))
        self.assertTrue(self.blocked(self.prompt("/yo-ship")))
        o = self.prompt("/ship"); self.assertTrue(self.blocked(o)); self.assertIn("Type /yo-ship", o["reason"])
        o = self.prompt("/yo-propose"); self.assertTrue(self.blocked(o)); self.assertIn("no thread is open", o["reason"])
        o = self.prompt("/yo-rejected"); self.assertTrue(self.blocked(o)); self.assertIn("no live proposal", o["reason"])
        # park: hook alone, named by date and title
        k = self.nm("dark mode")
        o = self.prompt("/yo-park-it spec: dark mode"); self.assertTrue(self.blocked(o)); self.assertIn(k, o["reason"])
        self.assertIn("dark mode", (self.d / f"work/park/{k}.md").read_text())
        self.assertTrue(self.blocked(self.prompt("/yo-park-it nonsense")))
        # talk-to-me by the parked item's title promotes it; a clashing name gets -2; write allowlist
        o = self.prompt("/yo dark mode"); T = self.state()["thread"]
        self.assertEqual(T, k + "-2"); self.assertIn(T, o["hookSpecificOutput"]["additionalContext"])
        self.assertIn("promoted", (self.d / f"work/park/{k}.md").read_text())
        self.assertFalse(self.deny(f"work/talk-to-me/{T}/code/x.md"))
        self.assertTrue(self.deny("SPEC.md")); self.assertTrue(self.deny("src/a.py"))
        self.assertTrue(self.deny("work/state.json")); self.assertTrue(self.deny(".claude/settings.json"))
        # Claude proposes: the proposal is the first change, C-001
        self.newp("Add dark mode")
        code = self.d / f"work/talk-to-me/{T}/code"; code.mkdir(parents=True, exist_ok=True)
        (code / "SPEC.md").write_text((self.d / "SPEC.md").read_text() + "\n## Theme\n\nDark mode is supported.\n")
        self.run_cl("diff", "C-001", str(code / "SPEC.md"))
        self.hook("stop"); self.assertIsNone(self.state()["current"])
        self.assertEqual(self.state()["proposal"], "C-001")
        # a second proposal withdraws the first
        self.prompt("/yo rethink")
        self.newp("Dark mode v2")
        self.run_cl("diff", "C-002", str(code / "SPEC.md")); self.hook("stop")
        self.assertIn("withdrawn", (self.d / "work/changes/C-001.md").read_text())
        # approve takes no number: the hook applies the one live proposal's exact diff and commits
        self.assertTrue(self.blocked(self.prompt("/yo-approved C-001")))
        o = self.prompt("/yo-approved"); self.assertTrue(self.blocked(o)); self.assertIn("Approved C-002", o["reason"])
        self.assertIn("Dark mode is supported", (self.d / "SPEC.md").read_text())
        self.assertEqual(self.state()["to_build"], ["C-002"]); self.assertIsNone(self.state()["thread"])
        self.assertIn("(C-002)", subprocess.run(["git", "log", "-1", "--format=%s"], cwd=self.d, capture_output=True, text=True).stdout)
        # build takes no number and builds the same change on its own branch; only /park while running
        self.assertTrue(self.blocked(self.prompt("/yo-build C-002")))
        o = self.prompt("/yo-build"); self.assertIn("build/C-002", o["hookSpecificOutput"]["additionalContext"])
        self.assertTrue(self.blocked(self.prompt("/yo hi")))
        self.assertIn("Parked ", self.prompt("/yo-park-it defect: x")["reason"])
        self.assertFalse(self.deny("src/theme.py")); self.assertTrue(self.deny("SPEC.md"))
        self.assertTrue(self.deny("work/changes/C-001.md")); self.assertFalse(self.deny("work/changes/C-002.md"))
        self.run_cl("branch", "C-002")
        (self.d / "src").mkdir(); (self.d / "src/theme.py").write_text("DARK=1\n")
        subprocess.run(["git", "add", "-A"], cwd=self.d); subprocess.run(["git", "commit", "-qm", "build"], cwd=self.d)
        self.hook("stop"); self.assertTrue(self.state()["current"]["awaiting"])
        self.assertTrue(self.blocked(self.prompt("/yo-ship")))
        self.assertFalse(self.blocked(self.prompt("/yo-build reply: yes use dark")))
        self.run_cl("build-done", "C-002", "fail"); self.assertEqual(self.state()["to_build"], ["C-002"])   # stays queued
        self.prompt("/yo-build"); self.run_cl("branch", "C-002")   # retried under the same number, same branch
        self.run_cl("build-done", "C-002", "pass")
        self.assertEqual(self.state()["candidate"], "C-002"); self.assertEqual(self.state()["to_build"], [])
        # ship: no number to type; the change number is the version
        self.assertTrue(self.blocked(self.prompt("/yo-ship C-002")))
        o = self.prompt("/yo-ship"); self.assertIn("Release C-002", o["hookSpecificOutput"]["additionalContext"])
        self.assertFalse(self.deny("work/changes/C-002.md"))
        self.run_cl("ship-done", "C-002")
        self.assertEqual(self.state()["live"], "C-002"); self.assertIsNone(self.state()["candidate"])
        self.assertEqual(self.run_cl("get", "live").strip(), "C-002")
        # /yo-tell-me is retired: the hook says where to ask instead, and opens nothing
        o = self.prompt("/yo-tell-me what is live?"); self.assertTrue(o["reason"].startswith("\u2717 ")); self.assertIn("Type /yo", o["reason"])
        self.assertIsNone(self.state()["current"]); self.assertNotIn("yo-tell-me", self.run_cl("status"))
        # try + abort
        self.prompt("/yo-try a new idea"); self.hook("stop")
        self.assertTrue(self.blocked(self.prompt("/yo x")))
        self.assertTrue(self.blocked(self.prompt("/yo-try abort")) is True)
        self.assertIsNone(self.state()["current"])
        # wiki integrity and index: one number for the change, names for everything else
        self.assertEqual(self.run_cl("check").strip(), "ok")
        idx = (self.d / "work/INDEX.txt").read_text()
        for i in ("[[C-001]]", "[[C-002]]", f"[[{T}]]", f"[[{k}]]"):
            self.assertIn(i, idx)
        for old in ("[[P-", "[[B-", "[[V-"):
            self.assertNotIn(old, idx)
        self.assertGreater(len((self.d / "work/log.tsv").read_text().splitlines()), 10)

    def test_hook_replies_start_with_a_mark(self):
        for text in ("hello", "/whatever", "/yo-approved", "/yo-build", "/yo-ship", "/yo-park-it junk", "/yo-talk-to-me close"):
            r = self.prompt(text)["reason"]
            self.assertTrue(r.startswith("\u2717 "), (text, r))
            self.assertNotIn("Pending:", r)
        self.assertTrue(self.prompt("/yo-park-it spec: x")["reason"].startswith("\u2713 "))
        self.prompt("/yo a topic"); self.hook("stop")
        o = self.prompt("/yo-talk-to-me close"); self.assertTrue(o["reason"].startswith("\u2717 ")); self.assertIn("is retired. Type /yo", o["reason"])

    def test_approve_reply_is_marked_done(self):
        self.prompt("/yo change")
        self.newp("t")
        new = self.d / "n.md"; new.write_text((self.d / "SPEC.md").read_text() + "\nmore\n")
        self.run_cl("diff", "C-001", str(new)); self.hook("stop")
        self.assertTrue(self.prompt("/yo-approved")["reason"].startswith("\u2713 Approved C-001"))
        self.assertTrue(self.prompt("/yo-approved")["reason"].startswith("\u2717 Nothing to approve"))
        self.prompt("/yo-build"); self.hook("stop")
        self.assertTrue(self.prompt("/yo-build abort")["reason"].startswith("\u2713 Aborted C-001"))
        self.assertEqual(self.state()["to_build"], ["C-001"])   # still queued, can be retried

    def test_inactive_project_is_noop(self):
        other = Path(tempfile.mkdtemp())
        r = subprocess.run([sys.executable, str(self.cl), "hook", "prompt"], input=json.dumps({"cwd": str(other), "prompt": "hi"}),
                           capture_output=True, text=True)
        self.assertEqual((r.returncode, r.stdout), (0, ""))

    def test_broken_link_detected(self):
        (self.d / "work/park/K-009.md").write_text("---\nid: K-009\ntype: parked\nstatus: open\ndate: 2026-01-01\n---\nsee [[P-099]]\n")
        r = subprocess.run([sys.executable, str(self.cl), "check"], cwd=self.d, capture_output=True, text=True)
        self.assertEqual(r.returncode, 1); self.assertIn("P-099", r.stdout)

    def test_links_in_code_spans_ignored(self):
        (self.d / "SPEC.md").write_text("example `[[T-777]]` and\n```\n[[P-888]]\n```\n")
        self.assertEqual(self.run_cl("check").strip(), "ok")

    def test_approve_diff_with_code_fence_in_context(self):
        (self.d / "SPEC.md").write_text("# Spec\n\n```\nflow\n```\n\nend\n")
        self.prompt("/yo change it")
        self.newp("edit near fence")
        new = self.d / "new.md"
        new.write_text("# Spec\n\n```\nflow\n```\n\nend\n\nmore\n")
        self.run_cl("diff", "C-001", str(new))
        self.run_cl("diff", "C-001", str(new))  # rewriting an existing block must also work
        body = (self.d / "work/changes/C-001.md").read_text()
        self.assertIn("\n ```\n", body)  # fence kept as diff context
        self.assertEqual(body.count("```diff"), 1)  # rewrite replaced the block, no duplicate
        self.hook("stop")
        o = self.prompt("/yo-approved"); self.assertIn("Approved C-001", o["reason"])
        spec = (self.d / "SPEC.md").read_text()
        self.assertIn("\nmore\n", spec); self.assertIn("[[C-001]]", spec)  # change applied, approval linked

    def test_update_removes_stale_ship_command(self):
        stale = self.d / ".claude/commands/ship.md"
        stale.write_text("---\ndescription: Release the tested candidate under a named version, or roll back\n---\n/ship $ARGUMENTS\n")
        mine = self.d / ".claude/commands/other.md"; mine.write_text("mine")
        subprocess.run([sys.executable, str(BIN), "init", str(self.d), "--update"], check=True, capture_output=True)
        self.assertFalse(stale.exists()); self.assertTrue((self.d / ".claude/commands/yo-ship.md").exists()); self.assertTrue(mine.exists())
        user = self.d / ".claude/commands/ship.md"; user.write_text("my own /ship")
        subprocess.run([sys.executable, str(BIN), "init", str(self.d), "--update"], check=True, capture_output=True)
        self.assertTrue(user.exists())  # not Yo's file: left alone

    def test_diff_adds_approval_line_to_spec(self):
        def propose(n, title, extra):
            self.prompt(f"/yo {title}")
            self.newp(title)
            new = self.d / f"n{n}.md"; new.write_text((self.d / "SPEC.md").read_text() + extra)
            self.run_cl("diff", f"C-00{n}", str(new)); self.run_cl("diff", f"C-00{n}", str(new))  # idempotent
            self.hook("stop")
            body = (self.d / f"work/changes/C-00{n}.md").read_text()
            self.assertEqual(body.count(f"+- [[C-00{n}]] {title}"), 1)
            self.assertTrue(self.prompt("/yo-approved")["reason"].startswith("\u2713"))
        propose(1, "first", "\nline one\n")
        propose(2, "second", "\nline two\n")
        spec = (self.d / "SPEC.md").read_text()
        self.assertEqual(spec.count("[[C-001]]"), 1); self.assertEqual(spec.count("[[C-002]]"), 1)
        self.assertLess(spec.index("[[C-001]]"), spec.index("[[C-002]]"))
        self.assertEqual(self.run_cl("check").strip(), "ok")
        self.assertIn("[[SPEC]]", (self.d / "work/INDEX.txt").read_text())

    def test_diff_creates_approvals_section_and_rejects_empty_change(self):
        (self.d / "SPEC.md").write_text("# Spec\n\ntext\n")
        self.prompt("/yo x"); self.newp("t")
        same = self.d / "same.md"; same.write_text("# Spec\n\ntext\n")
        r = subprocess.run([sys.executable, str(self.cl), "diff", "C-001", str(same)], cwd=self.d, capture_output=True, text=True)
        self.assertNotEqual(r.returncode, 0)  # a proposal with no real change is not made valid by its approval line
        same.write_text("# Spec\n\ntext\nmore\n"); self.run_cl("diff", "C-001", str(same)); self.hook("stop")
        self.prompt("/yo-approved")
        spec = (self.d / "SPEC.md").read_text()
        self.assertIn("## Approvals", spec); self.assertIn("- [[C-001]] t", spec)

    def test_escape_hatch_off_and_on(self):
        log = lambda: (self.d / "work/log.tsv").read_text().splitlines()
        # exit is refused while a command is running
        self.prompt("/yo-try an idea")
        o = self.prompt("/yo-exit"); self.assertTrue(o["reason"].startswith("\u2717 ")); self.assertIsNone(self.state()["off"])
        self.hook("stop"); self.assertTrue(self.prompt("/yo-exit")["reason"].startswith("\u2717 "))
        self.prompt("/yo-try abort")
        # exit
        o = self.prompt("/yo-exit"); self.assertTrue(o["reason"].startswith("\u2713 Yo is OFF"))
        self.assertIn("OFF", o["reason"].splitlines()[-1]); self.assertIsNotNone(self.state()["off"])
        n = len(log())
        # while off: everything passes, nothing is blocked, nothing is logged
        for text in ("hello", "/yo-build", "/yo-approved", "/whatever", "/yo-park-it spec: x"):
            self.assertIsNone(self.prompt(text), text)
        self.assertFalse(self.deny("SPEC.md")); self.assertFalse(self.deny("src/a.py"))
        self.hook("stop"); self.assertEqual(len(log()), n)
        self.assertEqual(self.run_cl("status").strip().split()[:3], ["Yo", "is", "OFF"])
        sl = subprocess.run([sys.executable, str(self.cl), "statusline"], input=json.dumps({"cwd": str(self.d)}),
                            capture_output=True, text=True).stdout
        self.assertIn("OFF", sl)
        self.assertTrue(self.prompt("/yo-exit")["reason"].startswith("\u2717 Yo is already off"))
        # off survives a new process (it is in state.json), the spec changes while off
        (self.d / "SPEC.md").write_text((self.d / "SPEC.md").read_text() + "\nsneaky\n")
        o = self.prompt("/yo-enter"); self.assertTrue(o["reason"].startswith("\u2713 Yo is ON"))
        self.assertIn("SPEC.md changed", o["reason"]); self.assertIsNone(self.state()["off"])
        self.assertEqual(len(log()), n + 1)
        self.assertTrue(self.blocked(self.prompt("hello")))  # enforcement is back
        self.assertTrue(self.prompt("/yo-enter")["reason"].startswith("\u2717 Yo is already on"))
        self.assertTrue(self.deny("SPEC.md"))
        # a round trip with no spec change gives no warning
        self.prompt("/yo-exit"); o = self.prompt("/yo-enter")
        self.assertNotIn("changed", o["reason"])
        self.assertTrue(any("yo-exit" in l for l in log()) and any("yo-enter" in l for l in log()))

    def test_old_state_without_off_still_loads(self):
        s = self.state(); s.pop("off", None); (self.d / "work/state.json").write_text(json.dumps(s))
        self.assertIn("Pending:", self.run_cl("status"))

    # ---- B-006: file names, header quoting, migration

    def test_headers_quote_links_and_colons(self):
        self.prompt("/yo topic: with a colon")
        self.newp("Combined: a, b")
        raw = (self.d / "work/changes/C-001.md").read_text()
        T = self.nm("topic: with a colon")
        self.assertIn(f'from: "[[{T}]]"', raw); self.assertIn('title: "Combined: a, b"', raw)
        self.assertIn('title: "topic: with a colon"', (self.d / f"work/talk-to-me/{T}/{T}.md").read_text())
        self.assertEqual(self.run_cl("check").strip(), "ok")  # quoted links still resolve
        self.assertIn(f"[[{T}]]", self.run_cl("links", "C-001"))

    def test_migrate_old_layout_and_idempotent(self):
        w = self.d / "work"
        (w / "tell-me/Q-001").mkdir(parents=True); (w / "try/X-001").mkdir(); (w / "talk-to-me/T-001/code").mkdir(parents=True)
        (w / "tell-me/Q-001/Q-001.md").write_text("---\nid: Q-001\ntype: question\nstatus: closed\ndate: 2026-01-01\n---\n# Q\n")
        (w / "tell-me/Q-001/answer.md").write_text("---\nid: Q-001\ntype: answer\nanswers: [[Q-001]]\n---\n# Answer\n\nyes\n")
        (w / "try/X-001/X-001.md").write_text("---\nid: X-001\ntype: experiment\nstatus: concluded\ndate: 2026-01-01\nfrom: [[K-009]]\n---\n# X\n")
        (w / "try/X-001/result.md").write_text("learned\n"); (w / "talk-to-me/T-001/code/SPEC.md").write_text("draft\n")
        (w / "park/K-009.md").write_text("---\nid: K-009\ntype: parked\nstatus: open\ndate: 2026-01-01\n---\nx\n")
        out = self.run_cl("migrate")
        self.assertIn("answer.md -> A-001.md", out); self.assertIn("X-001-result.md", out); self.assertIn("T-001-SPEC.txt", out)
        self.assertIn("-> work/qna/QNA-001.md", out)
        qna = (w / "qna/QNA-001.md").read_text()                  # question and answer are one file now
        self.assertIn("## Answer", qna); self.assertIn("yes", qna); self.assertIn("id: QNA-001", qna)
        self.assertFalse((w / "tell-me").exists())
        self.assertIn('from: "[[K-009]]"', (w / "try/X-001/X-001.md").read_text())
        self.assertTrue((w / "try/X-001/X-001-result.md").exists() and (w / "talk-to-me/T-001/code/T-001-SPEC.txt").exists())
        self.assertEqual(self.run_cl("migrate").strip(), "nothing to migrate")
        self.assertEqual(self.run_cl("check").strip(), "ok")

    def test_old_numbered_project_keeps_history_and_continues_after_the_highest_version(self):
        w = self.d / "work"
        (w / "ship").mkdir(exist_ok=True); (w / "proposals").mkdir(exist_ok=True); (w / "talk-to-me/T-003").mkdir()
        (w / "ship/V-007.md").write_text("---\nid: V-007\ntype: version\nstatus: live\ndate: 2026-01-01\nships: [[B-009]]\n---\n# V\n")
        (w / "build").mkdir(exist_ok=True)
        (w / "build/B-009.md").write_text("---\nid: B-009\ntype: build\nstatus: built\ndate: 2026-01-01\nbuilds: [[P-007]]\n---\n# B\n")
        (w / "proposals/P-007.md").write_text("---\nid: P-007\ntype: proposal\nstatus: approved\ndate: 2026-01-01\nfrom: [[T-003]]\n---\n# P\n")
        (w / "talk-to-me/T-003/T-003.md").write_text("---\nid: T-003\ntype: thread\nstatus: closed\ndate: 2026-01-01\n---\n# T\n")
        s = self.state(); s["counters"] = {"T": 3, "P": 7, "Q": 0, "X": 0, "B": 9, "V": 7, "K": 0}; s["live"] = "V-007"
        (w / "state.json").write_text(json.dumps(s))
        self.assertEqual(self.run_cl("check").strip(), "ok")          # old records still resolve
        self.run_cl("index"); self.assertIn("[[V-007]]", (w / "INDEX.txt").read_text())
        self.prompt("/yo next idea"); self.newp("first numbered change")
        self.assertEqual(self.state()["proposal"], "C-008")           # continues after V-007, never repeats a tag
        self.hook("stop"); new = self.d / "n.md"; new.write_text((self.d / "SPEC.md").read_text() + "\nmore\n")
        self.run_cl("diff", "C-008", str(new)); self.prompt("/yo-approved")
        self.prompt("/yo-build"); self.run_cl("build-done", "C-008", "pass"); self.run_cl("ship-done", "C-008")
        self.assertIn("status: retired", (w / "ship/V-007.md").read_text())   # the old live version is retired
        self.assertEqual(self.state()["live"], "C-008"); self.assertEqual(self.run_cl("get", "rollback-target").strip(), "V-007")

    def test_index_is_plain_text_and_the_old_markdown_index_is_removed(self):
        old = self.d / "work/INDEX.md"; old.write_text("old index\n")
        self.run_cl("index")
        self.assertFalse(old.exists()); self.assertTrue((self.d / "work/INDEX.txt").exists())
        self.assertEqual([p for p in (self.d / "work").rglob("INDEX.md")], [])
        self.assertTrue(self.deny("work/INDEX.txt"))              # hook-managed, like state.json
        self.prompt("/yo x"); self.hook("stop")
        self.assertIsNone(self.state()["audit"])                  # writing the index is never a violation

    def test_old_questions_and_answers_merge_into_qna_files_and_links_follow(self):
        w = self.d / "work"; q = w / "tell-me/Q-002"; (q / "evidence").mkdir(parents=True)
        (q / "Q-002.md").write_text("---\nid: Q-002\ntype: question\nstatus: closed\ndate: 2026-01-02\ntitle: why slow\n---\n# Q-002 why slow\n\n## Question\n> why slow\n")
        (q / "A-002.md").write_text("---\nid: A-002\ntype: answer\ndate: 2026-01-02\nanswers: \"[[Q-002]]\"\n---\n# A-002\n\nAnswer to [[Q-002]].\n\nBecause of the cache.\n")
        (q / "evidence/log.txt").write_text("evidence\n")
        (w / "park/K-009.md").write_text("---\nid: K-009\ntype: parked\nstatus: open\ndate: 2026-01-01\n---\nsee [[Q-002]] and [[A-002]]\n")
        self.run_cl("migrate")
        n = (w / "qna/QNA-002.md").read_text()
        self.assertIn("title: why slow", n); self.assertIn("Because of the cache.", n); self.assertIn("## Answer", n)
        self.assertIn("# QNA-002 why slow", n); self.assertNotIn("[[A-002]]", n); self.assertNotIn("[[Q-002]]", n)
        self.assertTrue((w / "qna/QNA-002-evidence/log.txt").exists())
        self.assertFalse((w / "tell-me").exists())
        self.assertIn("[[QNA-002]] and [[QNA-002]]", (w / "park/K-009.md").read_text())   # every old link follows
        self.assertEqual(self.run_cl("check").strip(), "ok")
        self.assertEqual(self.run_cl("migrate").strip(), "nothing to migrate")              # idempotent
        self.assertIn("[[QNA-002]]", (self.run_cl("index"), (w / "INDEX.txt").read_text())[1])

    def test_threads_close_by_themselves_when_a_build_try_or_ship_starts(self):
        def thread_status(text):
            n = self.nm(text); return (self.d / f"work/talk-to-me/{n}/{n}.md").read_text()
        for cmd, text in (("/yo-try an idea", "first"), ("/yo-build fix: a defect", "second")):
            self.prompt(f"/yo {text}"); self.hook("stop")
            self.assertEqual(self.state()["thread"], self.nm(text))
            self.assertTrue(self.blocked(self.prompt("/yo-build nonsense 3")))          # a refused command closes nothing
            self.assertEqual(self.state()["thread"], self.nm(text))
            self.prompt(cmd)
            self.assertIsNone(self.state()["thread"])
            t = thread_status(text); self.assertIn("status: closed", t); self.assertIn("outcome: no change, moved on", t)
            self.hook("stop"); self.prompt(cmd.split()[0] + " abort")
        self.prompt("/yo third"); self.hook("stop")                            # the next /yo opens a new thread
        self.assertEqual(self.state()["thread"], self.nm("third"))
        o = self.prompt("/yo close"); self.assertEqual(self.state()["thread"], self.nm("third"))   # "close" is just a message now
        self.assertIn("close", (self.d / f"work/talk-to-me/{self.nm('third')}/{self.nm('third')}.md").read_text())
        self.assertEqual(self.run_cl("check").strip(), "ok")

    def test_statusline_shows_only_what_is_waiting(self):
        line = lambda: subprocess.run([sys.executable, str(self.cl), "statusline"], input=json.dumps({"cwd": str(self.d)}),
                                      capture_output=True, text=True).stdout.strip()
        self.assertEqual(line(), "yo \u2502 idle \u2502 nothing waiting \u2502 live -")
        today = datetime.date.today().isoformat()
        self.prompt("/yo a rather long topic about many things")
        out = line(); self.assertNotIn(today, out); self.assertNotIn("thread", out)      # never a long name, no thread field
        self.assertEqual(out, "yo \u2502 talking \u2502 live -")                              # never "yo \u2502 yo"
        self.hook("stop"); self.assertEqual(line(), "yo \u2502 idle \u2502 nothing waiting \u2502 live -")
        self.newp("a change"); new = self.d / "n.md"; new.write_text((self.d / "SPEC.md").read_text() + "\nmore\n")
        self.run_cl("diff", "C-001", str(new)); self.hook("stop")
        self.assertEqual(line(), "yo \u2502 idle \u2502 C-001 proposed: approve or reject \u2502 live -")
        self.prompt("/yo-approved")
        self.assertEqual(line(), "yo \u2502 idle \u2502 C-001 approved: ready to build \u2502 live -")
        self.prompt("/yo-build"); out = line()                                               # running: the mode, not a queue
        self.assertEqual(out, "yo \u2502 yo-build C-001 \u2502 live -")
        self.hook("stop"); self.assertIn("(waiting for you)", line())
        self.run_cl("build-done", "C-001", "pass")
        self.assertEqual(line(), "yo \u2502 idle \u2502 C-001 built: ready to ship \u2502 live -")
        self.run_cl("ship-done", "C-001")
        self.assertEqual(line(), "yo \u2502 idle \u2502 nothing waiting \u2502 live C-001")
        self.prompt("/yo-try another quite long idea here"); self.assertNotIn(today, line())   # an experiment name never shows

    def test_scratch_spec_copies_are_plain_text_and_old_ones_are_renamed(self):
        o = self.prompt("/yo a change"); T = self.state()["thread"]
        self.hook("stop"); o = self.prompt("/yo-propose")
        self.assertIn(f"code/{T}-SPEC.txt", o["hookSpecificOutput"]["additionalContext"])
        code = self.d / f"work/talk-to-me/{T}/code"; code.mkdir(parents=True, exist_ok=True)
        (code / f"{T}-SPEC.txt").write_text((self.d / "SPEC.md").read_text() + "\nmore\n")
        self.run_cl("new", "C", "--from", T, "--title", "t"); self.run_cl("diff", "C-001", str(code / f"{T}-SPEC.txt"))   # diff takes any file
        self.assertIn("+more", (self.d / "work/changes/C-001.md").read_text())
        self.hook("stop")
        # an old project: scratch copies are Markdown, so Obsidian draws them; the update renames them
        (code / f"{T}-SPEC.txt").unlink(); (code / f"{T}-SPEC.md").write_text("old copy\n")
        other = self.d / "work/talk-to-me/2026-01-01-older/code"; other.mkdir(parents=True)
        (other / "2026-01-01-older-SPEC.md").write_text("old copy\n")
        out = self.run_cl("migrate")
        self.assertIn(f"{T}-SPEC.txt", out); self.assertIn("2026-01-01-older-SPEC.txt", out)
        self.assertEqual([p.name for p in (self.d / "work").rglob("*-SPEC.md")], [])    # none left to be a node in the graph
        self.assertEqual((code / f"{T}-SPEC.txt").read_text(), "old copy\n")
        self.assertEqual(self.run_cl("migrate").strip(), "nothing to migrate")

    def test_names_are_the_title_without_a_date_and_never_clash(self):
        self.prompt("/yo pricing rules"); self.hook("stop")
        self.assertEqual(self.state()["thread"], "pricing-rules")
        self.assertNotRegex(self.state()["thread"], r"\d{4}-\d{2}-\d{2}")
        self.assertIn(datetime.date.today().isoformat(), (self.d / "work/talk-to-me/pricing-rules/pricing-rules.md").read_text())  # the date is in the header
        self.prompt("/yo-park-it spec: pricing rules")                                # same title, another kind: -2
        self.assertTrue((self.d / "work/park/pricing-rules-2.md").exists())
        for title, expect in (("spec", "spec-2"), ("README", "readme-2"), ("c 001", "c-001-2"), ("Runbook", "runbook-2")):
            self.prompt(f"/yo-park-it spec: {title}"); self.assertTrue((self.d / f"work/park/{expect}.md").exists(), expect)
        self.assertEqual(self.run_cl("check").strip(), "ok")
        self.run_cl("index"); idx = (self.d / "work/INDEX.txt").read_text()
        self.assertIn("[[pricing-rules]]", idx)

    def test_update_drops_the_date_from_existing_names_and_rewrites_links(self):
        w = self.d / "work"
        def thread(name, extra=""):
            (w / f"talk-to-me/{name}/code").mkdir(parents=True)
            (w / f"talk-to-me/{name}/{name}.md").write_text(f"---\nid: {name}\ntype: thread\nstatus: closed\ndate: 2026-12-09\ntitle: t\n---\n# t\n{extra}")
            (w / f"talk-to-me/{name}/code/{name}-SPEC.txt").write_text("scratch\n")
        thread("2026-12-09-pricing"); thread("2026-12-08-pricing"); thread("2026-12-09-readme")   # a clash, and a reserved name
        (w / "try/2026-12-09-cache").mkdir(parents=True)
        (w / "try/2026-12-09-cache/2026-12-09-cache.md").write_text("---\nid: 2026-12-09-cache\ntype: experiment\nstatus: concluded\ndate: 2026-12-09\n---\n# x\n")
        (w / "try/2026-12-09-cache/2026-12-09-cache-result.md").write_text("learned\n")
        (w / "try/2026-12-09-tree/tree").mkdir(parents=True)                                       # a git worktree: left alone
        (w / "try/2026-12-09-tree/2026-12-09-tree.md").write_text("---\nid: 2026-12-09-tree\ntype: experiment\nstatus: running\ndate: 2026-12-09\n---\n# x\n")
        (w / "park/2026-12-09-dark-mode.md").write_text("---\nid: 2026-12-09-dark-mode\ntype: parked\nstatus: open\ndate: 2026-12-09\n---\ntext\n")
        (w / "changes/C-001.md").write_text("---\nid: C-001\ntype: change\nstatus: approved\ndate: 2026-12-09\nfrom: \"[[2026-12-09-pricing]]\"\n---\n# C\nsee [[2026-12-08-pricing]], [[2026-12-09-cache-result]], [[2026-12-09-dark-mode|dark]] and [[2026-12-09-tree]]\n")
        st = self.state(); st["thread"] = "2026-12-09-pricing"; st["current"] = {"cmd": "yo", "id": "2026-12-09-pricing", "awaiting": False}
        (w / "state.json").write_text(json.dumps(st))
        self.assertEqual(self.run_cl("check").strip(), "ok")
        out = self.run_cl("migrate")
        self.assertIn("2026-12-08-pricing -> pricing", out)   # the older one keeps the plain name
        self.assertIn("2026-12-09-pricing -> pricing-2", out)
        self.assertTrue((w / "talk-to-me/pricing/pricing.md").exists() and (w / "talk-to-me/pricing/code/pricing-SPEC.txt").exists())
        self.assertIn("id: pricing\n", (w / "talk-to-me/pricing/pricing.md").read_text())
        self.assertTrue((w / "talk-to-me/pricing-2/pricing-2.md").exists() and (w / "talk-to-me/pricing-2/code/pricing-2-SPEC.txt").exists())
        self.assertTrue((w / "talk-to-me/readme-2/readme-2.md").exists())                       # a reserved name
        self.assertTrue((w / "try/cache/cache.md").exists() and (w / "try/cache/cache-result.md").exists())
        self.assertTrue((w / "park/dark-mode.md").exists())
        self.assertTrue((w / "try/2026-12-09-tree").exists())                                  # worktree experiment untouched
        c = (w / "changes/C-001.md").read_text()
        for link in ('from: "[[pricing-2]]"', "see [[pricing]],", "[[cache-result]]", "[[dark-mode|dark]]", "[[2026-12-09-tree]]"):
            self.assertIn(link, c)
        self.assertEqual(self.state()["thread"], "pricing-2"); self.assertEqual(self.state()["current"]["id"], "pricing-2")
        self.assertEqual(self.run_cl("check").strip(), "ok")
        self.assertEqual(self.run_cl("migrate").strip(), "nothing to migrate")                  # idempotent

    def test_index_lists_newest_first_by_the_date_in_the_header(self):
        w = self.d / "work"
        for name, d in (("zeta", "2026-01-01"), ("alpha", "2026-03-01"), ("mid", "2026-02-01")):
            (w / f"park/{name}.md").write_text(f"---\nid: {name}\ntype: parked\nstatus: open\ndate: {d}\ntitle: {name}\n---\nx\n")
        self.run_cl("index"); idx = (w / "INDEX.txt").read_text()
        self.assertLess(idx.index("[[alpha]]"), idx.index("[[mid]]")); self.assertLess(idx.index("[[mid]]"), idx.index("[[zeta]]"))

    def test_yo_is_the_only_conversation_command_and_an_update_removes_the_old_one(self):
        d = self.d
        self.assertTrue((d / ".claude/commands/yo.md").exists()); self.assertFalse((d / ".claude/commands/yo-talk-to-me.md").exists())
        self.assertNotIn("close", (d / ".claude/commands/yo.md").read_text().split("---")[1])   # no close hint
        self.assertNotIn("Close with the human", self.prompt("/yo hello")["hookSpecificOutput"]["additionalContext"])
        # a project that still has the long name: the update deletes its file (only Yo's own) and maps the saved name
        old = d / ".claude/commands/yo-talk-to-me.md"
        old.write_text("---\ndescription: Discuss an idea or change about the spec (discussion only; /yo-propose drafts proposals)\n---\n")
        mine = d / ".claude/commands/other.md"; mine.write_text("mine")
        st = self.state(); st["current"] = {"cmd": "yo-talk-to-me", "id": st["thread"], "awaiting": False}
        (d / "work/state.json").write_text(json.dumps(st))
        subprocess.run([sys.executable, str(BIN), "init", str(d), "--update"], check=True, capture_output=True)
        self.assertFalse(old.exists()); self.assertTrue(mine.exists())
        self.assertEqual(self.state()["current"]["cmd"], "yo")
        self.hook("stop"); self.assertIn("/yo,", self.run_cl("status"))   # idle: /yo is offered
        self.assertNotIn("yo-talk-to-me", self.run_cl("status"))

    def test_template_files_have_distinct_names(self):
        names = [f.name for f in (REPO / "template").rglob("*.md")]
        self.assertEqual(len(names), len(set(names)))
        for taken in ("SPEC.md", "RUNBOOK.md", "CLAUDE.md", "README.md"):
            self.assertNotIn(taken, names)
        self.assertTrue((self.d / "SPEC.md").exists() and (self.d / "RUNBOOK.md").exists())  # init still installs them

    # ---- B-006: post-turn audit

    def test_audit_flags_writes_outside_the_allowlist(self):
        (self.d / "NOTES.txt").write_text("dirty before the turn\n")
        self.prompt("/yo an idea")
        (self.d / "SPEC.md").write_text((self.d / "SPEC.md").read_text() + "\nsneaky\n")   # as if by Bash
        (self.d / "src").mkdir(); (self.d / "src/a.py").write_text("x=1\n")
        with open(self.d / f"work/talk-to-me/{self.nm('an idea')}/{self.nm('an idea')}.md", "a") as f: f.write("allowed note\n")
        self.hook("stop")
        self.assertEqual(self.state()["audit"]["files"], ["SPEC.md", "src/a.py"])
        v = [l.split("\t") for l in (self.d / "work/log.tsv").read_text().splitlines() if "\tviolation\t" in l]
        self.assertEqual([x[-1] for x in v], ["SPEC.md", "src/a.py"])
        self.assertIn("\u26a0 2 file(s) outside the allowlist", self.run_cl("status"))
        self.assertIn("\u26a0 2 files", self.prompt("/yo-enter")["reason"])
        # a clean turn clears the warning; earlier dirt is not flagged again
        self.prompt("/yo anything"); self.hook("stop")
        self.assertIsNone(self.state()["audit"]); self.assertNotIn("\u26a0", self.run_cl("status"))

    def test_audit_catches_a_commit_and_allows_product_in_build(self):
        sh = lambda *a: subprocess.run(a, cwd=self.d, check=True, capture_output=True)
        self.prompt("/yo change"); (self.d / "SPEC.md").write_text("changed and committed\n")
        sh("git", "add", "SPEC.md"); sh("git", "commit", "-qm", "sneaky")
        self.hook("stop")
        self.assertEqual(self.state()["audit"]["files"], ["SPEC.md"])
        self.prompt("/yo-build fix: a defect"); self.run_cl("branch", "C-001")
        (self.d / "src").mkdir(); (self.d / "src/ok.py").write_text("ok\n"); sh("git", "add", "-A"); sh("git", "commit", "-qm", "build")
        self.hook("stop")
        self.assertIsNone(self.state()["audit"])   # product files and commits are fine in a build
        (self.d / "SPEC.md").write_text("build edits the spec\n"); self.hook("stop")
        self.assertEqual(self.state()["audit"]["files"], ["SPEC.md"])

    def test_audit_is_silent_when_off(self):
        self.prompt("/yo-exit"); (self.d / "SPEC.md").write_text("x\n"); self.hook("stop")
        self.assertNotIn("violation", (self.d / "work/log.tsv").read_text())

    # ---- B-006: ship script commits its state; rollback, in a real git repo

    def test_ship_script_commits_state_and_rolls_back(self):
        git = lambda *a: subprocess.run(["git", *a], cwd=self.d, check=True, capture_output=True, text=True).stdout.strip()
        def release(n, fname):
            c = f"C-00{n}"
            self.prompt(f"/yo-build fix: change {n}"); self.run_cl("branch", c)
            (self.d / fname).write_text(f"{n}\n"); git("add", "-A"); git("commit", "-qm", f"build {n}")
            self.run_cl("build-done", c, "pass"); git("add", "-A"); git("commit", "-qm", "record")
            self.assertIn("Release " + c, self.prompt("/yo-ship")["hookSpecificOutput"]["additionalContext"])
            git("add", "-A"); git("commit", "-qm", "open")
            subprocess.run(["bash", "scripts/ship.sh"], cwd=self.d, check=True, capture_output=True)
            self.assertEqual(git("status", "--porcelain"), "")                       # the tree is clean
            self.assertEqual(git("log", "-1", "--format=%s"), f"work: {c} live")      # state committed by the script
            self.assertEqual(len(git("rev-list", "--parents", "-1", c).split()), 3)  # tag on the merge commit
        release(1, "one.txt"); release(2, "two.txt")
        self.assertEqual(self.state()["live"], "C-002")
        self.assertIn("C-002 goes back to C-001", self.prompt("/yo-ship rollback")["hookSpecificOutput"]["additionalContext"])
        git("add", "-A"); git("commit", "-qm", "open rollback")
        subprocess.run(["bash", "scripts/ship.sh", "rollback"], cwd=self.d, check=True, capture_output=True)
        self.assertEqual(git("status", "--porcelain"), "")
        self.assertEqual(git("log", "-1", "--format=%s"), "work: C-001 live (rolls back C-002)")
        self.assertFalse((self.d / "two.txt").exists()); self.assertTrue((self.d / "one.txt").exists())
        self.assertEqual(self.state()["live"], "C-001")
        self.assertIn("status: rolled back", (self.d / "work/changes/C-002.md").read_text())
        self.assertIn("status: live", (self.d / "work/changes/C-001.md").read_text())

    def test_ship_refuses_a_candidate_with_no_product_commits(self):
        git = lambda *a: subprocess.run(["git", *a], cwd=self.d, check=True, capture_output=True, text=True).stdout.strip()
        ship = lambda: subprocess.run(["bash", "scripts/ship.sh"], cwd=self.d, capture_output=True, text=True)
        self.prompt("/yo-build fix: nothing committed"); self.run_cl("branch", "C-001")
        (self.d / "late.txt").write_text("uncommitted product file\n")
        self.run_cl("build-done", "C-001", "pass"); self.prompt("/yo-ship")
        r = ship(); self.assertNotEqual(r.returncode, 0); self.assertIn("uncommitted product files", r.stdout)
        (self.d / "late.txt").unlink(); git("add", "-A"); git("commit", "-qm", "records only")
        git("checkout", "-q", "--detach"); git("branch", "-f", "build/C-001", git("rev-parse", "HEAD"))
        git("checkout", "-q", "-B", "main")   # the branch holds no commits beyond main
        r = ship(); self.assertNotEqual(r.returncode, 0); self.assertIn("no product commits", r.stdout)
        self.assertEqual(self.state()["live"], None)

    # ---- B-006: live-check findings

    def test_background_agent_result_is_not_rejected_and_reopens_the_turn(self):
        self.prompt("/yo what does it print?"); self.hook("stop")
        note = "<task-notification>\n<task-id>abc</task-id>\n<status>completed</status>\n</task-notification>"
        self.assertIsNone(self.prompt(note))                       # passes through, not rejected
        self.assertEqual(self.state()["current"]["cmd"], "yo")  # the same turn is reopened
        self.hook("stop"); self.assertIsNone(self.state()["current"])
        self.assertNotIn("\trejected\t", (self.d / "work/log.tsv").read_text())
        # after a human message the old turn is no longer reopened, and free text is still rejected
        self.prompt("/yo x"); self.hook("stop")
        self.assertIsNone(self.prompt(note)); self.assertEqual(self.state()["current"]["cmd"], "yo")
        self.hook("stop"); self.assertTrue(self.blocked(self.prompt("hello")))
        self.assertIsNone(self.state()["last_turn"])

    def test_try_brief_has_a_skeleton_with_the_default_budget(self):
        self.prompt("/yo-try a tiny idea")
        brief = (self.d / f"work/try/{self.nm('a tiny idea')}/{self.nm('a tiny idea')}.md").read_text()
        for h in ("## Question", "## Budget", "## Kill criterion", "30 minutes, one worktree"):
            self.assertIn(h, brief)
        self.assertEqual(self.run_cl("check").strip(), "ok")

    def test_notification_does_not_disturb_a_running_command(self):
        self.prompt("/yo-try an idea")
        self.assertIsNone(self.prompt("<task-notification>x</task-notification>"))
        self.assertEqual(self.state()["current"]["cmd"], "yo-try")

    def test_statusline_command_works_from_a_subfolder_without_the_env_var(self):
        cmd = json.loads((self.d / ".claude/settings.json").read_text())["statusLine"]["command"]
        sub = self.d / "src" / "deep"; sub.mkdir(parents=True)
        env = {k: v for k, v in os.environ.items() if k != "CLAUDE_PROJECT_DIR"}
        for extra in ({}, {"CLAUDE_PROJECT_DIR": str(self.d)}):
            r = subprocess.run(["bash", "-c", cmd], cwd=sub, env={**env, **extra}, capture_output=True, text=True,
                               input=json.dumps({"workspace": {"current_dir": str(sub)}}))
            self.assertEqual(r.returncode, 0, r.stderr); self.assertIn("yo \u2502 idle", r.stdout)
        outside = Path(tempfile.mkdtemp())   # not a Yo project: prints nothing, no error
        r = subprocess.run(["bash", "-c", cmd], cwd=outside, env=env, capture_output=True, text=True, input="{}")
        self.assertEqual((r.stdout, r.stderr), ("", ""))
        old = json.loads((self.d / ".claude/settings.json").read_text())
        old["statusLine"]["command"] = 'python3 "${CLAUDE_PROJECT_DIR:-.}/scripts/yo" statusline'
        (self.d / ".claude/settings.json").write_text(json.dumps(old))
        subprocess.run([sys.executable, str(BIN), "init", str(self.d), "--update"], check=True, capture_output=True)
        self.assertEqual(json.loads((self.d / ".claude/settings.json").read_text())["statusLine"]["command"], cmd)  # old one refreshed

    def test_init_idempotent_and_merges(self):
        s = json.loads((self.d / ".claude/settings.json").read_text())
        subprocess.run([sys.executable, str(BIN), "init", str(self.d), "--update"], check=True, capture_output=True)
        s2 = json.loads((self.d / ".claude/settings.json").read_text())
        self.assertEqual(s, s2); self.assertEqual(len(s2["hooks"]["Stop"]), 1)
        self.assertEqual((self.d / "CLAUDE.md").read_text().count("yo:begin"), 1)

    def test_yo_alias_and_old_names(self):
        o = self.prompt("/yo first idea"); self.assertIn(self.nm("first idea"), o["hookSpecificOutput"]["additionalContext"])
        self.assertEqual(self.state()["current"]["cmd"], "yo")
        self.hook("stop")
        for old, new in (("talk-to-me", "yo"), ("yo-talk-to-me", "yo"), ("tell-me", "yo"), ("yo-tell-me", "yo"), ("approved", "yo-approved"),
                         ("build", "yo-build"), ("try", "yo-try"), ("ship-it", "yo-ship"), ("park", "yo-park-it"),
                         ("clauder-exit", "yo-exit"), ("clauder-enter", "yo-enter")):
            o = self.prompt(f"/{old} x"); self.assertTrue(o["reason"].startswith("\u2717 ")); self.assertIn(f"Type /{new}", o["reason"])
        self.assertEqual(len([p for p in (self.d / "work/talk-to-me").iterdir() if p.name != ".gitkeep"]), 1)  # nothing was opened by an old name

    def test_talk_is_discussion_only_and_propose_needs_a_thread(self):
        o = self.prompt("/yo an idea")
        self.assertNotIn("work/proposals", o["hookSpecificOutput"]["additionalContext"])
        T = self.nm("an idea")
        self.assertFalse(self.deny(f"work/talk-to-me/{T}/code/x.md")); self.assertTrue(self.deny("work/changes/C-001.md"))
        r = subprocess.run([sys.executable, str(self.cl), "new", "C", "--from", T, "--title", "t"], cwd=self.d, capture_output=True, text=True)
        self.assertNotEqual(r.returncode, 0)  # a proposal is drafted only under /yo-propose
        self.hook("stop")
        self.prompt("/yo-propose use dark colours")
        self.assertFalse(self.deny("work/changes/C-001.md")); self.assertTrue(self.deny("SPEC.md"))
        self.assertIn("use dark colours", (self.d / f"work/talk-to-me/{T}/{T}.md").read_text())

    def test_rejected_keeps_thread_and_records_reason(self):
        self.prompt("/yo change"); self.newp("Add dark mode")
        T = self.nm("change")
        code = self.d / f"work/talk-to-me/{T}/code"; code.mkdir(parents=True, exist_ok=True)
        (code / "SPEC.md").write_text((self.d / "SPEC.md").read_text() + "\nmore\n")
        self.run_cl("diff", "C-001", str(code / "SPEC.md")); self.hook("stop")
        o = self.prompt("/yo-rejected too vague"); self.assertTrue(o["reason"].startswith("\u2713 Rejected C-001"))
        st = self.state(); self.assertIsNone(st["proposal"]); self.assertEqual(st["thread"], T)
        text = (self.d / "work/changes/C-001.md").read_text()
        self.assertIn("status: rejected", text); self.assertIn("too vague", text)
        self.assertTrue(self.prompt("/yo-approved")["reason"].startswith("\u2717 "))  # nothing live to approve
        self.assertTrue(self.prompt("/yo-rejected")["reason"].startswith("\u2717 "))

    def test_status_is_answered_by_the_hook_even_while_a_command_runs(self):
        o = self.prompt("/yo-status"); self.assertTrue(o["reason"].startswith("\u2713 ")); self.assertIn("thread:    none", o["reason"])
        self.prompt("/yo-try an idea")
        o = self.prompt("/yo-status"); self.assertTrue(o["reason"].startswith("\u2713 ")); self.assertIn("/yo-try " + self.nm("an idea"), o["reason"])
        self.assertTrue(self.blocked(self.prompt("/yo-build")))  # still owned by the running command

    def test_update_migrates_a_project_that_uses_the_old_name(self):
        d = self.d
        (d / "scripts/clauder").write_text("old"); (d / ".claude/commands/talk-to-me.md").write_text(
            "---\ndescription: Discuss an idea or change; may end in one spec proposal\n---\n")
        (d / ".claude/commands/build.md").write_text("---\ndescription: my own build\n---\n")
        (d / ".claude/agents").mkdir(exist_ok=True)
        (d / ".claude/agents/clauder-teller.md").write_text("---\ndescription: Read-only investigator for /tell-me. Finds facts in the code, SPEC.md and work/ wiki; changes nothing.\n---\n")
        sj = d / ".claude/settings.json"; s = json.loads(sj.read_text())
        s["hooks"]["Stop"][0]["hooks"][0]["command"] = 'python3 "$CLAUDE_PROJECT_DIR/scripts/clauder" hook stop'
        s["permissions"]["deny"].append("Edit(/scripts/clauder)"); sj.write_text(json.dumps(s))
        cm = d / "CLAUDE.md"; cm.write_text("mine\n\n<!-- clauder:begin (managed block; refresh with `clauder init --update`) -->\nold\n<!-- clauder:end -->\n")
        st = self.state(); st["current"] = {"cmd": "tell-me", "id": "Q-001", "awaiting": False}
        (d / "work/state.json").write_text(json.dumps(st))
        subprocess.run([sys.executable, str(BIN), "init", str(d), "--update"], check=True, capture_output=True)
        self.assertFalse((d / "scripts/clauder").exists()); self.assertFalse((d / ".claude/commands/talk-to-me.md").exists())
        self.assertFalse((d / ".claude/agents/clauder-teller.md").exists()); self.assertFalse((d / ".claude/agents/yo-teller.md").exists())
        self.assertTrue((d / ".claude/commands/build.md").exists())  # not ours: left alone
        s = json.loads(sj.read_text()); blob = json.dumps(s)
        self.assertNotIn("scripts/clauder", blob); self.assertEqual(len(s["hooks"]["Stop"]), 1)
        self.assertIn("Edit(/scripts/yo)", s["permissions"]["deny"])
        text = cm.read_text(); self.assertTrue(text.startswith("mine")); self.assertNotIn("clauder", text); self.assertEqual(text.count("yo:begin"), 1)
        self.assertEqual(self.state()["current"]["cmd"], "yo")  # saved state is carried over

    def test_footer_offers_propose_and_reject_at_the_right_time(self):
        self.assertNotIn("/yo-propose", self.run_cl("status")); self.prompt("/yo x"); self.hook("stop")
        self.assertIn("/yo-propose", self.run_cl("status")); self.assertNotIn("/yo-rejected", self.run_cl("status"))
        self.newp("t"); (self.d / "o.md").write_text((self.d / "SPEC.md").read_text() + "\nmore\n")
        self.run_cl("diff", "C-001", str(self.d / "o.md")); self.hook("stop")
        self.assertIn("/yo-rejected", self.run_cl("status"))


class OtherRepo(Flow):
    """Any project that is not the Yo repo gets the spec side only."""
    IS_YO_REPO = False

    def test_build_try_ship_are_refused_with_a_reason(self):
        for c in ("/yo-build", "/yo-try an idea", "/yo-ship"):
            o = self.prompt(c)
            self.assertTrue(self.blocked(o), c)
            self.assertTrue(o["reason"].startswith("\u2717"), o["reason"])
            self.assertIn("only for the Yo repo", o["reason"])
        self.assertIsNone(self.state()["current"])

    def test_approve_offers_no_build_and_queues_nothing(self):
        self.prompt("/yo how should it work")
        self.newp("Add a line")
        spec = (self.d / "SPEC.md").read_text()
        scratch = self.d / "s.txt"; scratch.write_text(spec + "\n- extra line\n")
        self.run_cl("diff", self.state()["proposal"], str(scratch))
        self.hook("stop")
        o = self.prompt("/yo-approved")
        self.assertIn("Approved", o["reason"])
        self.assertNotIn("/yo-build", o["reason"])
        self.assertEqual(self.state()["to_build"], [])


for _n in [n for n in dir(Flow) if n.startswith("test_") and n not in OtherRepo.__dict__]:
    setattr(OtherRepo, _n, None)   # only the tests above belong to the spec-side-only project


if __name__ == "__main__":
    unittest.main()

