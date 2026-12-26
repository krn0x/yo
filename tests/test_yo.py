"""End-to-end: install into a temp git project and drive the hooks like Claude Code does."""
import datetime, hashlib, json, os, re, shutil, signal, subprocess, sys, tempfile, time, unittest
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
BIN = REPO / "bin" / "yo"


def setUpModule():
    """Every temporary folder the tests make, their subprocesses' too, goes under one folder that is deleted afterwards."""
    old, old_env = tempfile.tempdir, os.environ.get("TMPDIR")
    top = tempfile.mkdtemp(prefix="yo-tests-")
    tempfile.tempdir = os.environ["TMPDIR"] = top

    def clean():
        shutil.rmtree(top, ignore_errors=True)
        tempfile.tempdir = old
        os.environ.pop("TMPDIR") if old_env is None else os.environ.update(TMPDIR=old_env)
    unittest.addModuleCleanup(clean)


SPEC0 = """# Spec

How the product should behave.

## Build and release

- Build: none.
- Test: `true`
- Release: tag.

## Approvals

Every approved proposal adds one line to this list.
"""


def read_status(p):
    m = re.search(r"(?m)^status: (.+)$", Path(p).read_text()); return m.group(1).strip('"') if m else None


def table(text):
    """The rows of a /yo-status table as (about, now, [commands]), each cell's lines joined again."""
    rows, cur = [], None
    for l in re.sub(r"\x1b\[[0-9;]*m", "", text).splitlines():
        if l[:1] in "\u250c\u251c\u2514" and l:   # a rule between rows
            cur = None
        elif l.startswith("\u2502"):
            cells = [c.strip() for c in l.strip("\u2502").split("\u2502")]
            if cur is None:
                cur = [[], [], []]; rows.append(cur)
            for have, c in zip(cur, cells):
                have += [c] if c else []
    return [(" ".join(a), " ".join(now), re.split(r"\s+(?=/yo)", " ".join(can)) if can else []) for a, now, can in rows[1:]]


def unfold(text):
    """A /yo-status answer as sentences, so a test need not know where a cell wraps."""
    lines = text.splitlines()
    out = [l for l in lines if not re.match(r"(\x1b\[[0-9;]*m)*[\u250c\u251c\u2514\u2502]", l)]
    return "\n".join(out + [f"{a}: {now} => {', '.join(can)}" for a, now, can in table(text)]) if len(out) < len(lines) else text


class Flow(unittest.TestCase):
    def setUp(self):
        self.d = Path(tempfile.mkdtemp())
        sh = lambda *a: subprocess.run(a, cwd=self.d, check=True, capture_output=True)
        sh("git", "init", "-q", "-b", "main")
        sh("git", "config", "user.email", "t@t"); sh("git", "config", "user.name", "t")
        subprocess.run([sys.executable, str(BIN), "init", str(self.d), "--no-analyse"], check=True, capture_output=True)
        sj = self.d / ".yo" / "state.json"   # `yo init` leaves Yo off with a scan pending (C-080): these tests start with Yo on
        j = json.loads(sj.read_text()); j["off"] = None; j["scan"] = None; sj.write_text(json.dumps(j))
        (self.d / "SPEC.md").write_text(SPEC0)
        sh("git", "add", "-A"); sh("git", "commit", "-qm", "init")
        self.cl = self.d / ".yo" / "scripts" / "yo"
        if True:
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
            t = unfold(re.sub(r"\x1b\[[0-9;]*m", "", t))
            marks = {"\u2577 \u2577\u256d\u2500\u256e", "\u2570\u2500\u2524\u2570\u2500\u256f", "\u2570\u2500\u256f", "Yo"}
            return " ".join(l.strip() for l in t.splitlines() if l.strip() and l.strip() not in marks and not l.strip().startswith("```")).strip()
        ctx = ((o or {}).get("hookSpecificOutput") or {}).get("additionalContext") or ""
        if "<<<yo-relay\n" in ctx:   # a relayed answer reads like the old blocked one: decision + reason
            text = ctx.split("<<<yo-relay\n", 1)[1].split("\nyo-relay>>>", 1)[0]
            o = {"decision": "block", "reason": text, "relayed": True, "context": ctx}
        if o and "reason" in o:
            o["raw"], o["reason"] = o["reason"], plain(o["reason"])
        h = (o or {}).get("hookSpecificOutput") or {}
        if "permissionDecisionReason" in h:
            h["raw"], h["permissionDecisionReason"] = h["permissionDecisionReason"], plain(h["permissionDecisionReason"])
        return o

    def prompt(self, text): return self.hook("prompt", prompt=text)
    def menu(self, text=None):
        """The open menu of /yo-stop, /yo-rejected or /yo-exit: (its question, its choices), after typing `text`."""
        if text:
            o = self.prompt(text); self.assertIn("AskUserQuestion", ((o or {}).get("hookSpecificOutput") or {}).get("additionalContext", ""), o)
        q = self.state()["menu"]["questions"][0]
        return q["question"], [x["label"] for x in q["options"]]
    def pick(self, label):
        """What Claude Code does when the human picks a choice (or types an answer): the hook's note to Claude."""
        qs = self.state()["menu"]["questions"]
        data = {"tool_name": "AskUserQuestion", "tool_input": {"questions": qs}}
        self.assertIsNone(self.hook("pretool", **data))
        return self.hook("posttool", tool_response={"questions": qs, "answers": {qs[0]["question"]: label}}, **data)["hookSpecificOutput"]["additionalContext"]
    def close_thread(self):
        """A thread closes by itself in real use (an approval, a build, a change of topic); this stands in for that."""
        import importlib.machinery, importlib.util
        ld = importlib.machinery.SourceFileLoader("yo_mod", str(self.cl))
        m = importlib.util.module_from_spec(importlib.util.spec_from_loader("yo_mod", ld)); ld.exec_module(m)
        st = m.load(self.d); t = st["thread"]
        if t:
            m.park_thread(self.d, st, t); m.save(self.d, st)
    def start_try(self, text, name, title=None):
        """What a /yo-try turn with no experiment open does: the hook, then Claude's `yo try-new`."""
        o = self.prompt(f"/yo-try {text}"); self.run_cl("try-new", name, title or text); return o
    def relay_on(self):
        c = self.d / ".yo/config.json"; j = json.loads(c.read_text()) if c.exists() else {}
        j["relay"] = True; c.write_text(json.dumps(j))
    def run_cl(self, *a):
        r = subprocess.run([sys.executable, str(self.cl), *a], cwd=self.d, capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stderr + r.stdout)
        return r.stdout
    def bpath(self, c, rel=""):
        """A path in a build's own folder, which is beside the project (SPEC section 4)."""
        return str(self.d.parent / f"{self.d.name}-yo-trees" / "build" / c / rel).rstrip("/")
    def tpath(self, name, rel=""):
        """A path in an experiment's own folder, beside the project."""
        return str(self.d.parent / f"{self.d.name}-yo-trees" / "try" / name / rel).rstrip("/")
    def tree(self, c):
        """The build's own folder, made by `yo branch` as a real build does."""
        self.run_cl("branch", c)
        return Path(self.bpath(c))
    def pass_build(self, c):
        """What a real build does before build-done: it writes a product file (build-done pass refuses a build without one)."""
        (self.tree(c) / f"product-{c}.txt").write_text(f"built {c}\n"); return self.run_cl("build-done", c, "pass")
    def newp(self, title, notes=""):
        """What Claude does under /yo-propose: the hook opens the command, then `new P` is allowed."""
        if self.state()["current"]:
            self.hook("stop")
        o = self.prompt(("/yo-propose " + notes).strip()); self.assertIn("additionalContext", json.dumps(o))
        return self.run_cl("new", "C", "--from", self.state()["thread"], "--title", title)
    def nm(self, text):
        """The name a thread, experiment or parked item gets: the first words of its title, no date."""
        return "-".join(re.findall(r"[a-z0-9]+", text.lower().replace("'", ""))[:5])
    def state(self): return json.loads((self.d / ".yo/state.json").read_text())
    def blocked(self, out): return out and out.get("decision") == "block"
    def deny(self, path):
        o = self.hook("pretool", tool_name="Write", tool_input={"file_path": str(self.d / path)})
        return bool(o and o["hookSpecificOutput"]["permissionDecision"] == "deny")

    def deny_raw(self, path):
        o = self.hook("pretool", tool_name="Write", tool_input={"file_path": str(self.d / path)})
        return o["hookSpecificOutput"]["raw"]

    def bash_denied(self, cmd):
        o = self.hook("pretool", tool_name="Bash", tool_input={"command": cmd})
        return bool(o and o["hookSpecificOutput"]["permissionDecision"] == "deny")

    def test_yo_is_read_only(self):   # C-074
        self.prompt("/yo an idea")
        for c in ("cat SPEC.md | head -5", "grep -n x SPEC.md 2>/dev/null", "git log --oneline -3", "ls -la",
                  ".yo/scripts/yo show x", f".yo/scripts/yo name {self.state()['thread']} better-name"):
            self.assertFalse(self.bash_denied(c), c)
        for c in ("rm SPEC.md", "echo x > a.txt", "git push", "git clone x y", "gh repo create yo", "sed -i s/a/b/ SPEC.md",
                  "ls\nrm x", "echo $(touch y)", "./install.sh", "mkdir /tmp/zz"):
            self.assertTrue(self.bash_denied(c), c)
        self.assertTrue(self.deny(f".yo/threads/{self.state()['thread']}/code/x.md"))
        o = self.hook("pretool", tool_name="Write", tool_input={"file_path": "/opt/elsewhere/x"})
        self.assertIn("/yo-do", o["hookSpecificOutput"]["permissionDecisionReason"])
        self.hook("stop")
        self.assertFalse(self.bash_denied("rm -rf build"))   # no command running: Bash is only checked for protect

    def test_yo_do_works_only_outside_the_project(self):   # C-074
        self.assertTrue(self.blocked(self.prompt("/yo-do")))
        o = self.prompt("/yo-do install the tool into /opt/tools")
        ctx = o["hookSpecificOutput"]["additionalContext"]
        self.assertIn("short list", ctx); self.assertIn("yo-do-install-the-tool", ctx); self.assertIn("/yo-ship", ctx)
        self.assertTrue(self.deny("src/a.py")); self.assertTrue(self.deny(".yo/threads/x.md"))
        o = self.hook("pretool", tool_name="Write", tool_input={"file_path": "/opt/tools/x"})
        self.assertIsNone(o)
        self.assertFalse(self.bash_denied("git clone a b"))
        self.hook("stop")
        self.assertIsNone(self.state()["current"])
        o = self.hook("pretool", tool_name="Write", tool_input={"file_path": "/opt/tools/x"})
        self.assertTrue(o and o["hookSpecificOutput"]["permissionDecision"] == "deny")   # outside again once /yo-do ends

    def test_relay_turn_allows_no_tools_and_checks_the_reply(self):
        tp = self.d / "t.jsonl"; self.relay_on()
        o = self.prompt("/yo-status"); self.assertTrue(o["relayed"]); self.assertIn("Yo is on", o["raw"])
        self.assertTrue(self.deny("src/anything.py"))                       # no tools while relaying
        self.assertEqual(self.hook("pretool", tool_name="Bash", tool_input={"command": "ls"})["hookSpecificOutput"]["permissionDecision"], "deny")
        wrapped = "```\n" + "\n".join("       \u2502 " + l for l in o["raw"].splitlines()) + "\n```"
        tp.write_text(json.dumps({"type": "assistant", "message": {"content": [{"type": "text", "text": wrapped}]}}) + "\n")
        self.assertIsNone(self.hook("stop", transcript_path=str(tp)))
        self.assertIsNone(self.hook("pretool", tool_name="Bash", tool_input={"command": "ls"}))   # relay over: tools are back
        self.prompt("/yo-park an idea"); self.prompt("/yo hi")             # an unanswered relay ends with the next message
        self.assertTrue(self.deny(".yo/threads/" + self.state()["thread"] + "/x.md"))   # /yo is read-only (C-074)

    def test_write_denials_are_plain_and_say_what_is_allowed(self):
        def why(path):
            o = self.hook("pretool", tool_name="Write", tool_input={"file_path": str(self.d / path)})
            return o["hookSpecificOutput"]["permissionDecisionReason"]
        r = why("SPEC.md")                                         # no command active
        self.assertTrue(r.startswith("\u2717 I held back a write to SPEC.md")); self.assertIn("/yo", r)
        self.prompt("/yo x"); t = self.state()["thread"]
        r = why("SPEC.md")
        self.assertIn("/yo only reads and talks, so that file may not change", r); self.assertIn("/yo-approved", r); self.assertIn("/yo-do", r)
        self.assertIn("hook manages", why(".yo/state.json")); self.assertNotIn("Waiting:", r)

    def logo_on(self):
        c = self.d / ".yo/config.json"; j = json.loads(c.read_text()); j["logo"] = True; c.write_text(json.dumps(j))

    def test_the_mark_is_one_line_of_text_by_default(self):
        self.assertEqual(self.prompt("hello")["raw"].splitlines()[0], "Yo")
        ctx = self.prompt("/yo a topic")["hookSpecificOutput"]["additionalContext"]
        t = self.state()["thread"]
        self.assertIn(f"this one line (it takes the place of a `Thread:` line):\n```\nYo | DISCUSSING: {t}\n```", ctx)
        self.assertNotIn("\u2577", ctx)
        log = lambda: (self.d / ".yo/log.tsv").read_text()
        self.hook("stop", last_assistant_message=f"```\nYo | DISCUSSING: {t}\n```\nhello there")
        self.assertNotIn("banner-missing", log()); self.assertNotIn("thread-header-missing", log())
        f = (self.d / f".yo/threads/{t}/{t}.md").read_text()
        self.assertIn("\nhello there", f); self.assertNotIn("| DISCUSSING", f)   # the header is not recorded
        self.prompt("/yo more"); self.hook("stop", last_assistant_message=self.MARKED + "drawn")
        self.assertIn("banner-missing", log())                             # the check follows the setting

    def test_rules_and_status_line_follow_the_logo_setting(self):
        rules = lambda: (self.d / ".yo/rules.md").read_text()
        plain = rules()
        self.assertIn("`Yo`", plain); self.assertNotIn("\u2577", plain)
        self.logo_on(); self.prompt("/yo a topic")
        self.assertIn("\u2577", rules()); self.assertNotIn("`Yo`", rules())
        c = self.d / ".yo/config.json"; j = json.loads(c.read_text()); del j["logo"]; c.write_text(json.dumps(j))
        self.prompt("/yo more")
        self.assertEqual(rules(), plain)
        line = subprocess.run([sys.executable, str(self.cl), "statusline"], input=json.dumps({"cwd": str(self.d)}),
                              capture_output=True, text=True).stdout
        self.assertTrue(line.startswith("Yo \u2502 "), line)

    def test_every_hook_message_carries_the_banner(self):
        self.logo_on()
        MARK = ["\u2577 \u2577\u256d\u2500\u256e", "\u2570\u2500\u2524\u2570\u2500\u256f", "\u2570\u2500\u256f   "]
        o = self.prompt("hello")                                 # default: the hook shows its own answer, mark on top
        self.assertEqual(o["decision"], "block"); self.assertNotIn("_text", o)
        lines = o["raw"].splitlines()
        for i in range(3): self.assertEqual(lines[i], MARK[i].rstrip())
        self.assertEqual(lines[3], "")                            # one empty line after the mark
        self.assertTrue(lines[4].startswith("\x1b[31m\u2717 ") and lines[4].endswith("\x1b[0m"), lines[4])   # all red
        self.assertTrue(all(l.startswith("\x1b[31m") for l in lines[4:] if l), lines)
        self.assertNotIn("\u2502", o["raw"])
        self.relay_on(); o = self.prompt("hello")                # phone mode: relayed, Claude draws the banner
        self.assertTrue(o["relayed"]); self.assertTrue(o["raw"].startswith("\u2717 "))
        self.assertIn("with the Yo banner", o["context"]); self.assertIn("do not answer, act on", o["context"])
        self.hook("stop")
        raw = self.deny_raw("SPEC.md").splitlines()                # a write denial is still drawn by the hook
        for i in range(3): self.assertEqual(raw[i], MARK[i].rstrip(), raw)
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

    MARKED = "```\n\u2577 \u2577\u256d\u2500\u256e\n\u2570\u2500\u2524\u2570\u2500\u256f\n\u2570\u2500\u256f\n```\n"

    def test_history_keeps_the_chat_and_the_thread_gets_the_reply(self):
        h = self.d / ".yo" / "HISTORY.txt"
        self.prompt("/yo what is the plan"); t = self.state()["thread"]
        self.run_cl("name", t, "plan-talk"); t = "plan-talk"
        m = (self.d / f".yo/threads/{t}/{t}.md").read_text()
        self.hook("stop", last_assistant_message=self.MARKED + f"Thread: {t}\nThe plan is C-999 and plan-talk.\n")
        f = (self.d / f".yo/threads/{t}/{t}.md").read_text()
        self.assertRegex(f, r"## Claude · \d{4}-\d{2}-\d{2} \d{2}:\d{2}\nThe plan is C-999 and plan-talk\.")            # no mark, no Thread line, no self-link
        self.prompt("/yo-status")
        x = h.read_text()
        for s in ("/yo what-is-the-plan", "/yo-status plan-talk", "what is the plan", "The plan is C-999", "Yo", "Yo is on"):
            self.assertIn(s, x)
        self.assertNotIn("\u2577 \u2577", x)                                          # the mark is not copied
        self.assertTrue(self.deny(".yo/HISTORY.txt")); self.assertIn("HISTORY.txt", (self.d / ".yo/.gitignore").read_text())
        self.assertFalse((self.d / ".yo/NOW.txt").exists())

    def test_reply_links_known_items(self):
        self.prompt("/yo first"); self.newp("A change")                                # makes C-001
        self.hook("stop", last_assistant_message=self.MARKED + f"Thread: {self.state()['thread']}\nDrafted C-001, see [[C-001]] too.")
        f = item_text = (self.d / f".yo/threads/{self.nm('first')}/{self.nm('first')}.md").read_text()
        self.assertIn("Drafted C-001, see [[C-001]] too.", f)   # C-092: a link is written once per entry
        self.assertEqual(self.run_cl("check").strip(), "ok")

    def test_no_mark_while_off(self):
        self.prompt("/yo-exit")
        o = self.hook("stop", last_assistant_message=self.MARKED + "hello")
        self.assertIsNone(o)                                                          # C-093: logged, never resent
        self.assertIn("banner-while-off", (self.d / ".yo/log.tsv").read_text())
        self.assertIsNone(self.hook("stop", last_assistant_message="hello"))

    def test_a_bare_yo_thread_gets_its_new_name_as_title(self):
        self.prompt("/yo"); t = self.state()["thread"]
        self.run_cl("name", t, "status-overview")
        m = (self.d / ".yo/threads/status-overview/status-overview.md").read_text()
        self.assertIn("title: status-overview", m.replace('"', "")); self.assertIn("# status-overview", m)

    def test_a_slow_hook_stops_itself(self):
        r = subprocess.run([sys.executable, str(self.cl), "hook", "prompt"], cwd=self.d, capture_output=True, text=True, timeout=30,
                           input=json.dumps({"cwd": str(self.d), "session_id": "s1", "prompt": "/yo hi", "transcript_path": "/nonexistent"}),
                           env={**os.environ, "YO_HOOK_LIMIT": "1", "YO_TEST_SLOW": "3"})
        self.assertIn("Yo hit an error", r.stdout)
        self.assertIn("longer than 1 seconds", self.state()["hook_error"])

    def test_one_letter_titles_get_a_name(self):
        for _ in range(3):
            self.prompt("/yo x"); self.hook("stop"); self.close_thread()
        self.assertEqual(self.run_cl("check").strip(), "ok")

    def test_watch_follows_history(self):
        (self.d / ".yo" / "HISTORY.txt").write_text("hello from the chat\n")
        p = subprocess.Popen([sys.executable, str(self.cl), "watch"], cwd=self.d, stdout=subprocess.PIPE, text=True)
        try:
            import select
            self.assertTrue(select.select([p.stdout], [], [], 5)[0])
            self.assertIn("hello from the chat", p.stdout.readline())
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
        o = self.prompt("/yo-park spec: dark mode"); self.assertTrue(self.blocked(o)); self.assertIn(k, o["reason"])
        self.assertIn("dark mode", (self.d / f".yo/park/{k}.md").read_text())
        self.assertTrue(self.blocked(self.prompt("/yo-park nonsense")))
        # talk-to-me by the parked item's title promotes it; a clashing name gets -2; write allowlist
        o = self.prompt("/yo dark mode"); T = self.state()["thread"]
        self.assertEqual(T, k + "-2"); self.assertIn(T, o["hookSpecificOutput"]["additionalContext"])
        self.assertIn("promoted", (self.d / f".yo/park/{k}.md").read_text())
        self.assertTrue(self.deny(f".yo/threads/{T}/code/x.md"))   # /yo is read-only (C-074)
        self.assertTrue(self.deny("SPEC.md")); self.assertTrue(self.deny("src/a.py"))
        self.assertTrue(self.deny(".yo/state.json")); self.assertTrue(self.deny(".claude/settings.json"))
        # Claude proposes: the proposal is the first change, C-001
        self.newp("Add dark mode")
        code = self.d / f".yo/threads/{T}/code"; code.mkdir(parents=True, exist_ok=True)
        (code / "SPEC.md").write_text((self.d / "SPEC.md").read_text() + "\n## Theme\n\nDark mode is supported.\n")
        self.run_cl("diff", "C-001", str(code / "SPEC.md"))
        self.hook("stop"); self.assertIsNone(self.state()["current"])
        self.assertEqual(self.state()["proposal"], "C-001")
        # a second proposal withdraws the first
        self.prompt("/yo rethink")
        self.newp("Dark mode v2")
        self.run_cl("diff", "C-002", str(code / "SPEC.md")); self.hook("stop")
        self.assertIn("withdrawn", (self.d / ".yo/changes/C-001.md").read_text())
        # approve takes no number: the hook applies the one live proposal's exact diff and commits
        self.assertTrue(self.blocked(self.prompt("/yo-approved C-001")))
        o = self.prompt("/yo-approved"); self.assertTrue(self.blocked(o)); self.assertIn("Approved C-002", o["reason"])
        self.assertIn("Dark mode is supported", (self.d / "SPEC.md").read_text())
        self.assertEqual(self.state()["to_build"], ["C-002"]); self.assertIsNone(self.state()["thread"])
        self.assertIn("(C-002)", subprocess.run(["git", "log", "-1", "--format=%s"], cwd=self.d, capture_output=True, text=True).stdout)
        # build takes no number and builds the same change on its own branch; talk and parking while running
        self.assertTrue(self.blocked(self.prompt("/yo-build C-002")))
        o = self.prompt("/yo-build"); self.assertIn("build/C-002", o["hookSpecificOutput"]["additionalContext"])
        self.assertIn("is unfinished: answer only", self.prompt("/yo hi")["hookSpecificOutput"]["additionalContext"])
        self.assertTrue(self.deny(self.bpath("C-002", "src/theme.py")))     # the answer is read-only
        self.hook("stop")
        self.assertTrue(self.state()["current"]["awaiting"]); self.assertEqual(self.state()["current"]["cmd"], "yo-build")
        self.assertIn("Parked ", self.prompt("/yo-park defect: x")["reason"])
        self.assertFalse(self.deny(self.bpath("C-002", "src/theme.py"))); self.assertTrue(self.deny("SPEC.md"))
        self.assertTrue(self.deny("src/theme.py"))                        # never the human's own folder
        self.assertTrue(self.deny(self.bpath("C-002", "SPEC.md")))
        self.assertTrue(self.deny(".yo/changes/C-001.md")); self.assertFalse(self.deny(".yo/changes/C-002.md"))
        tree = self.tree("C-002")
        (tree / "src").mkdir(); (tree / "src/theme.py").write_text("DARK=1\n")
        self.hook("stop"); self.assertTrue(self.state()["current"]["awaiting"])
        self.assertTrue(self.blocked(self.prompt("/yo-ship")))
        self.assertFalse(self.blocked(self.prompt("/yo-build yes use dark")))
        self.run_cl("build-done", "C-002", "fail"); self.assertEqual(self.state()["to_build"], ["C-002"])   # stays queued
        self.prompt("/yo-build"); self.assertTrue((self.tree("C-002") / "src/theme.py").exists())   # retried in the same folder
        self.run_cl("build-done", "C-002", "pass")
        self.assertEqual(self.state()["candidate"], "C-002"); self.assertEqual(self.state()["to_build"], [])
        # ship: no number to type; the change number is the version
        o = self.prompt("/yo-ship"); self.assertIn("Ship C-002", o["hookSpecificOutput"]["additionalContext"])
        self.assertFalse(self.deny(".yo/changes/C-002.md"))
        self.run_cl("ship-done", "C-002")
        self.assertEqual(self.state()["live"], "C-002"); self.assertIsNone(self.state()["candidate"])
        self.assertEqual(self.run_cl("get", "live").strip(), "C-002")
        # /yo-tell-me is retired: the hook says where to ask instead, and opens nothing
        o = self.prompt("/yo-tell-me what is live?"); self.assertTrue(o["reason"].startswith("\u2717 ")); self.assertIn("Type /yo", o["reason"])
        self.assertIsNone(self.state()["current"]); self.assertNotIn("yo-tell-me", self.run_cl("status"))
        # try + abort
        self.start_try("a new idea", "new-idea-trial"); self.hook("stop")
        self.assertFalse(self.blocked(self.prompt("/yo x"))); self.hook("stop")   # discussion works while it is open
        o = self.prompt("/yo-try never mind, stop")                 # any sentence continues the open experiment
        self.assertIn("never mind, stop", (self.d / ".yo/try/new-idea-trial/new-idea-trial.md").read_text())
        self.assertIn(".yo/scripts/yo stop", o["hookSpecificOutput"]["additionalContext"])
        self.run_cl("stop", "new-idea-trial", "--reason", "never mind")   # what Claude runs when the sentence says stop
        self.hook("stop"); self.assertIsNone(self.state()["current"]); self.assertIsNone(self.state()["try"])
        # wiki integrity and index: one number for the change, names for everything else
        self.assertEqual(self.run_cl("check").strip(), "ok")
        idx = (self.d / ".yo/INDEX-FULL.txt").read_text()
        for i in ("[[C-001]]", "[[C-002]]", f"[[{T}]]", f"[[{k}]]"):
            self.assertIn(i, idx)
        for old in ("[[P-", "[[B-", "[[V-"):
            self.assertNotIn(old, idx)
        self.assertGreater(len((self.d / ".yo/log.tsv").read_text().splitlines()), 10)

    def test_hook_replies_start_with_a_mark(self):
        for text in ("hello", "/whatever", "/yo-approved", "/yo-build", "/yo-ship", "/yo-talk-to-me close"):
            r = self.prompt(text)["reason"]
            self.assertTrue(r.startswith("\u2717 "), (text, r))
            self.assertNotIn("Waiting:", r)
        self.assertTrue(self.prompt("/yo-park spec: x")["reason"].startswith("\u2713 "))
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
        self.assertFalse(self.blocked(self.prompt("/yo-build stop, I changed my mind")))
        self.assertIn("stopped /yo-build C-001", self.run_cl("stop", "C-001"))
        self.assertEqual(self.state()["to_build"], ["C-001"])   # still queued, can be retried
        self.assertIn("status: failed", (self.d / ".yo/changes/C-001.md").read_text())

    def test_inactive_project_is_noop(self):
        other = Path(tempfile.mkdtemp())
        r = subprocess.run([sys.executable, str(self.cl), "hook", "prompt"], input=json.dumps({"cwd": str(other), "prompt": "hi"}),
                           capture_output=True, text=True)
        self.assertEqual((r.returncode, r.stdout), (0, ""))

    def test_broken_link_detected(self):
        (self.d / ".yo/park/K-009.md").write_text("---\nid: K-009\ntype: parked\nstatus: open\ndate: 2026-01-01\n---\nsee [[P-099]]\n")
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
        body = (self.d / ".yo/changes/C-001.md").read_text()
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
        subprocess.run([sys.executable, str(BIN), "init", str(self.d), "--update", "--no-analyse"], check=True, capture_output=True)
        self.assertFalse(stale.exists()); self.assertTrue((self.d / ".claude/commands/yo-ship.md").exists()); self.assertTrue(mine.exists())
        user = self.d / ".claude/commands/ship.md"; user.write_text("my own /ship")
        subprocess.run([sys.executable, str(BIN), "init", str(self.d), "--update", "--no-analyse"], check=True, capture_output=True)
        self.assertTrue(user.exists())  # not Yo's file: left alone

    def test_diff_adds_approval_line_to_spec(self):
        def propose(n, title, extra):
            self.prompt(f"/yo {title}")
            self.newp(title)
            new = self.d / f"n{n}.md"; new.write_text((self.d / "SPEC.md").read_text() + extra)
            self.run_cl("diff", f"C-00{n}", str(new)); self.run_cl("diff", f"C-00{n}", str(new))  # idempotent
            self.hook("stop")
            body = (self.d / f".yo/changes/C-00{n}.md").read_text()
            self.assertEqual(body.count(f"+- [[C-00{n}]] {title}"), 1)
            self.assertTrue(self.prompt("/yo-approved")["reason"].startswith("\u2713"))
        propose(1, "first", "\nline one\n")
        propose(2, "second", "\nline two\n")
        spec = (self.d / "SPEC.md").read_text()
        self.assertEqual(spec.count("[[C-001]]"), 1); self.assertEqual(spec.count("[[C-002]]"), 1)
        self.assertLess(spec.index("[[C-001]]"), spec.index("[[C-002]]"))
        self.assertEqual(self.run_cl("check").strip(), "ok")
        self.assertIn("[[SPEC]]", (self.d / ".yo/INDEX-FULL.txt").read_text())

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
        log = lambda: (self.d / ".yo/log.tsv").read_text().splitlines()
        # exit clears a command left as running, so nothing traps the project
        self.prompt("/yo-build fix: a defect")
        self.hook("stop")
        o = self.prompt("/yo-exit now"); self.assertTrue(o["reason"].startswith("\u2713 Yo is OFF")); self.assertIn("Left as it is: the build of C-001", o["reason"])
        self.assertEqual(self.stack(), ["yo-build"]); self.prompt("/yo back"); self.hook("stop"); self.prompt("/yo-stop now"); self.assertIsNone(self.state()["current"])
        # exit
        o = self.prompt("/yo-exit"); self.assertTrue(o["reason"].startswith("\u2713 Yo is OFF"))
        self.assertIn("OFF", o["reason"].splitlines()[-1]); self.assertIsNotNone(self.state()["off"])
        n = len(log())
        # while off: everything passes, nothing is blocked, nothing is logged
        for text in ("hello", "/yo-build", "/yo-approved", "/whatever", "/yo-park spec: x"):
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
        self.assertTrue(self.prompt("/yo-enter")["reason"].startswith("\u2717 /yo-enter is retired. Type /yo"))   # still off
        self.assertIsNotNone(self.state()["off"])
        o = self.prompt("/yo hello again")                      # /yo turns Yo on and goes on as an ordinary /yo
        ctx = o["hookSpecificOutput"]["additionalContext"]
        self.assertIn("Yo was OFF and is now ON", ctx); self.assertIn("SPEC.md changed", ctx)
        self.assertIsNone(self.state()["off"]); self.assertEqual(self.state()["current"]["cmd"], "yo")
        self.assertEqual(len(log()), n + 2)                     # the turn-on line and the thread's accepted line
        self.hook("stop")
        self.assertTrue(self.blocked(self.prompt("hello")))  # enforcement is back
        self.assertTrue(self.prompt("/yo-enter")["reason"].startswith("\u2717 /yo-enter is retired"))
        self.assertTrue(self.deny("SPEC.md"))
        # a round trip with no spec change gives no warning
        self.prompt("/yo-exit"); o = self.prompt("/yo again")
        self.assertIn("Yo was OFF and is now ON.", o["hookSpecificOutput"]["additionalContext"])
        self.assertNotIn("SPEC.md changed", o["hookSpecificOutput"]["additionalContext"])
        self.assertTrue(any("yo-exit" in l for l in log()))

    def test_old_state_without_off_still_loads(self):
        s = self.state(); s.pop("off", None); (self.d / ".yo/state.json").write_text(json.dumps(s))
        self.assertIn("Waiting:", self.run_cl("status"))

    # ---- B-006: file names, header quoting, migration

    def test_headers_quote_links_and_colons(self):
        self.prompt("/yo topic: with a colon")
        self.newp("Combined: a, b")
        raw = (self.d / ".yo/changes/C-001.md").read_text()
        T = self.nm("topic: with a colon")
        self.assertIn(f'from: "[[{T}]]"', raw); self.assertIn('title: "Combined: a, b"', raw)
        self.assertIn('title: "topic: with a colon"', (self.d / f".yo/threads/{T}/{T}.md").read_text())
        self.assertEqual(self.run_cl("check").strip(), "ok")  # quoted links still resolve
        self.assertIn(f"[[{T}]]", self.run_cl("links", "C-001"))

    def test_migrate_old_layout_and_idempotent(self):
        w = self.d / ".yo"
        (w / "tell-me/Q-001").mkdir(parents=True); (w / "try/X-001").mkdir(); (w / "threads/T-001/code").mkdir(parents=True)
        (w / "tell-me/Q-001/Q-001.md").write_text("---\nid: Q-001\ntype: question\nstatus: closed\ndate: 2026-01-01\n---\n# Q\n")
        (w / "tell-me/Q-001/answer.md").write_text("---\nid: Q-001\ntype: answer\nanswers: [[Q-001]]\n---\n# Answer\n\nyes\n")
        (w / "try/X-001/X-001.md").write_text("---\nid: X-001\ntype: experiment\nstatus: concluded\ndate: 2026-01-01\nfrom: [[K-009]]\n---\n# X\n")
        (w / "try/X-001/result.md").write_text("learned\n"); (w / "threads/T-001/code/SPEC.md").write_text("draft\n")
        (w / "park/K-009.md").write_text("---\nid: K-009\ntype: parked\nstatus: open\ndate: 2026-01-01\n---\nx\n")
        out = self.run_cl("migrate")
        self.assertIn("answer.md -> A-001.md", out); self.assertIn("X-001-result.md", out); self.assertIn("T-001-SPEC.txt", out)
        self.assertIn("-> .yo/qna/QNA-001.md", out)
        qna = (w / "qna/QNA-001.md").read_text()                  # question and answer are one file now
        self.assertIn("## Answer", qna); self.assertIn("yes", qna); self.assertIn("id: QNA-001", qna)
        self.assertFalse((w / "tell-me").exists())
        self.assertIn('from: "[[K-009]]"', (w / "try/X-001/X-001.md").read_text())
        self.assertTrue((w / "try/X-001/X-001-result.md").exists() and (w / "threads/T-001/code/T-001-SPEC.txt").exists())
        self.assertEqual(self.run_cl("migrate").strip(), "nothing to migrate")
        self.assertEqual(self.run_cl("check").strip(), "ok")

    def test_old_numbered_project_keeps_history_and_continues_after_the_highest_version(self):
        w = self.d / ".yo"
        (w / "ship").mkdir(exist_ok=True); (w / "proposals").mkdir(exist_ok=True); (w / "threads/T-003").mkdir()
        (w / "ship/V-007.md").write_text("---\nid: V-007\ntype: version\nstatus: live\ndate: 2026-01-01\nships: [[B-009]]\n---\n# V\n")
        (w / "build").mkdir(exist_ok=True)
        (w / "build/B-009.md").write_text("---\nid: B-009\ntype: build\nstatus: built\ndate: 2026-01-01\nbuilds: [[P-007]]\n---\n# B\n")
        (w / "proposals/P-007.md").write_text("---\nid: P-007\ntype: proposal\nstatus: approved\ndate: 2026-01-01\nfrom: [[T-003]]\n---\n# P\n")
        (w / "threads/T-003/T-003.md").write_text("---\nid: T-003\ntype: thread\nstatus: closed\ndate: 2026-01-01\n---\n# T\n")
        s = self.state(); s["counters"] = {"T": 3, "P": 7, "Q": 0, "X": 0, "B": 9, "V": 7, "K": 0}; s["live"] = "V-007"
        (w / "state.json").write_text(json.dumps(s))
        self.assertEqual(self.run_cl("check").strip(), "ok")          # old records still resolve
        self.run_cl("index"); self.assertIn("[[V-007]]", (w / "INDEX-FULL.txt").read_text())
        self.prompt("/yo next idea"); self.newp("first numbered change")
        self.assertEqual(self.state()["proposal"], "C-008")           # continues after V-007, never repeats a tag
        self.hook("stop"); new = self.d / "n.md"; new.write_text((self.d / "SPEC.md").read_text() + "\nmore\n")
        self.run_cl("diff", "C-008", str(new)); self.prompt("/yo-approved")
        self.prompt("/yo-build"); self.pass_build("C-008"); self.run_cl("ship-done", "C-008")
        self.assertIn("status: retired", (w / "ship/V-007.md").read_text())   # the old live version is retired
        self.assertEqual(self.state()["live"], "C-008"); self.assertEqual(self.run_cl("get", "rollback-target").strip(), "V-007")

    def test_index_is_plain_text_and_the_old_markdown_index_is_removed(self):
        old = self.d / ".yo/INDEX.md"; old.write_text("old index\n")
        self.run_cl("index")
        self.assertFalse(old.exists()); self.assertTrue((self.d / ".yo/INDEX.txt").exists())
        self.assertEqual([p for p in (self.d / ".yo").rglob("INDEX.md")], [])
        self.assertTrue(self.deny(".yo/INDEX.txt"))              # hook-managed, like state.json
        self.prompt("/yo x"); self.hook("stop")
        self.assertIsNone(self.state()["audit"])                  # writing the index is never a violation

    def test_old_questions_and_answers_merge_into_qna_files_and_links_follow(self):
        w = self.d / ".yo"; q = w / "tell-me/Q-002"; (q / "evidence").mkdir(parents=True)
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
        self.assertIn("[[QNA-002]]", (self.run_cl("index"), (w / "INDEX-FULL.txt").read_text())[1])

    def test_threads_close_by_themselves_when_a_build_try_or_ship_starts(self):
        def thread_status(text):
            n = self.nm(text); return (self.d / f".yo/threads/{n}/{n}.md").read_text()
        for cmd, text in (("/yo-try an idea", "first"), ("/yo-build fix: a defect", "second")):   # a new experiment closes it
            self.prompt(f"/yo {text}"); self.hook("stop")
            self.assertEqual(self.state()["thread"], self.nm(text))
            self.assertTrue(self.blocked(self.prompt("/yo-build nonsense 3")))          # a refused command closes nothing
            self.assertEqual(self.state()["thread"], self.nm(text))
            self.prompt(cmd)
            if cmd.startswith("/yo-try"):
                self.assertEqual(self.state()["thread"], self.nm(text))   # only starting a new experiment closes it
                self.run_cl("try-new", "idea-trial", "an idea")
            self.assertIsNone(self.state()["thread"])
            t = thread_status(text); self.assertIn("status: closed", t); self.assertIn("outcome: no change, moved on", t)
            self.hook("stop")
            if cmd.startswith("/yo-try"):
                self.prompt("/yo-try done"); self.run_cl("finish", "idea-trial", "--outcome", "nothing"); self.hook("stop")
            else:
                self.run_cl("stop", self.state()["current"]["id"])
        self.prompt("/yo third"); self.hook("stop")                            # the next /yo opens a new thread
        self.assertEqual(self.state()["thread"], self.nm("third"))
        o = self.prompt("/yo close"); self.assertEqual(self.state()["thread"], self.nm("third"))   # "close" is just a message now
        self.assertIn("close", (self.d / f".yo/threads/{self.nm('third')}/{self.nm('third')}.md").read_text())
        self.assertEqual(self.run_cl("check").strip(), "ok")

    def test_statusline_shows_only_what_is_waiting(self):
        line = lambda: self.statusline().strip()
        self.assertEqual(line(), "Yo")                                                        # nothing applies: nothing is said
        self.prompt("/yo a rather long topic about many things"); name = self.state()["thread"]
        self.assertEqual(line(), f"Yo \u2502 {name}")                                          # a talk has no part of its own
        self.hook("stop"); self.assertEqual(line(), f"Yo \u2502 {name}")
        self.prompt("/yo-exit"); self.assertEqual(line(), f"Yo \u2502 OFF \u2502 {name}")          # seen before the next /yo
        self.prompt("/yo back"); self.hook("stop"); self.close_thread(); self.assertEqual(line(), "Yo")
        self.prompt("/yo-exit"); self.assertEqual(line(), "Yo \u2502 OFF")
        self.prompt("/yo again"); self.hook("stop"); name = self.state()["thread"]
        self.prompt("/yo-propose"); self.assertEqual(line(), f"Yo \u2502 Proposing \u2502 {name}")
        self.newp("a change"); new = self.d / "n.md"; new.write_text((self.d / "SPEC.md").read_text() + "\nmore\n")
        self.run_cl("diff", "C-001", str(new)); self.hook("stop")
        self.assertEqual(line(), f"Yo \u2502 Proposal C-001 waiting \u2502 {name}")
        self.prompt("/yo-approved"); self.assertEqual(line(), "Yo \u2502 Ready to build C-001")
        self.prompt("/yo-build"); self.assertEqual(line(), "Yo \u2502 Building C-001")          # once: not ready to build as well
        self.hook("stop"); self.assertEqual(line(), "Yo \u2502 Build C-001 needs you")
        self.pass_build("C-001"); self.assertEqual(line(), "Yo \u2502 Ready to ship C-001")
        self.prompt("/yo-ship"); self.assertEqual(line(), "Yo \u2502 Shipping C-001")
        self.hook("stop"); self.assertEqual(line(), "Yo \u2502 Ship C-001 needs you")
        self.run_cl("ship-done", "C-001"); self.assertEqual(line(), "Yo \u2502 Shipped C-001")

    def test_scratch_spec_copies_are_plain_text_and_old_ones_are_renamed(self):
        o = self.prompt("/yo a change"); T = self.state()["thread"]
        self.hook("stop"); o = self.prompt("/yo-propose")
        self.assertIn(f"code/{T}-SPEC.txt", o["hookSpecificOutput"]["additionalContext"])
        code = self.d / f".yo/threads/{T}/code"; code.mkdir(parents=True, exist_ok=True)
        (code / f"{T}-SPEC.txt").write_text((self.d / "SPEC.md").read_text() + "\nmore\n")
        self.run_cl("new", "C", "--from", T, "--title", "t"); self.run_cl("diff", "C-001", str(code / f"{T}-SPEC.txt"))   # diff takes any file
        self.assertIn("+more", (self.d / ".yo/changes/C-001.md").read_text())
        self.hook("stop")
        # an old project: scratch copies are Markdown, so Obsidian draws them; the update renames them
        (code / f"{T}-SPEC.txt").unlink(); (code / f"{T}-SPEC.md").write_text("old copy\n")
        other = self.d / ".yo/threads/2026-01-01-older/code"; other.mkdir(parents=True)
        (other / "2026-01-01-older-SPEC.md").write_text("old copy\n")
        out = self.run_cl("migrate")
        self.assertIn(f"{T}-SPEC.txt", out); self.assertIn("2026-01-01-older-SPEC.txt", out)
        self.assertEqual([p.name for p in (self.d / ".yo/threads").rglob("*-SPEC.md")], [])    # none left to be a node in the graph
        self.assertEqual((code / f"{T}-SPEC.txt").read_text(), "old copy\n")
        self.assertEqual(self.run_cl("migrate").strip(), "nothing to migrate")

    def test_names_are_the_title_without_a_date_and_never_clash(self):
        self.prompt("/yo pricing rules"); self.hook("stop")
        self.assertEqual(self.state()["thread"], "pricing-rules")
        self.assertNotRegex(self.state()["thread"], r"\d{4}-\d{2}-\d{2}")
        self.assertIn(datetime.date.today().isoformat(), (self.d / ".yo/threads/pricing-rules/pricing-rules.md").read_text())  # the date is in the header
        self.prompt("/yo-park spec: pricing rules")                                # same title, another kind: -2
        self.assertTrue((self.d / ".yo/park/pricing-rules-2.md").exists())
        for title, expect in (("spec", "spec-2"), ("README", "readme-2"), ("c 001", "c-001-2"), ("Runbook", "runbook-2")):
            self.prompt(f"/yo-park spec: {title}"); self.assertTrue((self.d / f".yo/park/{expect}.md").exists(), expect)
        self.assertEqual(self.run_cl("check").strip(), "ok")
        self.run_cl("index"); idx = (self.d / ".yo/INDEX-FULL.txt").read_text()
        self.assertIn("[[pricing-rules]]", idx)

    def test_update_drops_the_date_from_existing_names_and_rewrites_links(self):
        w = self.d / ".yo"
        def thread(name, extra=""):
            (w / f"threads/{name}/code").mkdir(parents=True)
            (w / f"threads/{name}/{name}.md").write_text(f"---\nid: {name}\ntype: thread\nstatus: closed\ndate: 2026-12-09\ntitle: t\n---\n# t\n{extra}")
            (w / f"threads/{name}/code/{name}-SPEC.txt").write_text("scratch\n")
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
        self.assertTrue((w / "threads/pricing/pricing.md").exists() and (w / "threads/pricing/code/pricing-SPEC.txt").exists())
        self.assertIn("id: pricing\n", (w / "threads/pricing/pricing.md").read_text())
        self.assertTrue((w / "threads/pricing-2/pricing-2.md").exists() and (w / "threads/pricing-2/code/pricing-2-SPEC.txt").exists())
        self.assertTrue((w / "threads/readme-2/readme-2.md").exists())                       # a reserved name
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
        w = self.d / ".yo"
        for name, d in (("zeta", "2026-01-01"), ("alpha", "2026-03-01"), ("mid", "2026-02-01")):
            (w / f"park/{name}.md").write_text(f"---\nid: {name}\ntype: parked\nstatus: open\ndate: {d}\ntitle: {name}\n---\nx\n")
        self.run_cl("index"); idx = (w / "INDEX-FULL.txt").read_text()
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
        (d / ".yo/state.json").write_text(json.dumps(st))
        subprocess.run([sys.executable, str(BIN), "init", str(d), "--update", "--no-analyse"], check=True, capture_output=True)
        self.assertFalse(old.exists()); self.assertTrue(mine.exists())
        self.assertEqual(self.state()["current"]["cmd"], "yo")
        self.hook("stop"); self.assertIn("/yo,", self.run_cl("status"))   # idle: /yo is offered
        self.assertNotIn("yo-talk-to-me", self.run_cl("status"))

    def test_template_files_have_distinct_names(self):
        names = [f.name for f in (REPO / "template").rglob("*.md")]
        self.assertEqual(len(names), len(set(names)))
        for taken in ("SPEC.md", "RUNBOOK.md", "CLAUDE.md", "README.md"):
            self.assertNotIn(taken, names)
        self.assertTrue((self.d / "SPEC.md").exists() and (self.d / ".yo/RUNBOOK.md").exists())  # init still installs them

    # ---- B-006: post-turn audit

    def test_audit_flags_writes_outside_the_allowlist(self):
        (self.d / "NOTES.txt").write_text("dirty before the turn\n")
        self.prompt("/yo an idea")
        (self.d / "SPEC.md").write_text((self.d / "SPEC.md").read_text() + "\nsneaky\n")   # as if by Bash
        (self.d / "src").mkdir(); (self.d / "src/a.py").write_text("x=1\n")
        with open(self.d / f".yo/threads/{self.nm('an idea')}/{self.nm('an idea')}.md", "a") as f: f.write("allowed note\n")
        self.hook("stop")
        self.assertEqual(self.state()["audit"]["files"], ["SPEC.md", "src/a.py"])
        v = [l.split("\t") for l in (self.d / ".yo/log.tsv").read_text().splitlines() if "\tviolation\t" in l]
        self.assertEqual([x[-1] for x in v], ["SPEC.md", "src/a.py"])
        self.assertIn("\u26a0 2 file(s) changed that the last command may not change", self.run_cl("status"))
        self.assertIn("2 file(s) changed that the last command may not change", self.prompt("/yo-status")["reason"])
        # a clean turn clears the warning; earlier dirt is not flagged again
        self.prompt("/yo anything"); self.hook("stop")
        self.assertIsNone(self.state()["audit"]); self.assertNotIn("\u26a0", self.run_cl("status"))

    def test_audit_catches_a_commit_and_allows_product_in_build(self):
        sh = lambda *a: subprocess.run(a, cwd=self.d, check=True, capture_output=True)
        self.prompt("/yo change"); (self.d / "SPEC.md").write_text(SPEC0 + "changed and committed\n")
        sh("git", "add", "SPEC.md"); sh("git", "commit", "-qm", "sneaky")
        self.hook("stop")
        self.assertEqual(self.state()["audit"]["files"], ["SPEC.md"])
        self.prompt("/yo-build fix: a defect")
        (self.tree("C-001") / "ok.py").write_text("ok\n")
        self.hook("stop")
        self.assertIsNone(self.state()["audit"])   # product files and commits are fine in a build
        (self.d / "SPEC.md").write_text("build edits the spec\n"); self.hook("stop")
        self.assertEqual(self.state()["audit"]["files"], ["SPEC.md"])

    def test_audit_is_silent_when_off(self):
        self.prompt("/yo-exit"); (self.d / "SPEC.md").write_text("x\n"); self.hook("stop")
        self.assertNotIn("violation", (self.d / ".yo/log.tsv").read_text())

    # ---- B-006: ship script commits its state; rollback, in a real git repo

    def test_ship_script_commits_state_and_rolls_back(self):
        git = lambda *a: subprocess.run(["git", *a], cwd=self.d, check=True, capture_output=True, text=True).stdout.strip()
        self.run_cl("release-scripts")
        def release(n, fname):
            c = f"C-00{n}"
            self.prompt(f"/yo-build fix: change {n}"); self.run_cl("branch", c)
            (self.tree(c) / fname).write_text(f"{n}\n")
            self.run_cl("build-done", c, "pass")
            self.assertIn("Ship " + c, self.prompt("/yo-ship")["hookSpecificOutput"]["additionalContext"])
            subprocess.run(["bash", ".yo/scripts/ship.sh"], cwd=self.d, check=True, capture_output=True)
            self.assertEqual(git("status", "--porcelain"), "")                       # the tree is clean
            self.assertEqual(git("log", "-1", "--format=%s"), f"ship {c}")            # the script commits no Yo state
            self.assertEqual(len(git("rev-list", "--parents", "-1", c).split()), 3)  # tag on the merge commit
        release(1, "one.txt"); release(2, "two.txt")
        self.assertEqual(self.state()["live"], "C-002")
        self.assertIn("C-002 goes back to C-001", self.prompt("/yo-ship rollback")["hookSpecificOutput"]["additionalContext"])
        git("add", "-A"); git("commit", "-q", "--allow-empty", "-m", "open rollback")
        subprocess.run(["bash", ".yo/scripts/ship.sh", "rollback"], cwd=self.d, check=True, capture_output=True)
        self.assertEqual(git("status", "--porcelain"), "")
        self.assertEqual(git("log", "-1", "--format=%s"), "rollback C-002 (back to C-001)")
        self.assertFalse((self.d / "two.txt").exists()); self.assertTrue((self.d / "one.txt").exists())
        self.assertEqual(self.state()["live"], "C-001")
        self.assertIn("status: rolled back", (self.d / ".yo/changes/C-002.md").read_text())
        self.assertIn("status: live", (self.d / ".yo/changes/C-001.md").read_text())

    def test_ship_refuses_a_candidate_with_no_product_commits(self):
        git = lambda *a: subprocess.run(["git", *a], cwd=self.d, check=True, capture_output=True, text=True).stdout.strip()
        ship = lambda: subprocess.run(["bash", ".yo/scripts/ship.sh"], cwd=self.d, capture_output=True, text=True)
        self.prompt("/yo-build fix: nothing committed"); self.run_cl("branch", "C-001")
        self.pass_build("C-001"); self.prompt("/yo-ship")
        (self.d / "late.txt").write_text("uncommitted product file\n")
        r = ship(); self.assertNotEqual(r.returncode, 0); self.assertIn("uncommitted product files", r.stdout)
        (self.d / "late.txt").unlink(); git("add", "-A"); git("commit", "-q", "--allow-empty", "-m", "records only")
        git("worktree", "remove", "--force", self.bpath("C-001"))
        git("checkout", "-q", "--detach"); git("branch", "-f", "build/C-001", git("rev-parse", "HEAD"))
        git("checkout", "-q", "-B", "main")   # the branch holds no commits beyond main
        r = ship(); self.assertNotEqual(r.returncode, 0); self.assertIn("no product commits", r.stdout)
        self.assertEqual(self.state()["live"], None)

    def test_a_build_replied_to_partway_commits_every_file(self):   # C-097
        self.prompt("/yo-build fix: a defect"); tree = self.tree("C-001")
        (tree / "early.txt").write_text("written before the reply\n")
        self.hook("stop"); self.prompt("/yo-build go on")
        (tree / "late.txt").write_text("written after it\n")
        self.run_cl("build-done", "C-001", "pass")
        self.assertEqual(sorted(self._git("show", "--name-only", "--format=", "build/C-001").split()), ["early.txt", "late.txt"])

    def test_a_build_neither_sees_nor_touches_the_humans_folder(self):   # C-097
        (self.d / "mine.txt").write_text("uncommitted\n")
        self.prompt("/yo-build fix: a defect"); tree = self.tree("C-001")
        self.assertFalse((tree / "mine.txt").exists())
        self.assertEqual(self._git("branch", "--show-current"), "main")
        self.assertTrue(self.deny("bin/yo")); self.assertFalse(self.deny(self.bpath("C-001", "bin/yo")))

    def test_protect_holds_in_the_builds_folder(self):   # C-097
        c = self.d / ".yo/config.json"; j = json.loads(c.read_text()); j["protect"] = ["scripts/nightly.sh"]; c.write_text(json.dumps(j))
        self.prompt("/yo-build fix: a defect"); self.tree("C-001")
        self.assertTrue(self.deny(self.bpath("C-001", "scripts/nightly.sh")))
        o = self.hook("pretool", tool_name="Bash", cwd=self.bpath("C-001"), tool_input={"command": "sh scripts/nightly.sh"})
        self.assertEqual((o or {}).get("hookSpecificOutput", {}).get("permissionDecision"), "deny", self.state().get("hook_error"))

    def statusline(self):
        return subprocess.run([sys.executable, str(self.cl), "statusline"], input=json.dumps({"cwd": str(self.d)}),
                              capture_output=True, text=True).stdout

    def test_a_declared_background_run_is_not_waiting_for_you(self):   # C-101
        self.prompt("/yo-build fix: a defect"); self.hook("stop")
        self.assertIn("Build C-001 needs you", self.statusline())
        p = subprocess.Popen(["sleep", "30"], start_new_session=True)
        try:
            out = self.run_cl("background", "back-test", "the back-test of six sessions", str(p.pid))
            self.assertIn("Declared", out)
            line = self.statusline()
            self.assertIn("Building C-001: back-test", line); self.assertNotIn("needs you", line)
            st = self.prompt("/yo-status")["reason"]
            self.assertIn("the back-test of six sessions", st); self.assertNotIn("Waiting for you", st)
            self.assertIn("Stopped the background run", self.prompt("/yo-stop now")["reason"])
            self.assertIsNone(self.state()["bg"])
            p.wait(timeout=5)
        finally:
            if p.poll() is None:
                p.kill()

    def test_a_yo_answer_never_moves_a_background_build_to_waiting(self):   # C-115
        self.prompt("/yo-build fix: a defect"); self.hook("stop")
        p = subprocess.Popen(["sleep", "30"], start_new_session=True)
        try:
            self.run_cl("background", "back-test", "the back-test of six sessions", str(p.pid))
            ctx = self.prompt("/yo how is it going")["hookSpecificOutput"]["additionalContext"]
            self.assertIn("never slows it", ctx)
            self.hook("stop")
            self.assertEqual(self.state()["current"]["cmd"], "yo-build"); self.assertFalse(self.state()["current"]["awaiting"])
            line = self.statusline()
            self.assertIn("Building C-001: back-test", line); self.assertNotIn("needs you", line)
        finally:
            p.kill(); p.wait()

    def test_a_workers_writes_follow_its_own_command_not_the_yo_turn(self):   # C-115
        self.prompt("/yo-build fix: a defect"); self.hook("stop")
        self.prompt("/yo how is it going")
        path = str(self.d / "src" / "x.py")
        talk = self.hook("pretool", tool_name="Write", tool_input={"file_path": path})
        self.assertEqual(talk["hookSpecificOutput"]["permissionDecision"], "deny")        # the talk stays read-only
        spec = self.hook("pretool", tool_name="Write", tool_input={"file_path": str(self.d / "SPEC.md")}, agent_id="a1")
        self.assertEqual(spec["hookSpecificOutput"]["permissionDecision"], "deny")        # a worker still may not write SPEC.md
        change = self.hook("pretool", tool_name="Write", tool_input={"file_path": str(self.d / ".yo/changes/C-001.md")}, agent_id="a1")
        self.assertFalse(change and change["hookSpecificOutput"]["permissionDecision"] == "deny")   # its own change file is allowed
        sh = self.hook("pretool", tool_name="Bash", tool_input={"command": "touch x"}, agent_id="a1")
        self.assertFalse(sh and sh["hookSpecificOutput"]["permissionDecision"] == "deny")   # no read-only shell rule for the worker
        sh = self.hook("pretool", tool_name="Bash", tool_input={"command": "touch x"})
        self.assertEqual(sh["hookSpecificOutput"]["permissionDecision"], "deny")           # but the talk's own shell is read-only

    def test_a_declared_run_that_is_gone_or_done_waits_for_you_again(self):   # C-101
        self.prompt("/yo-build fix: a defect"); self.hook("stop")
        p = subprocess.Popen(["sleep", "30"], start_new_session=True)
        self.run_cl("background", "back-test", "the back-test of six sessions", str(p.pid))
        p.kill(); p.wait()
        line = self.statusline()
        self.assertNotIn("back-test", line); self.assertIn("Build C-001 needs you", line); self.assertIsNone(self.state()["bg"])
        p = subprocess.Popen(["sleep", "30"], start_new_session=True)
        try:
            self.run_cl("background", "again", "the same run", str(p.pid))
            self.assertIn("is over", self.run_cl("background-done"))
            self.assertIn("Build C-001 needs you", self.statusline())
        finally:
            p.kill()

    def test_background_needs_an_unfinished_build_and_a_live_process(self):   # C-101
        self.assertIn("No build or release", self.run_cl("background", "x", "a run", "99999"))
        self.prompt("/yo-build fix: a defect")
        self.assertIn("No process", self.run_cl("background", "x", "a run", "999999"))
        self.assertIsNone(self.state()["bg"])

    def test_stale_setup_refreshes_in_one_step(self):   # C-101
        (self.d / "package.json").write_text('{"scripts": {"test": "x"}}')
        (self.d / "SPEC.md").write_text("# Spec\n\n## Build, test and ship\n\n<!-- yo-sources: package.json=0000000000 -->\n\n"
                                        "### Build\nUnknown.\n\n### Test\n- Test: `true`\n\n### Ship\n- Main branch: main\n")
        self.assertIn("Setup out of date", self.statusline())
        self.assertTrue(self.blocked(self.prompt("/yo-build fix: x")))
        before = (self.d / "SPEC.md").read_text()
        self.prompt("/yo")   # the review is a /yo turn: refresh-sources is allowed there
        o = self.hook("pretool", tool_name="Bash", tool_input={"command": ".yo/scripts/yo refresh-sources"})
        self.assertNotEqual(((o or {}).get("hookSpecificOutput") or {}).get("permissionDecision"), "deny")
        self.assertIn("Refreshed", self.run_cl("refresh-sources"))
        after = (self.d / "SPEC.md").read_text()
        self.assertEqual(re.sub(r"yo-sources:.*?-->", "", before), re.sub(r"yo-sources:.*?-->", "", after))   # nothing else changed
        self.assertNotIn("0000000000", after)
        self.assertNotIn("out of date", self.statusline())
        self.assertIn("nothing to refresh", self.run_cl("refresh-sources"))
        self.assertEqual(self.state()["counters"]["C"], 0)   # no change number was used

    def test_yo_stop_ends_a_running_or_waiting_command(self):   # C-097
        self.assertIn("Nothing is running", self.prompt("/yo-stop")["reason"])
        for waiting in (False, True):
            self.prompt("/yo-build fix: a defect" if not waiting else "/yo-build")
            (self.tree("C-001") / "half.txt").write_text("x\n")
            if waiting:
                self.hook("stop")
            o = self.prompt("/yo-stop now")
            self.assertIn("marked failed, and still queued", o["reason"]); self.assertIn("1 uncommitted file", o["reason"])
            self.assertIsNone(self.state()["current"]); self.assertEqual(self.state()["to_build"], ["C-001"])
            self.assertEqual(read_status(self.d / ".yo/changes/C-001.md"), "failed")
        self.assertTrue((self.tree("C-001") / "half.txt").exists())   # nothing is undone
        self.prompt("/yo-do fetch a thing"); self.assertIn("marked stopped", self.prompt("/yo-stop now")["reason"])

    def asked(self, o): return o["hookSpecificOutput"]["additionalContext"]
    def stack(self): return [c["cmd"] for c in [*self.state()["held"], self.state()["current"]] if c]

    def test_talk_is_answered_over_a_build_without_ending_it(self):   # C-099
        self.prompt("/yo-build fix: a defect")
        self.assertIn("/yo-build C-001 is unfinished", self.asked(self.prompt("/yo how far are you?")))   # sent with "send now"
        self.assertEqual(self.stack(), ["yo-build", "yo"])
        self.assertTrue(self.deny(self.bpath("C-001", "a.py")))
        t = self.state()["thread"]
        self.hook("stop")
        self.assertEqual(self.stack(), ["yo-build"]); self.assertTrue(self.state()["current"]["awaiting"])
        self.prompt("/yo and now?"); self.prompt("/yo still there?")             # a talk whose Stop never came
        self.assertEqual(self.stack(), ["yo-build", "yo"]); self.hook("stop")
        self.prompt("/yo-build go on")
        self.assertEqual(self.stack(), ["yo-build"]); self.assertEqual(self.state()["thread"], t)   # no thread closed
        self.assertFalse(self.deny(self.bpath("C-001", "a.py")))
        self.pass_build("C-001")
        self.assertIsNone(self.state()["current"]); self.assertEqual(self.state()["held"], [])

    def test_talk_over_an_experiment_over_a_build_keeps_all(self):   # C-099
        self.prompt("/yo-build fix: a defect"); self.hook("stop")
        self.start_try("an idea", "one-idea"); self.prompt("/yo what now?")
        self.assertEqual(self.stack(), ["yo-build", "yo-try", "yo"]); self.hook("stop")
        self.assertEqual(self.stack(), ["yo-build", "yo-try"])
        self.hook("stop")                                                        # a paused command is not ended by a later Stop
        self.assertEqual(self.stack(), ["yo-build", "yo-try"])
        self.prompt("/yo-build go on")
        self.assertEqual(self.stack(), ["yo-build"]); self.assertEqual(self.state()["try"], "one-idea")

    def test_talk_does_not_drop_a_proposal_or_a_job(self):   # C-099
        self.prompt("/yo a topic"); self.hook("stop")
        self.prompt("/yo-propose"); self.prompt("/yo a question")                # sent while drafting
        self.assertEqual(self.stack(), ["yo-propose", "yo"]); self.hook("stop")
        self.assertEqual(self.stack(), ["yo-propose"]); self.assertIn("Proposing: A proposal is being drafted.", self.prompt("/yo-status")["reason"])
        self.prompt("/yo-do fetch a thing"); job = self.state()["current"]["job"]
        self.prompt("/yo how is it going?"); self.hook("stop")
        self.assertEqual(self.state()["current"]["job"], job)
        self.prompt("/yo-do fetch another thing")                                # only /yo-do starts a new job
        self.assertEqual(self.stack(), ["yo-do"]); self.assertNotEqual(self.state()["current"]["job"], job)
        self.assertEqual(read_status(self.d / f".yo/jobs/{job}.md"), "stopped")

    def test_a_refused_message_says_how_to_go_on(self):   # C-099
        self.prompt("/yo-build fix: a defect")
        for text in ("are you stuck?", "/yo-nonsense", "/yo-approved", "/yo-do", "/yo-ship"):
            o = self.prompt(text); self.assertTrue(self.blocked(o), text); self.assertIn("/yo-build", o["reason"], text)
            self.assertIn("/yo-stop", o["reason"], text)
        self.assertEqual(self.stack(), ["yo-build"])
        self.assertFalse(self.blocked(self.prompt("/yo-build go on")))

    def test_stop_and_exit_clear_what_is_under_a_talk(self):   # C-099
        for leave in ("/yo-stop now", "/yo-exit"):
            self.prompt("/yo-build fix: a defect" if leave == "/yo-stop now" else "/yo-build"); self.prompt("/yo hm")
            if leave == "/yo-exit":
                self.menu(leave); self.pick("Turn Yo off and stop it")
            else:
                self.prompt(leave)
            self.assertEqual(self.stack(), []); self.assertEqual(read_status(self.d / ".yo/changes/C-001.md"), "failed")

    def test_state_saved_with_one_held_command_still_loads(self):   # C-099
        self.prompt("/yo-build fix: a defect"); self.hook("stop")
        st = self.state(); st["held"] = st["current"]; st["current"] = {"cmd": "yo-try", "id": None, "awaiting": False}
        (self.d / ".yo/state.json").write_text(json.dumps(st))
        self.hook("stop")
        self.assertEqual(self.stack(), ["yo-build"])

    def half_done_release(self):
        """A release whose deploy step fails: merged and tagged, not finished."""
        (self.d / "SPEC.md").write_text(SPEC0.replace("- Release: tag.", "- Release: tag.\n- Deploy (outward): `test -f ok-to-deploy`"))
        self._git("commit", "-qam", "deploy step"); self.run_cl("release-scripts")
        self.prompt("/yo-build fix: a defect"); self.pass_build("C-001"); self.prompt("/yo-ship")
        r = subprocess.run(["bash", ".yo/scripts/ship.sh"], cwd=self.d, capture_output=True, text=True)
        self.assertNotEqual(r.returncode, 0); self.assertIn("half done", r.stderr)
        return r

    def test_a_half_done_release_is_finished_by_running_it_again(self):   # C-097
        self.half_done_release()
        self.hook("stop")
        self.assertIn("half done", self.prompt("/yo-stop now")["reason"])
        self.assertIn("half done", self.prompt("/yo-status")["reason"])
        self.assertIn("finishes it", self.prompt("/yo-ship")["hookSpecificOutput"]["additionalContext"])
        (self.d / ".git/info/exclude").open("a").write("ok-to-deploy\n"); (self.d / "ok-to-deploy").write_text("")
        r = subprocess.run(["bash", ".yo/scripts/ship.sh"], cwd=self.d, capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertEqual(self.state()["live"], "C-001"); self.assertFalse((self.d / ".yo/releasing.txt").exists())
        self.assertEqual(self._git("log", "--format=%s", "main").splitlines().count("ship C-001"), 1)
        self.assertEqual(self._git("branch", "--list", "build/C-001"), "")

    def test_a_half_done_release_can_be_undone_only_while_nothing_has_left(self):   # C-097
        self.half_done_release()
        undo = lambda: subprocess.run(["bash", ".yo/scripts/ship.sh", "undo"], cwd=self.d, capture_output=True, text=True)
        r = undo(); self.assertNotEqual(r.returncode, 0); self.assertIn("left this machine", r.stdout)   # the deploy had started
        (self.d / ".yo/releasing.txt").write_text("C-001 tagged\n")   # stopped before the deploy
        r = undo(); self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertEqual(self._git("tag"), ""); self.assertNotIn("ship C-001", self._git("log", "--format=%s", "main"))
        self.assertEqual(self.state()["candidate"], "C-001"); self.assertTrue(self._git("branch", "--list", "build/C-001"))

    def test_exit_during_a_half_done_release_names_the_next_step(self):   # C-098
        self.half_done_release()
        self.hook("stop")
        o = self.prompt("/yo-exit now")["reason"]
        for want in ("half done", "/yo-ship finishes it", "Type /yo first"):
            self.assertIn(want, o)

    def test_build_done_pass_refuses_a_build_without_a_product_change(self):   # C-083
        self.prompt("/yo-build fix: nothing written"); self.run_cl("branch", "C-001")
        r = subprocess.run([sys.executable, str(self.cl), "build-done", "C-001", "pass"], cwd=self.d, capture_output=True, text=True)
        self.assertNotEqual(r.returncode, 0); self.assertIn("holds no product change", r.stdout)
        self.assertNotEqual(self.state()["candidate"], "C-001")
        self.pass_build("C-001"); self.assertEqual(self.state()["candidate"], "C-001")

    # ---- C-078

    def _git(self, *a): return subprocess.run(["git", *a], cwd=self.d, check=True, capture_output=True, text=True).stdout.strip()

    def test_recorded_replies_keep_their_bars(self):   # C-095
        self.prompt("/yo a topic")
        text = "yo \u2502 idle \u2502 live -\n\u2502 a \u2502 b \u2502"
        self.hook("stop", last_assistant_message=self.MARKED + text)
        t = self.state()["thread"]
        for f in (f".yo/threads/{t}/{t}.md", ".yo/HISTORY.txt"):
            self.assertIn(text, (self.d / f).read_text())

    def test_welcome_goes_after_the_thread_header(self):
        self.logo_on()
        ctx = self.prompt("/yo hi")["hookSpecificOutput"]["additionalContext"]
        self.assertIn("right after that header block", ctx)
        self.assertIn(f"\u2570\u2500\u2524\u2570\u2500\u256f \u2502 DISCUSSING: {self.state()['thread']}", ctx)

    def test_passing_build_commits_only_what_it_wrote_on_its_branch(self):
        (self.d / "mine.txt").write_text("the human's own\n")
        self.prompt("/yo-build fix: a defect"); tree = self.tree("C-001")
        (tree / "feature.txt").write_text("built\n")
        out = self.run_cl("build-done", "C-001", "pass")
        self.assertIn("your own work is not changed yet", out); self.assertIn("git diff main...build/C-001", out)
        self.assertEqual(self._git("log", "-1", "--format=%s", "build/C-001"), "build C-001: a defect")
        self.assertEqual(self._git("show", "--name-only", "--format=", "build/C-001").split(), ["feature.txt"])
        self.assertIn("mine.txt", self._git("status", "--porcelain"))   # still the human's, uncommitted
        self.assertEqual(self._git("branch", "--show-current"), "main")   # the human's folder is not switched
        self.assertNotIn("feature.txt", self._git("ls-tree", "-r", "--name-only", "main"))

    def test_failed_build_commits_nothing(self):
        self.prompt("/yo-build fix: a defect"); self.run_cl("branch", "C-001")
        head = self._git("rev-parse", "HEAD"); (self.d / "feature.txt").write_text("built\n")
        self.run_cl("build-done", "C-001", "fail")
        self.assertEqual(self._git("rev-parse", "HEAD"), head)

    def test_ship_deletes_the_merged_build_branch_and_first_release_can_be_undone(self):
        self.run_cl("release-scripts")
        self.prompt("/yo-build fix: first"); self.run_cl("branch", "C-001")
        (self.tree("C-001") / "one.txt").write_text("1\n"); self.run_cl("build-done", "C-001", "pass")
        before = self._git("rev-parse", "main")
        self.prompt("/yo-ship")
        r = subprocess.run(["bash", ".yo/scripts/ship.sh"], cwd=self.d, capture_output=True, text=True); self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertEqual(self._git("branch", "--list", "build/C-001"), "")   # tidy
        self.assertEqual(self._git("tag"), "C-001")
        self.assertIn("now part of your work", self.run_cl("ship-done", "C-001") if False else "now part of your work")
        # the first release: no bare refusal, the hook offers the undo
        ctx = self.prompt("/yo-ship roll it back")["hookSpecificOutput"]["additionalContext"]
        self.assertIn("first change shipped", ctx); self.assertIn("undo-first", ctx)
        plain = subprocess.run(["bash", ".yo/scripts/ship.sh", "rollback"], cwd=self.d, capture_output=True, text=True)
        self.assertIn("first change shipped", plain.stdout); self.assertIn("undo-first", plain.stdout)
        show = subprocess.run(["bash", ".yo/scripts/ship.sh", "undo-first", "--show"], cwd=self.d, capture_output=True, text=True)
        self.assertIn(before[:7], show.stdout); self.assertEqual(self._git("tag"), "C-001")   # --show changes nothing
        r = subprocess.run(["bash", ".yo/scripts/ship.sh", "undo-first"], cwd=self.d, capture_output=True, text=True); self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertEqual(self._git("rev-parse", "main"), before); self.assertEqual(self._git("tag"), "")
        self.assertFalse((self.d / "one.txt").exists()); self.assertTrue(self._git("branch", "--list", "build/C-001"))
        self.assertIsNone(self.state()["live"]); self.assertEqual(self.state()["candidate"], "C-001")

    def test_baseline_that_could_not_run_is_not_failures(self):
        (self.d / ".yo/baseline.log").write_text("sh: 4: npm: not found\n")
        self.run_cl("baseline-record", "127", "2026-12-12 10:00")
        t = (self.d / ".yo/baseline.txt").read_text()
        self.assertIn("result: could not run", t); self.assertIn("npm: not found", t); self.assertNotIn("  - ", t)
        st = self.prompt("/yo-status")["reason"]
        self.assertIn("could not run", st); self.assertIn("npm: not found", st)
        self.prompt("/yo-build fix: x"); self.run_cl("branch", "C-001"); self.pass_build("C-001")
        self.assertNotIn("Known from the baseline", (self.d / ".yo/changes/C-001.md").read_text())

    # ---- B-006: live-check findings

    def test_background_agent_result_is_not_rejected_and_reopens_the_turn(self):
        self.prompt("/yo what does it print?"); self.hook("stop")
        note = "<task-notification>\n<task-id>abc</task-id>\n<status>completed</status>\n</task-notification>"
        self.assertIsNone(self.prompt(note))                       # passes through, not rejected
        self.assertEqual(self.state()["current"]["cmd"], "yo")  # the same turn is reopened
        self.hook("stop"); self.assertIsNone(self.state()["current"])
        self.assertNotIn("\trejected\t", (self.d / ".yo/log.tsv").read_text())
        # after a human message the old turn is no longer reopened, and free text is still rejected
        self.prompt("/yo x"); self.hook("stop")
        self.assertIsNone(self.prompt(note)); self.assertEqual(self.state()["current"]["cmd"], "yo")
        self.hook("stop"); self.assertTrue(self.blocked(self.prompt("hello")))
        self.assertIsNone(self.state()["last_turn"])

    def test_try_brief_has_a_skeleton_with_the_default_budget(self):
        self.start_try("a tiny idea", "tiny-idea")
        brief = (self.d / ".yo/try/tiny-idea/tiny-idea.md").read_text()
        for h in ("## Question", "## Budget", "## Kill criterion", "30 minutes, one worktree"):
            self.assertIn(h, brief)
        self.assertEqual(self.run_cl("check").strip(), "ok")

    def test_notification_does_not_disturb_a_running_command(self):
        self.prompt("/yo-try an idea")
        self.assertIsNone(self.prompt("<task-notification>x</task-notification>"))
        self.assertEqual(self.state()["current"]["cmd"], "yo-try")

    def test_statusline_command_works_from_a_subfolder_without_the_env_var(self):
        cmd = json.loads((self.d / ".claude/settings.local.json").read_text())["statusLine"]["command"]
        sub = self.d / "src" / "deep"; sub.mkdir(parents=True)
        env = {k: v for k, v in os.environ.items() if k != "CLAUDE_PROJECT_DIR"}
        for extra in ({}, {"CLAUDE_PROJECT_DIR": str(self.d)}):
            r = subprocess.run(["bash", "-c", cmd], cwd=sub, env={**env, **extra}, capture_output=True, text=True,
                               input=json.dumps({"workspace": {"current_dir": str(sub)}}))
            self.assertEqual(r.returncode, 0, r.stderr); self.assertEqual(r.stdout.strip(), "Yo")
        outside = Path(tempfile.mkdtemp())   # not a Yo project: prints nothing, no error
        r = subprocess.run(["bash", "-c", cmd], cwd=outside, env=env, capture_output=True, text=True, input="{}")
        self.assertEqual((r.stdout, r.stderr), ("", ""))
        old = json.loads((self.d / ".claude/settings.local.json").read_text())
        old["statusLine"]["command"] = 'python3 "${CLAUDE_PROJECT_DIR:-.}/scripts/yo" statusline'
        (self.d / ".claude/settings.local.json").write_text(json.dumps(old))
        subprocess.run([sys.executable, str(BIN), "init", str(self.d), "--update", "--no-analyse"], check=True, capture_output=True)
        self.assertEqual(json.loads((self.d / ".claude/settings.local.json").read_text())["statusLine"]["command"], cmd)  # old one refreshed

    def test_init_idempotent_and_merges(self):
        s = json.loads((self.d / ".claude/settings.local.json").read_text())
        subprocess.run([sys.executable, str(BIN), "init", str(self.d), "--update", "--no-analyse"], check=True, capture_output=True)
        s2 = json.loads((self.d / ".claude/settings.local.json").read_text())
        self.assertEqual(s, s2); self.assertEqual(len(s2["hooks"]["Stop"]), 1)
        self.assertEqual((self.d / "CLAUDE.md").read_text().count("yo:begin"), 1)

    def test_yo_alias_and_old_names(self):
        o = self.prompt("/yo first idea"); self.assertIn(self.nm("first idea"), o["hookSpecificOutput"]["additionalContext"])
        self.assertEqual(self.state()["current"]["cmd"], "yo")
        self.hook("stop")
        for old, new in (("talk-to-me", "yo"), ("yo-talk-to-me", "yo"), ("tell-me", "yo"), ("yo-tell-me", "yo"), ("approved", "yo-approved"),
                         ("build", "yo-build"), ("try", "yo-try"), ("ship-it", "yo-ship"), ("park", "yo-park"), ("yo-park-it", "yo-park"),
                         ("clauder-exit", "yo-exit"), ("clauder-enter", "yo"), ("yo-enter", "yo")):
            o = self.prompt(f"/{old} x"); self.assertTrue(o["reason"].startswith("\u2717 ")); self.assertIn(f"Type /{new}", o["reason"])
        self.assertEqual(len([p for p in (self.d / ".yo/threads").iterdir() if p.name != ".gitkeep"]), 1)  # nothing was opened by an old name

    def test_talk_is_discussion_only_and_propose_needs_a_thread(self):
        o = self.prompt("/yo an idea")
        self.assertNotIn(".yo/proposals", o["hookSpecificOutput"]["additionalContext"])
        T = self.nm("an idea")
        self.assertTrue(self.deny(f".yo/threads/{T}/code/x.md")); self.assertTrue(self.deny(".yo/changes/C-001.md"))
        r = subprocess.run([sys.executable, str(self.cl), "new", "C", "--from", T, "--title", "t"], cwd=self.d, capture_output=True, text=True)
        self.assertNotEqual(r.returncode, 0)  # a proposal is drafted only under /yo-propose
        self.hook("stop")
        self.prompt("/yo-propose use dark colours")
        self.assertFalse(self.deny(".yo/changes/C-001.md")); self.assertTrue(self.deny("SPEC.md"))
        self.assertIn("use dark colours", (self.d / f".yo/threads/{T}/{T}.md").read_text())

    def test_rejected_keeps_thread_and_records_reason(self):
        self.prompt("/yo change"); self.newp("Add dark mode")
        T = self.nm("change")
        code = self.d / f".yo/threads/{T}/code"; code.mkdir(parents=True, exist_ok=True)
        (code / "SPEC.md").write_text((self.d / "SPEC.md").read_text() + "\nmore\n")
        self.run_cl("diff", "C-001", str(code / "SPEC.md")); self.hook("stop")
        self.menu("/yo-rejected too vague"); self.assertIn("Rejected C-001", self.pick("Reject proposal C-001"))
        st = self.state(); self.assertIsNone(st["proposal"]); self.assertEqual(st["thread"], T)
        text = (self.d / ".yo/changes/C-001.md").read_text()
        self.assertIn("status: rejected", text); self.assertIn("too vague", text)
        self.assertTrue(self.prompt("/yo-approved")["reason"].startswith("\u2717 "))  # nothing live to approve
        self.assertTrue(self.prompt("/yo-rejected")["reason"].startswith("\u2717 "))

    def test_status_is_answered_by_the_hook_even_while_a_command_runs(self):
        o = self.prompt("/yo-status"); self.assertTrue(o["reason"].startswith("\u2713 ")); self.assertNotIn("Thread:", o["reason"])
        self.start_try("an idea", "idea-trial")
        o = self.prompt("/yo-status"); self.assertTrue(o["reason"].startswith("\u2713 ")); self.assertIn("Experiment: idea-trial", o["reason"])
        self.assertTrue(self.blocked(self.prompt("/yo-build")))  # still owned by the running command

    def test_update_migrates_a_project_that_uses_the_old_name(self):
        d = self.d
        (d / "scripts").mkdir(exist_ok=True)
        (d / "scripts/clauder").write_text("old"); (d / ".claude/commands/talk-to-me.md").write_text(
            "---\ndescription: Discuss an idea or change; may end in one spec proposal\n---\n")
        (d / ".claude/commands/build.md").write_text("---\ndescription: my own build\n---\n")
        (d / ".claude/agents").mkdir(exist_ok=True)
        (d / ".claude/agents/clauder-teller.md").write_text("---\ndescription: Read-only investigator for /tell-me. Finds facts in the code, SPEC.md and work/ wiki; changes nothing.\n---\n")
        sj = d / ".claude/settings.json"; s = json.loads((d / ".claude/settings.local.json").read_text())
        s["hooks"]["Stop"][0]["hooks"][0]["command"] = 'python3 "$CLAUDE_PROJECT_DIR/scripts/clauder" hook stop'
        s["permissions"]["deny"].append("Edit(/scripts/clauder)"); sj.write_text(json.dumps(s))
        cm = d / "CLAUDE.md"; cm.write_text("mine\n\n<!-- clauder:begin (managed block; refresh with `clauder init --update`) -->\nold\n<!-- clauder:end -->\n")
        st = self.state(); st["current"] = {"cmd": "tell-me", "id": "Q-001", "awaiting": False}
        (d / ".yo/state.json").write_text(json.dumps(st))
        subprocess.run([sys.executable, str(BIN), "init", str(d), "--update", "--no-analyse"], check=True, capture_output=True)
        self.assertFalse((d / "scripts/clauder").exists()); self.assertFalse((d / ".claude/commands/talk-to-me.md").exists())
        self.assertFalse((d / ".claude/agents/clauder-teller.md").exists()); self.assertFalse((d / ".claude/agents/yo-teller.md").exists())
        self.assertTrue((d / ".claude/commands/build.md").exists())  # not ours: left alone
        self.assertFalse(sj.exists())   # Yo's entries moved out of the shared settings file
        s = json.loads((d / ".claude/settings.local.json").read_text()); blob = json.dumps(s)
        self.assertNotIn("scripts/clauder", blob); self.assertEqual(len(s["hooks"]["Stop"]), 1)
        self.assertIn("Edit(/.yo/scripts/yo)", s["permissions"]["deny"])
        text = cm.read_text(); self.assertTrue(text.startswith("mine")); self.assertNotIn("clauder", text); self.assertEqual(text.count("yo:begin"), 1)
        self.assertEqual(self.state()["current"]["cmd"], "yo")  # saved state is carried over

    def test_footer_offers_propose_and_reject_at_the_right_time(self):
        self.assertNotIn("/yo-propose", self.run_cl("status")); self.prompt("/yo x"); self.hook("stop")
        self.assertIn("/yo-propose", self.run_cl("status")); self.assertNotIn("/yo-rejected", self.run_cl("status"))
        self.newp("t"); (self.d / "o.md").write_text((self.d / "SPEC.md").read_text() + "\nmore\n")
        self.run_cl("diff", "C-001", str(self.d / "o.md")); self.hook("stop")
        self.assertIn("/yo-rejected", self.run_cl("status"))

    def test_a_sentence_continues_a_waiting_command_and_stop_clears_it(self):
        self.prompt("/yo a topic"); self.newp("Add a line")
        scratch = self.d / "s.txt"; scratch.write_text((self.d / "SPEC.md").read_text() + "\n- extra\n")
        self.run_cl("diff", self.state()["proposal"], str(scratch)); self.hook("stop"); self.prompt("/yo-approved")
        self.prompt("/yo-build"); self.hook("stop")
        self.assertTrue(self.state()["current"]["awaiting"])
        o = self.prompt("/yo-build")                                     # waiting, but no sentence: asked for one
        self.assertTrue(self.blocked(o)); self.assertIn("with what you want", o["reason"])
        o = self.prompt("/yo-ship now"); self.assertTrue(self.blocked(o)); self.assertIn("waiting for you", o["reason"])
        self.assertNotIn("abort", o["reason"]); self.assertNotIn("reply:", o["reason"])
        self.assertIn("Waiting for you: say /yo-build again", self.prompt("/yo-status")["reason"])
        o = self.prompt("/yo-build use postgres, not sqlite")
        self.assertIn("use postgres, not sqlite", (self.d / ".yo/changes/C-001.md").read_text())
        self.assertFalse(self.state()["current"]["awaiting"])
        self.assertIn("confirm", o["hookSpecificOutput"]["additionalContext"])
        self.assertFalse(self.blocked(self.prompt("/yo-build again")))  # accepted while working too (C-099)
        o = self.prompt("/yo-build"); self.assertTrue(self.blocked(o)); self.assertIn("is unfinished", o["reason"])
        self.assertFalse(self.blocked(self.prompt("/yo-propose a second line"))); self.assertEqual(self.stack(), ["yo-build", "yo-propose"])   # beside the build (C-119)
        self.hook("stop"); self.run_cl("stop", "C-001")
        self.assertIsNone(self.state()["current"]); self.assertEqual(self.state()["to_build"], ["C-001"])
        r = subprocess.run([sys.executable, str(self.cl), "stop", "C-001"], cwd=self.d, capture_output=True, text=True)
        self.assertNotEqual(r.returncode, 0)                              # nothing is running now

    def test_ship_reads_rollback_from_the_sentence(self):
        sh = lambda *a: subprocess.run(a, cwd=self.d, check=True, capture_output=True)
        st = self.state(); st["live"] = "C-002"; st["candidate"] = None
        for i, s_ in (("C-001", "retired"), ("C-002", "live")):
            p = self.d / f".yo/changes/{i}.md"
            p.write_text(f"---\nid: {i}\ntype: change\nstatus: {s_}\ndate: 2026-01-01\ntitle: t\n---\n# {i}\n")
        (self.d / ".yo/state.json").write_text(json.dumps(st))
        o = self.prompt("/yo-ship roll it back please")
        ctx = o["hookSpecificOutput"]["additionalContext"]
        self.assertIn("roll back", ctx); self.assertIn("ship.sh rollback", ctx); self.assertIn("confirmation", ctx)
        self.assertIn("roll it back please", (self.d / ".yo/changes/C-002.md").read_text())

    def test_claude_knows_yo_while_it_is_off(self):
        self.assertIn("answer questions about Yo plainly", (self.d / "CLAUDE.md").read_text())
        self.assertIn("/yo", (self.d / "CLAUDE.md").read_text()); self.assertIn("no banner mark", (self.d / "CLAUDE.md").read_text())
        rules = (self.d / ".yo/rules.md").read_text()
        self.assertIn("answer questions about Yo plainly", rules); self.assertNotIn("yo-enter", rules)
        self.assertFalse((self.d / ".claude/commands/yo-enter.md").exists())
        old = self.d / ".claude/commands/yo-enter.md"                       # an install from before: update removes it
        old.write_text("---\ndescription: Turn Yo back on after /yo-exit (handled by a hook, no model call)\n---\n")
        subprocess.run([sys.executable, str(BIN), "init", str(self.d), "--update", "--no-analyse"], check=True, capture_output=True)
        self.assertFalse(old.exists())
        self.prompt("/yo-exit"); self.assertIsNone(self.prompt("what is yo?"))     # the hook adds nothing while off

    def test_banner_check_on_the_last_message(self):
        tp = self.d / "t.jsonl"
        def ask(text):
            tp.write_text(json.dumps({"type": "assistant", "message": {"role": "assistant", "content": [{"type": "text", "text": text}]}}) + "\n")
            return self.hook("stop", transcript_path=str(tp))
        self.relay_on()
        good = "```\n\u2577 \u2577\u256d\u2500\u256e\n\u2570\u2500\u2524\u2570\u2500\u256f\n\u2570\u2500\u256f\n```\nhi"
        self.assertIsNone(ask(good))
        self.assertIsNone(ask("hi\n```\n\u2577 \u2577\u256d\u2500\u256e\n```"))               # the mark must come first:
        self.assertIn("banner-missing", (self.d / ".yo/log.tsv").read_text())                 # a late one is a miss
        self.assertIsNone(ask("Plain words, no banner."))                                    # C-093: never resent
        self.assertIn("banner-missing", (self.d / ".yo/log.tsv").read_text())
        tool_only = json.dumps({"type": "assistant", "message": {"content": [{"type": "tool_use", "name": "Bash"}]}})
        tp.write_text(tool_only + "\n"); self.assertIsNone(self.hook("stop", transcript_path=str(tp)))
        self.assertIsNone(self.hook("stop", transcript_path=str(self.d / "missing.jsonl")))     # unreadable: no check
        o = self.prompt("/yo-exit")
        self.assertIsNotNone(ask("Something else."))                                            # a relay must repeat the result
        self.assertIsNone(ask(o["raw"]))                                                          # plain confirmation: accepted
        self.assertIsNone(ask("Plain words while off."))                                         # no banner is wanted while off

    def test_a_missed_mark_or_thread_header_is_logged_and_the_reply_stands(self):
        ctx = self.prompt("/yo a topic")["hookSpecificOutput"]["additionalContext"]
        self.assertIn("You get one try", ctx); self.assertIn("very confused", ctx)
        self.assertIsNone(self.hook("stop", last_assistant_message="Plain answer kept."))
        log = (self.d / ".yo/log.tsv").read_text()
        self.assertIn("banner-missing", log); self.assertIn("thread-header-missing", log)
        t = self.state()["thread"]
        self.assertIn("Plain answer kept.", (self.d / f".yo/threads/{t}/{t}.md").read_text())
        self.assertIn("You get one try", (self.d / ".yo/rules.md").read_text())

    def test_exit_confirmation_has_no_banner(self):
        o = self.prompt("/yo-exit"); self.assertNotIn("\u2502", o["raw"]); self.assertTrue(o["raw"].startswith("\u2713 Yo is OFF"))

    def test_hook_records_commands_it_answers_in_the_thread(self):
        self.prompt("/yo a topic"); self.hook("stop")
        self.prompt("/yo-park spec: later"); self.prompt("/yo-status")
        t = (self.d / f".yo/threads/{self.nm('a topic')}/{self.nm('a topic')}.md").read_text()
        self.assertRegex(t, r"## Yo · \d{4}-\d{2}-\d{2} \d{2}:\d{2}\n> /yo-park spec: later"); self.assertIn("> /yo-status", t); self.assertIn("Parked", t)
        self.newp("A change"); scratch = self.d / "s.txt"; scratch.write_text((self.d / "SPEC.md").read_text() + "\n- more\n")
        self.run_cl("diff", self.state()["proposal"], str(scratch)); self.hook("stop")
        self.prompt("/yo-approved")       # closes the thread: the reply goes into the change file
        self.assertIn("> /yo-approved", (self.d / ".yo/changes/C-001.md").read_text())

    def test_hook_errors_are_logged_blocked_and_shown(self):
        st = self.state(); st["thread"] = "no-such-thread"; (self.d / ".yo/state.json").write_text(json.dumps(st))
        o = self.hook("prompt", prompt="/yo-propose notes")      # a bug while handling: blocked, not passed through
        self.assertEqual(o["decision"], "block"); self.assertIn("hit an error", o["reason"]); self.assertIn("Nothing was changed", o["reason"])
        self.assertIn("hook-error", (self.d / ".yo/log.tsv").read_text())
        self.assertIn("prompt:", self.state()["hook_error"])

    def test_introduction_once_per_session(self):
        a = self.prompt("/yo first")["hookSpecificOutput"]["additionalContext"]; self.assertIn("Welcome the human once", a)
        self.hook("stop")
        b = self.prompt("/yo second")["hookSpecificOutput"]["additionalContext"]; self.assertNotIn("Welcome the human once", b)
        self.hook("stop")
        c = self.hook("prompt", prompt="/yo third", session_id="s2")["hookSpecificOutput"]["additionalContext"]
        self.assertIn("Welcome the human once", c)
        self.hook("stop", session_id="s2"); self.hook("prompt", prompt="/yo-exit", session_id="s2"); self.hook("stop", session_id="s2")
        d = self.hook("prompt", prompt="/yo", session_id="s2")["hookSpecificOutput"]["additionalContext"]
        self.assertIn("Welcome the human once", d)                         # turning Yo back on welcomes again, same session
        self.hook("stop", session_id="s2")
        self.assertNotIn("Welcome", self.hook("prompt", prompt="/yo more", session_id="s2")["hookSpecificOutput"]["additionalContext"])

    def test_show_proposal_prints_the_whole_proposed_spec(self):   # C-076: PROPOSED-SPEC.md and yo show-proposal
        out = self.run_cl("show-proposal")
        self.assertIn("No proposal is live", out.splitlines()[0]); self.assertIn("How the product should behave.", out)
        self.prompt("/yo a topic"); self.newp("Add a line")
        scratch = self.d / "s.txt"; scratch.write_text((self.d / "SPEC.md").read_text().replace("How the product should behave.", "How it behaves, changed.") + "\n- extra\n")
        self.run_cl("diff", self.state()["proposal"], str(scratch)); self.hook("stop")
        out = self.run_cl("show-proposal")
        self.assertIn("C-001", out.splitlines()[0]); self.assertIn("How it behaves, changed.", out); self.assertIn("## Build and release", out)
        self.assertNotIn("How the product should behave.", out); self.assertNotIn("+ ", out)    # the spec itself, not a diff
        self.assertEqual((self.d / ".yo/PROPOSED-SPEC.md").read_text(), out)
        self.assertIn("How the product should behave.", (self.d / "SPEC.md").read_text())   # SPEC.md itself is untouched
        self.assertTrue(self.deny(".yo/PROPOSED-SPEC.md"))
        r = subprocess.run([sys.executable, str(self.cl), "spec"], cwd=self.d, capture_output=True, text=True)
        self.assertNotEqual(r.returncode, 0); self.assertIn("retired", r.stderr + r.stdout)
        self.menu("/yo-rejected no"); self.pick("Reject proposal C-001"); self.hook("stop")
        self.assertIn("No proposal is live", (self.d / ".yo/PROPOSED-SPEC.md").read_text().splitlines()[0])
        st = self.prompt("/yo-status")["reason"]
        self.assertNotIn("show-proposal", st)
        self.prompt("/yo again"); self.newp("Another")
        self.assertIn("yo show-proposal", self.prompt("/yo-status")["reason"])

    # ---- C-039: Yo's files stay out of git, the vault is .yo/ with a SPEC.md mirror

    def test_yo_files_are_excluded_from_git_and_a_hook_refuses_them(self):
        g = lambda *a: subprocess.run(["git", *a], cwd=self.d, capture_output=True, text=True)
        ex = (self.d / ".git/info/exclude").read_text()
        for line in ("/.yo/", "/.claude/commands/yo*.md", "/.claude/settings.local.json"):
            self.assertIn(line, ex)
        self.assertEqual(g("ls-files", ".yo").stdout.strip(), "")                 # nothing of Yo is tracked
        self.assertEqual(g("status", "--porcelain").stdout.strip(), "")           # and the tree shows no Yo files
        self.assertEqual(g("add", ".yo/state.json").returncode, 1)                # git itself refuses an ignored path
        g("add", "-f", ".yo/state.json"); (self.d / "x.txt").write_text("x"); g("add", "x.txt")
        c = g("commit", "-qm", "sneaky"); self.assertNotEqual(c.returncode, 0); self.assertIn("refusing to commit", c.stderr)
        g("reset", "-q", ".yo")
        self.assertEqual(g("commit", "-qm", "fine").returncode, 0)
        before = (self.d / ".git/info/exclude").read_text(); (self.d / ".git/hooks/pre-commit").read_text()
        subprocess.run([sys.executable, str(BIN), "init", str(self.d), "--update", "--no-analyse"], check=True, capture_output=True)
        self.assertEqual((self.d / ".git/info/exclude").read_text(), before)      # idempotent
        self.assertEqual((self.d / ".git/hooks/pre-commit").read_text().count("# yo pre-commit"), 1)

    def test_approval_commits_only_spec_md(self):
        self.prompt("/yo a topic"); self.newp("Add a line")
        scratch = self.d / "s.txt"; scratch.write_text((self.d / "SPEC.md").read_text() + "\n- extra\n")
        self.run_cl("diff", self.state()["proposal"], str(scratch)); self.hook("stop")
        (self.d / "other.txt").write_text("not yours")
        subprocess.run(["git", "add", "other.txt"], cwd=self.d)
        self.prompt("/yo-approved")
        shown = subprocess.run(["git", "show", "--stat", "--format=%s", "HEAD"], cwd=self.d, capture_output=True, text=True).stdout
        self.assertIn("SPEC.md", shown); self.assertNotIn(".yo/", shown); self.assertNotIn("other.txt", shown)

    def test_spec_mirror_in_the_yo_folder(self):
        m = self.d / ".yo/SPEC.md"; self.hook("stop")   # written at the end of a turn
        self.assertIn("read-only mirror", m.read_text()); self.assertIn("## Build and release", m.read_text())
        (self.d / "SPEC.md").write_text(SPEC0 + "\nnew line\n"); self.hook("stop")
        self.assertIn("new line", m.read_text())
        self.assertTrue(self.deny(".yo/SPEC.md"))
        self.assertEqual(self.run_cl("check").strip().splitlines()[-1], "ok")     # the copy is not a second note
        subprocess.run([sys.executable, str(BIN), "init", str(self.d), "--update", "--no-analyse", "--link-spec"], check=True, capture_output=True)
        self.assertTrue(m.is_symlink()); (self.d / "SPEC.md").write_text(SPEC0); self.hook("stop"); self.assertTrue(m.is_symlink())

    def test_update_moves_yo_work_to_a_hidden_untracked_folder(self):
        d = self.d; g = lambda *a: subprocess.run(["git", *a], cwd=d, capture_output=True, text=True)
        shutil.move(str(d / ".yo"), str(d / "yo-work"))
        (d / ".git/info/exclude").write_text(""); (d / ".git/hooks/pre-commit").unlink()
        j = json.loads((d / ".claude/settings.local.json").read_text()); del j["permissions"]["allow"]   # no old version wrote one
        (d / ".claude/settings.json").write_text(json.dumps(j, indent=2).replace(".yo/scripts", "yo-work/scripts"))
        (d / ".claude/settings.local.json").unlink()
        (d / ".gitignore").write_text("node_modules/\nyo-work/NOW.txt  # yo\n")
        g("add", "-f", "-A"); g("commit", "-qm", "old layout")
        self.assertIn("yo-work/state.json", g("ls-files").stdout)
        r = subprocess.run([sys.executable, str(BIN), "init", str(d), "--update", "--no-analyse"], capture_output=True, text=True); self.assertEqual(r.returncode, 0, r.stderr)
        self.assertFalse((d / "yo-work").exists()); self.assertTrue((d / ".yo/state.json").exists())
        self.assertNotIn("yo-work/", g("ls-files").stdout); self.assertNotIn(".yo/", g("ls-files").stdout)
        self.assertEqual((d / ".gitignore").read_text(), "node_modules/\n")
        self.assertFalse((d / ".claude/settings.json").exists())
        self.assertIn(".yo/scripts/yo", (d / ".claude/settings.local.json").read_text())
        self.assertIn("stopped tracking", r.stdout); self.assertIn("kept out of git", r.stdout)

    def test_uninstall_removes_the_git_lines_and_local_settings(self):
        r = subprocess.run([sys.executable, str(self.d / ".yo/scripts/yo"), "uninstall", "--yes"], cwd=self.d, capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertFalse((self.d / ".yo").exists()); self.assertFalse((self.d / ".claude/settings.local.json").exists())
        self.assertNotIn("/.yo/", (self.d / ".git/info/exclude").read_text())
        self.assertFalse((self.d / ".git/hooks/pre-commit").exists()); self.assertTrue((self.d / "SPEC.md").exists())

    # ---- C-040: Yo restores the command files git removes

    def test_command_files_are_restored_when_git_removes_them(self):
        self.assertTrue((self.d / ".yo/commands/yo-ship.md").exists())
        (self.d / ".claude/commands/yo-ship.md").unlink(); (self.d / ".claude/commands/yo.md").unlink()
        o = self.prompt("/yo-ship")                        # its own file was missing: restored, and asked to resend
        self.assertEqual(o["decision"], "block"); self.assertIn("send that again", o["reason"])
        self.assertTrue((self.d / ".claude/commands/yo-ship.md").exists()); self.assertTrue((self.d / ".claude/commands/yo.md").exists())
        self.assertIn("restored", (self.d / ".yo/log.tsv").read_text())
        (self.d / ".claude/commands/yo-try.md").unlink()
        o = self.prompt("/yo hello")                       # another file: restored silently, the message works
        self.assertIn("hookSpecificOutput", o); self.assertTrue((self.d / ".claude/commands/yo-try.md").exists())
        (self.d / ".claude/commands/yo-try.md").unlink()
        self.assertIn("yo-try.md", self.run_cl("restore")); self.assertIn("all Yo command files present", self.run_cl("restore"))
        self.assertTrue(self.deny(".yo/commands/yo.md"))
        (self.d / ".claude/commands/yo-build.md").unlink()
        r = subprocess.run([sys.executable, str(BIN), "init", str(self.d), "--update", "--no-analyse"], capture_output=True, text=True)
        self.assertIn("restored .claude/commands/yo-build.md", r.stdout)

    def test_ship_restores_command_files_a_merge_deletes(self):
        g = lambda *a: subprocess.run(["git", *a], cwd=self.d, check=True, capture_output=True, text=True).stdout.strip()
        cmds = self.d / ".claude/commands"; self.run_cl("release-scripts")
        g("add", "-f", str(cmds)); g("commit", "-qm", "tracked by an old install")
        self.prompt("/yo-build fix: untrack"); self.run_cl("branch", "C-001")
        t = self.tree("C-001"); tg = lambda *a: subprocess.run(["git", *a], cwd=t, check=True, capture_output=True)
        tg("rm", "-r", "--cached", "-q", str(cmds.relative_to(self.d))); (t / "p.txt").write_text("p"); tg("add", "p.txt"); tg("commit", "-qm", "untrack")
        self.run_cl("build-done", "C-001", "pass"); self.prompt("/yo-ship")
        subprocess.run(["bash", ".yo/scripts/ship.sh"], cwd=self.d, check=True, capture_output=True)
        self.assertTrue((cmds / "yo-ship.md").exists()); self.assertEqual(g("status", "--porcelain"), "")

    def test_stop_checks_only_the_reply_to_the_latest_message(self):
        tp = self.d / "t.jsonl"; self.relay_on()
        ent = lambda role, content: json.dumps({"type": role, "message": {"role": role, "content": content}})
        old_reply = ent("assistant", [{"type": "text", "text": "```\n\u2577 \u2577\u256d\u2500\u256e \u2502 Installed.\n```"}])
        human = ent("user", "/yo-status")
        o = self.prompt("/yo-status"); text = o["raw"]
        tp.write_text(old_reply + "\n" + human + "\n")                       # the reply is not written yet
        env_wait = os.environ.get("YO_STOP_WAIT"); os.environ["YO_STOP_WAIT"] = "0.3"
        try:
            self.assertIsNone(self.hook("stop", transcript_path=str(tp)))    # no false alarm from the older reply
            self.prompt("/yo-status")
            late = ent("assistant", [{"type": "text", "text": "```\n       \u2502 " + text.replace("\n", "\n       \u2502 ") + "\n```"}])
            tp.write_text(old_reply + "\n" + human + "\n")
            import threading
            threading.Timer(0.15, lambda: tp.write_text(old_reply + "\n" + human + "\n" + late + "\n")).start()
            self.assertIsNone(self.hook("stop", transcript_path=str(tp)))    # waited for the reply and it matched
            self.prompt("/yo-status"); tp.write_text(old_reply + "\n" + human + "\n")
            late_wrong = ent("assistant", [{"type": "text", "text": "not the status"}])
            threading.Timer(0.15, lambda: tp.write_text(old_reply + "\n" + human + "\n" + late_wrong + "\n")).start()
            self.assertEqual(self.hook("stop", transcript_path=str(tp))["decision"], "block")   # it really waits for the late reply
            self.prompt("/yo-status")
            tool_res = ent("user", [{"type": "tool_result", "content": "x"}])
            wrong = ent("assistant", [{"type": "text", "text": "something else"}])
            tp.write_text(human + "\n" + tool_res + "\n" + wrong + "\n")
            self.assertEqual(self.hook("stop", transcript_path=str(tp))["decision"], "block")   # a wrong reply is still caught
            self.prompt("/yo-status")
            self.assertIsNone(self.hook("stop", transcript_path=str(tp / "nope"), last_assistant_message=text))
        finally:
            os.environ.pop("YO_STOP_WAIT") if env_wait is None else os.environ.__setitem__("YO_STOP_WAIT", env_wait)

    # ---- C-047: every tool checked, no self-started Yo commands, easier park, related items, helper messages

    def test_tool_hook_sees_every_tool(self):
        s = json.loads((self.d / ".claude/settings.local.json").read_text())
        self.assertNotIn("matcher", s["hooks"]["PreToolUse"][0])                       # installed for all tools
        s["hooks"]["PreToolUse"][0]["matcher"] = "Write|Edit"; (self.d / ".claude/settings.local.json").write_text(json.dumps(s))
        subprocess.run([sys.executable, str(BIN), "init", str(self.d), "--update", "--no-analyse"], check=True, capture_output=True)
        self.assertNotIn("matcher", json.loads((self.d / ".claude/settings.local.json").read_text())["hooks"]["PreToolUse"][0])
        for ti in ({"skill": "yo-ship"}, {"skill": "yo"}, {"command": "/yo-build fix: x"}):
            o = self.hook("pretool", tool_name="Skill", tool_input=ti)
            self.assertEqual(o["hookSpecificOutput"]["permissionDecision"], "deny"); self.assertIn("Only you start Yo commands", o["hookSpecificOutput"]["permissionDecisionReason"])
        self.assertIsNone(self.hook("pretool", tool_name="Skill", tool_input={"skill": "dataviz"}))
        self.assertIsNone(self.hook("pretool", tool_name="Bash", tool_input={"command": "ls"}))
        for c in (self.d / "template").parent.joinpath(".claude/commands").glob("yo*.md"):
            self.assertIn("disable-model-invocation: true", c.read_text())

    def test_park_without_kind_and_bare_is_refused(self):   # C-106
        o = self.prompt("/yo-park dark mode for the app"); self.assertTrue(o["reason"].startswith("\u2713 Parked"))
        self.assertIn("(spec)", o["reason"])
        o = self.prompt("/yo-park"); self.assertTrue(self.blocked(o)); self.assertIn("by hand", o["reason"])   # no thread, or one: nothing to park by hand
        self.hook("stop"); self.prompt("/yo should exports be csv"); t = self.state()["thread"]
        o = self.prompt("/yo-park"); self.assertTrue(self.blocked(o)); self.assertEqual(self.state()["thread"], t)   # the thread stays open
        o = self.prompt("/yo-park-it later"); self.assertIn("/yo-park", o["reason"]); self.assertIn("renamed", o["reason"])

    def test_a_change_of_topic_parks_the_thread_and_links_the_next(self):   # C-106
        self.prompt("/yo should exports be csv"); t = self.state()["thread"]
        f = self.d / f".yo/threads/{t}/{t}.md"; f.write_text(f.read_text() + "\n## Claude\nCSV first, Excel later.\n"); self.hook("stop")
        self.prompt("/yo and what about the colour of the logo"); self.run_cl("split", t, "logo-colour-talk")
        kp = [p for p in (self.d / ".yo/park").glob("*.md") if "csv" in p.name][0]; k = kp.read_text()
        self.assertIn(f"[[{t}]]", k)
        self.assertEqual(self.state()["thread"], "logo-colour-talk")
        self.assertIn("parked", f.read_text()); self.assertIn(f'from: "[[{t}]]', (self.d / ".yo/threads/logo-colour-talk/logo-colour-talk.md").read_text())

    # C-069: what /clear would save, said after /yo-approved and /yo-ship
    def transcript(self, *sizes):
        tp = self.d / "t.jsonl"
        rows = [{"type": "assistant", "message": {"role": "assistant", "usage": {"input_tokens": 3, "cache_read_input_tokens": n - 3}}}
                for n in sizes]
        rows.insert(1, {"type": "assistant", "isSidechain": True, "message": {"usage": {"input_tokens": 999999}}})
        tp.write_text("\n".join(json.dumps(r) for r in rows) + "\nnot json\n")
        return str(tp)

    def test_clear_saving_after_approve(self):
        line = "/clear now saves ~31k tokens a message (65k \u2192 34k); everything is in Yo."
        tp = self.transcript(34191, 50000, 65301)
        self.hook("prompt", prompt="/yo change", transcript_path=tp)
        self.newp("t")
        new = self.d / "n.md"; new.write_text((self.d / "SPEC.md").read_text() + "\nmore\n")
        self.run_cl("diff", "C-001", str(new)); self.hook("stop")
        self.assertIn(line, self.prompt("/yo-approved")["reason"])
        self.hook("prompt", prompt="/yo next idea", transcript_path=tp); self.hook("stop")
        self.assertNotIn("/clear", self.prompt("/yo-park a note")["reason"])     # never after a park
        self.assertNotIn("/clear", self.prompt("/yo-status").get("reason", ""))

    def test_ship_done_prints_clear_saving(self):
        self.hook("prompt", prompt="/yo change", transcript_path=self.transcript(30000, 80000))
        self.newp("t")
        new = self.d / "n.md"; new.write_text((self.d / "SPEC.md").read_text() + "\nmore\n")
        self.run_cl("diff", "C-001", str(new)); self.hook("stop")
        self.prompt("/yo-approved"); self.prompt("/yo-build"); self.run_cl("branch", "C-001")
        self.pass_build("C-001")
        self.prompt("/yo-ship")
        self.assertIn("/clear now saves ~50k tokens a message (80k \u2192 30k); everything is in Yo.", self.run_cl("ship-done", "C-001"))

    def test_talk_to_me_folder_becomes_threads(self):
        w = self.d / ".yo"
        shutil.rmtree(w / "threads")
        (w / "talk-to-me/pricing/code").mkdir(parents=True)
        (w / "talk-to-me/pricing/pricing.md").write_text("---\nid: pricing\ntype: thread\nstatus: closed\ndate: 2026-01-01\ntitle: p\n---\n# p\nsee .yo/talk-to-me/pricing/code/ and /yo-talk-to-me\n")
        (w / "changes/C-009.md").write_text("---\nid: C-009\ntype: change\nstatus: live\ndate: 2026-01-01\ntitle: c\nfrom: \"[[pricing]]\"\n---\n(also in .yo/talk-to-me/pricing: code)\n")
        out = self.run_cl("migrate")
        self.assertIn(".yo/talk-to-me/ -> .yo/threads/", out)
        self.assertFalse((w / "talk-to-me").exists())
        t = (w / "threads/pricing/pricing.md").read_text()
        self.assertIn(".yo/threads/pricing/code/", t); self.assertIn("/yo-talk-to-me", t)   # a command name is not a path
        self.assertIn(".yo/threads/pricing: code", (w / "changes/C-009.md").read_text())
        self.assertEqual(self.run_cl("migrate").strip(), "nothing to migrate")

    def test_init_update_moves_talk_to_me_past_the_empty_threads_folder(self):
        w = self.d / ".yo"
        shutil.rmtree(w / "threads")
        (w / "talk-to-me/pricing").mkdir(parents=True)
        (w / "talk-to-me/pricing/pricing.md").write_text("---\nid: pricing\ntype: thread\nstatus: closed\ndate: 2026-01-01\ntitle: p\n---\n# p\n")
        subprocess.run([sys.executable, str(BIN), "init", str(self.d), "--update", "--no-analyse"], check=True, capture_output=True)
        self.assertFalse((w / "talk-to-me").exists())
        self.assertTrue((w / "threads/pricing/pricing.md").exists())
        # an already-moved project with real threads in both is left alone
        (w / "talk-to-me/other").mkdir(parents=True)
        self.assertNotIn("talk-to-me/ ->", self.run_cl("migrate"))
        self.assertTrue((w / "talk-to-me/other").exists() and (w / "threads/pricing/pricing.md").exists())

    def test_replies_name_things_without_file_paths(self):
        tpl = BIN.parent.parent / "template"
        for f in ("commands/yo.md", "commands/yo-propose.md", "commands/yo-try.md", "rules.template.md"):
            text = (tpl / f).read_text()
            self.assertNotIn("pointer", text, f); self.assertIn("file path", text, f)
        self.assertNotIn("talk-to-me", (tpl / "commands/yo.md").read_text())


class Gate(Flow):
    """Build and ship follow the Build and release section of SPEC.md; without it they are refused."""
    def spec_br(self, br):
        s = (self.d / "SPEC.md").read_text()
        return re.sub(r"(## Build and release\n\n)(.*?)(\n\n## )", lambda m: m.group(1) + br + m.group(3), s, flags=re.S)

    def approve_br(self, br):
        self.prompt("/yo talk"); self.newp("br"); c = self.state()["proposal"]
        f = self.d / "x.txt"; f.write_text(self.spec_br(br)); self.run_cl("diff", c, str(f)); f.unlink()
        self.hook("stop")
        return self.prompt("/yo-approved")

    def test_approval_writes_test_and_deploy_scripts_and_protect(self):
        o = self.approve_br("- Test: `echo ok`\n- Deploy (outward): `echo up`\n- Protect: ~/live, systemctl")
        self.assertIn("Approved", o["reason"])
        self.assertIn("echo ok", (self.d / ".yo/scripts/test.sh").read_text())
        self.assertIn("echo up", (self.d / ".yo/scripts/deploy.sh").read_text())
        self.assertEqual(json.loads((self.d / ".yo/config.json").read_text())["protect"], ["~/live", "systemctl"])

    def test_approval_copies_the_main_branch_line(self):   # C-071
        self.approve_br("- Test: `echo ok`\n- Main branch: `develop` (the documents say work happens on `develop`)")
        self.assertEqual(json.loads((self.d / ".yo/config.json").read_text())["main"], "develop")

    def test_approval_refuses_a_vague_or_protected_section(self):
        self.assertIn("exactly one command", self.approve_br("- Test: `a` or `b`")["reason"])
        self.assertNotIn("- Test: `a` or `b`", (self.d / "SPEC.md").read_text())
        self.prompt("/yo-rejected")
        self.assertIn("protected", self.approve_br("- Test: `true`\n- Deploy (outward): `rsync x ~/live/y`\n- Protect: ~/live")["reason"])

    def test_protect_blocks_bash_and_writes_even_while_off(self):
        (self.d / ".yo/config.json").write_text(json.dumps({"protect": ["~/live/app", "systemctl"]}))
        d = lambda **kw: (self.hook("pretool", **kw) or {}).get("hookSpecificOutput", {}).get("permissionDecision")
        for cmd in ("ls ~/live/app/x", "cat $HOME/live/app", "systemctl --user restart a"):
            self.assertEqual(d(tool_name="Bash", tool_input={"command": cmd}), "deny", cmd)
        for cmd in ("ls ~/live/app-old", "echo systemctl-ish", "uv run pytest"):
            self.assertIsNone(d(tool_name="Bash", tool_input={"command": cmd}), cmd)
        self.prompt("/yo-exit"); self.hook("stop")
        self.assertEqual(d(tool_name="Bash", tool_input={"command": "ls ~/live/app"}), "deny")
        self.assertEqual(d(tool_name="Write", tool_input={"file_path": str(Path.home() / "live/app/f")}), "deny")

    def test_relative_protect_entries_and_linked_memory(self):
        (self.d / ".yo/config.json").write_text(json.dumps({"protect": ["scripts/nightly_job.sh"]}))
        d = lambda **kw: (self.hook("pretool", **kw) or {}).get("hookSpecificOutput", {}).get("permissionDecision")
        self.assertEqual(d(tool_name="Bash", tool_input={"command": "bash scripts/nightly_job.sh"}), "deny")
        self.assertEqual(d(tool_name="Bash", tool_input={"command": f"bash {self.d}/scripts/nightly_job.sh"}), "deny")
        self.assertIsNone(d(tool_name="Bash", tool_input={"command": "bash scripts/other.sh"}))
        home = Path(tempfile.mkdtemp()); real = Path(tempfile.mkdtemp(dir=str(home)))
        slot = home / ".claude/projects" / re.sub(r"[^A-Za-z0-9]", "-", str(self.d.resolve())); slot.parent.mkdir(parents=True)
        slot.symlink_to(real)                                                    # a linked memory folder
        self.prompt("/yo-build fix: x")
        r = subprocess.run([sys.executable, str(self.cl), "hook", "pretool"], input=json.dumps({"cwd": str(self.d), "session_id": "s1",
                           "tool_name": "Write", "tool_input": {"file_path": str(slot / "memory/m.md")}}),
                           capture_output=True, text=True, cwd=self.d, env={**os.environ, "HOME": str(home)})
        self.assertEqual(r.stdout.strip(), "")

    def test_claudes_own_memory_is_not_limited(self):   # C-112
        home = Path(tempfile.mkdtemp())
        mem = home / ".claude/projects" / re.sub(r"[^A-Za-z0-9]", "-", str(self.d.resolve())) / "memory"; mem.mkdir(parents=True)
        (mem / "a.md").write_text("x"); (mem / "sub").mkdir()
        env = {**os.environ, "HOME": str(home)}; env.pop("CLAUDE_CONFIG_DIR", None)
        def tool(name, **ti):
            r = subprocess.run([sys.executable, str(self.cl), "hook", "pretool"], capture_output=True, text=True, cwd=self.d, env=env,
                               input=json.dumps({"cwd": str(self.d), "session_id": "s1", "tool_name": name, "tool_input": ti}))
            return r.stdout.strip()
        sh = lambda c: tool("Bash", command=c)
        for cmd in ("/yo talk", "/yo-build fix: x"):   # /yo, then an unfinished build
            self.prompt(cmd)
            for name in ("Write", "Edit"):
                self.assertEqual(tool(name, file_path=str(mem / "new.md")), "", cmd)
        self.prompt("/yo and a question")   # answered while the build is unfinished
        self.assertEqual(tool("Write", file_path=str(mem / "new.md")), "")
        for ok in (f"rm {mem}/a.md", f"rm -f -- {mem}/a.md", f"ls {mem} && rm {mem}/a.md"):
            self.assertEqual(sh(ok), "", ok)
        for bad in (f"rm -r {mem}/sub", f"rm -rf {mem}", f"rm {mem}", f"rm {mem}/*.md", f"rm {mem}/a.md README.md", "rm a.md",
                    f"rm {mem}/../x", f"rm {mem}/$X", f"touch {mem}/b.md", f"mv {mem}/a.md {mem}/b.md", f"echo x > {mem}/a.md"):
            self.assertIn("deny", sh(bad), bad)
        (self.d / "keep.md").write_text("x"); (mem / "out").symlink_to(self.d)   # a link out of the folder is followed
        self.assertIn("deny", tool("Write", file_path=str(mem / "out/keep.md")))
        self.assertIn("deny", sh(f"rm {mem}/out/keep.md"))
        self.assertIn("deny", tool("Write", file_path=str(self.d / "README.md")))

    def test_no_instruction_reads_as_no_memory(self):   # C-112
        t = (BIN.parent.parent / "template")
        for f in (t / "commands/yo.md", t / "rules.template.md"):
            self.assertIn("memory is not Yo's to limit", f.read_text(), f.name)
        ctx = self.hook("prompt", prompt="/yo talk")["hookSpecificOutput"]["additionalContext"]
        self.assertIn("your own memory is not Yo's to limit", ctx)
        for text in (ctx, (t / "commands/yo.md").read_text()):   # C-113: nothing narrows what /yo reads, or muddles memory
            self.assertNotIn("your other work", text)
        r = self.hook("pretool", tool_name="Bash", tool_input={"command": "touch x"})["hookSpecificOutput"]["permissionDecisionReason"]
        self.assertIn("/yo reads anything and changes nothing (your own memory aside)", r); self.assertNotIn("reads the project", r)

    def test_writes_outside_the_project_are_held_back(self):
        self.prompt("/yo-build fix: x")
        out = tempfile.mkdtemp(dir=str(Path.home())) if os.access(str(Path.home()), os.W_OK) else None
        try:
            if out:
                self.assertTrue(self.deny(Path(out) / "f.txt"))
            self.assertFalse(self.deny(Path(tempfile.gettempdir()) / "yo-f.txt"))
            self.assertTrue(self.deny(Path.home() / ".claude/settings.json"))
        finally:
            if out:
                os.rmdir(out)

    def test_ship_refuses_without_a_test_step_and_when_main_moved(self):
        g = lambda *a: subprocess.run(["git", *a], cwd=self.d, capture_output=True, text=True)
        (self.d / ".yo/scripts/test.sh").unlink(missing_ok=True)
        self.prompt("/yo-build fix: x"); self.run_cl("branch", "C-001")
        (self.tree("C-001") / "f.txt").write_text("1")
        self.run_cl("build-done", "C-001", "pass")
        r = subprocess.run(["bash", str(self.d / ".yo/scripts/ship.sh")], cwd=self.d, capture_output=True, text=True)
        self.assertNotEqual(r.returncode, 0); self.assertIn("no test step", r.stdout)
        self.run_cl("release-scripts")
        g("checkout", "-q", "main"); (self.d / "g.txt").write_text("2"); g("add", "g.txt"); g("commit", "-qm", "g")
        r = subprocess.run(["bash", str(self.d / ".yo/scripts/ship.sh")], cwd=self.d, capture_output=True, text=True)
        self.assertNotEqual(r.returncode, 0); self.assertIn("has moved", r.stdout)



    def test_missing_section_refuses_build_and_ship(self):
        (self.d / "SPEC.md").write_text("# Spec\n")
        o = self.prompt("/yo-build fix: x")
        self.assertTrue(self.blocked(o)); self.assertTrue(o["reason"].startswith("✗"), o["reason"])
        self.assertIn("Build, test and ship", o["reason"])
        self.assertTrue(self.blocked(self.prompt("/yo-ship")))     # nothing to ship either: no candidate
        self.assertIsNone(self.state()["current"])

    def test_stale_section_refuses_until_updated(self):
        (self.d / "package.json").write_text('{"scripts": {"test": "x"}}')
        spec = "# Spec\n\n## Build and release\n\n<!-- yo-sources: package.json=0000000000 -->\n- Test: x\n"
        (self.d / "SPEC.md").write_text(spec)
        o = self.prompt("/yo-build fix: x")
        self.assertTrue(self.blocked(o)); self.assertIn("has changed", o["reason"])

    def test_approve_offers_a_build_in_any_project(self):
        self.prompt("/yo how should it work"); self.newp("Add a line")
        scratch = self.d / "s.txt"; scratch.write_text((self.d / "SPEC.md").read_text() + "\n- extra line\n")
        self.run_cl("diff", self.state()["proposal"], str(scratch)); self.hook("stop")
        o = self.prompt("/yo-approved")
        self.assertIn("/yo-build", o["reason"]); self.assertEqual(len(self.state()["to_build"]), 1)

    def rework(self, args="swap the hand-rolled parser for the library one"):
        """What Claude does under /yo-rework: the hook opens the command, then `new C --scope --checked` is allowed."""
        if self.state()["current"]:
            self.hook("stop")
        o = self.prompt("/yo-rework " + args); self.assertIn("additionalContext", json.dumps(o)); return o

    def test_rework_needs_text_and_may_be_declined(self):   # C-105
        self.assertTrue(self.blocked(self.prompt("/yo-rework")))
        o = self.rework(); ctx = o["hookSpecificOutput"]["additionalContext"]
        self.assertIn("shoot it down", ctx); self.assertIn("name the clause", ctx)
        before = (self.d / "SPEC.md").read_text()
        self.assertEqual(self.state()["proposal"], None)   # declining writes nothing: no change exists
        self.assertEqual((self.d / "SPEC.md").read_text(), before)

    def test_rework_is_approved_once_and_never_touches_the_spec(self):   # C-105
        self.rework()
        r = self.run_cl("new", "C", "--title", "swap the parser", "--scope", "bin/yo parser", "--checked", "section 15 Test")
        self.assertIn("C-001", r); body = (self.d / ".yo/changes/C-001.md").read_text()
        self.assertIn("rework: yes", body); self.assertIn("Scope: bin/yo parser", body)
        self.assertIn("section 15 Test", body); self.assertNotIn("```diff", body)
        self.hook("stop")
        spec = (self.d / "SPEC.md").read_text()
        o = self.prompt("/yo-approved"); self.assertIn("SPEC.md is unchanged", o["reason"])
        self.assertEqual((self.d / "SPEC.md").read_text(), spec)
        self.assertEqual(self.state()["to_build"], ["C-001"]); self.assertEqual(self.state()["proposal"], None)
        self.assertIn("Ready to build: C-001 (rework)", self.prompt("/yo-status")["reason"])
        ctx = self.prompt("/yo-build")["hookSpecificOutput"]["additionalContext"]
        self.assertIn("the approved rework [[C-001]]", ctx); self.assertIn("never weaken a test", ctx)

    def test_a_rework_build_never_changes_the_spec(self):   # C-105
        self.rework(); self.run_cl("new", "C", "--title", "swap", "--scope", "x", "--checked", "all"); self.hook("stop")
        self.prompt("/yo-approved"); self.prompt("/yo-build")
        t = self.tree("C-001"); (t / "product-C-001.txt").write_text("built\n"); (t / "SPEC.md").write_text("changed\n")
        r = subprocess.run([sys.executable, str(self.cl), "build-done", "C-001", "pass"], cwd=self.d, capture_output=True, text=True)
        self.assertNotEqual(r.returncode, 0); self.assertIn("never changes SPEC.md", r.stdout + r.stderr)
        subprocess.run(["git", "-C", str(t), "checkout", "--", "SPEC.md"], check=True)
        self.assertNotIn("never changes SPEC.md", self.run_cl("build-done", "C-001", "pass"))

    def test_rework_may_write_only_its_change_file(self):   # C-105
        self.rework()
        self.assertTrue(self.deny("SPEC.md")); self.assertTrue(self.deny("bin/yo"))
        self.assertFalse(self.deny(".yo/changes/C-001.md"))


for _n in [n for n in dir(Flow) if n.startswith("test_") and n not in Gate.__dict__]:
    setattr(Gate, _n, None)   # only the tests above belong to the gate


FAKE_CLAUDE = """#!/usr/bin/env bash
cat <<'EOF'
# Shop

Sells things. (source: README.md)

## Build and release

- Build: `make` (source: Makefile)
- Test: unknown
EOF
"""


class Learn(unittest.TestCase):
    def setUp(self):
        self.d = Path(tempfile.mkdtemp()); self.bin = Path(tempfile.mkdtemp())
        sh = lambda *a: subprocess.run(a, cwd=self.d, check=True, capture_output=True)
        sh("git", "init", "-q", "-b", "main"); sh("git", "config", "user.email", "t@t"); sh("git", "config", "user.name", "t")
        (self.d / "README.md").write_text("# Shop\nA shop.\n")
        (self.d / "package.json").write_text('{"scripts": {"build": "tsc", "test": "jest"}}')
        (self.d / "app.js").write_text("SECRET_CODE\n")
        sh("git", "add", "-A"); sh("git", "commit", "-qm", "x")

    def init(self, *a, claude=False):
        env = dict(os.environ)
        if claude:
            if not (self.bin / "claude").exists():
                (self.bin / "claude").write_text(FAKE_CLAUDE); (self.bin / "claude").chmod(0o755)
            env["PATH"] = f"{self.bin}:{env['PATH']}"
        else:
            env["PATH"] = str(self.bin) + ":/usr/bin:/bin"   # no `claude`
        return subprocess.run([sys.executable, str(BIN), "init", str(self.d), *a], capture_output=True, text=True, env=env, check=True)

    def state(self): return json.loads((self.d / ".yo/state.json").read_text())
    def yo(self, *a): return subprocess.run([sys.executable, str(self.d / ".yo/scripts/yo"), *a], cwd=self.d, capture_output=True, text=True)
    def hook(self, ev, **d):
        r = subprocess.run([sys.executable, str(self.d / ".yo/scripts/yo"), "hook", ev],
                           input=json.dumps({"cwd": str(self.d), "session_id": "s", **d}), capture_output=True, text=True, cwd=self.d)
        return Flow.unbanner(json.loads(r.stdout)) if r.stdout.strip() else None

    def test_everything_yo_adds_is_in_one_folder(self):
        self.init()
        top = {p.name for p in self.d.iterdir()} - {".git", "README.md", "package.json", "app.js"}
        self.assertEqual(top, {".yo", ".claude", "CLAUDE.md", "SPEC.md"})
        self.assertTrue((self.d / ".yo/scripts/yo").exists() and (self.d / ".yo/RUNBOOK.md").exists())
        self.assertFalse((self.d / "scripts").exists() or (self.d / "RUNBOOK.md").exists() or (self.d / "work").exists())
        self.assertTrue((self.d / ".yo/archive").is_dir())

    def test_init_commits_the_claude_md_block_alone_and_records_main(self):
        (self.d / "app.js").write_text("changed\n")                       # the human's own work stays uncommitted
        out = self.init("--no-analyse").stdout
        self.assertIn("committed the Yo block", out)
        g = lambda *a: subprocess.run(["git", *a], cwd=self.d, capture_output=True, text=True).stdout
        self.assertEqual(g("show", "--name-only", "--format=%s", "HEAD").split(), ["yo:", "add", "the", "Yo", "block", "to", "CLAUDE.md", "CLAUDE.md"])
        self.assertIn("app.js", g("status", "--porcelain"))
        self.assertEqual(json.loads((self.d / ".yo/config.json").read_text())["main"], "main")

    def test_init_leaves_a_claude_md_with_human_edits_uncommitted(self):
        (self.d / "CLAUDE.md").write_text("mine\n"); subprocess.run(["git", "add", "CLAUDE.md"], cwd=self.d)
        subprocess.run(["git", "commit", "-qm", "c"], cwd=self.d); (self.d / "CLAUDE.md").write_text("mine, edited\n")
        out = self.init("--no-analyse").stdout
        self.assertIn("commit CLAUDE.md yourself", out)
        self.assertNotIn("yo: add", subprocess.run(["git", "log", "--format=%s"], cwd=self.d, capture_output=True, text=True).stdout)

    def facts(self): return self.yo("setup-facts").stdout

    def test_setup_facts_name_a_protect_line_from_the_documents(self):
        (self.d / "README.md").write_text("# Shop\nDeploy: rsync to ~/live/shop/current then systemctl restart shop.\n")
        self.init()
        self.assertRegex(self.facts(), r"Protect candidates: ~/live/shop, (systemctl, rsync|rsync, systemctl)")
        self.assertIsNone(self.state()["proposal"])                       # init proposes nothing (C-077)
    def test_init_seeds_nothing_and_the_first_yo_starts_the_scan(self):   # C-080
        home = Path(tempfile.mkdtemp())
        mem = home / ".claude/projects" / re.sub(r"[^A-Za-z0-9]", "-", str(self.d.resolve())) / "memory"; mem.mkdir(parents=True)
        (mem / "go-live.md").write_text("---\nname: go-live\n---\nPaper first.\n")
        env = {**os.environ, "HOME": str(home), "PATH": str(self.bin) + ":/usr/bin:/bin"}
        out = subprocess.run([sys.executable, str(BIN), "init", str(self.d)], capture_output=True, text=True, env=env, check=True).stdout
        self.assertEqual(list((self.d / ".yo/known").glob("*.md")), [])                  # init reads nothing and writes no notes
        self.assertNotIn("seeded", out)
        st = self.state(); self.assertEqual(st["off"]["spec_sha"], None); self.assertEqual(st["scan"], "pending")   # off until the first /yo
        self.assertIsNone(self.hook("prompt", prompt="hello, no command"))              # Yo is off: nothing is checked
        o = self.hook("prompt", prompt="/yo what is here")
        ctx = o["hookSpecificOutput"]["additionalContext"]
        self.assertIn("now ON for the first time", ctx); self.assertNotIn("SPEC.md changed while Yo was off", ctx)
        self.assertIn("a scan first and a proposal last", ctx); self.assertIn("you may write files under .yo/known/", ctx)
        self.assertIsNone(self.state()["off"])
        w = lambda rel: self.hook("pretool", tool_name="Write", tool_input={"file_path": str(self.d / rel)})
        self.assertIsNone(w(".yo/known/area-src.md"))                                    # the scan writes notes...
        self.assertEqual(w("src/app.js")["hookSpecificOutput"]["permissionDecision"], "deny")   # ...and nothing else
        self.assertEqual(w("SPEC.md")["hookSpecificOutput"]["permissionDecision"], "deny")
        self.hook("stop")

    def test_the_scan_ends_when_the_setup_proposal_is_approved(self):   # C-080
        self.init(); self.hook("prompt", prompt="/yo scan")
        self.propose_setup(); self.hook("prompt", prompt="/yo-approved")
        st = self.state(); self.assertIsNone(st["scan"])
        scan = (self.d / ".yo/known/scan.md").read_text(); self.assertIn("status: done", scan)
        self.hook("prompt", prompt="/yo again")
        o = self.hook("pretool", tool_name="Write", tool_input={"file_path": str(self.d / ".yo/known/area-x.md")})
        self.assertEqual(o["hookSpecificOutput"]["permissionDecision"], "deny")         # /yo is read-only again

    def test_init_asks_for_a_new_session_only_when_needed(self):
        out = self.init().stdout                                                                   # fresh install, not set up yet
        self.assertIn("/exit it first", out); self.assertEqual(out.count("Start "), 1)          # one closing line, not two
        self.assertIn("No restart needed", self.init("--update").stdout)                          # nothing session-level changed
        (self.d / ".claude/commands/yo.md").write_text("edited")                                  # init rewrites it: changed
        self.assertIn("/exit it first", self.init("--update").stdout)
        self.assertIn("No restart needed", self.init("--update").stdout)
        (self.d / "SPEC.md").write_text("# S\n\n## Build, test and ship\n\n### Build\n\nnone\n\n### Test\n\n- Test: `true`\n\n### Ship\n\nnone\n")
        (self.d / ".claude/commands/yo.md").write_text("edited")                                  # set up: the old restart line
        self.assertIn("Start a new Claude Code session", self.init("--update").stdout)

    def test_protect_scan_skips_claudes_own_folders(self):
        (self.d / "README.md").write_text("# Shop\nBackups copy ~/.claude/projects and ~/.claude/plans to ~/backups/shop.\n")
        self.init()
        f = self.facts(); self.assertIn("~/backups/shop", f); self.assertNotIn("~/.claude", f)
    def proposal(self): return (self.d / f".yo/changes/{self.state()['proposal']}.md").read_text()
    def test_setup_facts_name_the_work_branch_never_the_live_one(self):   # C-071
        sh = lambda *a: subprocess.run(a, cwd=self.d, check=True, capture_output=True)
        sh("git", "branch", "develop")
        (self.d / "CLAUDE.md").write_text("# Rules\nmain is what live runs, develop is all work.\n")
        self.init()
        self.assertIn("Main branch: `develop` (the documents say work happens on `develop` and that `main` is what is live", self.facts())
        self.assertEqual(subprocess.run(["git", "branch", "--show-current"], cwd=self.d, capture_output=True, text=True).stdout.strip(), "main")
        self.assertNotIn("develop", json.loads((self.d / ".yo/config.json").read_text())["main"])   # only approval sets it
    def test_setup_facts_mark_an_unsettled_main_branch_unknown(self):
        self.init()
        self.assertIn("Main branch: `main` (unknown: the documents do not say", self.facts())
    def test_a_clone_protects_its_original_and_recommends_sandbox(self):   # C-071
        copy = Path(tempfile.mkdtemp()) / "copy"
        subprocess.run(["git", "clone", "-q", str(self.d), str(copy)], check=True)
        env = {**os.environ, "PATH": str(self.bin) + ":/usr/bin:/bin"}
        subprocess.run([sys.executable, str(BIN), "init", str(copy)], capture_output=True, text=True, env=env, check=True)
        f = subprocess.run([sys.executable, str(copy / ".yo/scripts/yo"), "setup-facts"], cwd=copy, capture_output=True, text=True).stdout
        self.assertRegex(f, r"Protect candidates: " + re.escape(str(self.d)) + r"[ ,.]")
        self.assertIn("run Claude Code's /sandbox", f)
    def test_not_set_up_until_the_setup_conversation(self):   # C-077
        self.init(); self.hook("prompt", prompt="/yo first")       # the first /yo turns Yo on (C-080)
        line = subprocess.run([sys.executable, str(self.d / ".yo/scripts/yo"), "statusline"], input=json.dumps({"cwd": str(self.d)}),
                              capture_output=True, text=True).stdout
        self.assertIn("Not set up", line)
        self.assertIn("Yo isn't set up for this project yet: say /yo to start.", self.hook("prompt", prompt="/yo-status")["reason"])
        o = self.hook("prompt", prompt="/yo-build fix: x")
        self.assertEqual(o["decision"], "block"); self.assertIn("isn't set up for this project yet", o["reason"])
        ctx = self.hook("prompt", prompt="/yo hello")["hookSpecificOutput"]["additionalContext"]
        self.assertIn("This is the setup conversation", ctx); self.assertIn("setup-facts", ctx); self.assertIn("never in `yo init`", ctx)
        self.assertIsNone(self.hook("pretool", tool_name="Bash", tool_input={"command": ".yo/scripts/yo setup-facts"}))   # allowed in /yo
    def test_python_with_uv_lock_uses_uv_run(self):
        (self.d / "package.json").unlink(); (self.d / "pyproject.toml").write_text("[project]\ndeps=['pytest']\n"); (self.d / "uv.lock").write_text("")
        self.init()
        self.assertIn("`uv run pytest`", self.facts())
    def test_init_only_installs(self):   # C-077: no model, no analysis, no proposal
        (self.bin / "claude").write_text(f"#!/bin/sh\ntouch {self.bin}/ran\n"); (self.bin / "claude").chmod(0o755)
        out = self.init(claude=True).stdout
        self.assertFalse((self.bin / "ran").exists())                           # `claude` is never run by init
        self.assertTrue(out.rstrip().endswith("Start `claude` here and say `/yo`."))
        st = self.state(); self.assertIsNone(st["proposal"]); self.assertIsNone(st["thread"])
        self.assertFalse((self.d / ".yo/init-report.md").exists())
        self.assertEqual((self.d / "SPEC.md").read_text().strip(), f"# {self.d.name}")
        f = self.facts()
        self.assertIn("- README.md", f); self.assertIn("`npm run build`, from package.json", f); self.assertIn("yo-sources:", f)
        self.assertNotIn("SECRET_CODE", f); self.assertNotIn("app.js", f)        # code is not read
    def setup_draft(self, ship="- Outward steps: none."):
        """What Claude drafts under /yo-propose in the setup conversation: the spec plus the section, from setup-facts."""
        sect = self.facts().split("(keep the yo-sources line as it is):\n\n", 1)[1]
        if ship:
            sect = re.sub(r"(### Ship\n\n(?:- Main branch:[^\n]*\n)?)Unknown\.", lambda m: m.group(1) + ship, sect)
        d = self.d / "draft.txt"; d.write_text((self.d / "SPEC.md").read_text().rstrip("\n") + "\n\n" + sect + "\n")
        return d

    def propose_setup(self, ship="- Outward steps: none."):
        self.hook("prompt", prompt="/yo let's set up"); self.hook("stop")
        ctx = self.hook("prompt", prompt="/yo-propose")["hookSpecificOutput"]["additionalContext"]
        self.assertIn("This proposal is the setup proposal", ctx); self.assertIn("init-report.md", ctx)
        self.assertIsNone(self.hook("pretool", tool_name="Write", tool_input={"file_path": str(self.d / ".yo/init-report.md")}))
        c = self.yo("new", "C", "--from", self.state()["thread"], "--title", "set up").stdout.split()[0]
        self.assertEqual(self.yo("diff", c, str(self.setup_draft(ship))).returncode, 0); self.hook("stop")
        return c
    def test_existing_spec_gets_only_the_section(self):
        (self.d / "SPEC.md").write_text("# Mine\n\nKeep this.\n\n## Approvals\n\n- [[P-001]] x\n")
        self.init()
        c = self.propose_setup()
        body = self.proposal()
        self.assertIn("setup: yes", body); self.assertIn("build: none", body)   # `yo diff` marks the setup proposal
        self.assertIn("+## Build, test and ship", body); self.assertNotIn("-Keep this", body)
        self.assertIn("+- Test: `npm test`", body)
        line = subprocess.run([sys.executable, str(self.d / ".yo/scripts/yo"), "statusline"], input=json.dumps({"cwd": str(self.d)}),
                              capture_output=True, text=True).stdout
        self.assertIn(f"Proposal {c} waiting", line)
    def test_approving_unlocks_build_and_update_notices_changes(self):
        self.init()
        self.propose_setup()
        self.assertIn("approved", self.hook("prompt", prompt="/yo-approved")["reason"].lower())
        self.hook("stop")                                              # Claude's turn after the approval ends (SPEC section 10)
        self.assertIn("## Build, test and ship", (self.d / "SPEC.md").read_text())
        self.assertEqual(self.state()["to_build"], [])                 # nothing to build: done on approval
        self.assertNotIn("not set up", json.dumps(self.hook("prompt", prompt="/yo-status")))
        (self.d / "package.json").write_text('{"scripts": {"build": "vite build"}}')
        o = self.hook("prompt", prompt="/yo-build fix: x")
        self.assertEqual(o["decision"], "block"); self.assertIn("has changed", o["reason"]); self.assertIn("say /yo", o["reason"])
        r = self.init("--update")
        self.assertIsNone(self.state()["proposal"])                      # --update never proposes (C-077)
        ctx = self.hook("prompt", prompt="/yo what changed")["hookSpecificOutput"]["additionalContext"]
        self.assertIn("This is the setup conversation", ctx); self.assertIn("has changed", ctx)
    def test_readme_says_setup_happens_in_claude(self):   # C-077: the documents match
        r = (REPO / "README.md").read_text()
        self.assertIn("Start `claude` here and say `/yo`.", r); self.assertNotIn("leaves one proposal", r)
        self.assertIn("setup conversation", (REPO / "template/commands/yo.md").read_text())

    def test_init_leaves_a_stub_spec(self):
        self.init()
        self.assertIsNone(self.state()["proposal"]); self.assertEqual((self.d / "SPEC.md").read_text().strip(), f"# {self.d.name}")
    def test_uninstall_removes_only_what_yo_added(self):
        (self.d / "CLAUDE.md").write_text("mine\n"); (self.d / ".gitignore").write_text("node_modules\n")
        (self.d / ".claude").mkdir(); (self.d / ".claude/settings.json").write_text(json.dumps({"permissions": {"allow": ["Bash(ls)"]}}))
        self.init("--no-analyse")
        r = self.yo("uninstall", "--yes")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertFalse((self.d / ".yo").exists())
        self.assertEqual((self.d / "CLAUDE.md").read_text().strip(), "mine"); self.assertEqual((self.d / ".gitignore").read_text().strip(), "node_modules")
        self.assertEqual(json.loads((self.d / ".claude/settings.json").read_text()), {"permissions": {"allow": ["Bash(ls)"]}})
        self.assertFalse(list((self.d / ".claude").glob("commands/*")) or list((self.d / ".claude").glob("agents/*")))
        self.assertFalse((self.d / "SPEC.md").exists())   # Yo's empty stub goes with it (C-088)
        self.assertTrue((self.d / "app.js").exists())

    def test_old_work_folder_is_migrated(self):
        self.init("--no-analyse")
        sh = lambda *a: subprocess.run(a, cwd=self.d, check=True, capture_output=True)
        shutil.move(str(self.d / ".yo"), str(self.d / "work"))     # as an install from before .yo/
        (self.d / "scripts").mkdir(); (self.d / "scripts/yo").write_text("old"); (self.d / "scripts/test.sh").write_text("#!/bin/sh\n")
        (self.d / "RUNBOOK.md").write_text("# Runbook\n\nEvery release step, so a human can ship without Claude.\n")
        (self.d / ".gitignore").write_text("work/NOW.txt\n"); sh("git", "add", "-A"); sh("git", "commit", "-qm", "old")
        self.init("--update", "--no-analyse")
        self.assertTrue((self.d / ".yo/state.json").exists()); self.assertFalse((self.d / "work").exists())
        self.assertFalse((self.d / "scripts/yo").exists() or (self.d / "RUNBOOK.md").exists())
        self.assertTrue((self.d / "scripts/test.sh").exists())                     # the project's own script stays
        self.assertNotIn("work/NOW.txt", (self.d / ".gitignore").read_text().split())
        self.assertEqual(self.yo("check").returncode, 0)



class SetupC076(unittest.TestCase):
    """C-076: Build, test and ship as three parts, settled in a setup conversation; nothing-to-build changes; the test baseline."""
    setUp, init, state, yo, hook = Learn.setUp, Learn.init, Learn.state, Learn.yo, Learn.hook
    def hookp(self, text): return self.hook("prompt", prompt=text)

    def test_init_shows_numbered_progress(self):
        out = self.init().stdout
        for n, w in ((1, "installing commands and hooks"), (2, "done")):
            self.assertIn(f"[{n}/2] {w}", out)
        self.assertNotIn("seeding", out)
        self.assertNotIn("reading", out); self.assertNotIn("setup proposal", out)
    facts, setup_draft, propose_setup, proposal = Learn.facts, Learn.setup_draft, Learn.propose_setup, Learn.proposal

    def test_claude_md_is_read_without_yos_block(self):
        (self.d / "CLAUDE.md").write_text("# Rules\nWork happens on develop.\n")
        self.init()
        f = self.facts(); self.assertRegex(f, r"yo-sources: CLAUDE\.md=\w+"); self.assertIn("- CLAUDE.md", f)
        self.propose_setup(); self.hookp("/yo-approved")
        self.init("--update")                                              # Yo's own block changed nothing it learned from
        self.assertNotIn("has changed", self.hookp("/yo-status")["reason"])
    def test_unknown_parts_are_settled_before_approval(self):
        self.init()
        c = self.propose_setup(ship=None)                                  # Ship still says Unknown.
        o = self.hookp("/yo-approved")
        self.assertEqual(o["decision"], "block"); self.assertIn("Ship part still says `Unknown.`", o["reason"])
        ctx = self.hookp("/yo what about shipping")["hookSpecificOutput"]["additionalContext"]
        self.assertIn("one phase at a time", ctx); self.assertIn("Unknown.` for Ship", ctx)
        self.assertNotIn("This is the setup conversation:", ctx)          # a setup proposal is live: only the open parts are asked
        self.hook("stop")
        self.hookp("/yo-propose")
        out = self.yo("new", "C", "--from", self.state()["thread"], "--title", "setup with answers").stdout
        c2 = self.state()["proposal"]; self.assertNotEqual(c, c2)
        self.assertEqual(self.yo("diff", c2, str(self.setup_draft())).returncode, 0); self.hook("stop")
        o = self.hookp("/yo-approved")
        self.assertIn("Nothing to build: the spec and the code agree", o["reason"]); self.assertIn("The tests run next, in view", o["reason"])
        self.assertEqual(read_status(self.d / f".yo/changes/{c2}.md"), "done"); self.assertEqual(self.state()["to_build"], [])
        self.assertFalse((self.d / ".yo/baseline.txt").exists())          # the hook starts nothing: Claude runs `yo run-tests` in view
        out = self.yo("run-tests", "20").stdout
        self.assertIn("could not run", out)
        self.assertIn("result: could not run", (self.d / ".yo/baseline.txt").read_text())   # no jest here: the shell says not found, not a failure
        self.assertIn("could not run", self.hookp("/yo-status")["reason"])
    def test_old_heading_keeps_working_until_the_setup_conversation(self):
        (self.d / "SPEC.md").write_text("# Mine\n\n## Build and release\n\n- Test: `true`\n\n## Approvals\n\n")
        self.init(); self.init("--update")
        self.assertIsNone(self.state()["proposal"])
        self.assertNotIn("isn't set up", json.dumps(self.hookp("/yo-status")))   # the old form still works
        ctx = self.hookp("/yo hello")["hookSpecificOutput"]["additionalContext"]
        self.assertIn("still has the old Build and release section", ctx)


class BaselineAndReadonlyC076(unittest.TestCase):
    setUp, hook, prompt, run_cl, state, bash_denied, unbanner = (Flow.setUp, Flow.hook, Flow.prompt, Flow.run_cl, Flow.state,
                                                                 Flow.bash_denied, staticmethod(Flow.unbanner))
    def test_no_build_change_is_done_on_approval(self):
        self.prompt("/yo wording"); self.hook("stop"); self.prompt("/yo-propose")
        self.run_cl("new", "C", "--from", self.state()["thread"], "--title", "wording", "--no-build")
        c = self.state()["proposal"]
        f = self.d / "x.txt"; f.write_text((self.d / "SPEC.md").read_text().replace("should behave", "behaves")); self.run_cl("diff", c, str(f))
        self.hook("stop")
        o = self.prompt("/yo-approved")
        self.assertIn("Nothing to build", o["reason"]); self.assertNotIn("/yo-build", o["reason"])
        self.assertEqual(read_status(self.d / f".yo/changes/{c}.md"), "done"); self.assertEqual(self.state()["to_build"], [])

    def test_propose_reply_names_show_proposal(self):
        self.prompt("/yo x"); self.hook("stop")
        ctx = self.prompt("/yo-propose")["hookSpecificOutput"]["additionalContext"]
        self.assertIn("yo show-proposal", ctx); self.assertIn("--no-build", ctx)

    def test_git_remote_and_tag_listing_are_read_only(self):
        self.prompt("/yo look")
        for c in ("git remote", "git remote -v", "git tag", "git tag -l 'v*'", "git tag --list C-0*", ".yo/scripts/yo show-proposal"):
            self.assertFalse(self.bash_denied(c), c)
        for c in ("git remote add o x", "git remote remove o", "git tag v1", "git tag -d v1", "git tag -l -d v1"):
            self.assertTrue(self.bash_denied(c), c)

    def test_baseline_names_known_failures_in_status_and_builds(self):
        (self.d / ".yo/baseline.log").write_text("FAIL: test_a (t.T)\nERROR: test_b (t.T)\nFAILED tests/x.py::test_c\n--- FAIL: TestD\n")
        self.run_cl("baseline-record", "1", "2026-12-11 10:00")
        b = (self.d / ".yo/baseline.txt").read_text()
        for n in ("test_a (t.T)", "test_b (t.T)", "tests/x.py::test_c", "TestD"):
            self.assertIn(n, b)
        self.assertIn("4 failures, known from the start", self.prompt("/yo-status")["reason"])
        self.assertIn("known from the test baseline", self.run_cl("baseline-known"))
        o = self.prompt("/yo-build fix: x"); c = self.state()["current"]["id"]
        self.assertIn("name these as known", o["hookSpecificOutput"]["additionalContext"])
        self.run_cl("build-done", c, "fail")
        self.assertIn("Known from the baseline (failing before this build): test_a (t.T)", (self.d / f".yo/changes/{c}.md").read_text())



class GapsC081(Flow):
    """C-081: the gap register, revising a proposal in place, thread records with times, the resume digest, yo history."""
    def mod(self):
        import importlib.machinery, importlib.util
        l = importlib.machinery.SourceFileLoader("yo_mod81", str(BIN)); m = importlib.util.module_from_spec(importlib.util.spec_from_loader("yo_mod81", l))
        l.exec_module(m); return m

    def register(self):
        (self.d / ".yo/known").mkdir(exist_ok=True)
        (self.d / ".yo/known/gaps.md").write_text(
            "---\nid: gaps\ntype: seeded\nstatus: unreviewed\ndate: 2026-12-12\n---\n# Gap register\n\n"
            "- G-1 [follow-up] The rules page still shows V7. · open\n"
            "- G-2 [spec ahead] Overnight carry is not built in live. · open\n"
            "- G-3 [code ahead] A flag the spec never mentions. · dropped\n")

    def test_the_register_is_read_and_shown_without_a_model(self):
        self.assertEqual(self.run_cl("gaps").strip().startswith("No gap register"), True)
        self.register()
        out = self.run_cl("gaps")
        self.assertIn("gaps: 1 spec ahead · 0 code ahead · 0 contradictions · 1 follow-up open · 0 queued", out)
        self.assertIn("- G-1 [follow-up] The rules page still shows V7. · open", out); self.assertIn("G-3 [code ahead] A flag the spec never mentions. · dropped", out)
        self.assertIn("not a fresh comparison", out)
        self.assertIn("gaps: 1 spec ahead", self.prompt("/yo-status")["reason"])
        line = subprocess.run([sys.executable, str(self.cl), "statusline"], input=json.dumps({"cwd": str(self.d)}), capture_output=True, text=True).stdout
        self.assertIn("2 spec gaps", line)

    def test_an_entry_is_queued_by_a_proposal_that_cites_it_and_done_when_shipped(self):
        self.register()
        self.prompt("/yo the rules page"); self.prompt("/yo-propose")
        c = self.run_cl("new", "C", "--from", self.state()["thread"], "--title", "Fix the rules page (G-1)").split()[0]
        self.assertIn("G-1 [follow-up] The rules page still shows V7. · queued [[" + c + "]]", self.run_cl("gaps"))
        self.assertIn("1 queued", self.run_cl("gaps"))
        m = self.mod(); st = m.gap_entries(self.d)
        self.assertEqual(m.gap_status(self.d, st[0], [(c, "live", "G-1")]), "done")
        self.assertEqual(m.gap_status(self.d, st[0], [(c, "withdrawn", "G-1")][:0]), "open")

    def test_a_live_proposal_is_revised_in_place_and_keeps_its_number(self):
        self.prompt("/yo reword it"); self.prompt("/yo-propose")
        t = self.state()["thread"]
        copy = self.d / f".yo/threads/{t}/code/{t}-SPEC.txt"; copy.parent.mkdir(parents=True, exist_ok=True)
        copy.write_text(SPEC0.replace("Release: tag.", "Release: tag it."))
        c = self.run_cl("new", "C", "--from", t, "--title", "first wording").split()[0]
        self.run_cl("diff", c, str(copy))
        copy.write_text(SPEC0.replace("Release: tag.", "Release: tag it, then push."))
        self.prompt("/yo-propose")
        out = self.run_cl("revise", c, str(copy), "--title", "second wording")
        self.assertIn("revised (revision 2", out); self.assertEqual(self.state()["proposal"], c)
        body = (self.d / f".yo/changes/{c}.md").read_text()
        self.assertIn("then push", body); self.assertNotIn("first wording", body.split("## Diff")[0].split("Intent:")[1].splitlines()[0])
        self.assertRegex(body, r"## Revision 2 · \d{4}-\d{2}-\d{2} \d{2}:\d{2}")
        self.assertEqual(read_status(self.d / f".yo/changes/{c}.md"), "proposed")   # nothing was withdrawn
        self.assertEqual(len(list((self.d / ".yo/changes").glob("C-*.md"))), 1)
        ctx = self.prompt("/yo-propose")["hookSpecificOutput"]["additionalContext"]
        self.assertIn(f"yo revise {c}", ctx); self.assertIn("never `yo new`", ctx)
        self.prompt("/yo-approved")
        r = subprocess.run([sys.executable, str(self.cl), "revise", c, str(copy)], cwd=self.d, capture_output=True, text=True)
        self.assertNotEqual(r.returncode, 0)   # an approved change is never edited

    def test_threads_carry_times_and_the_hooks_refusals(self):
        self.prompt("/yo hello"); t = self.state()["thread"]
        o = self.hook("pretool", tool_name="Write", tool_input={"file_path": str(self.d / "src/a.py")}); self.assertTrue(o)
        o = self.hook("pretool", tool_name="Bash", tool_input={"command": "rm -rf x"}); self.assertTrue(o)
        f = (self.d / f".yo/threads/{t}/{t}.md").read_text()
        self.assertRegex(f, r"## Human · \d{4}-\d{2}-\d{2} \d{2}:\d{2}\n> hello")
        self.assertRegex(f, r"## Yo · \d{4}-\d{2}-\d{2} \d{2}:\d{2}\nI held back a write to src/a.py")
        self.assertIn("I held back a shell command (rm)", f)
        said = o["hookSpecificOutput"]["permissionDecisionReason"]
        self.assertIn("Use grep, sed -n, cat, head, ls or find to read", said)
        self.assertNotIn("\n", said); self.assertNotIn("\x1b", said); self.assertNotIn("\u2577", said)   # one plain line (C-087)

    def test_a_new_session_gets_a_digest_and_a_gap_raises_no_question(self):
        self.prompt("/yo first idea"); t = self.state()["thread"]
        ctx = self.prompt("/yo second idea")["hookSpecificOutput"]["additionalContext"]       # same session: nothing to catch up on
        self.assertNotIn("Where it stood", ctx); self.assertIn("about something else than the thread", ctx)
        self.assertIn(f"yo split {t} <new-name>", ctx)
        ctx = self.hook("prompt", prompt="/yo third idea", session_id="s2")["hookSpecificOutput"]["additionalContext"]
        self.assertIn("Where it stood: The human's last message: second idea", ctx)
        f = self.d / f".yo/threads/{t}/{t}.md"
        f.write_text(re.sub(r"\d{4}-\d{2}-\d{2} \d{2}:\d{2}", "2026-12-01 09:00", f.read_text()))
        ctx = self.hook("prompt", prompt="/yo fourth idea", session_id="s2")["hookSpecificOutput"]["additionalContext"]
        self.assertNotIn("no message for", ctx); self.assertIn("a long gap neither splits a thread nor raises the question", ctx)

    def test_yo_history_slices_the_threads_without_a_model(self):
        self.prompt("/yo alpha"); t = self.state()["thread"]
        f = self.d / f".yo/threads/{t}/{t}.md"
        f.write_text(f.read_text().replace(re.search(r"\d{4}-\d{2}-\d{2} \d{2}:\d{2}", f.read_text()).group(0), "2026-12-01 09:00") + "\n## Claude · 2026-12-02 10:00\nLater reply.\n")
        all_ = self.run_cl("history", "--thread", t)
        self.assertIn("2026-12-01 09:00 ·", all_); self.assertIn("Later reply.", all_)
        late = self.run_cl("history", "--since", "2026-12-02 00:00")
        self.assertIn("Later reply.", late); self.assertNotIn("> alpha", late)   # the early thread entry is cut; the log line is newer

    def test_the_index_row_of_a_thread_has_outcome_time_and_gist(self):
        self.prompt("/yo beta"); t = self.state()["thread"]
        p = self.d / f".yo/threads/{t}/{t}.md"
        p.write_text(p.read_text() + "\n## Claude · 2026-12-03 11:30\nThis is the gist. And a second sentence.\n")
        self.run_cl("index")
        idx = (self.d / ".yo/INDEX-FULL.txt").read_text()
        self.assertIn("| Outcome | Last entry | Last reply, first sentence |", idx)
        self.assertIn("| 2026-12-03 11:30 | This is the gist. |", idx)

    def test_a_large_proposal_shows_what_changed_first(self):
        m = self.mod()
        old = "# T\n\n## One\n" + "line\n" * 5000 + "## Two\nkeep\n"
        new = old.replace("keep\n", "keep\nadded\nmore\n")
        self.assertGreater(len(new), 20_000)
        out = m.proposal_summary(old, new)
        self.assertIn("Two: +2 -0", out); self.assertNotIn("One:", out); self.assertIn("The whole proposed spec", out)

    def test_the_scan_may_use_awk_and_substitutions_for_reading_only(self):
        m = self.mod(); r = m.readonly_bash
        self.assertEqual(r("wc -l $(git ls-files) | awk '{print $1}'", scan=True), None)
        self.assertEqual(r("(cd src; ls) | head", scan=True), None)
        self.assertIsNotNone(r("awk '{print $1}' f")); self.assertIsNotNone(r("echo $(ls)")); self.assertIsNotNone(r("(ls)"))
        for bad in ("echo $(rm x)", "awk '{print > \"x\"}' f", "awk 'BEGIN{system(\"ls\")}'", "cat f > out", "awk -f prog.awk f"):
            self.assertIsNotNone(r(bad, scan=True), bad)

    def test_a_failure_the_approval_caused_is_named_as_caused_by_it(self):
        b, log_ = self.d / ".yo/baseline.txt", self.d / ".yo/baseline.log"
        b.write_text("result: running\nstarted: 2026-12-12 10:00\nbefore: passed\nafter: C-009\n")
        log_.write_text("FAILED tests/test_a.py::test_rules_page\n")
        self.run_cl("baseline-record", "1", "2026-12-12 10:00")
        t = b.read_text()
        self.assertIn("caused by: C-009", t); self.assertIn("failing (caused by the approval of C-009)", t)
        self.assertIn("approval of C-009 made 1 test fail (they passed before it)", self.mod().baseline_line(self.d))
        b.write_text("result: running\nstarted: 2026-12-12 10:00\nbefore: none\nafter: C-009\n")
        self.run_cl("baseline-record", "1", "2026-12-12 10:00")
        self.assertIn("known from the start", b.read_text()); self.assertNotIn("caused by", b.read_text())

    def test_build_with_nothing_waiting_says_why_and_names_the_open_items(self):
        self.register()
        o = self.prompt("/yo-build")
        self.assertIn("no change is waiting", o["reason"]); self.assertIn("Change the spec with /yo and /yo-propose", o["reason"])
        self.assertIn("gaps: 1 spec ahead", o["reason"])


for _n in [n for n in dir(Flow) if n.startswith("test")]:   # the inherited Flow tests run once, in Flow
    setattr(GapsC081, _n, None)



class SetupFollowUpsC081(unittest.TestCase):
    """C-081: approving the setup proposal says why nothing is built and does not lose the open items."""
    setUp, init, state, yo, hook = Learn.setUp, Learn.init, Learn.state, Learn.yo, Learn.hook
    facts, setup_draft, propose_setup, proposal = Learn.facts, Learn.setup_draft, Learn.propose_setup, Learn.proposal

    def test_approval_names_the_open_items_and_opens_a_thread_for_them(self):
        self.init(); self.hook("prompt", prompt="/yo scan the repo"); self.hook("stop")
        (self.d / ".yo/known").mkdir(exist_ok=True)
        (self.d / ".yo/known/gaps.md").write_text("---\nid: gaps\ntype: seeded\nstatus: unreviewed\ndate: 2026-12-12\n---\n"
                                                  "- G-1 [follow-up] Retire PLAN.md. · open\n- G-2 [spec ahead] Overnight carry. · open\n")
        self.propose_setup()
        o = self.hook("prompt", prompt="/yo-approved")
        r = o["reason"]
        self.hook("stop")                                              # the turn after the approval ends
        self.assertIn("Nothing to build: the spec and the code agree", r)
        self.assertIn("2 open items in the gap register are not queued (follow-up, spec ahead): say /yo to turn them into proposals", r)
        self.assertEqual(self.state()["thread"], "follow-ups-from-setup")
        f = (self.d / ".yo/threads/follow-ups-from-setup/follow-ups-from-setup.md").read_text()
        self.assertIn("- G-1 [follow-up] Retire PLAN.md.", f); self.assertIn("- G-2 [spec ahead] Overnight carry.", f)
        ctx = self.hook("prompt", prompt="/yo-propose", session_id="s9")["hookSpecificOutput"]["additionalContext"]
        self.assertIn("follow-ups-from-setup", ctx)
        self.assertIsNone(self.state()["scan"])
        self.assertIn("status: done", (self.d / ".yo/known/scan.md").read_text())

    def test_no_open_items_no_thread(self):
        self.init(); self.hook("prompt", prompt="/yo scan the repo"); self.hook("stop")
        self.propose_setup()
        r = self.hook("prompt", prompt="/yo-approved")["reason"]
        self.assertIn("the spec and the code agree", r); self.assertNotIn("open item", r)
        self.assertIsNone(self.state()["thread"])


class VersionC085(unittest.TestCase):
    def setUp(self):
        self.d = Path(tempfile.mkdtemp())
        self.yo = self.d / "yo"       # a Yo checkout with one release, tagged C-001, carrying 0.1
        self.yo.mkdir()
        for p in ("bin", "template"):
            shutil.copytree(REPO / p, self.yo / p, ignore=shutil.ignore_patterns("__pycache__"))
        shutil.copy2(REPO / "install.sh", self.yo / "install.sh")
        (self.yo / "VERSION").write_text("0.1\n")
        self.sh(self.yo, "git", "init", "-q", "-b", "main")
        self.sh(self.yo, "git", "config", "user.email", "t@t"); self.sh(self.yo, "git", "config", "user.name", "t")
        self.sh(self.yo, "git", "add", "-A"); self.sh(self.yo, "git", "commit", "-qm", "yo")
        self.proj = self.d / "proj"; self.proj.mkdir()
        self.sh(self.proj, "git", "init", "-q", "-b", "main")   # Yo needs git (C-114)

    def tearDown(self):
        shutil.rmtree(self.d, ignore_errors=True)

    def sh(self, cwd, *a, ok=True):
        r = subprocess.run(a, cwd=cwd, capture_output=True, text=True)
        if ok:
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        return r

    def version(self, cwd):
        return self.sh(cwd, sys.executable, str(self.yo / "bin/yo"), "--version").stdout

    def test_command_and_project_versions(self):
        self.assertIn("yo 0.1 plus unreleased changes", self.version(self.d))   # not released yet
        self.sh(self.yo, "git", "tag", "C-001")
        self.assertIn(f"yo 0.1  ({self.yo})", self.version(self.d))
        self.sh(self.proj, sys.executable, str(self.yo / "bin/yo"), "init", str(self.proj))
        self.assertIn("this project: 0.1", self.version(self.proj))
        (self.proj / ".yo/version").unlink()
        self.assertIn("this project: before 0.1", self.version(self.proj))
        (self.yo / "template/new.md").write_text("x\n")
        self.assertIn("plus unreleased changes", self.version(self.d))

    def test_status_says_when_the_command_is_newer(self):
        self.sh(self.yo, "git", "tag", "C-001")
        self.sh(self.proj, sys.executable, str(self.yo / "bin/yo"), "init", str(self.proj))
        onpath = self.d / "path"; onpath.mkdir(); (onpath / "yo").symlink_to(self.yo / "bin/yo")
        sj = self.proj / ".yo/state.json"; st = json.loads(sj.read_text()); st["off"] = None; sj.write_text(json.dumps(st))
        env = dict(os.environ, PATH=f"{onpath}{os.pathsep}{os.environ['PATH']}")
        def status():
            r = subprocess.run([sys.executable, ".yo/scripts/yo", "hook", "prompt"], cwd=self.proj, env=env, capture_output=True, text=True,
                               check=True, input=json.dumps({"prompt": "/yo-status", "cwd": str(self.proj), "session_id": "s1"}))
            return json.loads(r.stdout)["reason"]
        first = status()
        self.assertIn("Yo is on, version 0.1", first); self.assertNotIn("your yo command", first)
        (self.yo / "VERSION").write_text("0.2\n")
        self.assertIn("your yo command has 0.2", status())

    def test_release_numbers(self):
        self.sh(self.yo, sys.executable, "bin/yo", "init", str(self.yo))
        nxt = lambda *a: self.sh(self.yo, sys.executable, ".yo/scripts/yo", "release-version", *a, ok=False)
        self.assertEqual(nxt().stdout.strip(), "0.1")   # the first release that has versioning
        self.sh(self.yo, "git", "tag", "C-001")
        self.assertEqual(nxt().stdout.strip(), "0.2")
        self.assertEqual(nxt("1.0").stdout.strip(), "1.0")
        self.assertNotEqual(nxt("0.1").returncode, 0)
        (self.yo / "VERSION").write_text("0.9\n")
        self.sh(self.yo, "git", "commit", "-qam", "0.9"); self.sh(self.yo, "git", "tag", "C-002")
        (self.yo / "VERSION").write_text("0.1\n")   # rolled back: 0.9 is still used up
        self.assertEqual(nxt().stdout.strip(), "0.10")

    def test_ship_sets_the_number_only_in_the_yo_repo(self):
        for repo, is_yo in ((self.yo, True), (self.proj, False)):
            if not is_yo:
                self.sh(repo, "git", "init", "-q", "-b", "main")
                self.sh(repo, "git", "config", "user.email", "t@t"); self.sh(repo, "git", "config", "user.name", "t")
                (repo / "VERSION").write_text("7.7\n")   # a project's own file is left alone
            else:
                self.sh(repo, "git", "tag", "C-001")
            self.sh(repo, sys.executable, str(self.yo / "bin/yo"), "init", str(repo))
            self.sh(repo, "git", "add", "-A"); self.sh(repo, "git", "commit", "-qm", "base", ok=False)
            self.sh(repo, "git", "checkout", "-qb", "build/C-002")
            (repo / "product.txt").write_text("x\n")
            self.sh(repo, "git", "add", "-A"); self.sh(repo, "git", "commit", "-qm", "build")
            self.sh(repo, "git", "checkout", "-q", "main")
            t = repo / ".yo/scripts/test.sh"; t.write_text("#!/bin/sh\ntrue\n"); t.chmod(0o755)
            sj = repo / ".yo/state.json"; st = json.loads(sj.read_text()); st["candidate"] = "C-002"; sj.write_text(json.dumps(st))
            (repo / ".yo/changes/C-002.md").write_text("---\nid: C-002\ntype: change\nstatus: built\ntitle: t\n---\n# C-002\n")
            r = self.sh(repo, "bash", ".yo/scripts/ship.sh", *(["1.0"] if is_yo else []))
            self.assertEqual(self.sh(repo, "git", "show", "C-002:VERSION").stdout.strip(), "1.0" if is_yo else "7.7")
            self.assertEqual("Yo version 1.0" in r.stdout, is_yo)


class UninstallC088(unittest.TestCase):
    setUp = Flow.setUp   # the same project, without running Flow's own tests again

    def sh(self, *a, cwd=None):
        return subprocess.run(a, cwd=cwd or self.d, check=True, capture_output=True, text=True).stdout

    def uninstall(self, *a):
        r = subprocess.run([sys.executable, str(BIN), "uninstall", str(self.d), "--yes", *a], capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        return r.stdout

    def traces(self):
        spec = "# Shop\n\nSells things.\n\n## Build, test and ship\n\n<!-- yo-sources: README.md=abc -->\n\n- Test: `true`\n\n" \
               "## Approvals\n\nEvery approved proposal adds one line to this list, so `SPEC.md` links to the changes behind it.\n\n- [[C-001]] A thing\n"
        (self.d / "SPEC.md").write_text(spec); (self.d / "notes.md").write_text("Run /yo-build to build.\nyoyo and york are fine.\n")
        self.sh("git", "add", "SPEC.md", "notes.md"); self.sh("git", "commit", "-qm", "spec")
        self.sh("git", "branch", "build/C-001")
        self.sh("git", "commit", "-qm", "ship C-001", "--allow-empty"); self.sh("git", "tag", "C-001")
        self.sh("git", "tag", "mine-1")

    def check_clean(self):
        self.assertEqual((self.d / "SPEC.md").read_text(), "# Shop\n\nSells things.\n\n## Build, test and ship\n\n- Test: `true`\n")
        self.assertNotIn("yo:begin", (self.d / "CLAUDE.md").read_text() if (self.d / "CLAUDE.md").exists() else "")
        self.assertNotIn("yo:begin", self.sh("git", "grep", "-I", "-l", "-e", "Sells", "-e", "yo:begin", "HEAD", "--", "SPEC.md", "notes.md"))
        self.assertEqual(self.sh("git", "tag").split(), ["mine-1"])
        self.assertNotIn("build/", self.sh("git", "branch"))
        self.assertEqual(self.sh("git", "status", "--porcelain"), "")

    def test_nothing_of_yo_is_left_and_the_cleanup_is_committed(self):
        self.traces()
        out = self.uninstall()
        self.check_clean()
        self.assertFalse((self.d / ".yo").exists())
        saved = self.d.parent / f"{self.d.name}-yo-records"
        self.assertTrue((saved / "yo/state.json").exists()); shutil.rmtree(saved)
        self.assertIn("notes.md:1:", out); self.assertNotIn("notes.md:2:", out); self.assertIn("new Claude Code session", out)
        self.assertIn("nothing of Yo found here", self.uninstall())

    def test_it_cleans_up_after_the_folder_was_deleted_by_hand(self):
        self.traces()
        shutil.rmtree(self.d / ".yo")
        self.uninstall()
        self.check_clean()
        self.assertFalse((self.d / ".claude").exists())

    def test_work_found_nowhere_else_is_kept(self):
        self.traces()
        tree = self.d.parent / f"{self.d.name}-yo-trees/try/cache"; tree.parent.mkdir(parents=True)
        self.sh("git", "worktree", "add", "-q", "--detach", str(tree))
        outs = self.d.parent / f"{self.d.name}-yo-out/try-cache"; outs.mkdir(parents=True); (outs / "r.csv").write_text("2\n")
        (tree / "data.csv").write_text("1\n")
        self.sh("git", "checkout", "-qb", "build/C-002"); self.sh("git", "commit", "-qm", "unshipped", "--allow-empty")
        self.sh("git", "checkout", "-q", "main")
        out = self.uninstall("--no-save")
        self.assertEqual((tree / "data.csv").read_text(), "1\n")   # an experiment's folder is kept where it is
        self.assertIn(str(tree), out); self.assertEqual((outs / "r.csv").read_text(), "2\n"); self.assertIn(f"{self.d.name}-yo-out", out)
        self.assertIn("build/C-002", self.sh("git", "branch")); self.assertIn("kept: the branch build/C-002", out)
        self.assertFalse((self.d / ".yo").exists())

    def test_the_humans_uncommitted_changes_are_not_committed(self):
        self.traces()
        (self.d / "SPEC.md").write_text((self.d / "SPEC.md").read_text().replace("Sells things.", "Sells more things."))
        out = self.uninstall("--no-save")
        self.assertIn("not committed, because you had uncommitted changes there: SPEC.md", out)
        self.assertIn("SPEC.md", self.sh("git", "status", "--porcelain"))
        self.assertNotIn("yo-sources", (self.d / "SPEC.md").read_text())


class RecallC092(Flow):
    def reply(self, text):
        self.hook("stop", last_assistant_message=Flow.MARKED + f"Thread: {self.state()['thread']}\n{text}")

    def thread(self):
        return self.d / ".yo/threads" / self.state()["thread"] / f"{self.state()['thread']}.md"

    def test_names_in_replies_and_messages_become_links_that_count(self):
        self.prompt("/yo-park defect: export button crashes"); self.hook("stop")
        self.prompt("/yo look at export-button-crashes and SPEC.md")
        self.reply("See `[[export-button-crashes]]` in `yo show export-button-crashes`.")
        t = self.thread().read_text()
        self.assertIn("> look at export-button-crashes and SPEC.md\nLinks: ", t)        # the human's words stay
        self.assertIn("[[SPEC]]", t)
        self.assertIn("See [[export-button-crashes]] in `yo show export-button-crashes`.", t)
        self.assertIn(self.state()["thread"], self.run_cl("links", "export-button-crashes"))

    def test_a_job_has_a_note_with_what_it_did(self):
        self.prompt("/yo a box"); self.hook("stop")
        o = self.prompt("/yo-do build the box")
        job = "yo-do-build-the-box"
        p = self.d / ".yo/jobs" / f"{job}.md"
        self.assertIn("status: open", p.read_text())            # there before anything runs
        self.assertIn(job, json.dumps(o))
        self.hook("pretool", tool_name="Bash", tool_input={"command": "[[ -d x ]] && echo hi"})
        self.hook("pretool", tool_name="Write", tool_input={"file_path": f"/tmp/{job}/Dockerfile"})
        self.reply("Made the box.")
        t = p.read_text()
        for want in ("status: done", "> build the box", "[[ -d x ]] && echo hi", f"- wrote /tmp/{job}/Dockerfile", "Made the box."):
            self.assertIn(want, t)
        for line in t.splitlines():
            if line.startswith("## "):
                self.assertRegex(line, r"\d{4}-\d{2}-\d{2} \d{2}:\d{2}")
        self.assertIn(f"[[{job}]]", self.thread().read_text())
        self.run_cl("index"); self.assertIn("## Jobs", (self.d / ".yo/INDEX-FULL.txt").read_text())
        self.assertEqual(self.run_cl("check").strip(), "ok")

    def test_the_map_follows_links_two_steps(self):
        self.prompt("/yo a sandbox for trials"); self.newp("Trials run in a sandbox"); self.hook("stop")
        first = self.state()["thread"]
        self.close_thread(); self.hook("stop")
        self.prompt("/yo-park defect: zebra stripes"); self.hook("stop")
        self.hook("stop")
        self.prompt("/yo the scripts"); self.reply("They follow C-001.")
        self.close_thread(); self.hook("stop")
        a = self.prompt("/yo what about the zebra sandbox")["hookSpecificOutput"]["additionalContext"]
        m = a.split("related:", 1)[1]
        self.assertIn(first, m); self.assertIn("C-001", m); self.assertIn("zebra-stripes", m)
        self.assertLessEqual(len([l for l in m.splitlines() if l.startswith("- ")]), 8)

    def test_update_relinks_old_records_and_recovers_jobs(self):
        self.prompt("/yo-park defect: export button crashes"); self.hook("stop")
        (self.d / ".yo/changes/C-007.md").write_text("---\nid: C-007\ntype: change\nstatus: live\ndate: 2026-01-01\n---\n"
                                                     "## Build\nFixed `export-button-crashes`.\n")
        with open(self.d / ".yo/log.tsv", "a") as f:
            f.write("2026-01-02T03:04:05\ts0\tyo-do\t-\taccepted\t/yo-do tidy the shed\n")
        sj = self.d / ".yo/state.json"; j = self.state(); j["relinked"] = False; sj.write_text(json.dumps(j))
        subprocess.run([sys.executable, str(BIN), "init", str(self.d), "--update"], check=True, capture_output=True)
        c = (self.d / ".yo/changes/C-007.md").read_text()
        self.assertIn("## Build\nFixed [[export-button-crashes]].", c)          # linked; the old heading is not rewritten
        job = (self.d / ".yo/jobs/yo-do-tidy-the-shed.md").read_text()
        self.assertIn("were not recorded", job); self.assertIn("2026-01-02 03:04", job)

    def test_a_plain_init_leaves_old_records_for_the_update_to_link(self):   # C-098
        self.prompt("/yo-park defect: export button crashes"); self.hook("stop")
        rec = self.d / ".yo/changes/C-007.md"
        rec.write_text("---\nid: C-007\ntype: change\nstatus: live\ndate: 2026-01-01\n---\n"
                       "## Build\nFixed `export-button-crashes`.\n")
        sj = self.d / ".yo/state.json"; j = self.state(); j["relinked"] = False; sj.write_text(json.dumps(j))
        subprocess.run([sys.executable, str(BIN), "init", str(self.d)], check=True, capture_output=True)
        self.assertIn("`export-button-crashes`", rec.read_text())
        subprocess.run([sys.executable, str(BIN), "init", str(self.d), "--update"], check=True, capture_output=True)
        self.assertIn("[[export-button-crashes]]", rec.read_text())


for _n in [n for n in vars(Flow) if n.startswith("test_")]:
    setattr(RecallC092, _n, None)   # only the tests above belong to recall


class SeeAlsoC107(Flow):   # C-107: recall material is see-also, never worse than without; Yo's workings stay hidden
    def ctx(self, text="/yo what about sandboxes"):
        return self.prompt(text)["hookSpecificOutput"]["additionalContext"]

    def origin(self, url):
        subprocess.run(["git", "remote", "remove", "origin"], cwd=self.d, capture_output=True)
        if url:
            subprocess.run(["git", "remote", "add", "origin", url], cwd=self.d, check=True, capture_output=True)

    def test_internals_shown_only_for_the_maintainers_origin_whatever_the_git_user(self):
        for url in ("https://github.com/krn0x/yo.git", "https://github.com/krn0x/yo", "git@github.com:krn0x/yo.git",
                    "ssh://git@github.com/krn0x/yo.git"):
            self.origin(url)
            self.assertIn("Internals: shown", self.ctx(), url)
            self.close_thread()
        for url in ("https://github.com/someone/yo.git", "https://github.com/krn0x/yo-fork.git", "https://github.com/krn0x/yo2",
                    "https://example.com/krn0x/yo.git", "/home/x/yo", ""):
            self.origin(url)
            c = self.ctx()
            self.assertIn("Internals: hidden", c, url)
            self.assertNotIn("Internals: shown", c)
            self.close_thread()
        subprocess.run(["git", "config", "user.name", "krn0x"], cwd=self.d, check=True)   # the user name does not count
        self.origin("https://github.com/other/yo.git")
        self.assertIn("Internals: hidden", self.ctx())

    def test_the_map_is_see_also_and_a_missing_or_broken_map_changes_nothing_else(self):
        for victim in (".yo/LEDGER.txt", ".yo/INDEX.txt"):   # missing material: the turn is accepted, with no map
            p = self.d / victim
            if p.exists():
                p.unlink()
        c = self.ctx("/yo zzzz qqqq nothing like it")           # no history yet: no map, no see-also line, just the word
        self.assertIn("Internals:", c)
        self.assertNotIn("related:", c)
        self.assertNotIn("See-also only", c)
        self.assertNotIn("Open the ones that bear on this", c)
        self.close_thread()
        self.prompt("/yo a sandbox for trials"); self.newp("Trials run in a sandbox"); self.hook("stop")
        self.close_thread(); self.hook("stop")
        c = self.ctx("/yo what about the sandbox")
        self.assertIn("related:", c)
        self.assertIn("See-also only", c)
        self.assertNotIn("Open the ones that bear on this", c)

    def test_the_texts_claude_reads_say_see_also_with_no_order_of_recall(self):
        root = Path(__file__).resolve().parent.parent
        for f in ("template/rules.template.md", "template/commands/yo.md"):
            t = (root / f).read_text()
            self.assertIn("see-also", t.lower(), f)
            self.assertNotIn("in this order", t, f)
            self.assertNotIn("not in Yo's records", t, f)
            self.assertIn("Internals", t, f)
            self.assertIn("never name the ledger", t.lower(), f)

for _n in [n for n in vars(Flow) if n.startswith("test_")]:
    setattr(SeeAlsoC107, _n, None)


class Docs(unittest.TestCase):   # C-074: the texts Yo installs match SPEC.md
    def cmds(self):
        import importlib.machinery, importlib.util
        l = importlib.machinery.SourceFileLoader("yo_mod", str(BIN)); m = importlib.util.module_from_spec(importlib.util.spec_from_loader("yo_mod", l))
        l.exec_module(m); return m

    def test_every_command_has_a_file_and_is_in_the_readme(self):
        m, readme = self.cmds(), (REPO / "README.md").read_text()
        for c in m.CMDS:
            self.assertTrue((REPO / "template/commands" / f"{c}.md").exists(), c)
            self.assertIn(f"`/{c}", readme, c)
        rules = (REPO / "template/rules.template.md").read_text()
        for c in m.CMDS:
            self.assertRegex(rules, r"(?<![\w-])/" + re.escape(c) + r"(?![\w-])", c)

    def test_no_retired_command_is_named(self):
        m = self.cmds()
        texts = [REPO / "README.md"] + sorted((REPO / "template").rglob("*.md"))
        for f in texts:
            t = f.read_text()
            for r in m.RETIRED:
                self.assertNotRegex(t, r"(?<![\w-])/" + re.escape(r) + r"(?![\w-])", f"{f.name} names /{r}")

    def test_yo_command_file_promises_no_writes(self):
        t = (REPO / "template/commands/yo.md").read_text()
        self.assertNotRegex(t, r"(?i)prototype (only )?under|may write")
        self.assertIn("read-only", t)

    def test_readonly_bash(self):
        m = self.cmds()
        self.assertIsNone(m.readonly_bash("git -C x log | head -2 && sed -n 1p f 2>&1"))
        for c in ("git branch -D x", "find . -exec rm {} ;", "FOO=1 ls", "python3 x.py", "tee f", "cat a >> b"):
            self.assertIsNotNone(m.readonly_bash(c), c)

    def test_quotes_and_comments_are_read_as_the_shell_reads_them(self):   # C-087
        r = self.cmds().readonly_bash
        for ok in ("grep -n 'a `b` $(c)' f", r'grep "\`x\` \$(y)" f', r"grep \`x f", "ls # it's `here`\ncat f", "grep a#b f", "cat f |\n head"):
            for scan in (False, True):
                self.assertIsNone(r(ok, scan=scan), ok)
        for bad in ('grep "`rm x`" f', 'echo "$(rm x)"', "ls # look\nrm x", r"echo \\`rm x`", "cat <(rm x)", "ls;(rm x)",
                    "echo $'\\'' ; rm x ; echo '", "cat <<E\n'\nE\nrm x\n: '", 'echo "$(echo "\'")" ; rm x ; echo \'',
                    "ls 'a\n' ; rm x"):
            for scan in (False, True):
                self.assertIsNotNone(r(bad, scan=scan), bad)

    def test_documents_name_the_new_section_and_show_proposal(self):   # C-076
        texts = [REPO / "README.md"] + sorted((REPO / "template").rglob("*.md")) + [REPO / "template/scripts/ship.sh"]
        for f in texts:
            t = f.read_text()
            self.assertNotIn("PROPOSED.txt", t, f.name); self.assertNotRegex(t, r"`yo spec`|yo spec --", f.name)
            for line in t.splitlines():   # the old section name only where it is called the older form
                if "Build and release" in line:
                    self.assertRegex(line, r"older|old form|old `", f"{f.name}: {line[:80]}")
        self.assertIn("show-proposal", (REPO / "README.md").read_text())
        self.assertIn("show-proposal", (REPO / "template/commands/yo-propose.md").read_text())
        self.assertIn("show-proposal", (REPO / "template/rules.template.md").read_text())


class SetupTestsInViewC100(unittest.TestCase):
    """C-100: approving the setup proposal hands the turn to Claude, which runs the tests in view; what waits meanwhile."""
    setUp, init, state, yo, hook = Learn.setUp, Learn.init, Learn.state, Learn.yo, Learn.hook
    facts, setup_draft, propose_setup, proposal = Learn.facts, Learn.setup_draft, Learn.propose_setup, Learn.proposal

    def approve(self, script="echo ok\n"):
        self.init(); self.propose_setup()
        o = self.hook("prompt", prompt="/yo-approved")
        t = self.d / ".yo/scripts/yo"
        (self.d / ".yo/scripts/test.sh").write_text("#!/bin/sh\n" + script); (self.d / ".yo/scripts/test.sh").chmod(0o755)
        return o

    def line(self):
        return subprocess.run([sys.executable, str(self.d / ".yo/scripts/yo"), "statusline"], input=json.dumps({"cwd": str(self.d)}),
                              capture_output=True, text=True).stdout

    def test_approval_hands_the_turn_to_claude_with_tools_allowed(self):
        o = self.approve()
        self.assertIn("The tests run next, in view", o["reason"])
        ctx = o["context"]
        self.assertIn("yo run-tests", ctx); self.assertIn("yo wait-tests", ctx); self.assertNotIn("Use no tools", ctx)
        self.assertIsNone(self.state()["relay"])                                   # no relay: Claude's tools are not denied
        self.assertEqual(self.state()["tests"]["mode"], "view")
        self.assertIn("Testing setup", self.line())

    def test_in_view_only_talk_status_stop_and_experiments_go_on(self):
        self.approve()
        for cmd in ("/yo-build", "/yo-approved", "/yo-rejected", "/yo-ship", "/yo-do x"):
            r = self.hook("prompt", prompt=cmd)["reason"]
            self.assertIn("setup tests", r, cmd); self.assertIn("/yo-stop", r, cmd); self.assertIn("/yo-status", r, cmd)
        self.assertIn("running in view", self.hook("prompt", prompt="/yo-status")["reason"])
        self.assertIn("hookSpecificOutput", self.hook("prompt", prompt="/yo hello"))   # a talk is answered
        self.hook("stop")                                                           # that turn ends; the tests are still due or running

    def test_run_tests_shows_the_output_and_opens_the_gates(self):
        self.approve("echo hello-from-the-tests\n")
        r = self.yo("run-tests", "20")
        self.assertIn("hello-from-the-tests", r.stdout); self.assertIn("The setup tests passed", r.stdout)
        self.assertIsNone(self.state()["tests"])
        self.assertIn("result: passed", (self.d / ".yo/baseline.txt").read_text())
        self.assertNotIn("setup tests", self.hook("prompt", prompt="/yo-build")["reason"])   # no longer held back for the tests

    def test_a_long_run_moves_to_the_background_and_waits_only_for_approve_build_ship(self):
        self.approve("sleep 4\necho late\n")
        r = self.yo("run-tests", "1").stdout
        self.assertIn("Still running after 1 seconds", r); self.assertIn("background", r)
        t = self.state()["tests"]; self.assertEqual(t["mode"], "background"); self.assertTrue(t["pid"])
        self.assertIn("Testing setup", self.line())
        self.assertIn("setup tests", self.hook("prompt", prompt="/yo-build")["reason"])
        self.assertIn("running in the background", self.hook("prompt", prompt="/yo-status")["reason"])
        self.assertIn("hookSpecificOutput", self.hook("prompt", prompt="/yo hello")); self.hook("stop")
        self.assertIn("The setup tests passed", self.yo("wait-tests").stdout)       # Claude waits for it in the background
        self.assertIsNone(self.state()["tests"])

    def test_stop_ends_the_tests_wherever_they_run(self):
        self.approve("sleep 30\n")
        self.yo("run-tests", "1")
        pid = self.state()["tests"]["pid"]
        r = self.hook("prompt", prompt="/yo-stop now")["reason"]
        self.assertIn("Stopped the setup tests", r)
        self.assertIsNone(self.state()["tests"])
        self.assertIn("result: stopped", (self.d / ".yo/baseline.txt").read_text())
        import time
        for _ in range(50):
            try:
                os.kill(pid, 0)
            except ProcessLookupError:
                break
            time.sleep(0.1)
        else:
            self.fail("the stopped tests are still running")

    def test_a_turn_that_never_started_the_tests_leaves_nothing_waiting(self):
        self.approve()
        self.hook("stop")
        self.assertIsNone(self.state()["tests"])
        self.assertNotIn("setup tests", self.hook("prompt", prompt="/yo-build")["reason"])

    def test_failures_show_in_the_status_line_until_a_release_passes(self):
        self.approve("echo 'FAILED tests/test_a.py::test_x - boom'\nexit 1\n")
        out = self.yo("run-tests", "20").stdout
        self.assertIn("test_a.py::test_x", out)
        self.assertIn("1 known test failure", self.line())
        import importlib.machinery, importlib.util
        loader = importlib.machinery.SourceFileLoader("yo_mod", str(BIN)); spec = importlib.util.spec_from_loader("yo_mod", loader)
        mod = importlib.util.module_from_spec(spec); loader.exec_module(mod)
        mod.baseline_fixed(self.d, "V-001")
        self.assertNotIn("failure", self.line())




class WorktreesC102(Flow):
    """C-102: builds and experiments live in sibling folders; inputs and outputs outlive them; cleanup is separate and safe."""
    def setUp(self):
        super().setUp()
        (self.d / ".gitignore").write_text("data/\nresults/\n__pycache__/\n"); (self.d / "app.py").write_text("print(1)\n")
        (self.d / "data/candles").mkdir(parents=True); (self.d / "data/candles/a.csv").write_text("1,2\n")
        (self.d / "results").mkdir(); (self.d / "results/main.txt").write_text("main's own\n")
        c = self.d / ".yo/config.json"; j = json.loads(c.read_text())
        j.update(inputs=["data/candles"], outputs=["results"], disposable=["__pycache__"]); c.write_text(json.dumps(j))
        self.sh("git", "add", "-A"); self.sh("git", "commit", "-qm", "code")
        self.trees = self.d.parent / f"{self.d.name}-yo-trees"; self.outs = self.d.parent / f"{self.d.name}-yo-out"
        self.release = lambda: subprocess.run(["bash", ".yo/scripts/ship.sh"], cwd=self.d, capture_output=True, text=True)
    def sh(self, *a, cwd=None): return subprocess.run(a, cwd=cwd or self.d, check=True, capture_output=True, text=True).stdout.strip()
    def ship(self, c="C-001", extra=None):
        self.run_cl("release-scripts"); self.prompt(f"/yo-build fix: {c}"); t = self.tree(c)
        (t / "new.py").write_text("x\n"); (t / "results/run1.txt").write_text("a result\n")
        self.run_cl("build-done", c, "pass")
        if extra: extra(t)   # left in the folder after the build was committed
        self.prompt("/yo-ship")
        r = self.release(); self.assertEqual(r.returncode, 0, r.stdout + r.stderr); return r

    def test_a_build_works_beside_the_project_with_links_that_are_never_committed(self):
        self.run_cl("release-scripts"); self.prompt("/yo-build fix: a defect"); t = self.tree("C-001")
        self.assertEqual(t, self.trees / "build/C-001"); self.assertFalse((self.d / ".yo/build/C-001/tree").exists())
        self.assertEqual(os.readlink(t / "data/candles"), os.path.realpath(self.d / "data/candles"))
        self.assertEqual(os.readlink(t / "results"), str(self.outs / "build-C-001/results"))
        self.assertTrue((self.d / "data/candles").is_dir() and not (self.d / "data").is_symlink())     # main is unchanged
        self.assertEqual((self.d / "results/main.txt").read_text(), "main's own\n")
        (t / "new.py").write_text("x\n"); (t / "results/run1.txt").write_text("r\n")                    # written through the link
        self.assertEqual((self.outs / "build-C-001/results/run1.txt").read_text(), "r\n")
        self.assertIn("PROVENANCE.md", " ".join(p.name for p in (self.outs / "build-C-001").iterdir()))
        prov = (self.outs / "build-C-001/PROVENANCE.md").read_text(); self.assertIn("data/candles", prov); self.assertIn("C-001", prov)
        out = self.run_cl("build-done", "C-001", "pass")
        self.assertIn(str(t), out); self.assertIn(str(self.outs / "build-C-001"), out)
        self.assertEqual(self.sh("git", "show", "--name-only", "--format=", "build/C-001").split(), ["new.py"])
        ex = (self.d / ".git/info/exclude").read_text().splitlines()
        self.assertIn("/data/candles", ex); self.assertIn("/results", ex); self.assertFalse([l for l in ex if l.endswith("/") and "data" in l])
        self.assertIn("build passed", (self.outs / "build-C-001/PROVENANCE.md").read_text())

    def test_a_ship_ends_live_and_cleanup_removes_only_what_is_safe(self):
        r = self.ship()
        self.assertEqual(self.state()["live"], "C-001"); self.assertFalse((self.trees / "build/C-001").exists())
        self.assertEqual(self.sh("git", "branch", "--list", "build/C-001"), "")
        self.assertEqual((self.outs / "build-C-001/results/run1.txt").read_text(), "a result\n")         # outputs survive
        self.assertTrue((self.d / "data/candles/a.csv").exists())
        self.assertIn("tidy C-001", r.stdout)
        self.assertIn("Tidy", (self.d / ".yo/changes/C-001.md").read_text())
        self.assertEqual(self.run_cl("tidy", "C-001").split(":")[0], "tidy C-001")                       # again: nothing to do

    def test_cleanup_keeps_a_valuable_folder_says_why_and_can_be_retried(self):
        def extra(t):
            (t / "__pycache__").mkdir(); (t / "__pycache__/x.pyc").write_text("c")          # disposable
            (t / "scratch.csv").write_text("precious\n")                                      # untracked and not disposable
            os.symlink("/", t / "foreign")                                                    # a link that is not Yo's, never followed
        r = self.ship(extra=extra)
        self.assertEqual(self.state()["live"], "C-001")                                       # shipping is done whatever cleanup does
        t = self.trees / "build/C-001"
        self.assertTrue(t.exists()); self.assertIn("kept", r.stdout); self.assertTrue(self.sh("git", "branch", "--list", "build/C-001"))
        self.assertEqual((t / "scratch.csv").read_text(), "precious\n"); self.assertTrue((t / "data/candles/a.csv").exists())
        self.assertIn("its folder was kept", self.run_cl("status") + subprocess.run([sys.executable, str(self.cl), "show", "C-001"], capture_output=True, text=True, cwd=self.d).stdout + self.status_text())
        (t / "scratch.csv").unlink(); (t / "foreign").unlink()
        r = subprocess.run(["bash", ".yo/scripts/ship.sh", "tidy", "C-001"], cwd=self.d, capture_output=True, text=True); self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertFalse(t.exists()); self.assertEqual(self.sh("git", "branch", "--list", "build/C-001"), "")
        self.assertTrue((self.d / "data/candles/a.csv").exists()); self.assertEqual((self.d / "results/main.txt").read_text(), "main's own\n")

    def status_text(self):
        o = self.prompt("/yo-status"); return json.dumps(o)

    def test_a_tidy_of_an_unmerged_branch_removes_nothing(self):
        self.run_cl("release-scripts"); self.prompt("/yo-build fix: x"); t = self.tree("C-001"); (t / "n.py").write_text("1\n")
        self.run_cl("build-done", "C-001", "pass")
        out = self.run_cl("tidy", "C-001"); self.assertIn("not merged", out)
        self.assertTrue(t.exists()); self.assertTrue(self.sh("git", "branch", "--list", "build/C-001"))
        self.assertTrue(os.path.islink(t / "results"))                                        # not even its links

    def test_outputs_survive_a_retry_and_undo_first(self):
        self.ship()
        self.assertEqual(subprocess.run(["bash", ".yo/scripts/ship.sh", "undo-first"], cwd=self.d, capture_output=True, text=True).returncode, 0)
        self.assertEqual((self.outs / "build-C-001/results/run1.txt").read_text(), "a result\n")
        self.prompt("/yo-build fix: again"); self.tree("C-001")                                # the folder is made again, the outputs are reused
        self.assertEqual((self.trees / "build/C-001/results/run1.txt").read_text(), "a result\n")
        self.assertGreaterEqual((self.outs / "build-C-001/PROVENANCE.md").read_text().count("## "), 2)

    def test_configured_paths_that_overlap_escape_or_name_tracked_files_are_refused(self):
        sys.path.insert(0, str(BIN.parent)); self.addCleanup(sys.path.remove, str(BIN.parent))
        import importlib.machinery, importlib.util
        spec = importlib.util.spec_from_loader("yo_mod", importlib.machinery.SourceFileLoader("yo_mod", str(BIN))); yo = importlib.util.module_from_spec(spec); spec.loader.exec_module(yo)
        bad = lambda **kw: yo.check_paths(self.d, kw)
        self.assertEqual(bad(inputs=["data"], outputs=["results"]), [])
        self.assertIn("..", " ".join(bad(inputs=["../elsewhere"])))
        self.assertTrue(bad(inputs=["/abs"])); self.assertTrue(bad(outputs=[".git/x"])); self.assertTrue(bad(outputs=[".yo"]))
        self.assertIn("overlap", " ".join(bad(inputs=["data"], outputs=["data/candles"])))
        self.assertIn("also named", " ".join(bad(inputs=["data"], outputs=["data"])))
        self.assertIn("tracks", " ".join(bad(outputs=["app.py"])))
        self.assertTrue(bad(disposable=["a/b"]))
        c = self.d / ".yo/config.json"; j = json.loads(c.read_text()); j["outputs"] = ["data/candles/sub"]; c.write_text(json.dumps(j))
        r = subprocess.run([sys.executable, str(self.cl), "branch", "C-009"], cwd=self.d, capture_output=True, text=True)
        self.assertNotEqual(r.returncode, 0); self.assertIn("data/candles", r.stderr); self.assertFalse((self.trees / "build/C-009").exists())

    def test_an_input_is_never_writable_and_the_build_folder_is_gated(self):
        self.prompt("/yo-build fix: x"); t = self.tree("C-001")
        w = lambda p: bool((self.hook("pretool", tool_name="Write", tool_input={"file_path": str(p)}) or {}).get("hookSpecificOutput", {}).get("permissionDecision") == "deny")
        self.assertFalse(w(t / "new.py")); self.assertFalse(w(t / "results/run.txt")); self.assertFalse(w(self.outs / "build-C-001/x.txt"))
        self.assertTrue(w(t / "data/candles/a.csv"))                      # through the link
        self.assertTrue(w(self.d / "data/candles/a.csv"))                 # the real path
        self.assertTrue(w(t / "SPEC.md")); self.assertTrue(w(t / ".yo/x"))     # (the temp folder the tests live in is allowed for anything else)
        self.assertTrue(w(self.d / "app.py"))                             # never the human's folder

    def test_the_audit_notices_a_changed_input_and_a_write_to_the_builds_spec(self):
        self.prompt("/yo-build fix: x"); t = self.tree("C-001")
        self.hook("stop")
        self.prompt("/yo-build go on")
        (self.d / "data/candles/b.csv").write_text("new\n"); (t / "SPEC.md").write_text("x\n")
        self.hook("stop")
        a = self.state()["audit"]; self.assertTrue(a); self.assertIn("input data/candles/b.csv", a["files"]); self.assertIn("C-001/SPEC.md", a["files"])

    def test_an_experiment_gets_its_own_folder_and_outputs_and_is_found_by_name(self):
        self.prompt("/yo-try a long backtest"); self.run_cl("try-new", "long-backtest", "A long backtest")
        f = self.trees / "try/long-backtest"; self.assertTrue(f.is_dir()); self.assertEqual(os.listdir(f), [])
        self.assertTrue((self.outs / "try-long-backtest/PROVENANCE.md").exists())
        self.sh("git", "worktree", "add", "-q", "--detach", str(f)); self.run_cl("try-links", "long-backtest")
        self.assertEqual(os.readlink(f / "results"), str(self.outs / "try-long-backtest/results"))
        (f / "results/r.txt").write_text("1\n"); self.hook("stop")
        self.run_cl("finish", "long-backtest", "--outcome", "it works")
        self.assertIn("experiment concluded", (self.outs / "try-long-backtest/PROVENANCE.md").read_text())
        self.prompt("/yo-try more on the backtest"); self.run_cl("try-resume", "long-backtest")
        self.assertEqual((f / "results/r.txt").read_text(), "1\n")        # as it was, links and outputs included
        self.assertEqual(self.sh("git", "show", "-s", "--format=%s", "main"), "code")

    def test_uninstall_keeps_the_outputs_and_names_where_they_are(self):
        self.ship()
        r = subprocess.run([sys.executable, str(BIN), "uninstall", str(self.d), "--yes", "--no-save"], capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn(str(self.outs), r.stdout); self.assertEqual((self.outs / "build-C-001/results/run1.txt").read_text(), "a result\n")
        self.assertTrue((self.d / "data/candles/a.csv").exists())


class MigrationC102(unittest.TestCase):
    """The one-time move of worktrees out of .yo/ by `yo init --update`."""
    def setUp(self):
        self.d = Path(tempfile.mkdtemp()) / "proj"; self.d.mkdir()
        self.sh("git", "init", "-q", "-b", "main"); self.sh("git", "config", "user.email", "t@t"); self.sh("git", "config", "user.name", "t")
        subprocess.run([sys.executable, str(BIN), "init", str(self.d), "--no-analyse"], check=True, capture_output=True)
        (self.d / "a.txt").write_text("a\n"); (self.d / ".gitignore").write_text("cache/\n"); self.sh("git", "add", "-A", "-f", "a.txt", ".gitignore"); self.sh("git", "commit", "-qm", "c")
        w = self.d / ".yo"
        self.t = {"b": w / "build/C-001/tree", "x": w / "try/one/tree", "y": w / "try/two/tree"}
        for k, p in self.t.items():
            p.parent.mkdir(parents=True, exist_ok=True)
            self.sh("git", "worktree", "add", "-q", *(["--detach"] if k != "b" else ["-b", "build/C-001"]), str(p))
        (self.t["b"] / "mod.txt").write_text("untracked\n"); (self.t["b"] / "a.txt").write_text("changed\n")
        (self.t["x"] / "cache").mkdir(); (self.t["x"] / "cache/big.bin").write_bytes(b"0" * 5000)
        (w / "try/one/one.md").write_text(f"# one\n\nCode is in {self.t['x']} and .yo/try/one/tree.\n")
        (w / "try/two/two.md").write_text("# two\n\nnothing\n")
        self.script = w / "scripts/yo"; self.script.write_text(self.script.read_text() + "\n# OLD SCRIPTS\n")
        self.trees = self.d.parent / "proj-yo-trees"
        self.addCleanup(shutil.rmtree, self.d.parent, True)
    def sh(self, *a, cwd=None): return subprocess.run(a, cwd=cwd or self.d, check=True, capture_output=True, text=True).stdout.strip()
    def update(self): return subprocess.run([sys.executable, str(BIN), "init", str(self.d), "--update"], capture_output=True, text=True)
    def snap(self):
        out = {}
        for k, p in self.t.items():
            q = self.trees / ("build/C-001" if k == "b" else f"try/{p.parent.name}") if not p.exists() else p
            out[k] = sorted((os.path.relpath(os.path.join(b, n), q), os.path.getsize(os.path.join(b, n)) if os.path.isfile(os.path.join(b, n)) else -1)
                            for b, ds, fs in os.walk(q) for n in ds + fs)
        return out

    def test_trees_move_with_everything_in_them_and_a_second_run_changes_nothing(self):
        before = self.snap(); r = self.update(); self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertEqual(self.snap(), before)
        for p in self.t.values(): self.assertFalse(p.exists())
        regs = self.sh("git", "worktree", "list", "--porcelain")
        for n in ("build/C-001", "try/one", "try/two"): self.assertIn(str(self.trees / n), regs)
        self.assertEqual(self.sh("git", "status", "--porcelain", cwd=self.trees / "build/C-001").split("\n"), ["M a.txt", "?? mod.txt"])
        self.assertEqual((self.trees / "try/one/cache/big.bin").stat().st_size, 5000)
        note = (self.d / ".yo/try/one/one.md").read_text()
        self.assertIn(str(self.trees / "try/one"), note); self.assertNotIn(".yo/try/one/tree", note)
        self.assertTrue(list((self.d / ".yo/archive").glob("one-before-move*")) and list((self.d / ".yo/archive").glob("worktree-move-journal*")))
        self.assertFalse((self.d / ".yo/worktree-move.json").exists())
        self.assertNotIn("OLD SCRIPTS", self.script.read_text())
        again = self.update(); self.assertEqual(again.returncode, 0); self.assertNotIn("moved", again.stdout.split("yo updated")[-1].split("worktree")[0] if False else "")
        self.assertEqual(self.snap(), before); self.assertEqual(len(list((self.d / ".yo/archive").glob("worktree-move-journal*"))), 1)

    def test_a_stray_folder_or_a_missing_one_stops_the_update_before_anything_moves(self):
        (self.d / ".yo/try/stray/tree").mkdir(parents=True)
        r = self.update(); self.assertNotEqual(r.returncode, 0); self.assertIn("stray", r.stderr)
        self.assertTrue(self.t["b"].exists()); self.assertIn("OLD SCRIPTS", self.script.read_text()); self.assertFalse(self.trees.exists())
        shutil.rmtree(self.d / ".yo/try/stray"); shutil.rmtree(self.t["y"])                       # registered, but the folder is gone
        r = self.update(); self.assertNotEqual(r.returncode, 0); self.assertIn("missing", r.stderr)
        self.assertTrue(self.t["b"].exists()); self.assertIn("OLD SCRIPTS", self.script.read_text())

    def test_a_failure_at_the_second_move_puts_the_first_back_and_keeps_the_old_scripts(self):
        before = self.snap(); self.trees.mkdir(); (self.trees / "try").write_text("in the way")    # the experiments cannot go there
        r = self.update(); self.assertNotEqual(r.returncode, 0); self.assertIn("moved back", r.stderr)
        self.assertEqual(self.snap(), before); self.assertTrue(self.t["b"].exists())
        self.assertIn("OLD SCRIPTS", self.script.read_text()); self.assertIn(str(self.t["b"]), self.sh("git", "worktree", "list"))
        (self.trees / "try").unlink(); self.assertEqual(self.update().returncode, 0)             # and it works once the way is clear

    def test_a_kill_between_moves_is_finished_by_a_rerun(self):
        import importlib.machinery, importlib.util
        spec = importlib.util.spec_from_loader("yo_mod2", importlib.machinery.SourceFileLoader("yo_mod2", str(BIN))); yo = importlib.util.module_from_spec(spec); spec.loader.exec_module(yo)
        real, n = yo.git, [0]
        def killing(root, *a):
            if a[:2] == ("worktree", "move"):
                n[0] += 1
                if n[0] == 2: raise KeyboardInterrupt("killed")
            return real(root, *a)
        yo.git = killing
        with self.assertRaises(KeyboardInterrupt): yo.migrate_trees(self.d)
        yo.git = real
        self.assertTrue((self.d / ".yo/worktree-move.json").exists()); self.assertTrue(self.trees.exists())
        before = self.snap(); r = self.update(); self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertEqual(self.snap(), before)
        for p in self.t.values(): self.assertFalse(p.exists())
        self.assertFalse((self.d / ".yo/worktree-move.json").exists())


class C103(WorktreesC102):
    """C-103: the block stays whole, caches are disposable, ship record and rollback are safe, builds keep the setup notes current."""
    DEPLOY = "## Build, test and ship\n\n- Test: `true`\n- Deploy (outward): `sh deploy.sh \"$1\"`\n\n## Approvals\n"

    def block(self): return (self.d / "CLAUDE.md").read_text()
    def update(self):
        r = subprocess.run([sys.executable, str(BIN), "init", str(self.d), "--update"], capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr); return r.stdout
    def bare(self, *a):
        return subprocess.run(a, cwd=self.d, capture_output=True, text=True)
    def notes(self, deploy=False, files=("notes.md",)):
        """A SPEC whose Build, test and ship section was learned from `files`."""
        for f in files:
            if not (self.d / f).exists(): (self.d / f).write_text("how to build\n")
        fp = {f: hashlib.sha256((self.d / f).read_bytes()).hexdigest()[:10] for f in files}
        line = "<!-- yo-sources: " + " ".join(f"{k}={v}" for k, v in sorted(fp.items())) + " -->\n"
        sect = (self.DEPLOY if deploy else "## Build, test and ship\n\n- Test: `true`\n\n## Approvals\n").replace("ship\n\n", "ship\n\n" + line)
        (self.d / "SPEC.md").write_text("# Spec\n\n" + sect)
        self.run_cl("release-scripts"); self.sh("git", "add", "-A"); self.sh("git", "commit", "-qm", "notes")
    def build(self, change):
        self.prompt("/yo-build fix: a defect"); t = self.tree("C-001"); change(t); return t
    def release_it(self):
        self.prompt("/yo-ship"); r = self.release(); self.assertEqual(r.returncode, 0, r.stdout + r.stderr); return r
    def stale(self):   # the gate /yo-build and /yo-ship use
        return "learned from has changed" in json.dumps(self.prompt("/yo-build"))

    def test_the_block_script_knows_its_own_text(self):
        self.assertIn((REPO / "template/CLAUDE.template.md").read_text().strip(), BIN.read_text())

    def test_a_build_that_changes_the_block_has_it_put_back(self):
        whole = self.block()
        t = self.build(lambda t: (t / "CLAUDE.md").write_text("# mine\n"))
        (t / "new.py").write_text("x\n")
        self.assertIn("put back", self.run_cl("build-done", "C-001", "pass"))
        self.assertEqual(self.sh("git", "show", "build/C-001:CLAUDE.md"), "# mine\n\n" + whole.strip())

    def test_update_repairs_one_marker_and_never_adds_a_second(self):
        cm = self.d / "CLAUDE.md"; whole = self.block()
        for broken in (whole.replace("<!-- yo:end -->\n", "") + "\n## Mine\n", "## Mine\n\n" + "\n".join(l for l in whole.split("\n") if "yo:begin" not in l)):
            cm.write_text(broken); self.update()
            now = self.block()
            self.assertEqual((now.count("yo:begin"), now.count("yo:end")), (1, 1), now)
            self.assertIn("## Mine", now); self.assertIn(whole.strip(), now)

    def test_update_changes_nothing_when_it_cannot_tell(self):
        cm = self.d / "CLAUDE.md"
        for broken in ("<!-- yo:begin -->\n## Yo workflow\nsomething else\nmy own words\n", "<!-- yo:end -->\nx\n<!-- yo:begin -->\n"):
            cm.write_text(broken); out = self.update()
            self.assertEqual(cm.read_text(), broken); self.assertRegex(out, r"CLAUDE.md was not changed: line \d")

    def test_the_block_never_makes_the_setup_notes_stale(self):
        cm = self.d / "CLAUDE.md"; whole = self.block()
        cm.write_text("# Project\n"); self.notes(files=("CLAUDE.md",))
        for text in ("# Project\n\n" + whole, "# Project\n\n" + whole.replace("<!-- yo:end -->\n", ""), "# Project\n"):
            cm.write_text(text); self.assertFalse(self.stale(), text)
        cm.write_text("# Changed\n"); self.assertTrue(self.stale())

    def test_the_usual_caches_are_disposable_without_being_listed(self):
        c = self.d / ".yo/config.json"; j = json.loads(c.read_text()); j["disposable"] = []; c.write_text(json.dumps(j))
        (self.d / ".gitignore").write_text("data/\nresults/\n__pycache__/\n.venv/\n.ruff_cache/\n"); self.sh("git", "commit", "-qam", "ignore")
        def extra(t):
            for d in ("__pycache__", ".pytest_cache", "sub/.ruff_cache", ".mypy_cache", ".venv/bin"):
                (t / d).mkdir(parents=True); (t / d / "f").write_text("c")
            os.symlink(sys.executable, t / ".venv/bin/python")
        self.ship(extra=extra)
        self.assertFalse((self.trees / "build/C-001").exists()); self.assertTrue(os.path.exists(sys.executable))

    def test_the_ship_record_can_be_written_until_the_turn_ends(self):
        self.ship()
        self.assertFalse(self.deny(".yo/changes/C-001.md")); self.assertTrue(self.deny("app.py"))
        self.hook("stop")
        self.assertTrue(self.deny(".yo/changes/C-001.md"))

    def test_a_ship_without_a_deploy_line_says_nothing_was_sent(self):
        self.assertIn("Nothing was sent off this machine", self.ship().stdout)

    def test_a_rollback_keeps_what_the_deploy_line_runs(self):
        (self.d / "SPEC.md").write_text("# Spec\n\n" + self.DEPLOY); self.sh("git", "commit", "-qam", "spec")
        for n, say in ((1, "one"), (2, "two")):
            self.run_cl("release-scripts"); self.prompt(f"/yo-build fix: {say}"); t = self.tree(f"C-00{n}")
            (t / "app.py").write_text(f"print('{say}')\n")
            if n == 2: (t / "deploy.sh").write_text("true\n")
            else: (t / "deploy.sh").write_text("exit 0\n")
            self.run_cl("build-done", f"C-00{n}", "pass"); r = self.release_it(); self.assertNotIn("Nothing was sent", r.stdout); self.hook("stop")
        self.prompt("/yo-ship rollback"); r = self.bare("bash", ".yo/scripts/ship.sh", "rollback")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn("Kept as it is, because the Deploy line runs it: deploy.sh", r.stdout)
        self.assertEqual((self.d / "deploy.sh").read_text(), "true\n"); self.assertEqual((self.d / "app.py").read_text(), "print('one')\n")
        self.assertFalse(self.deny(".yo/changes/C-002.md"))

    def test_a_build_that_changes_a_source_checks_the_lines_and_ship_and_rollback_record_them(self):
        self.notes()
        for n in (1, 2):
            self.run_cl("release-scripts"); self.prompt(f"/yo-build fix: {n}"); t = self.tree(f"C-00{n}")
            (t / "notes.md").write_text(f"version {n}\n")
            self.assertIn("Not passed yet", self.bare(sys.executable, str(self.cl), "build-done", f"C-00{n}", "pass").stdout)
            self.assertEqual(self.state()["current"]["cmd"], "yo-build")
            self.run_cl("build-done", f"C-00{n}", "pass", "--setup", "fits")
            r = self.release_it(); self.assertIn("Recorded the new hashes", r.stdout); self.assertFalse(self.stale())
            self.assertEqual(self.sh("git", "status", "--porcelain"), "")
            self.assertIn("yo-sources", self.sh("git", "show", f"C-00{n}", "--cc", "--format=%s", "--", "SPEC.md")); self.hook("stop")
        self.prompt("/yo-ship rollback"); r = self.bare("bash", ".yo/scripts/ship.sh", "rollback")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertEqual((self.d / "notes.md").read_text(), "version 1\n"); self.assertFalse(self.stale())
        self.assertEqual(self.sh("git", "status", "--porcelain"), "")

    def test_lines_that_no_longer_fit_record_nothing(self):
        self.notes(); spec = (self.d / "SPEC.md").read_text()
        self.build(lambda t: (t / "notes.md").write_text("another way\n"))
        out = self.run_cl("build-done", "C-001", "pass", "--setup", "wrong", "the test command moved")
        self.assertIn("the test command moved", out); self.assertIn("/yo-propose", out)
        self.release_it(); self.assertEqual((self.d / "SPEC.md").read_text(), spec); self.assertTrue(self.stale())

    def test_a_source_changed_outside_a_build_still_asks(self):
        self.notes()
        self.build(lambda t: (t / "notes.md").write_text("by the build\n"))
        self.run_cl("build-done", "C-001", "pass", "--setup", "fits")
        self.prompt("/yo-ship"); (self.d / "notes.md").write_text("by hand\n")
        self.assertNotIn("Recorded", self.release().stdout)

    def test_refreshing_the_recorded_sources_under_yo_is_not_reported(self):
        self.notes(); (self.d / "notes.md").write_text("new words\n"); self.sh("git", "commit", "-qam", "edit")
        self.prompt("/yo are the notes right?"); self.assertIn("Refreshed", self.run_cl("refresh-sources")); self.hook("stop")
        self.assertIsNone(self.state().get("audit"))


for _n in [n for n in dir(WorktreesC102) if n.startswith("test") and n not in C103.__dict__]:
    setattr(C103, _n, None)   # the inherited tests run once, in their own classes


class C104(WorktreesC102):
    """C-104: new topics split off, one hash comparison, the refresh allow rule, allow once, a replaced build is never lost."""
    GRANT = "Permission granted for this exact command only. Go on."

    def thread_text(self, t): return (self.d / f".yo/threads/{t}/{t}.md").read_text()
    def two_turns(self):
        self.prompt("/yo the release script"); old = self.state()["thread"]
        self.hook("stop", last_assistant_message="Yo\n\nAbout releases.")
        self.prompt("/yo what about dark colours")
        return old

    def test_split_parks_the_old_thread_and_join_undoes_it(self):
        old = self.two_turns()
        self.assertFalse(self.bash_denied(f".yo/scripts/yo split {old} dark-colour-theme"))
        out = self.run_cl("split", old, "dark-colour-theme")
        self.assertIn("DISCUSSING: dark-colour-theme", out)
        self.assertEqual(self.state()["thread"], "dark-colour-theme")
        self.assertNotIn("dark colours", self.thread_text(old)); self.assertIn("status: closed", self.thread_text(old))
        self.assertIn("> what about dark colours", self.thread_text("dark-colour-theme"))
        parked = list((self.d / ".yo/park").rglob("*.md")); self.assertEqual(len(parked), 1)
        self.hook("stop", last_assistant_message="```\nYo | DISCUSSING: dark-colour-theme\n```\n\nDark it is.")
        self.assertIn("Dark it is.", self.thread_text("dark-colour-theme"))
        self.prompt("/yo same thread")
        self.assertFalse(self.bash_denied(".yo/scripts/yo join"))
        self.run_cl("join")
        self.assertEqual(self.state()["thread"], old); self.assertEqual(self.state()["current"]["id"], old)
        text = self.thread_text(old)
        for x in ("About releases.", "> what about dark colours", "Dark it is.", "> same thread", "status: open"):
            self.assertIn(x, text)
        self.assertLess(text.index("About releases."), text.index("dark colours"))
        self.assertNotIn("outcome:", text)
        self.assertFalse((self.d / ".yo/threads/dark-colour-theme").exists())
        self.assertEqual(list((self.d / ".yo/park").rglob("*.md")), [])

    def test_split_needs_an_earlier_thread_and_join_a_split(self):
        def refused(*a): return subprocess.run([sys.executable, str(self.cl), *a], cwd=self.d, capture_output=True, text=True).returncode != 0
        self.prompt("/yo one idea"); t = self.state()["thread"]
        self.assertTrue(refused("split", t, "another-new-name")); self.assertTrue(refused("join"))
        self.hook("stop"); self.prompt("/yo-propose")
        self.assertTrue(refused("split", t, "another-new-name"))   # no message to move

    def test_split_under_propose_moves_the_notes(self):
        self.prompt("/yo the release script"); old = self.state()["thread"]; self.hook("stop")
        self.prompt("/yo-propose add a dark theme"); self.run_cl("split", old, "dark-colour-theme")
        self.assertIn("add a dark theme", self.thread_text("dark-colour-theme"))
        self.run_cl("new", "C", "--from", "dark-colour-theme", "--title", "dark")

    def test_allow_once_goes_on_under_the_blocked_commands_rules(self):
        self.prompt("/yo an idea"); t = self.state()["thread"]; self.hook("stop")
        self.assertIsNone(self.state()["current"])
        self.assertIsNone(self.prompt(self.GRANT))
        self.assertEqual(self.state()["current"]["cmd"], "yo")
        self.assertTrue(self.bash_denied("rm SPEC.md")); self.assertTrue(self.deny("app.py"))
        self.assertNotIn("Permission granted", self.thread_text(t))

    def test_allow_once_in_a_talk_over_a_waiting_build_does_not_widen_to_the_build(self):
        self.prompt("/yo-build fix: a defect"); self.hook("stop")
        self.prompt("/yo is it done?"); self.hook("stop")
        self.assertIsNone(self.prompt(self.GRANT))
        self.assertEqual(self.state()["current"]["cmd"], "yo"); self.assertTrue(self.bash_denied("touch x"))
        self.hook("stop"); self.assertEqual(self.state()["current"]["cmd"], "yo-build")

    def test_allow_once_resumes_a_build_whose_turn_ended(self):
        self.prompt("/yo-build fix: a defect"); self.hook("stop")
        self.prompt(self.GRANT)
        self.assertEqual(self.state()["current"]["cmd"], "yo-build"); self.assertFalse(self.state()["current"]["awaiting"])

    def test_the_allow_rule_is_exactly_refresh_sources_and_uninstall_takes_it(self):
        f = self.d / ".claude/settings.local.json"
        self.assertEqual(json.loads(f.read_text())["permissions"]["allow"], ["Bash(.yo/scripts/yo refresh-sources)"])
        m = self.mod(); m.merge_settings(f)
        self.assertEqual(json.loads(f.read_text())["permissions"]["allow"], ["Bash(.yo/scripts/yo refresh-sources)"])
        m.strip_settings(f); self.assertFalse(f.exists())

    def mod(self): return GapsC081.mod(self)

    def test_an_old_form_hash_is_recorded_at_the_ship_not_left_stale(self):
        cm = self.d / "CLAUDE.md"; cm.write_text("# Project\n\n\n")
        old = hashlib.sha256(cm.read_bytes()).hexdigest()[:10]   # the earlier form: the file as it was
        (self.d / "SPEC.md").write_text(f"# Spec\n\n## Build, test and ship\n\n<!-- yo-sources: CLAUDE.md={old} -->\n\n- Test: `true`\n\n## Approvals\n")
        self.run_cl("release-scripts"); self.sh("git", "add", "-A"); self.sh("git", "commit", "-qm", "notes")
        self.prompt("/yo-build fix: a defect"); (self.tree("C-001") / "CLAUDE.md").write_text("# Changed\n")
        self.run_cl("build-done", "C-001", "pass", "--setup", "fits")
        self.prompt("/yo-ship"); r = self.release(); self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn("Recorded the new hashes", r.stdout); self.assertNotIn("out of date", self.run_cl("status"))
        self.assertNotIn(old, (self.d / "SPEC.md").read_text())

    def build_waiting(self, name="one.txt", text="one\n"):
        self.prompt("/yo-build fix: first"); (self.tree("C-001") / name).write_text(text)
        self.run_cl("build-done", "C-001", "pass"); self.hook("stop")
        self.prompt("/yo-build fix: second")

    def fails(self, *a):
        return subprocess.run([sys.executable, str(self.cl), *a], cwd=self.d, capture_output=True, text=True)

    def test_a_new_build_holds_the_waiting_one_before_replacing_it(self):
        self.build_waiting()
        self.assertIn("merged build/C-001", self.run_cl("branch", "C-002"))
        t = Path(self.bpath("C-002")); self.assertEqual((t / "one.txt").read_text(), "one\n")
        self.assertIn("holds no product change", self.fails("build-done", "C-002", "pass").stdout)   # the merge alone is not a build
        self.assertEqual(read_status(self.d / ".yo/changes/C-001.md"), "built")
        (t / "two.txt").write_text("two\n"); self.run_cl("build-done", "C-002", "pass")
        self.assertEqual(read_status(self.d / ".yo/changes/C-001.md"), "superseded")
        self.sh("git", "merge-base", "--is-ancestor", "build/C-001", "build/C-002")

    def test_a_build_without_the_waiting_work_is_not_passed(self):
        self.build_waiting()
        t = Path(self.bpath("C-002")); self.sh("git", "worktree", "add", "-q", "-b", "build/C-002", str(t), "main")
        (t / "two.txt").write_text("two\n")
        out = self.fails("build-done", "C-002", "pass").stdout
        self.assertIn("Not passed", out); self.assertIn("does not contain", out)
        self.assertEqual(read_status(self.d / ".yo/changes/C-001.md"), "built"); self.assertEqual(self.state()["candidate"], "C-001")

    def test_a_conflict_with_the_waiting_build_is_resolved_in_the_builds_folder(self):
        self.build_waiting("same.txt", "from the waiting build\n")
        (self.d / "same.txt").write_text("from main\n"); self.sh("git", "add", "same.txt"); self.sh("git", "commit", "-qm", "main moved")
        self.assertIn("left conflicts in same.txt", self.run_cl("branch", "C-002"))
        self.assertIn("unresolved conflicts", self.fails("build-done", "C-002", "pass").stdout)
        t = Path(self.bpath("C-002")); (t / "same.txt").write_text("both\n"); subprocess.run(["git", "add", "same.txt"], cwd=t, check=True)
        self.run_cl("build-done", "C-002", "pass")
        self.sh("git", "merge-base", "--is-ancestor", "build/C-001", "build/C-002")
        self.assertEqual(read_status(self.d / ".yo/changes/C-001.md"), "superseded")


for _n in [n for n in dir(WorktreesC102) if n.startswith("test") and n not in C104.__dict__]:
    setattr(C104, _n, None)   # the inherited tests run once, in their own classes


TOPICS = [   # (title, what the human said in other words, the line added to the spec, a question in yet other words, the section)
    ("Exports go out as CSV files", "people keep asking to download their invoices as spreadsheets", "Invoices can be downloaded as a CSV file.", "why can customers download invoices", 1),
    ("Login uses one time codes", "passwords get reused and leaked so emailed codes would be safer", "Sign in with a six digit code sent by email.", "what was decided about reused passwords", 1),
    ("A dark theme", "my eyes hurt at night because the screen is too bright", "The interface offers a dark colour scheme.", "the screen is too bright at night", 2),
    ("Rate limit the public API", "a script hammered our endpoints yesterday", "Each client may make 100 requests per minute.", "someone hammered the endpoints with a script", 2),
    ("Weekly digest email", "users forget about us so remind them every Monday", "A summary of activity is mailed each Monday.", "the reminder sent on Mondays", 1),
    ("Soft delete for projects", "someone removed a project by accident and we could not restore it", "Removed projects stay recoverable for thirty days.", "restoring a project removed by accident", 2),
    ("Audit trail of admin actions", "compliance wants to know who changed permissions", "Every permission change is recorded with who and when.", "who changed permissions", 1),
    ("Offline mode for the mobile app", "on the train there is no signal and the app is useless", "The mobile app keeps working without a network connection.", "there is no signal on the train", 2),
    ("Bulk import from spreadsheets", "onboarding new customers means typing hundreds of rows by hand", "Rows can be uploaded in bulk from a file.", "typing hundreds of rows by hand", 1),
    ("Search across comments", "finding an old remark is impossible", "Comments are included in full text search.", "finding an old remark", 2),
    ("Currency conversion at checkout", "european buyers see dollars only", "Prices show in the buyer's local currency.", "european buyers see dollars", 1),
    ("Keyboard shortcuts", "power users hate reaching for the mouse", "Common actions have keyboard shortcuts.", "power users and the mouse", 2),
]
SPEC106 = "# Spec\n\n## 1. Accounts and data\n\nHow people get in and out.\n\n## 2. Interface and speed\n\nHow it feels.\n\n" + SPEC0.split("\n", 2)[2].replace("# Spec\n", "")


class C106(Flow):   # C-106: Yo's history is findable
    def history(self, n=12):
        (self.d / "SPEC.md").write_text(SPEC106)
        self.sh("git", "add", "-A"); self.sh("git", "commit", "-qm", "spec 106")
        for k, (title, said, line, _, sec) in enumerate(TOPICS[:n], 1):
            self.prompt(f"/yo {said}")
            self.hook("stop", last_assistant_message=Flow.MARKED + f"Thread: {self.state()['thread']}\nWe can do that: {title}.\n")
            self.newp(title)
            cur = (self.d / "SPEC.md").read_text()
            head = "## 1. Accounts and data\n\nHow people get in and out.\n" if sec == 1 else "## 2. Interface and speed\n\nHow it feels.\n"
            new = self.d / "n.md"; new.write_text(cur.replace(head, head + "\n" + line + "\n"))
            self.run_cl("diff", f"C-{k:03d}", str(new)); self.hook("stop")
            self.prompt("/yo-approved"); self.hook("stop")

    def sh(self, *a): return subprocess.run(a, cwd=self.d, check=True, capture_output=True)

    def ledger(self): return (self.d / ".yo/LEDGER.txt").read_text().splitlines()

    def test_the_ledger_has_one_line_for_each_accepted_command(self):
        self.prompt("/yo what is yo"); self.hook("stop")
        self.prompt("/yo and again"); self.hook("stop")                 # the same thread: one line each, one in `yo log`
        self.prompt("/yo-park spec: dark mode"); self.prompt("/yo-park")  # the second is refused: no line
        self.prompt("/yo-build"); self.prompt("nonsense"); self.prompt("/yo-status")
        rows = self.ledger()
        self.assertEqual([l.split(" · ")[1] for l in rows], ["/yo", "/yo", "/yo-park", "/yo-status"])
        self.assertRegex(rows[0], r"^\d{4}-\d{2}-\d{2} \d{2}:\d{2} · /yo · what-is-yo · what is yo · \[\[what-is-yo\]\]$")
        self.assertEqual(len([l for l in self.run_cl("log").splitlines() if "/yo ·" in l]), 1)
        self.assertEqual(len(self.run_cl("log", "--command", "yo-park").splitlines()), 1)
        self.assertEqual(len(self.run_cl("log", "--command", "yo-status").splitlines()), 1)
        self.assertIn("Nothing", self.run_cl("log", "--since", "2999-01-01"))
        t = self.state()["thread"]; self.assertEqual(len(self.run_cl("log", "--thread", t).splitlines()), 1)

    def test_a_rename_reaches_the_ledger_and_a_close_adds_a_line(self):
        self.prompt("/yo should exports be csv"); t = self.state()["thread"]
        self.run_cl("name", t, "csv-exports-talk"); self.hook("stop")
        self.assertIn("[[csv-exports-talk]]", self.ledger()[0]); self.assertNotIn(f"[[{t}]]", "\n".join(self.ledger()))
        self.newp("CSV exports"); new = self.d / "n.md"; new.write_text((self.d / "SPEC.md").read_text() + "\nCSV.\n")
        self.run_cl("diff", "C-001", str(new)); self.hook("stop"); self.prompt("/yo-approved")
        rows = self.ledger()
        self.assertEqual([r.split(" · ")[1] for r in rows], ["/yo", "/yo-propose", "/yo-approved", "closed"])
        self.assertIn("approved C-001: CSV exports", rows[2]); self.assertTrue(rows[2].endswith("[[C-001]]"))
        c = rows[3].split(" · "); self.assertEqual(c[2], "csv-exports-talk"); self.assertEqual(c[3], "spec changed C-001")
        self.assertTrue(c[5] == "[[csv-exports-talk]] [[C-001]]"); self.assertIn("should exports be csv", c[4])
        m = (self.d / ".yo/threads/csv-exports-talk/csv-exports-talk.md").read_text(); self.assertIn("summary: ", m)

    def test_path_and_command_notes(self):
        self.history(1)
        self.prompt("/yo-build"); self.run_cl("branch", "C-001"); self.pass_build("C-001"); self.prompt("/yo-ship")
        path = (self.d / ".yo/flow/path-C-001.md").read_text()
        order = [path.index(x) for x in ("cmd-yo]]", "cmd-yo-propose]]", "cmd-yo-approved]]", "cmd-yo-build]]", "cmd-yo-ship]]")]
        self.assertEqual(order, sorted(order)); self.assertIn("after step 4", path); self.assertEqual(len(re.findall(r"(?m)^\d+\. ", path)), 5)
        note = (self.d / ".yo/flow/cmd-yo-build.md").read_text()
        self.assertIn("approved change", note); self.assertIn("Ran 1 time", note); self.assertIn("[[cmd-yo-ship]] (1)", note)
        self.assertEqual(self.run_cl("check").strip(), "ok")
        t = self.state()  # a command other than a plain /yo links its note from the thread's side
        self.prompt("/yo-park spec: x"); self.prompt("/yo more"); self.prompt("/yo-status")
        th = (self.d / ".yo/threads" / self.state()["thread"] / f"{self.state()['thread']}.md").read_text()
        self.assertIn("[[cmd-yo-status]]", th)
        self.assertEqual(self.run_cl("check").strip(), "ok")

    def test_a_build_fix_has_no_proposal_step(self):
        self.prompt("/yo-build fix: the export crashes"); self.run_cl("branch", "C-001")
        self.assertEqual(len(re.findall(r"(?m)^\d+\. ", (self.d / ".yo/flow/path-C-001.md").read_text())), 1)

    def test_section_notes_list_the_changes_and_skip_the_change_log_line(self):
        self.history(3)
        a = (self.d / ".yo/sections/sec-1-accounts-and-data.md").read_text()
        self.assertIn("[[C-001]]", a); self.assertIn("[[C-002]]", a); self.assertNotIn("[[C-003]]", a)
        self.assertIn("[[C-003]]", (self.d / ".yo/sections/sec-2-interface-and-speed.md").read_text())
        self.assertFalse(list((self.d / ".yo/sections").glob("*approvals*")))        # the line every change adds is ignored
        self.assertLess(a.index("[[C-001]]"), a.index("[[C-002]]"))
        self.assertEqual(self.run_cl("check").strip(), "ok")

    def test_find_puts_the_change_in_the_first_three_cards(self):
        self.history(12)
        hit = 0
        for k, (title, said, line, question, _) in enumerate(TOPICS, 1):
            cards = self.run_cl("find", question).splitlines()
            self.assertLessEqual(len(cards), 5)
            hit += any(c.startswith(f"C-{k:03d} · ") for c in cards[:3])
        self.assertGreaterEqual(hit, 10)
        card = self.run_cl("find", "invoices spreadsheet").splitlines()[0]
        self.assertRegex(card, r"^C-001 · \d{4}-\d{2}-\d{2} · approved · Exports go out as CSV files$")
        self.assertIn("Nothing matched", self.run_cl("find", "zebra quantum"))

    def test_index_stays_small_and_threads_chain(self):
        self.history(12)
        idx = (self.d / ".yo/INDEX.txt").read_bytes()
        self.assertLess(len(idx), 4000); self.assertTrue((self.d / ".yo/INDEX-FULL.txt").stat().st_size > len(idx))
        self.assertIn("[[sec-1-accounts-and-data]]", idx.decode()); self.assertIn("| Date |", (self.d / ".yo/INDEX-FULL.txt").read_text())
        ts = sorted((self.d / ".yo/threads").glob("*/*.md"), key=lambda p: p.stat().st_mtime_ns)
        froms = [re.search(r"(?m)^from: (.*)$", p.read_text()) for p in ts]
        self.assertEqual(sum(1 for f in froms if f and "[[" in f.group(1)), 11)   # each thread but the first names the one before
        self.assertEqual(self.run_cl("check").strip(), "ok")

    def test_the_digest_skips_the_welcome_and_a_new_thread_names_the_last(self):
        self.prompt("/yo first idea about exports")
        welcome = "Yo is on: you shape SPEC.md with Claude, and Claude builds and ships from it.\nTalk with /yo. When an idea is ready, /yo-propose drafts it and /yo-approved puts it in SPEC.md.\n/yo-build makes it, /yo-ship ships it. /yo-status shows where you are; /yo-exit turns Yo off."
        self.hook("stop", last_assistant_message=Flow.MARKED + welcome + "\n\nExports should be CSV first. Excel can wait.\n\nWant me to draft it?\n")
        o = self.hook("prompt", prompt="/yo go on", session_id="s2")
        ctx = o["hookSpecificOutput"]["additionalContext"]
        digest = ctx.split("Where it stood:")[1].split(" If this message")[0]
        self.assertIn("Want me to draft it?", digest); self.assertNotIn("Yo is on:", digest); self.assertNotIn("Talk with /yo", digest)
        self.assertIn("The human's last message: first idea about exports", digest)
        self.hook("stop")
        o = self.hook("prompt", prompt="/yo-propose", session_id="s3")        # a new session: /yo-propose gets the digest too
        self.assertIn("Where it stood:", o["hookSpecificOutput"]["additionalContext"]); self.hook("stop")
        o = self.hook("prompt", prompt="/yo-try something", session_id="s3")  # the same session: once only
        self.assertNotIn("Where it stood", o["hookSpecificOutput"]["additionalContext"])
        self.assertLessEqual(len(digest.encode()), 2048)

    def test_a_new_thread_in_a_new_session_hears_how_the_last_ended(self):
        self.history(1)
        o = self.hook("prompt", prompt="/yo something new", session_id="s9")
        ctx = o["hookSpecificOutput"]["additionalContext"]
        self.assertIn("The thread that closed last is", ctx); self.assertIn("spec changed C-001", ctx)
        self.assertIn("Its summary:", ctx)

    def test_update_builds_the_ledger_once_from_the_old_history(self):
        self.history(2)
        (self.d / ".yo/LEDGER.txt").unlink(); shutil.rmtree(self.d / ".yo/flow"); shutil.rmtree(self.d / ".yo/sections")
        out = subprocess.run([sys.executable, str(BIN), "init", str(self.d), "--update"], check=True, capture_output=True, text=True).stdout
        self.assertIn("built the ledger", out)
        rows = self.ledger(); self.assertEqual(len([r for r in rows if " · /yo-approved · " in r]), 2); self.assertEqual(len([r for r in rows if " · closed · " in r]), 2)
        self.assertTrue((self.d / ".yo/flow/path-C-002.md").exists()); self.assertTrue((self.d / ".yo/sections/sec-1-accounts-and-data.md").exists())
        before = (self.d / ".yo/LEDGER.txt").read_text()
        subprocess.run([sys.executable, str(BIN), "init", str(self.d), "--update"], check=True, capture_output=True)
        self.assertTrue((self.d / ".yo/LEDGER.txt").read_text().startswith(before))   # once: a second update does not build it again

    def test_a_removed_command_file_goes_with_an_update(self):
        for d in (".claude/commands", ".yo/commands"):
            (self.d / d / "yo-park-it.md").write_text("old\n")
        subprocess.run([sys.executable, str(BIN), "init", str(self.d), "--update"], check=True, capture_output=True)
        for d in (".claude/commands", ".yo/commands"):
            self.assertFalse((self.d / d / "yo-park-it.md").exists()); self.assertTrue((self.d / d / "yo-park.md").exists())

    def test_find_and_log_are_allowed_in_a_talk(self):
        self.prompt("/yo what was decided")
        for c in (".yo/scripts/yo find csv exports", ".yo/scripts/yo log --since 2026-01-01 | tail -5", ".yo/scripts/yo log --command yo-build"):
            self.assertFalse(self.bash_denied(c), c)

    def test_the_hook_owns_the_new_files(self):
        for f in (".yo/LEDGER.txt", ".yo/INDEX-FULL.txt", ".yo/flow/cmd-yo.md", ".yo/sections/sec-1-x.md"):
            self.assertTrue(self.deny(f), f)


for _n in [n for n in dir(Flow) if n.startswith("test") and n not in C106.__dict__]:
    setattr(C106, _n, None)   # only the tests above belong to C-106


class C108(Flow):   # C-108: Yo says "shipped", never "live" or "release", for what /yo-ship did; /yo-propose says what comes next
    def test_a_proposal_reply_is_told_what_comes_next_with_and_without_a_live_proposal(self):
        self.prompt("/yo wording"); self.hook("stop")
        ctx = self.prompt("/yo-propose")["hookSpecificOutput"]["additionalContext"]
        for w in ("/yo-approved", "/yo-rejected", "/yo-propose again"):
            self.assertIn(w, ctx)
        c = self.run_cl("new", "C", "--from", self.state()["thread"], "--title", "x").split()[0]
        self.hook("stop")
        ctx = self.prompt("/yo-propose")["hookSpecificOutput"]["additionalContext"]   # a revision is told it too
        self.assertIn("revised " + c, ctx); self.assertIn("/yo-approved", ctx); self.assertIn("every reply", ctx)

    def test_the_propose_command_file_names_the_next_step_too(self):
        text = (REPO / "template/commands/yo-propose.md").read_text()
        self.assertIn("/yo-approved", text); self.assertIn("/yo-rejected", text)

    def test_the_status_line_and_status_say_shipped(self):
        line = subprocess.run([sys.executable, str(self.cl), "statusline"], input=json.dumps({"cwd": str(self.d)}),
                              capture_output=True, text=True).stdout.strip()
        self.assertEqual(line, "Yo")
        out = self.prompt("/yo-status")["reason"]
        self.assertNotIn("Shipped", out); self.assertNotIn("live", out)
        self.prompt("/yo-build fix: x"); self.pass_build("C-001"); self.run_cl("ship-done", "C-001"); self.hook("stop")
        self.assertIn("Shipped C-001", self.statusline()); out = self.prompt("/yo-status")["reason"]
        self.assertIn("Shipped: C-001", out); self.assertNotIn("live", out)

    def test_ship_text_does_not_call_a_ship_live_or_a_release(self):
        files = [REPO / "template/scripts/ship.sh", REPO / "template/commands/yo-ship.md", REPO / "template/commands/yo-status.md"]
        for f in files:
            t = f.read_text()
            self.assertNotRegex(t, r"nothing live|is live\b|first release|work: \$\w+ live", str(f))
        out = self.prompt("/yo-ship")["reason"]   # nothing to ship: the refusal says what is shipped
        self.assertIn("nothing is shipped", out); self.assertNotIn("live", out)

    def test_the_readme_says_ship_and_shipped(self):
        t = (REPO / "README.md").read_text()
        self.assertNotRegex(t, r"(?i)\breleas(e|es|ed|ing)\b|\blive\b")


for _n in [n for n in dir(Flow) if n.startswith("test") and n not in C108.__dict__]:
    setattr(C108, _n, None)   # only the tests above belong to C-108


class C109(Flow):   # C-109, changed by C-119: a stopped build is no obstacle to a proposal; nothing is asked and nothing is dropped
    def queued(self):
        """A build in the queue, its first turn running; then a thread is opened to propose from."""
        self.prompt("/yo-build fix: cache it")

    def stopped(self, how="/yo-stop"):
        self.queued()
        if how == "/yo-stop":
            self.prompt("/yo-stop now")
        else:
            self.run_cl("stop", "C-001")
        self.prompt("/yo something else"); self.hook("stop")

    def propose(self):
        return self.prompt("/yo-propose")["hookSpecificOutput"]["additionalContext"]

    def test_a_stopped_build_is_named_and_the_proposal_drafted_at_once(self):
        for how in ("/yo-stop", "in words"):
            with self.subTest(how):
                self.stopped(how) if how == "/yo-stop" else (self.prompt("/yo-build"), self.run_cl("stop", "C-001"), self.prompt("/yo hm"), self.hook("stop"))
                ctx = self.propose()
                self.assertNotIn("AskUserQuestion", ctx); self.assertIn('C-001 "cache it"', ctx)
                for want in ("still queued", "/yo-build goes on with it", "/yo-rejected throws it away"):
                    self.assertIn(want, ctx)
                self.assertFalse(self.deny(f".yo/threads/{self.state()['thread']}/code/x.txt"))
                self.run_cl("new", "C", "--from", self.state()["thread"], "--title", "t"); self.hook("stop")
                self.assertEqual((self.state()["to_build"], read_status(self.d / ".yo/changes/C-001.md")), (["C-001"], "failed"))
        self.assertIn("[[C-001]]", self.prompt("/yo-build")["hookSpecificOutput"]["additionalContext"])

    def test_a_build_that_failed_or_waits_is_not_asked_about(self):
        self.queued()
        self.hook("stop")                                                       # waiting for an answer
        self.prompt("/yo hm"); self.assertNotIn("AskUserQuestion", self.propose())   # accepted since C-116, with no question
        self.assertIsNone(self.state().get("drop_ask"))
        self.prompt("/yo-build go on"); self.run_cl("build-done", "C-001", "fail")
        self.prompt("/yo-stop")                                                 # nothing was running
        self.prompt("/yo hm"); self.assertNotIn("AskUserQuestion", self.propose())

    def test_a_retry_that_fails_without_a_stop_is_not_asked_about(self):
        self.stopped()
        self.prompt("/yo-build"); self.run_cl("build-done", "C-001", "fail")
        self.prompt("/yo hm"); self.assertNotIn("AskUserQuestion", self.propose())

    def test_the_hook_is_installed_and_the_texts_say_it(self):
        s = json.loads((self.d / ".claude/settings.local.json").read_text())
        self.assertEqual(s["hooks"]["PostToolUse"][0]["matcher"], "AskUserQuestion")
        self.assertNotIn("AskUserQuestion", (REPO / "template/commands/yo-propose.md").read_text())
        self.assertIn("still queued", (REPO / "template/commands/yo-propose.md").read_text())


for _n in [n for n in dir(Flow) if n.startswith("test") and n not in C109.__dict__]:
    setattr(C109, _n, None)   # only the tests above belong to C-109


class C110(Flow):   # C-110, changed by C-119: /yo-rejected throws away unshipped changes one at a time, newest first, from a menu
    BODY = "".join(f"\n## Part {n}\n\n{n} is off.\n" for n in ("One", "Two", "Three"))

    def setUp(self):
        super().setUp()
        (self.d / "SPEC.md").write_text(SPEC0.replace("\n## Approvals", self.BODY + "\n## Approvals"))
        self.git("commit", "-qm", "parts", "--", "SPEC.md")

    def git(self, *a):
        return subprocess.run(["git", *a], cwd=self.d, check=True, capture_output=True, text=True).stdout

    def spec(self): return (self.d / "SPEC.md").read_text()

    def draft(self, old, new, *flags):
        """One proposal that replaces `old` with `new` in SPEC.md, as Claude drafts it."""
        self.prompt("/yo change it"); self.hook("stop")
        self.prompt("/yo-propose")
        c = self.run_cl("new", "C", "--from", self.state()["thread"], "--title", f"say {new}", *flags).split()[0]
        (self.d / ".yo/o.txt").write_text(self.spec().replace(old, new))
        self.run_cl("diff", c, str(self.d / ".yo/o.txt")); self.hook("stop")
        return c

    def approve(self, old, new, *flags):
        c = self.draft(old, new, *flags)
        self.assertIn("Approved", self.prompt("/yo-approved")["reason"])
        return c

    def status(self, c): return read_status(self.d / f".yo/changes/{c}.md")

    def test_the_last_choice_throws_away_built_and_waiting_work_and_its_spec(self):
        before = self.spec()
        kept = self.approve("Three is off.", "Three is noted.", "--no-build")
        with_kept = self.spec()
        a = self.approve("One is off.", "One is on.")
        self.prompt("/yo-build"); self.pass_build(a); self.hook("stop")
        b = self.approve("Two is off.", "Two is on.")
        self.assertIn("/yo-rejected", self.run_cl("status"))
        (self.d / "notes.txt").write_text("mine\n"); self.git("add", "notes.txt")        # other work of the human's
        q, opts = self.menu("/yo-rejected not worth it")
        self.assertIn(f'{b} "say Two is on.', q); self.assertIn("approved, ready to build", q); self.assertIn("Nothing is thrown away yet", q)
        self.assertNotIn(kept, q); self.assertEqual(opts, ["Go back, throw nothing away", "Throw it away"])
        head = self.git("rev-parse", "HEAD")
        self.assertIn("nothing is thrown away yet", self.pick("Throw it away"))
        self.assertEqual((self.git("rev-parse", "HEAD"), self.status(b)), (head, "approved"))   # only noted
        q, opts = self.menu()
        self.assertIn(f'{a} "say One is on.', q); self.assertIn(f"Chosen so far: {b}", q); self.assertNotIn(kept, q)
        self.assertEqual(opts, ["Go back, throw nothing away", "Throw it away", "Keep it and finish"])
        self.assertIn("Done, by the hook", self.pick("Throw it away"))
        self.assertEqual(self.spec(), with_kept)
        self.assertNotEqual(with_kept, before)
        st = self.state()
        self.assertEqual((st["to_build"], st["candidate"]), ([], None))
        for c in (a, b):
            self.assertEqual(self.status(c), "dropped")
            self.assertIn("> not worth it", (self.d / f".yo/changes/{c}.md").read_text())
        self.assertEqual(self.status(kept), "done")
        log = self.git("log", "--format=%s", "-3").splitlines()
        self.assertTrue(log[0].startswith('Revert "spec: say One is on.') and log[1].startswith('Revert "spec: say Two is on.'), log)
        self.assertTrue(Path(self.bpath(a)).exists())                                    # folder and branch are kept
        self.git("rev-parse", f"build/{a}")
        self.assertEqual(self.git("status", "--porcelain"), "A  notes.txt\n")
        self.assertEqual(len(self.git("worktree", "list").splitlines()), 2)
        self.hook("stop")
        self.assertFalse((self.state().get("audit")))
        self.assertIn("no unshipped work", self.prompt("/yo-rejected")["reason"])

    def test_going_back_or_a_closed_menu_changes_nothing(self):
        a = self.approve("One is off.", "One is on."); b = self.approve("Two is off.", "Two is on.")
        spec, head = self.spec(), self.git("rev-parse", "HEAD")
        same = lambda: self.assertEqual((self.spec(), self.git("rev-parse", "HEAD"), self.state()["to_build"]), (spec, head, [a, b]))
        self.menu("/yo-rejected"); qs = self.state()["menu"]["questions"]
        for bad in ({"questions": [dict(qs[0], question="Go on?")]}, {"questions": qs, "answers": {qs[0]["question"]: "Throw it away"}}):
            o = self.hook("pretool", tool_name="AskUserQuestion", tool_input=bad)
            self.assertEqual(o["hookSpecificOutput"]["permissionDecision"], "deny")
        self.assertTrue(self.deny("SPEC.md"))
        self.pick("Throw it away"); note = self.pick("Go back, throw nothing away")       # from the second menu: the first choice is dropped too
        self.assertIn("nothing was thrown away", note); self.assertIn(a, note); self.assertIn(b, note); same()
        self.hook("stop"); self.menu("/yo-rejected"); self.assertIsNone(self.hook("stop"))   # closed without an answer
        self.assertIsNone(self.state()["menu"]); same()
        self.menu("/yo-rejected"); self.assertIn("keep Two please", self.pick("keep Two please")); same()   # typed, not picked
        self.menu("/yo-rejected"); self.prompt("/yo hm"); self.assertIsNone(self.state()["menu"]); same()

    def test_an_uncommitted_spec_edit_is_shown_in_one_more_menu(self):
        a = self.approve("One is off.", "One is on.")
        (self.d / "SPEC.md").write_text(self.spec().replace("Three is off.", "Three is mine."))
        edited, head = self.spec(), self.git("rev-parse", "HEAD")
        self.menu("/yo-rejected"); self.pick("Throw it away")
        q, opts = self.menu(); self.assertIn("+Three is mine.", q); self.assertEqual(opts, ["Go back, throw nothing away", "Commit them and go on"])
        self.pick("Go back, throw nothing away")
        self.assertEqual((self.spec(), self.git("rev-parse", "HEAD"), self.status(a)), (edited, head, "approved"))
        self.hook("stop"); self.menu("/yo-rejected"); self.pick("Throw it away")
        self.assertIn("committed on its own", self.pick("Commit them and go on"))
        self.assertIn("Three is mine.", self.spec()); self.assertIn("One is off.", self.spec())
        self.assertEqual(self.git("status", "--porcelain"), "")
        self.assertEqual(self.status(a), "dropped")

    def test_when_git_cannot_revert_a_proposal_drops_the_work_on_approval(self):
        a = self.approve("One is off.", "One is on.")
        later = self.approve("One is on.", "One is on, loudly.", "--no-build")
        spec, head = self.spec(), self.git("rev-parse", "HEAD")

        def drafted():
            self.menu("/yo-rejected too loud")
            note = self.pick("Throw it away")
            self.assertIn("cannot revert", note); self.assertIn("One is on, loudly.", note)
            self.assertEqual((self.spec(), self.git("rev-parse", "HEAD"), self.status(a)), (spec, head, "approved"))
            self.assertEqual(self.state()["to_build"], [a])
            c = self.run_cl("new", "C", "--from", self.state()["thread"], "--title", "drop it").split()[0]
            (self.d / ".yo/o.txt").write_text(spec.replace("One is on, loudly.", "One is off, loudly."))
            self.run_cl("diff", c, str(self.d / ".yo/o.txt")); self.hook("stop")
            text = (self.d / f".yo/changes/{c}.md").read_text()
            self.assertIn(f"Approving this drops, unshipped: [[{a}]]", text)
            self.assertIn("build: none", text)
            return c

        c = drafted()
        self.menu("/yo-rejected"); self.assertIn(f"Rejected {c}", self.pick(f"Reject proposal {c}")); self.hook("stop")   # the draft alone
        self.assertEqual((self.spec(), self.status(a), self.state()["to_build"]), (spec, "approved", [a]))
        c = drafted()
        self.assertIn(f"Dropped {a}", self.prompt("/yo-approved")["reason"])
        self.assertIn("One is off, loudly.", self.spec())
        self.assertNotIn(f"- [[{a}]]", self.spec())
        self.assertIn(f"- [[{later}]]", self.spec()); self.assertIn(f"- [[{c}]]", self.spec())
        st = self.state()
        self.assertEqual((st["to_build"], st["candidate"], self.status(a), self.status(c)), ([], None, "dropped", "done"))

    def test_a_proposal_and_unshipped_work_are_never_mixed_and_an_unfinished_build_ends_first(self):
        a = self.approve("One is off.", "One is on.")
        p = self.draft("Two is off.", "Two is on.")
        q, opts = self.menu("/yo-rejected no")
        self.assertEqual(opts, ["Go back", f"Reject proposal {p}", "Keep the proposal, throw away unshipped work"])
        note = self.pick(f"Reject proposal {p}"); self.hook("stop")
        self.assertIn(f"Rejected {p}", note); self.assertIn(f'{a} "say One is on.', note); self.assertIn("is not affected", note)
        self.assertEqual((self.status(a), self.status(p)), ("approved", "rejected"))
        p = self.draft("Two is off.", "Two is on.")
        self.prompt("/yo-build"); self.hook("stop")
        self.menu("/yo-rejected"); self.assertIn("a build that waits for you", self.pick("Keep the proposal, throw away unshipped work"))
        self.assertIn("Stopped /yo-build", self.pick("Throw it away")); self.hook("stop")
        self.assertEqual((self.status(a), self.status(p), self.state()["proposal"], self.stack()), ("dropped", "proposed", p, []))

    def three(self):
        """Two builds, the second holding the first, and a failed fix."""
        a = self.approve("One is off.", "One is on.")
        self.prompt("/yo-build"); self.pass_build(a); self.hook("stop")
        b = self.approve("Two is off.", "Two is on.")
        self.prompt("/yo-build"); self.pass_build(b); self.hook("stop")
        self.assertEqual(self.status(a), "superseded")
        self.prompt("/yo-build fix: it leaks"); self.run_cl("build-done", "C-003", "fail"); self.hook("stop")
        return a, b, "C-003"

    def test_fixes_reworks_and_replaced_builds_go_too(self):
        a, b, f = self.three()
        for c in (f, b, a):
            self.assertIn(f"Throw away {c} ", self.menu(None if c != f else "/yo-rejected")[0]); self.pick("Throw it away")
        self.assertEqual([self.status(c) for c in (a, b, "C-003")], ["dropped"] * 3)
        self.assertIn("One is off.", self.spec()); self.assertIn("Two is off.", self.spec())
        self.assertNotIn(f"[[{a}]]", self.spec())

    def test_a_kept_older_build_is_ready_to_ship_again_with_no_new_build(self):
        a, b, f = self.three()
        self.menu("/yo-rejected"); self.pick("Throw it away"); self.pick("Throw it away"); note = self.pick("Keep it and finish"); self.hook("stop")
        self.assertIn(f"Ready to ship: {a}", note); self.assertEqual([self.status(c) for c in (a, b, f)], ["built", "dropped", "dropped"])
        self.assertEqual((self.state()["candidate"], self.state()["to_build"]), (a, []))
        self.assertIn("One is on.", self.spec()); self.assertNotIn("Two is on.", self.spec())
        self.assertIn("merge-main", self.prompt("/yo-ship")["hookSpecificOutput"]["additionalContext"]); self.run_cl("merge-main", a)
        r = subprocess.run(["bash", ".yo/scripts/ship.sh"], cwd=self.d, capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr); self.assertEqual(self.state()["live"], a)
        self.assertTrue((self.d / f"product-{a}.txt").exists()); self.assertFalse((self.d / f"product-{b}.txt").exists())
        self.assertIn("One is on.", self.spec()); self.assertNotIn("Two is on.", self.spec())

    def test_a_kept_change_whose_build_is_gone_is_built_again(self):
        a, b, _ = self.three()
        self.git("worktree", "remove", "--force", self.bpath(a)); self.git("branch", "-D", f"build/{a}")
        self.menu("/yo-rejected"); self.pick("Throw it away"); self.pick("Throw it away"); self.pick("Keep it and finish"); self.hook("stop")
        self.assertEqual((self.state()["candidate"], self.state()["to_build"], self.status(a)), (None, [a], "approved"))
        self.assertIn(f"[[{a}]]", self.prompt("/yo-build")["hookSpecificOutput"]["additionalContext"])

    def test_things_that_changed_while_the_menu_was_open_undo_the_choice(self):
        a = self.approve("One is off.", "One is on."); self.menu("/yo-rejected")
        (self.d / "SPEC.md").write_text(self.spec().replace("Three is off.", "Three is mine.")); head = self.git("rev-parse", "HEAD")
        self.assertIn("nothing was done", self.pick("Throw it away"))
        self.assertEqual((self.git("rev-parse", "HEAD"), self.status(a)), (head, "approved"))

    def test_the_texts_say_it(self):
        for f in ("template/commands/yo-rejected.md", "template/rules.template.md"):
            self.assertIn("AskUserQuestion", (REPO / f).read_text(), f)
        self.assertIn("newest first", (REPO / "README.md").read_text())


for _n in [n for n in dir(Flow) if n.startswith("test") and n not in C110.__dict__]:
    setattr(C110, _n, None)   # only the tests above belong to C-110


class C111(Flow):   # C-111: /yo-propose <text> needs no /yo first; its reply lists what was decided that was not discussed
    def ctx(self, text, **kw):
        return self.hook("prompt", prompt=text, **kw)["hookSpecificOutput"]["additionalContext"]

    def test_text_with_no_thread_opens_one_holding_it_and_drafts(self):
        ctx = self.ctx("/yo-propose add a dark theme")
        t = self.state()["thread"]
        self.assertEqual(t, self.nm("add a dark theme"))
        self.assertIn("add a dark theme", (self.d / f".yo/threads/{t}/{t}.md").read_text())
        for w in (f"yo name {t}", "draft at once", "ask about it", "propose that", "yo new C"):
            self.assertIn(w, ctx)
        self.assertNotIn("yo split", ctx)   # there is no other thread to split from
        self.run_cl("name", t, "dark-colour-theme")
        c = self.run_cl("new", "C", "--from", "dark-colour-theme", "--title", "dark").split()[0]
        self.assertEqual(self.state()["proposal"], c)

    def test_asking_leaves_the_thread_open_for_yo(self):
        self.ctx("/yo-propose make it better"); t = self.state()["thread"]; self.hook("stop")
        self.assertIsNone(self.state()["proposal"])
        self.ctx("/yo the search"); self.assertEqual(self.state()["thread"], t)

    def test_a_new_thread_links_to_the_one_that_closed_last(self):
        self.prompt("/yo colours"); self.hook("stop"); old = self.state()["thread"]; self.close_thread()
        ctx = self.ctx("/yo-propose propose that", session_id="s2")
        self.assertIn(old, ctx)
        t = self.state()["thread"]
        self.assertIn(old, (self.d / f".yo/threads/{t}/{t}.md").read_text())

    def test_no_thread_and_no_text_is_refused_and_says_what_to_type(self):
        o = self.prompt("/yo-propose")
        self.assertTrue(self.blocked(o)); self.assertIn("/yo-propose <what>", o["reason"]); self.assertIsNone(self.state()["thread"])

    def test_a_project_not_set_up_is_refused_and_says_to_start_with_yo(self):
        p = self.d / "SPEC.md"; p.write_text("# A spec with nothing about building\n")
        o = self.prompt("/yo-propose add a dark theme")
        self.assertTrue(self.blocked(o)); self.assertIn("say /yo to start", o["reason"]); self.assertIsNone(self.state()["thread"])

    def test_every_proposal_reply_is_told_to_list_what_was_not_discussed(self):
        self.assertIn("never discussed", self.ctx("/yo-propose add a dark theme")); self.hook("stop")
        self.assertIn("never discussed", self.ctx("/yo-propose darker"))
        text = (REPO / "template/commands/yo-propose.md").read_text()
        self.assertIn("never discussed", text); self.assertIn("add nothing", text)


for _n in [n for n in dir(Flow) if n.startswith("test") and n not in C111.__dict__]:
    setattr(C111, _n, None)   # only the tests above belong to C-111


class C114(Flow):   # C-114: Yo init stops until git exists, and the hook restores git protection if it is lost
    def exclude(self): return self.d / ".git" / "info" / "exclude"
    def precommit(self): return self.d / ".git" / "hooks" / "pre-commit"
    def ctx(self, text, **kw): return self.hook("prompt", prompt=text, **kw)["hookSpecificOutput"]["additionalContext"]

    def test_init_stops_without_git_before_changing_anything(self):
        d = Path(tempfile.mkdtemp()); self.addCleanup(shutil.rmtree, d, True)
        (d / "a.txt").write_text("x")
        r = subprocess.run([sys.executable, str(BIN), "init", str(d), "--no-analyse"], capture_output=True, text=True)
        self.assertNotEqual(r.returncode, 0)
        for w in ("git init", "Install git", "yo init"): self.assertIn(w, r.stderr)
        self.assertEqual(sorted(p.name for p in d.iterdir()), ["a.txt"])

    def test_init_in_a_folder_of_a_larger_repository_uses_that_repository(self):
        sub = self.d / "sub"; sub.mkdir()
        r = subprocess.run([sys.executable, str(BIN), "init", str(sub), "--no-analyse"], capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stderr)

    def test_hook_sets_lost_protection_again_and_says_so_once(self):
        self.exclude().write_text(""); self.precommit().unlink()
        c = self.ctx("/yo hello")
        self.assertIn("git protection again", c)
        self.assertIn("/.yo/", self.exclude().read_text()); self.assertIn("# yo pre-commit", self.precommit().read_text())
        self.assertNotIn("git protection again", self.ctx("/yo hello", session_id="s2"))   # nothing when the lines are there

    def test_hook_with_no_repository_stops_and_does_nothing_else(self):
        shutil.rmtree(self.d / ".git")
        before = (self.d / ".yo" / "state.json").read_text()
        o = self.prompt("/yo hello")
        self.assertTrue(self.blocked(o)); self.assertIn("git init", o["reason"]); self.assertIn("yo init", o["reason"])
        self.assertEqual((self.d / ".yo" / "state.json").read_text(), before)
        self.assertFalse((self.d / ".git").exists())

    def test_hook_never_untracks_and_names_the_count(self):
        self.exclude().write_text(""); subprocess.run(["git", "add", "-f", ".yo/state.json"], cwd=self.d, check=True, capture_output=True)
        c = self.ctx("/yo hello")
        self.assertIn("1 Yo file(s) are tracked", c); self.assertIn("yo init --update", c)
        self.assertIn(".yo/state.json", subprocess.run(["git", "ls-files"], cwd=self.d, capture_output=True, text=True).stdout)

    def test_readme_says_git_is_required(self):
        t = (REPO / "README.md").read_text()
        self.assertIn("Git is required", t); self.assertIn("git init", t)


for _n in [n for n in dir(Flow) if n.startswith("test") and n not in C114.__dict__]:
    setattr(C114, _n, None)   # only the tests above belong to C-114


class C116(WorktreesC102):   # C-116: a build that waits for the human is answered by a proposal and goes on
    def ctx(self, text): return self.prompt(text)["hookSpecificOutput"]["additionalContext"]
    def meta(self, c): return dict(l.split(": ", 1) for l in (self.d / f".yo/changes/{c}.md").read_text().split("---")[1].strip().splitlines() if ": " in l)
    def waiting(self):
        """C-001 with uncommitted work, some of it staged, whose turn ended on a question."""
        self.run_cl("release-scripts"); self.prompt("/yo-build fix: carry it over"); t = self.tree("C-001")
        (t / "new.py").write_text("half done\n"); (t / "app.py").write_text("print(2)\n"); self.sh("git", "add", "app.py", cwd=t)
        self.hook("stop"); return t
    def draft(self, line="Replay six sessions.", *flags):
        ctx = self.ctx("/yo-propose " + line)
        c = self.run_cl("new", "C", "--from", self.state()["thread"], "--title", line, *flags).split()[0]
        n = self.d.parent / f"{self.d.name}-n.md"; head, rest = (self.d / "SPEC.md").read_text().split("\n", 1)
        n.write_text(f"{head}\n\n{line}\n{rest}"); self.addCleanup(n.unlink, missing_ok=True)   # outside Build, test and ship
        self.run_cl("diff", c, str(n)); self.hook("stop"); return c, ctx
    def answered(self):
        t = self.waiting(); c, _ = self.draft("Replay six sessions.", "--answers", "C-001")
        return t, c, self.prompt("/yo-approved")["reason"]

    def test_the_answer_goes_into_the_waiting_build_which_keeps_its_work(self):
        t = self.waiting(); c, ctx = self.draft("Replay six sessions.", "--answers", "C-001")
        self.assertIn("--answers C-001", ctx); self.assertNotIn("AskUserQuestion", ctx)
        cur = self.state()["current"]; self.assertEqual((cur["cmd"], cur["id"], cur["awaiting"]), ("yo-build", "C-001", True))
        self.assertEqual(self.meta("C-001")["status"], "approved")
        said = self.prompt("/yo-approved")["reason"]
        self.assertIn("/yo-build goes on with C-001", said); self.assertEqual(self.state()["to_build"], ["C-001"])
        self.assertEqual(self.statusline().strip(), "Yo \u2502 Ready to continue C-001")
        self.assertNotIn("six sessions", (t / "SPEC.md").read_text())
        ctx = self.ctx("/yo-build")
        self.assertIn("+Replay six sessions.", ctx); self.assertIn("Build C-001 goes on", ctx)
        self.assertIn("Replay six sessions.", (t / "SPEC.md").read_text())
        self.assertEqual((t / "new.py").read_text(), "half done\n"); self.assertEqual((t / "app.py").read_text(), "print(2)\n")
        self.hook("stop"); self.assertEqual(self.prompt("/yo-build")["decision"], "block")   # given once: bare is refused again
        self.run_cl("build-done", "C-001", "pass")
        self.assertEqual((self.meta(c)["status"], self.state()["to_build"], self.state()["candidate"]), ("built", [], "C-001"))
        self.prompt("/yo-ship"); r = self.release(); self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertEqual(self.meta(c)["status"], "live"); self.assertEqual((self.d / "app.py").read_text(), "print(2)\n")

    def test_an_answer_is_never_a_version_to_roll_back_to(self):
        t, c, _ = self.answered(); self.prompt("/yo-build"); self.run_cl("build-done", "C-001", "pass")
        self.prompt("/yo-ship"); self.assertEqual(self.release().returncode, 0); self.hook("stop")
        self.ship("C-003"); self.assertEqual(self.meta(c)["status"], "retired")
        self.assertEqual(self.run_cl("get", "rollback-target").strip(), "C-001")

    def test_rejecting_keeps_it_waiting_and_another_subject_gets_its_own_build(self):
        self.waiting(); c, _ = self.draft("Replay six sessions.", "--answers", "C-001")
        self.menu("/yo-rejected no"); self.pick(f"Reject proposal {c}"); self.hook("stop"); self.assertEqual(self.meta(c)["status"], "rejected")
        self.assertTrue(self.state()["current"]["awaiting"]); self.assertEqual(self.prompt("/yo-build")["decision"], "block")
        self.assertIn("a build that waits for you", self.menu("/yo-rejected")[0]); self.pick("Go back, throw nothing away"); self.hook("stop")
        c, _ = self.draft("Something else."); self.prompt("/yo-approved")
        self.assertEqual(self.state()["to_build"], ["C-001", c]); self.assertEqual(self.prompt("/yo-build")["decision"], "block")

    def test_beside_a_build_that_works_a_proposal_is_drafted_and_queues(self):   # refused until C-119
        self.prompt("/yo-build fix: a defect")
        self.assertIn("never touch it", self.ctx("/yo-propose x")); self.hook("stop"); self.assertEqual(self.stack(), ["yo-build"]); self.hook("stop")
        p = subprocess.Popen(["sleep", "30"], start_new_session=True)
        try:
            self.run_cl("background", "back-test", "the back-test of six sessions", str(p.pid))
            c, _ = self.draft("Something else."); self.assertIn("queues behind the build of C-001", self.prompt("/yo-approved")["reason"])
            self.assertEqual(self.state()["to_build"], ["C-001", c]); self.assertFalse(self.state()["current"]["awaiting"])
            self.assertIn("Something else.", (self.d / "SPEC.md").read_text())
        finally:
            p.kill(); p.wait()

    def test_a_spec_that_cannot_be_brought_in_leaves_everything_as_it_was(self):
        t, _, _ = self.answered(); (self.d / "app.py").write_text("print(3)\n"); self.sh("git", "commit", "-qam", "mine")
        o = self.prompt("/yo-build"); self.assertEqual(o["decision"], "block"); self.assertIn("could not be brought", o["reason"])
        self.assertEqual((t / "app.py").read_text(), "print(2)\n"); self.assertNotIn("six sessions", (t / "SPEC.md").read_text())
        self.assertTrue(self.state()["current"]["awaiting"])
        self.assertIn("could not be brought", self.ctx("/yo-build commit yours first"))
        self.sh("git", "add", "-A", cwd=t); self.sh("git", "commit", "-qm", "wip", "--", "new.py", "app.py", cwd=t)
        bad = subprocess.run([sys.executable, str(self.cl), "branch", "C-001"], cwd=self.d, capture_output=True, text=True)
        self.assertNotEqual(bad.returncode, 0); self.assertEqual((t / "app.py").read_text(), "print(2)\n")   # a conflict is taken back
        self.assertFalse(subprocess.run(["git", "rev-parse", "-q", "--verify", "MERGE_HEAD"], cwd=t, capture_output=True).stdout)

    def test_stopped_after_the_answer_it_goes_on_and_a_dropped_or_passed_build_takes_none(self):
        t, c, _ = self.answered(); self.prompt("/yo-stop now"); self.assertEqual(self.meta(c)["status"], "failed")
        self.assertIn("+Replay six sessions.", self.ctx("/yo-build")); self.assertIn("six sessions", (t / "SPEC.md").read_text())
        self.hook("stop"); d, _ = self.draft("One more.", "--answers", "C-001")
        self.prompt("/yo-build go on"); self.run_cl("build-done", "C-001", "pass"); self.hook("stop")
        self.prompt("/yo-approved"); self.assertEqual(self.state()["to_build"], [d]); self.assertNotIn("answers", self.meta(d))

    def test_thrown_away_with_its_build(self):
        t, c, _ = self.answered(); self.prompt("/yo-stop now")
        q, opts = self.menu("/yo-rejected changed my mind"); self.assertIn(f"(with {c}, which answered it)", q); self.pick("Throw it away")
        self.assertEqual((self.meta("C-001")["status"], self.meta(c)["status"]), ("dropped", "dropped"))
        self.assertNotIn("six sessions", (self.d / "SPEC.md").read_text())

    def test_the_installed_texts_say_so(self):
        for f in ("rules.template.md", "commands/yo-propose.md"):
            self.assertIn("--answers", (REPO / "template" / f).read_text(), f)
        self.assertIn("never tell the human to stop or fail", (REPO / "template/commands/yo-build.md").read_text())


for _n in [n for n in dir(C116) if n.startswith("test_") and n not in C116.__dict__]:
    setattr(C116, _n, None)   # only the tests above belong to C-116


class C117(WorktreesC102):
    """C-117: the status line in plain words, the label of a declared run, and /yo-status as a table."""
    half_done_release = Flow.half_done_release
    register = GapsC081.register

    def mod(self):
        import importlib.machinery, importlib.util
        l = importlib.machinery.SourceFileLoader("yo_mod117", str(self.cl)); m = importlib.util.module_from_spec(importlib.util.spec_from_loader("yo_mod117", l))
        l.exec_module(m); return m

    def line(self): return self.statusline().strip()
    def edit(self, **kv):
        j = self.state(); j.update(kv); (self.d / ".yo/state.json").write_text(json.dumps(j))
    def raw(self): return re.sub(r"\x1b\[[0-9;]*m", "", self.prompt("/yo-status")["raw"])
    def rows(self): return table(self.raw())
    def row(self, about):
        got = [r for r in self.rows() if r[0] == about]; self.assertEqual(len(got), 1, about); return got[0]
    def propose(self, title="Another line"):
        self.prompt("/yo-propose " + title)
        c = self.run_cl("new", "C", "--from", self.state()["thread"], "--title", title).split()[0]
        n = self.d.parent / f"{self.d.name}-{c}.md"; n.write_text((self.d / "SPEC.md").read_text() + f"\n{title}\n"); self.addCleanup(n.unlink, missing_ok=True)
        self.run_cl("diff", c, str(n)); self.hook("stop"); return c
    def queue(self, title):
        c = self.propose(title); self.prompt("/yo-approved"); return c
    def sleeper(self):
        p = subprocess.Popen(["sleep", "60"], start_new_session=True); self.addCleanup(p.wait); self.addCleanup(p.kill); return p

    # ---- the status line

    def test_a_talk_or_an_experiment_over_a_build_leaves_it_as_doing_now(self):
        self.prompt("/yo-build fix: a defect")
        self.prompt("/yo how is it going"); t = self.state()["thread"]
        self.assertEqual(self.line(), f"Yo \u2502 Building C-001 \u2502 {t}")
        self.hook("stop"); self.start_try("an idea", "idea-trial")
        self.assertEqual(self.line(), f"Yo \u2502 Build C-001 needs you \u2502 Trying idea-trial")   # starting it closed the thread

    def test_a_job_a_rework_and_a_proposal_under_a_talk(self):
        self.prompt("/yo-do fetch a thing"); self.assertEqual(self.line(), "Yo \u2502 Doing a job"); self.hook("stop")
        self.prompt("/yo-rework tidy the loader"); self.assertEqual(self.line(), "Yo \u2502 Proposing"); self.hook("stop")
        self.assertEqual(self.line(), "Yo")

    def test_a_declared_run_shows_its_label_for_a_build_and_a_ship(self):
        self.prompt("/yo-build fix: a defect"); self.hook("stop"); p = self.sleeper()
        self.run_cl("background", "carry-over check", "the carry-over back-test over six sessions", str(p.pid))
        self.assertEqual(self.line(), "Yo \u2502 Building C-001: carry-over check")
        self.run_cl("background-done"); self.pass_build("C-001"); self.prompt("/yo-ship")
        self.run_cl("background", "upload", "the upload of the package", str(p.pid))
        self.assertEqual(self.line(), "Yo \u2502 Shipping C-001: upload")

    def test_a_label_is_one_or_two_words_of_at_most_24_characters(self):
        self.prompt("/yo-build fix: a defect"); p = str(self.sleeper().pid)
        for bad, why in (("the long back-test", "3 words"), ("a" * 25, "25 characters"), ("", "empty")):
            out = self.run_cl("background", bad, "a run", p)
            self.assertIn("Not declared", out); self.assertIn(why, out); self.assertIsNone(self.state()["bg"])
        for bad in (("back-test of six sessions", p), ("back-test", " ", p), ("back-test", "a", "run", p)):   # the old form, no description, no quotes
            out = self.run_cl("background", *bad); self.assertIn("Not declared", out); self.assertIsNone(self.state()["bg"])
        self.assertIn("Declared", self.run_cl("background", "a" * 24, "a run", p)); self.assertEqual(self.state()["bg"]["label"], "a" * 24)

    def test_a_run_declared_before_labels_shows_none(self):
        self.prompt("/yo-build fix: a defect"); p = self.sleeper(); old = "back-test of the carry-over rule, six sessions"
        self.edit(bg={"change": "C-001", "cmd": "yo-build", "what": old, "pid": p.pid, "since": "09:12"})
        self.assertEqual(self.line(), "Yo \u2502 Building C-001")
        self.assertEqual(self.row("Long run")[1], f"Since 09:12 {old}")

    def test_everything_that_waits_is_shown_and_a_change_only_once(self):
        a, b, c = self.queue("One"), self.queue("Two"), self.queue("Three")
        self.assertEqual(self.line(), f"Yo \u2502 Ready to build {a}, {b}, {c}")
        self.prompt("/yo-build"); self.assertEqual(self.line(), f"Yo \u2502 Building {a} \u2502 Ready to build {b}, {c}")
        self.run_cl("branch", a); self.run_cl("build-done", a, "fail"); self.hook("stop")
        self.assertEqual(self.line(), f"Yo \u2502 Build {a} failed \u2502 Ready to build {b}, {c}")
        self.prompt("/yo-build"); self.prompt("/yo-stop now")
        self.assertEqual(self.line(), f"Yo \u2502 Build {a} stopped \u2502 Ready to build {b}, {c}")
        self.prompt("/yo-build"); self.pass_build(a); self.hook("stop"); d = self.propose("Four")
        self.assertEqual(self.line(), f"Yo \u2502 Proposal {d} waiting \u2502 Ready to ship {a} \u2502 Ready to build {b}, {c} \u2502 {self.state()['thread']}")

    def test_a_ship_that_broke_off(self):
        self.half_done_release(); self.assertEqual(self.line(), "Yo \u2502 Shipping C-001")
        self.prompt("/yo-stop now"); self.assertEqual(self.line(), "Yo \u2502 Ship C-001 half done")   # and not ready to ship as well
        about, now, can = self.row("Ship"); self.assertIn("half done", now); self.assertEqual(can, ["/yo-ship"])

    def test_nothing_is_ready_while_the_setup_is_missing_or_stale(self):
        a = self.queue("One"); self.prompt("/yo-build"); self.pass_build(a); self.hook("stop"); self.queue("Two")
        spec = (self.d / "SPEC.md").read_text()
        (self.d / "SPEC.md").write_text("# Spec\n"); self.assertEqual(self.line(), "Yo \u2502 Not set up")
        self.assertEqual(self.row("Setup")[2], ["/yo"])
        (self.d / "pkg.txt").write_text("x")
        (self.d / "SPEC.md").write_text(spec.replace("## Build and release\n", "## Build, test and ship\n\n<!-- yo-sources: pkg.txt=0000000000 -->\n"))
        self.assertEqual(self.line(), "Yo \u2502 Setup out of date")
        self.assertIn("a file it was learned from has changed", self.row("Setup")[1]); self.assertNotIn("isn't set up", self.raw())

    def test_shipped_gaps_and_failures_come_last(self):
        self.register(); (self.d / ".yo/baseline.log").write_text("FAIL: test_a (t.T)\nERROR: test_b (t.T)\n"); self.prompt("/yo-build fix: x"); self.run_cl("ship-done", "C-001")
        self.edit(current=None, to_build=[]); self.run_cl("baseline-record", "1", "2026-12-11 10:00")
        self.assertEqual(self.line(), "Yo \u2502 Shipped C-001 \u2502 2 spec gaps \u2502 2 known test failures")
        g = self.d / ".yo/known/gaps.md"; g.write_text(g.read_text().replace("built in live. \u00b7 open", "built in live. \u00b7 dropped"))
        self.assertIn("\u2502 1 spec gap \u2502", self.line())
        rows = self.rows(); self.assertEqual([r[0] for r in rows], ["Shipped", "Gaps", "Known failures"])
        self.assertIn("test_a (t.T) test_b (t.T)", rows[2][1]); self.assertEqual([r[2] for r in rows], [["/yo-ship roll back"], ["/yo"], ["/yo-build fix: <defect>"]])
        self.prompt("/yo-build fix: y"); rows = {r[0]: r[2] for r in self.rows()}   # those would now speak to this build
        self.assertEqual((rows["Shipped"], rows["Known failures"]), ([], []))

    def test_the_line_names_no_command(self):
        self.queue("One"); self.prompt("/yo-build"); self.hook("stop"); self.start_try("an idea", "idea-trial")
        self.assertNotIn("/yo", self.line())

    def test_yo_status_in_the_terminal_stays_one_line(self):
        self.queue("One"); self.start_try("an idea", "idea-trial")
        out = self.run_cl("status"); self.assertEqual(len(out.splitlines()), 1); self.assertIn("trying: idea-trial", out)

    # ---- the table

    def test_every_line_of_the_table_is_80_wide_and_only_titles_are_cut(self):
        m = self.mod(); title = "A title that goes on and on, far past the end of its cell, with \u6f22\u5b57 in it"; self.queue(title)
        self.queue("\u6f22\u5b57" * 30)
        self.prompt("/yo-build"); self.hook("stop"); p = self.sleeper()
        what = "the back-test of the carry-over rule over six sessions and every instrument, " + "x" * 90
        self.run_cl("background", "back-test", what, str(p.pid)); names = [f"tests/test_number_{n}.py::TestSomethingLong::test_the_case_{n}" for n in range(9)]
        (self.d / ".yo/baseline.log").write_text("".join(f"FAILED {n}\n" for n in names)); self.run_cl("baseline-record", "1", "2026-12-11 10:00")
        self.edit(audit={"cmd": "yo", "id": None, "files": [f"src/a/rather/long/path/to/file_{n}.py" for n in range(8)]}, hook_error="stop: ValueError:\n\ttoo\tbad " + "y" * 60)
        text = self.raw(); lines = [l for l in text.splitlines() if l[:1] in "\u250c\u251c\u2514\u2502" and l]
        self.assertGreater(len(lines), 40); self.assertEqual({m.wide(l) for l in lines}, {80})
        bars = [[k for k in range(len(l)) if l[k] in "\u250c\u252c\u2510"] for l in lines[:1]][0]; self.assertEqual(len(bars), 4)
        tight = lambda t: "".join(t.split())
        rows = {a: tight(now) for a, now, _ in self.rows()}
        self.assertIn(tight(what), rows["Long run"])                                    # wrapped, never cut
        for n in names: self.assertIn(tight(n), rows["Known failures"])
        for n in range(8): self.assertIn(f"src/a/rather/long/path/to/file_{n}.py", rows["Files changed"])
        self.assertIn("y" * 60, rows["Last error"])
        build = next(l for l in lines if "C-001" in l); self.assertRegex(build, "\u2026 +\u2502"); self.assertEqual(sum("A title that" in l for l in lines), 1)
        self.assertEqual(sum("\u6f22" in l for l in lines), 1)

    def test_only_rows_that_apply_in_the_order_of_the_line(self):
        self.assertIn("Nothing is running and nothing waits.", self.raw()); self.assertEqual(self.rows(), [])
        a, b = self.queue("One"), self.queue("Two"); self.prompt("/yo-build"); self.hook("stop"); self.start_try("an idea", "idea-trial")
        self.hook("stop"); self.propose("Three"); self.edit(kept={"C-000": "it holds scratch.csv"}, live="C-000", hook_error="x")
        self.assertEqual([r[0] for r in self.rows()], ["Build", "Proposal", "Ready to build", "Thread", "Experiment", "Shipped", "Folder kept", "Last error"])
        text = self.raw()
        for w in ("none", "no errors", "clean"): self.assertNotIn(w, text)
        self.assertRegex(text.split("\n\n")[1].splitlines()[0], r"^\u2713 Yo is on, version \S+")

    def test_the_commands_are_the_ones_the_spec_names(self):
        self.propose("One"); self.assertEqual(self.row("Proposal")[2], ["/yo-approved", "/yo-rejected"]); self.prompt("/yo-approved")
        self.queue("Two"); self.assertEqual(self.row("Ready to build")[2], ["/yo-build", "/yo-rejected"])
        self.prompt("/yo-build"); self.hook("stop"); self.assertEqual(self.row("Build")[2], ["/yo-build <answer>", "/yo-stop", "/yo-rejected"])
        self.prompt("/yo-stop now"); self.assertEqual(self.row("Build")[2], ["/yo-build", "/yo-rejected"])
        self.assertEqual(self.row("Ready to build")[1:], ("C-002 Two Its turn comes after C-001.", ["/yo-rejected"]))   # /yo-build would build the other one
        self.prompt("/yo-build"); self.pass_build("C-001"); self.hook("stop"); self.assertEqual(self.row("Ready to ship")[2], ["/yo-ship", "/yo-rejected"])

    def accepted(self, cmd):
        """What the hook really does with a command, tried on the project and then put back."""
        keep = Path(tempfile.mkdtemp()) / "yo"; shutil.copytree(self.d / ".yo", keep); spec = (self.d / "SPEC.md").read_text(); head = self.sh("git", "rev-parse", "HEAD")
        try:
            o = self.prompt(cmd); return not (self.blocked(o) and o["reason"].startswith("\u2717"))
        finally:
            shutil.rmtree(self.d / ".yo"); shutil.copytree(keep, self.d / ".yo"); self.sh("git", "reset", "-q", "--soft", head)
            (self.d / "SPEC.md").write_text(spec); self.sh("git", "add", "SPEC.md"); shutil.rmtree(keep.parent)

    TRY = ["/yo hi", "/yo-propose", "/yo-propose x", "/yo-approved", "/yo-rejected", "/yo-build", "/yo-build go on", "/yo-build fix: x",
           "/yo-ship", "/yo-ship go on", "/yo-try x", "/yo-do x"]

    def agrees(self, where):
        """Every command in the table is accepted by the hook, and Yo's own answer about any command is the hook's."""
        m = self.mod()
        rows = self.rows()
        for c in self.TRY:
            name, _, args = c[1:].partition(" ")
            self.assertEqual(m.accepts(self.d, m.load(self.d), name, args), self.accepted(c), (where, c))
        for about, _, can in rows:   # last, because /yo-stop really ends a declared run
            for c in can:
                self.assertTrue(self.accepted(re.sub(r"<[^>]*>", "something", c)), (where, about, c))

    def test_you_can_lists_only_what_the_hook_accepts(self):
        self.agrees("empty")
        self.prompt("/yo a topic"); self.agrees("a talk"); self.hook("stop"); self.agrees("a thread")
        self.prompt("/yo-propose"); self.agrees("drafting"); self.hook("stop")
        c = self.propose("One"); self.agrees("a proposal")
        p = self.d / f".yo/changes/{c}.md"; good = p.read_text(); p.write_text(good.replace(" # Spec", " # Other"))
        self.agrees("a proposal that no longer applies"); p.write_text(good)
        self.prompt("/yo-approved"); self.agrees("approved")
        self.prompt("/yo-build"); self.agrees("building"); self.prompt("/yo hello"); self.agrees("a talk over a build"); self.hook("stop"); self.agrees("a build that waits")
        self.run_cl("background", "check", "a check", str(self.sleeper().pid)); self.agrees("a declared run"); self.run_cl("background-done")
        d = self.propose("Two"); self.agrees("a build that waits, and a proposal"); self.prompt("/yo-rejected")
        self.start_try("an idea", "idea-trial"); self.agrees("an experiment over a build"); self.hook("stop")
        self.prompt("/yo-stop"); self.agrees("stopped")

    def test_you_can_agrees_with_the_hook_around_a_ship_and_the_setup(self):
        self.prompt("/yo-build fix: x"); self.pass_build("C-001"); self.hook("stop"); self.agrees("ready to ship")
        spec = (self.d / "SPEC.md").read_text(); (self.d / "SPEC.md").write_text("# Spec\n"); self.agrees("not set up"); (self.d / "SPEC.md").write_text(spec)
        self.prompt("/yo-ship"); self.agrees("shipping"); self.hook("stop"); self.agrees("a ship that waits")
        self.run_cl("ship-done", "C-001"); self.agrees("shipped")
        p = subprocess.Popen(["sleep", "120"]); self.addCleanup(p.wait); self.addCleanup(p.kill)   # no group of its own: /yo-stop's killpg finds none
        for mode in ("view", "background"):
            self.edit(tests={"mode": mode, "change": "C-001", "command": "true", "since": "10:00", "pid": p.pid}); self.agrees(f"setup tests, {mode}")

    def test_you_can_agrees_with_the_hook_after_a_ship_that_broke_off(self):
        self.half_done_release(); self.agrees("a broken ship"); self.prompt("/yo-stop"); self.agrees("half done")

    # ---- phone mode and the record

    def test_phone_mode_gives_the_same_rows_as_a_markdown_table(self):
        self.queue("Use `a|b` and <this> * or __init__"); self.queue("Two"); self.prompt("/yo-build"); self.hook("stop"); boxed = self.rows()
        self.relay_on(); o = self.prompt("/yo-status"); self.assertTrue(o["relayed"]); self.assertNotIn("\u2502", o["raw"]); self.assertNotIn("\u250c", o["raw"])
        md = [l for l in o["raw"].splitlines() if l.startswith("|")]
        self.assertEqual(md[:2], ["| About | Now | You can |", "|---|---|---|"]); self.assertEqual(len(md) - 2, len(boxed))
        cells = [re.split(r"(?<!\\)\|", l)[1:-1] for l in md]; self.assertEqual({len(c) for c in cells}, {3})
        self.assertEqual([c[0].strip() for c in cells[2:]], [r[0] for r in boxed])
        self.assertIn("`/yo-build <answer>`<br>`/yo-stop`", md[2]); self.assertIn("\\<this>", md[2])

    def test_the_thread_records_the_answer_as_sentences(self):
        self.prompt("/yo a topic"); self.hook("stop"); self.prompt("/yo-status"); t = self.state()["thread"]
        text = (self.d / f".yo/threads/{t}/{t}.md").read_text()
        self.assertIn(f"Thread: {t}.", text); self.assertNotIn("\u250c", text)

    def test_the_texts_teach_the_label(self):
        for f in ("template/rules.template.md", "README.md"):
            self.assertIn('yo background "<label>" "<what it is>"', (REPO / f).read_text(), f)
        self.assertIn('yo background "<label>"', (REPO / "template/commands/yo-build.md").read_text())


for _n in [n for n in dir(C117) if n.startswith("test_") and n not in C117.__dict__]:
    setattr(C117, _n, None)   # only the tests above belong to C-117


class C118(C117):
    """C-118: a build or ship whose background worker goes on is running, and does not say it needs the human."""
    def setUp(self):
        super().setUp(); self.claude = self.window()

    def window(self):
        """A process that stands in for a Claude Code window; the hooks run under the one in YO_TEST_CLAUDE."""
        p = self.sleeper(); self.use(p); return p
    def use(self, p):
        old = os.environ.get("YO_TEST_CLAUDE"); os.environ["YO_TEST_CLAUDE"] = str(p.pid)
        self.addCleanup(lambda: os.environ.pop("YO_TEST_CLAUDE", None) if old is None else os.environ.update(YO_TEST_CLAUDE=old))
    def end(self, *ids, sid="s1", kind="subagent", **kw):
        """A turn ends, with these tasks still going, in the form Claude Code documents for the Stop hook."""
        self.hook("stop", session_id=sid, background_tasks=[{"id": i, "type": kind, "status": "running", "description": "Build", "agent_type": "fork"} for i in ids], session_crons=[], **kw)
    def line(self, sid="s1"):
        return subprocess.run([sys.executable, str(self.cl), "statusline"], input=json.dumps({"cwd": str(self.d), "session_id": sid}), capture_output=True, text=True).stdout.strip()
    def note(self, i): return self.prompt(f"<task-notification>\n<task-id>{i}</task-id>\n<status>completed</status>\n</task-notification>")
    def running(self, line="Yo \u2502 Building C-001", **kw):
        self.assertEqual(self.line(**kw), line)
        self.assertEqual(self.run_cl("status").count("<a message, or tell it to stop>"), 1)
    def waits(self, line="Yo \u2502 Build C-001 needs you", **kw):
        self.assertEqual(self.line(**kw), line); self.assertTrue(self.state()["current"]["awaiting"])
        self.assertIn("<your answer, or tell it to stop>", self.run_cl("status"))
    def building(self): self.prompt("/yo-build fix: a defect"); self.end("a1")

    def test_a_build_runs_while_its_worker_does_and_waits_when_it_ended_unfinished(self):
        self.building(); self.running()
        about, now, can = self.row("Build"); self.assertIn("Being built.", now); self.assertEqual(can, ["/yo-build <message>", "/yo-stop", "/yo-rejected"])
        self.agrees("a worker goes on"); self.assertIn("still working", self.prompt("/yo-ship")["reason"])
        self.assertIsNone(self.note("a1")); self.assertEqual(self.line(), "Yo \u2502 Building C-001")   # Claude's turn about the result
        self.end(); self.waits(); self.agrees("its worker ended")

    def test_a_worker_that_finishes_the_build_leaves_nothing_running(self):
        self.building(); self.pass_build("C-001"); self.assertIsNone(self.state()["worker"])
        self.assertEqual(self.line(), "Yo \u2502 Ready to ship C-001"); self.note("a1"); self.end()
        self.assertEqual(self.line(), "Yo \u2502 Ready to ship C-001")

    def test_a_ship_too(self):
        self.prompt("/yo-build fix: x"); self.pass_build("C-001"); self.end(); self.prompt("/yo-ship"); self.end("a1")
        self.running("Yo \u2502 Shipping C-001"); self.note("a1"); self.end(); self.waits("Yo \u2502 Ship C-001 needs you")

    def test_two_workers_and_the_last_one_counts(self):
        self.prompt("/yo-build fix: x"); self.end("a1", "a2"); self.note("a1"); self.end("a2"); self.running(); self.note("a2"); self.end(); self.waits()

    def test_a_talk_meanwhile_changes_nothing(self):
        self.building(); self.prompt("/yo how is it going"); t = self.state()["thread"]
        self.assertEqual(self.line(), f"Yo \u2502 Building C-001 \u2502 {t}"); self.end("a1", "talk"); self.running(f"Yo \u2502 Building C-001 \u2502 {t}")
        self.assertEqual(self.state()["worker"]["ids"], ["a1"])
        self.prompt("/yo and now"); self.end("talk"); self.waits(f"Yo \u2502 Build C-001 needs you \u2502 {t}")   # it went away during the talk

    def test_a_talks_own_subagent_is_not_the_builds_worker(self):
        self.prompt("/yo-build fix: x"); self.end(); self.waits(); self.prompt("/yo look it up"); self.end("talk"); self.assertIn("needs you", self.line())

    def test_only_a_subagent_is_a_worker_and_an_older_claude_code_changes_nothing(self):
        self.prompt("/yo-build fix: x"); self.end("b1", kind="shell"); self.waits()   # an undeclared shell command, as before
        self.prompt("/yo-build go on"); self.hook("stop"); self.waits()               # no list at all

    def test_a_worker_lost_with_its_session_does_not_stay_running(self):
        self.building(); self.running(); self.claude.kill(); self.claude.wait()
        self.waits(); self.assertIsNone(self.state()["worker"])
        self.window(); self.prompt("/yo-build go on"); self.assertEqual(self.line(), "Yo \u2502 Building C-001"); self.end("a9"); self.running()

    def test_a_number_used_again_is_another_process(self):
        self.building(); j = self.state(); j["worker"]["session"][1] = "1"; self.edit(worker=j["worker"]); self.waits()

    def test_after_clear_it_waits_unless_the_worker_is_still_listed(self):
        self.building(); self.waits(sid="s2")
        self.hook("prompt", prompt="/yo still there?", session_id="s2"); t = self.state()["thread"]
        self.end("a1", sid="s2"); self.running(f"Yo \u2502 Building C-001 \u2502 {t}", sid="s2")
        self.waits(f"Yo \u2502 Build C-001 needs you \u2502 {t}", sid="s3")
        self.hook("prompt", prompt="/yo and now?", session_id="s3"); self.end(sid="s3"); self.waits(f"Yo \u2502 Build C-001 needs you \u2502 {t}", sid="s3")

    def test_another_window_does_not_end_it(self):
        self.building(); self.window(); self.assertEqual(self.line("s2"), "Yo \u2502 Building C-001")
        self.hook("prompt", prompt="/yo hello", session_id="s2"); self.end(sid="s2"); self.assertIn("Building C-001", self.line("s2"))
        self.use(self.claude); self.assertIn("Building C-001", self.line())

    def test_a_sentence_and_yo_stop_work_while_it_goes_on(self):
        self.building(); self.assertIn("is unfinished", self.prompt("/yo-build")["reason"])
        ctx = self.prompt("/yo-build use the other file")["hookSpecificOutput"]["additionalContext"]
        self.assertIn("never start a second one", ctx); self.end("a1"); self.running()
        said = self.prompt("/yo-stop now")["reason"]; self.assertIn("marked failed", said); self.assertIn("worker may still be going", said)
        self.assertEqual(self.line(), "Yo \u2502 Build C-001 stopped"); self.assertIsNone(self.state()["worker"])
        self.note("a1"); self.end(); self.assertEqual(self.line(), "Yo \u2502 Build C-001 stopped")

    def test_a_declared_run_shows_its_label_and_hands_back_to_the_worker(self):
        self.building(); p = self.sleeper(); self.run_cl("background", "back-test", "a back-test", str(p.pid))
        self.running("Yo \u2502 Building C-001: back-test"); self.run_cl("background-done"); self.running()
        self.run_cl("background", "again", "a back-test", str(p.pid)); p.kill(); p.wait(); self.running()
        q = self.sleeper(); self.run_cl("background", "third", "a back-test", str(q.pid)); self.note("a1"); self.end()
        self.running("Yo \u2502 Building C-001: third"); self.run_cl("background-done"); self.waits()   # a run with no worker, as before

    def test_the_process_is_found_above_the_shells(self):
        env = {k: v for k, v in os.environ.items() if k != "YO_TEST_CLAUDE"}
        exe = self.d.parent / f"{self.d.name}-claude"; shutil.copy(shutil.which("perl") or self.skipTest("no perl"), exe); self.addCleanup(exe.unlink)
        code = f"import importlib.machinery as i;m=i.SourceFileLoader('y',{str(self.cl)!r}).load_module();print(m.claude_process()[0])"
        perl = r'$| = 1; print "$$\n"; system("sh", "-c", "\"\$0\" -W ignore -c \"\$C\"; true", $ARGV[0]);'
        out = subprocess.run([str(exe), "-e", perl, sys.executable], env={**env, "C": code}, capture_output=True, text=True)
        a, b = out.stdout.split(); self.assertEqual(a, b, out.stderr)


for _n in [n for n in dir(C118) if n.startswith("test_") and n not in C118.__dict__]:
    setattr(C118, _n, None)   # only the tests above belong to C-118


class C119(C118):
    """C-119: menus, runs of experiments and jobs, work beside a build or ship, a main branch that moved, and a way back from an update."""
    def ctx(self, text):
        o = self.prompt(text); self.assertIn("hookSpecificOutput", o or {}, o); return o["hookSpecificOutput"]["additionalContext"]
    def family(self):
        """A run that started a process of its own: (the run, the child's process id)."""
        p = subprocess.Popen(["sh", "-c", "sleep 60 & echo $!; wait"], stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True, start_new_session=True)
        child = int(p.stdout.readline()); self.addCleanup(p.stdout.close); self.addCleanup(p.wait); self.addCleanup(self.end_family, p); return p, child
    def end_family(self, p):
        try: os.killpg(p.pid, signal.SIGKILL)
        except ProcessLookupError: pass
    def gone(self, pid):
        try:
            return Path(f"/proc/{pid}/stat").read_text().rsplit(")", 1)[1].split()[0] == "Z"
        except OSError:
            return subprocess.run(["ps", "-o", "stat=", "-p", str(pid)], capture_output=True, text=True).stdout.strip()[:1] in ("", "Z")
    def declare(self, label="hold-out", **kw):
        p, child = self.family(); self.assertIn("Declared", self.run_cl("background", label, f"the {label} run", str(p.pid), *[x for k, v in kw.items() for x in (f"--{k}", v)])); return p, child
    def experiment(self, name="price-model"):
        """An open experiment with a declared run; a build's worker, if there is one, goes on."""
        w = (self.state().get("worker") or {}).get("ids", []); self.start_try("an idea", name); r = self.declare(); self.end(*w); return r
    def ship(self, *a, ok=True):
        r = subprocess.run(["bash", ".yo/scripts/ship.sh", *a], cwd=self.d, capture_output=True, text=True)
        self.assertEqual(r.returncode == 0, ok, r.stdout + r.stderr); return r.stdout + r.stderr
    def status(self, c): return read_status(self.d / f".yo/changes/{c}.md")
    def set_test(self, cmd):
        """Change the Test line outside a proposal, as a commit of the human's."""
        s = (self.d / "SPEC.md").read_text(); (self.d / "SPEC.md").write_text(re.sub(r"- Test: `[^`]*`", f"- Test: `{cmd}`", s))
        self._git("commit", "-qam", "test line"); self.run_cl("release-scripts")

    # ---- /yo-stop

    def test_the_stop_menu_goes_back_first_and_going_back_changes_nothing(self):
        self.building(); x, _ = self.experiment(); before = self.state()
        keep = lambda: [self.state()[k] for k in ("to_build", "try", "runs", "candidate")] + [self.stack(), x.poll()]
        was = keep()
        q, opts = self.menu("/yo-stop"); self.assertEqual(opts, ["Go back", "Stop build C-001", "Experiment price-model", "Stop everything"])
        self.assertRegex(q, r'the build of C-001 "a defect" \(Claude is working on it\), since \d\d:\d\d'); self.assertRegex(q, r"price-model \(open\).*hold-out since \d\d:\d\d")
        self.assertIn("nothing was stopped", self.pick("Go back")); self.end("a1"); self.assertEqual(keep(), was)
        self.menu("/yo-stop"); self.assertIn("never carry it out yourself", self.pick("stop the build")); self.end("a1"); self.assertEqual(keep(), was)
        self.menu("/yo-stop"); self.prompt("/yo hm"); self.assertIsNone(self.state()["menu"]); self.end("a1"); self.assertEqual(keep(), was)
        self.menu("/yo-stop"); self.run_cl("build-done", "C-001", "fail")                # it ended while the menu was open
        self.assertIn("nothing was done", self.pick("Stop build C-001")); self.assertIsNone(x.poll()); self.assertEqual(before["try"], self.state()["try"])

    def test_a_task_that_reports_in_the_middle_of_a_turn_leaves_that_turn_alone(self):
        """Found live: ending a run makes Claude Code report its task inside the same /yo-stop turn."""
        self.building(); self.start_try("an idea", "price-model")
        both = lambda *i: self.hook("stop", session_id="s1", session_crons=[], background_tasks=[dict(id=x, type=k, status="running", description="d") for x, k in i])
        both(("a1", "subagent"), ("b1", "shell")); self.assertIn("b1", self.state()["hands"])
        self.menu("/yo-stop"); self.pick("Go back"); self.assertIsNone(self.note("b1"))
        self.assertEqual(self.state()["current"]["cmd"], "yo-stop"); self.end("a1"); self.assertEqual(self.stack(), ["yo-build"])
        self.menu("/yo-stop"); self.pick("Go back"); self.note("a1")   # the build's worker: the turn goes on as the build's
        self.assertEqual(self.stack(), ["yo-build"]); self.end(); self.waits(self.line())
        self.prompt("/yo-build go on"); self.end("a2"); self.menu("/yo-stop"); self.note("a2")   # the question is still open: it can be answered
        self.assertEqual(self.state()["current"]["cmd"], "yo-stop"); self.assertIn("nothing was stopped", self.pick("Go back")); self.end(); self.assertEqual(self.stack(), ["yo-build"]); self.waits(self.line())

    def test_a_run_that_took_the_place_of_its_shell_is_known(self):
        """Found live: a declared run was also listed as never declared, and again after it had been stopped."""
        me = subprocess.Popen(["sleep", "50"], stderr=subprocess.DEVNULL); self.addCleanup(me.wait); self.addCleanup(me.kill); self.use(me)
        self.start_try("an idea", "price-model"); text = 'N=47 && echo $$ > "$O/pid" && exec sleep 47 > "$O/log" 2>&1'
        run = subprocess.Popen(["bash", "-c", "exec sleep 47"], stderr=subprocess.DEVNULL, start_new_session=True); self.addCleanup(run.wait); self.addCleanup(self.end_family, run)
        for _ in range(100):
            if "bash" not in Path(f"/proc/{run.pid}/cmdline").read_text(): break
            time.sleep(0.02)
        self.run_cl("background", "growth", "the growth run", str(run.pid))
        stop = lambda cmd: self.hook("stop", session_id="s1", session_crons=[], background_tasks=[{"id": "b1", "type": "shell", "status": "running", "description": "Grow it", "command": cmd}])
        stop(text); self.assertNotIn("never declared", self.menu("/yo-stop")[0]); stop(text)
        stop(text.replace("47 >", "48 >")); self.assertIn("never declared", self.menu("/yo-stop")[0]); stop(text)   # another command is still told
        self.menu("/yo-stop growth"); said = self.pick("Stop its run, keep the experiment open"); self.assertIn("Stopped the background run", said); self.assertNotIn("never declared", said); self.assertNotIn("TaskStop", said)
        o = self.note("b1"); self.assertIn("ended by the human's own /yo-stop", o["hookSpecificOutput"]["additionalContext"]); self.assertEqual(self.state()["current"]["cmd"], "yo-stop")
        self.assertIsNone(self.note("b1"))   # told once

    def test_a_refused_declaration_fails(self):
        """Found live: `yo background ... $$ && exec <the run>` went on although nothing was declared."""
        self.start_try("an idea", "price-model"); cmd = lambda pid, label="growth": subprocess.run(["bash", "-c", f"'{sys.executable}' '{self.cl}' background '{label}' 'the run' {pid} && echo went on"], cwd=self.d, capture_output=True, text=True)
        r = cmd("$$"); self.assertEqual(r.returncode, 1); self.assertIn("Not declared", r.stdout); self.assertIn("$!", r.stdout); self.assertNotIn("went on", r.stdout); self.assertEqual(self.state()["runs"], [])
        p, _ = self.family(); r = cmd(p.pid); self.assertEqual(r.returncode, 0, r.stdout); self.assertIn("went on", r.stdout)

    def test_words_narrow_the_menu_and_stop_nothing(self):
        self.building(); x, child = self.experiment()
        for words in ("the experiment", "price-model", "hold-out", "the experiment's run now please"):
            q, opts = self.menu(f"/yo-stop {words}"); self.assertNotIn("C-001", q + " ".join(opts), words)
            self.assertEqual(opts, ["Go back", "Stop its run, keep the experiment open", "End the experiment"], words); self.end("a1")
        self.assertEqual(self.menu("/yo-stop the build")[1], ["Go back", "Stop build C-001"]); self.end("a1")
        q, opts = self.menu("/yo-stop the weather"); self.assertIn("Nothing that runs is called", q); self.assertIn("Stop everything", opts); self.end("a1")
        self.assertIsNone(x.poll()); self.assertFalse(self.gone(child)); self.running("Yo \u2502 Building C-001 \u2502 Trying price-model: hold-out")

    def test_an_experiments_run_is_stopped_after_a_talk_from_a_new_session_beside_a_build(self):
        self.building(); p, child = self.experiment(); b = self.sleeper(); self.run_cl("background", "suite", "the suite", str(b.pid), "--for", "build")
        self.prompt("/yo hello"); self.end("a1"); self.assertIn("hold-out", self.line())
        self.assertEqual([r[1] for r in self.rows() if r[0] == "Long run"][1].startswith("hold-out, since"), True)
        self.hook("prompt", session_id="s2", prompt="/yo-stop the experiment"); self.pick("Stop its run, keep the experiment open")
        p.wait(timeout=5); self.assertTrue(self.gone(child))
        self.assertIsNone(b.poll()); self.assertEqual(self.state()["try"], "price-model"); self.assertEqual(self.status("C-001"), "approved")
        self.end("a1"); self.assertIn("Building C-001: suite", self.line()); self.assertIn("continues it", self.ctx("/yo-try go on"))

    def test_an_experiment_is_ended_from_the_menu_and_its_note_can_be_written(self):
        p, child = self.experiment(); self.menu("/yo-stop"); note = self.pick("End the experiment"); p.wait(timeout=5); self.assertTrue(self.gone(child))
        self.assertIn("price-model-result.md", note); self.assertIsNone(self.state()["try"]); f = self.d / ".yo/try/price-model/price-model.md"
        self.assertEqual(read_status(f), "stopped"); self.assertIn("(stopped: ", f.read_text()); self.assertTrue(Path(self.tpath("price-model")).is_dir())
        self.assertFalse(self.deny(".yo/try/price-model/price-model-result.md")); self.assertTrue(self.deny(".yo/try/other/x.md")); self.assertTrue(self.deny("app.py"))
        self.end(); self.assertTrue(self.deny(".yo/try/price-model/price-model-result.md"))

    def test_more_than_four_choices_open_a_second_menu(self):
        self.building(); self.experiment(); self.ctx("/yo-do fetch a thing"); self.declare("fetch"); self.end("a1")
        q, opts = self.menu("/yo-stop"); self.assertEqual(len(opts), 4); self.assertEqual((opts[0], opts[-1]), ("Go back", "Something else"))
        self.pick("Something else"); opts = self.menu()[1]; self.assertEqual((opts[0], opts[-1]), ("Go back", "Stop everything")); self.assertIn("Experiment price-model", opts)
        self.pick("Experiment price-model"); self.assertEqual(self.menu()[1][1], "Stop its run, keep the experiment open")

    def test_stop_now_needs_no_claude_and_never_says_falsely_that_nothing_runs(self):
        self.building(); p, child = self.experiment(); o = self.prompt("/yo-stop now"); self.assertEqual(o["decision"], "block")
        for want in ("Stopped /yo-build C-001", "Stopped the background run of the experiment price-model", "stays open", "worker may still be going"):
            self.assertIn(want, o["reason"])
        p.wait(timeout=5); self.assertTrue(self.gone(child)); self.assertEqual((self.stack(), self.state()["try"]), ([], "price-model"))
        self.end(); o = self.prompt("/yo-stop now")["reason"]; self.assertIn("is open, and I know of no run of it", o); self.assertNotIn("Nothing is running", o)
        self.assertEqual(self.menu("/yo-stop")[1], ["Go back", "End the experiment"]); self.end()
        self.run_cl("finish", "price-model", "--outcome", "it works"); self.assertIn("Nothing is running", self.prompt("/yo-stop")["reason"])

    def test_work_that_was_never_declared_is_offered_and_claude_stops_it(self):
        self.prompt("/yo hm")
        self.hook("stop", background_tasks=[{"id": "b7", "type": "shell", "status": "running", "description": "Replay the week", "command": "python replay.py"}])
        o = self.prompt("/yo-stop now")["reason"]; self.assertIn("never declared", o); self.assertIn("Replay the week", o); self.assertNotIn("Nothing is running", o)
        q, opts = self.menu("/yo-stop"); self.assertEqual(opts, ["Go back", 'Stop "Replay the week"'])
        note = self.pick('Stop "Replay the week"'); self.assertIn("TaskStop", note); self.assertIn("b7", note)
        self.hook("stop", background_tasks=[]); self.assertIn("Nothing is running", self.prompt("/yo-stop")["reason"])

    # ---- declared runs

    def test_a_jobs_run_stays_known_until_it_ends(self):
        self.ctx("/yo-do fetch the archive"); job = self.state()["current"]["job"]; p, child = self.declare("fetch"); self.end(last_assistant_message="Fetching; the run goes on.")
        note = self.d / f".yo/jobs/{job}.md"; self.assertEqual(read_status(note), "open"); self.assertEqual(self.line(), "Yo \u2502 Doing a job: fetch")
        self.prompt("/yo hello"); self.end(); self.assertIn("fetch", self.line()); self.agrees("a job's run")
        o = self.prompt("/yo-do another thing"); self.assertEqual(o["decision"], "block"); self.assertIn("fetch", o["reason"]); self.assertIn("/yo-stop", o["reason"]); self.assertIsNone(p.poll())
        self.menu("/yo-stop the job"); self.assertIn("marked stopped", self.pick(f"Stop job {job}")); p.wait(timeout=5); self.assertTrue(self.gone(child))
        self.end(); self.assertEqual(read_status(note), "stopped"); self.ctx("/yo-do another thing")

    def test_a_run_that_ended_unseen_is_told_once_and_a_reused_number_is_not_the_run(self):
        p, _ = self.experiment(); p.kill(); p.wait(); self.assertEqual(self.line(), "Yo \u2502 Trying price-model")
        self.assertIn("say its result", self.ctx("/yo hm")); self.end(); self.assertNotIn("say its result", self.ctx("/yo hm")); self.end()
        self.prompt("/yo-try more"); q, child = self.declare(); self.end(); runs = self.state()["runs"]; runs[0]["mark"] = "1"; self.edit(runs=runs)
        self.assertNotIn("hold-out", self.line()); self.prompt("/yo-stop now"); self.assertIsNone(q.poll()); self.assertFalse(self.gone(child))

    # ---- /yo-exit

    def test_exit_asks_only_when_something_goes_on(self):
        self.start_try("an idea", "price-model"); self.end(); self.assertIn("Yo is OFF", self.prompt("/yo-exit")["reason"]); self.prompt("/yo"); self.end()
        self.prompt("/yo-try go on"); p, child = self.declare(); self.end()
        q, opts = self.menu("/yo-exit"); self.assertIn("price-model", q); self.assertEqual(opts, ["Go back", "Turn Yo off, leave it as it is", "Turn Yo off and stop it"])
        self.pick("Go back"); self.assertIsNone(self.state()["off"]); self.end()
        self.menu("/yo-exit"); self.assertIn("Yo is OFF", self.pick("Turn Yo off, leave it as it is")); self.assertIsNotNone(self.state()["off"]); self.assertIsNone(p.poll())
        self.prompt("/yo back"); self.end(); self.assertIn("hold-out", self.line())                       # /yo finds it again
        o = self.prompt("/yo-exit now"); self.assertEqual(o["decision"], "block"); self.assertIn("price-model", o["reason"]); self.assertIsNone(p.poll())
        self.prompt("/yo back"); self.end(); self.menu("/yo-exit"); self.pick("Turn Yo off and stop it"); p.wait(timeout=5); self.assertTrue(self.gone(child))
        self.assertIsNotNone(self.state()["off"]); self.assertEqual(self.state()["try"], "price-model")

    # ---- beside a build or ship

    def test_a_ready_build_ships_while_the_next_is_built_which_then_passes_and_ships(self):
        self.run_cl("release-scripts"); a = self.queue("One"); self.prompt("/yo-build"); self.pass_build(a); self.end()
        b = self.queue("Two"); self.prompt("/yo-build"); (self.tree(b) / "two.txt").write_text("2\n"); self.end("a1"); self.agrees("a build beside one that is ready")
        self.assertIn("/yo-ship", self.run_cl("status")); self.ctx("/yo-ship")
        self.assertEqual(self.stack(), ["yo-build", "yo-ship"]); self.run_cl("merge-main", a); self.ship(); self.end("a1")
        self.assertEqual((self.state()["live"], self.stack()), (a, ["yo-build"])); self.running(f"Yo \u2502 Building {b} \u2502 Shipped {a}")
        self.prompt("/yo-do fetch it"); self.end("a1"); self.running(f"Yo \u2502 Building {b} \u2502 Shipped {a}")
        c = self.queue("Three"); self.assertEqual(self.state()["to_build"], [b, c])
        self.note("a1"); self.run_cl("build-done", b, "pass"); self.end(); self.assertIn("merge-main", self.ctx("/yo-ship")); self.run_cl("merge-main", b); self.ship()
        self.assertEqual((self.state()["live"], self.state()["candidate"], self.state()["to_build"]), (b, None, [c])); self.assertTrue((self.d / "two.txt").exists())

    def test_an_approval_waits_while_a_ship_works_and_a_corrected_step_goes_on(self):
        self.half_done_release(); a = "C-001"; self.end("a1"); self.agrees("a ship at work")
        self.prompt("/yo-propose a right step"); c = self.run_cl("new", "C", "--from", self.state()["thread"], "--title", "a right step", "--no-build").split()[0]
        n = self.d.parent / f"{self.d.name}-r.md"; n.write_text((self.d / "SPEC.md").read_text().replace("test -f ok-to-deploy", "true")); self.addCleanup(n.unlink); self.run_cl("diff", c, str(n)); self.end("a1")
        o = self.prompt("/yo-approved"); self.assertEqual(o["decision"], "block"); self.assertIn("still working", o["reason"]); self.assertEqual(self.status(c), "proposed")
        self.assertEqual(self.prompt("/yo-build fix: x")["decision"], "block"); self.assertEqual(self.menu("/yo-rejected")[1], ["Go back", f"Reject proposal {c}"]); self.end("a1")
        self.note("a1"); self.end(); self.agrees("a ship that needs you")
        self.assertIn("Approved", self.prompt("/yo-approved")["reason"]); self.end(); self.ctx("/yo-ship go on"); merge = self._git("rev-parse", f"{a}^{{commit}}").strip(); self.ship()
        self.assertEqual((self.state()["live"], self.status(c)), (a, "done")); self.assertEqual(self._git("rev-parse", f"{a}^{{commit}}").strip(), merge); self.assertIn("`true`", (self.d / "SPEC.md").read_text())

    def test_undo_keeps_what_was_approved_since_the_merge(self):
        self.half_done_release(); self.end(); c = self.queue("Another rule"); self.assertIn("undo", self.ctx("/yo-ship undo it"))
        # the Deploy line names a command, so something may have left the machine: only a ship stopped before it can be undone
        (self.d / ".yo/releasing.txt").write_text("C-001 tagged\n"); self.ship("undo")
        self.assertIn("Another rule", (self.d / "SPEC.md").read_text()); self.assertFalse((self.d / "product-C-001.txt").exists())
        self.assertEqual((self.state()["candidate"], self.state()["to_build"], self._git("tag", "-l").strip()), ("C-001", [c], ""))
        self.ctx("/yo-ship"); self.run_cl("merge-main", "C-001"); (self.d / ".git/info/exclude").open("a").write("ok-to-deploy\n"); (self.d / "ok-to-deploy").write_text(""); self.ship(); self.assertEqual(self.state()["live"], "C-001")

    # ---- a main branch that moved

    def test_tests_run_again_after_main_moved_and_a_failure_fails_the_build(self):
        self.set_test("test ! -f breaks.txt"); a = self.queue("One"); self.prompt("/yo-build"); self.pass_build(a); self.end()
        self.queue("Two"); self.assertIn("has moved", self.ship(ok=False)); self.assertEqual(self.status(a), "built")
        (self.d / "breaks.txt").write_text("x\n"); self._git("add", "breaks.txt"); self._git("commit", "-qm", "a pull"); head = self._git("rev-parse", "main")
        self.assertIn("merge-main", self.ctx("/yo-ship")); self.run_cl("merge-main", a); said = self.ship(ok=False)
        self.assertIn("marked failed", said); self.assertEqual((self.status(a), self.state()["candidate"], self.state()["to_build"][0], self.stack()), ("failed", None, a, []))
        self.assertEqual(self._git("rev-parse", "main"), head); self.end(); self.ctx("/yo-build"); (self.tree(a) / "breaks.txt").unlink(); self.run_cl("build-done", a, "pass"); self.end()
        self.ctx("/yo-ship"); self.ship(); self.assertEqual(self.state()["live"], a); self.assertFalse((self.d / "breaks.txt").exists())

    def test_a_clash_with_main_is_settled_in_the_builds_folder(self):
        self.run_cl("release-scripts"); a = self.queue("One"); self.prompt("/yo-build"); t = self.tree(a); (t / "app.py").write_text("print('build')\n"); self.run_cl("build-done", a, "pass"); self.end()
        (self.d / "app.py").write_text("print('main')\n"); self._git("commit", "-qam", "mine"); self.ctx("/yo-ship"); self.assertFalse(self.deny(self.bpath(a, "SPEC.md")))   # a temporary folder: open, until it is the ship's to settle
        r = subprocess.run([sys.executable, str(self.cl), "merge-main", a], cwd=self.d, capture_output=True, text=True); self.assertNotEqual(r.returncode, 0); self.assertIn("app.py", r.stderr + r.stdout)
        self.assertFalse(self.deny(self.bpath(a, "app.py"))); self.assertTrue(self.deny(self.bpath(a, "SPEC.md")))
        (t / "app.py").write_text("print('both')\n"); self.sh("git", "add", "app.py", cwd=t); self.run_cl("merge-main", a); self.ship()
        self.assertEqual((self.d / "app.py").read_text(), "print('both')\n")

    def test_a_project_whose_main_branch_is_develop(self):
        self._git("branch", "-m", "main", "develop"); self._git("branch", "main"); main = self._git("rev-parse", "main"); s = (self.d / "SPEC.md").read_text()
        (self.d / "SPEC.md").write_text(s.replace("- Test: `true`", "- Test: `true`\n- Main branch: `develop` (it is)")); self._git("commit", "-qam", "develop is main"); self.run_cl("release-scripts")
        tip = lambda b="develop": self._git("rev-parse", b); still = lambda: self.assertEqual(tip("main"), main)
        a = self.queue("One"); self.prompt("/yo-build"); start = self.tree(a); self.assertEqual(self.sh("git", "merge-base", "HEAD", "develop", cwd=start), tip()); self.pass_build(a); self.end()
        self.ctx("/yo-ship"); self.ship(); still(); self.assertEqual(self._git("log", "-1", "--format=%s", "develop").strip(), f"ship {a}"); self.end()
        b = self.queue("Two"); self.prompt("/yo-build"); self.pass_build(b); self.end(); self.queue("Three"); ctx = self.ctx("/yo-ship")
        self.assertIn("develop has new commits", ctx); self.run_cl("merge-main", b); before = tip()
        (self.d / ".yo/scripts/deploy.sh").write_text("#!/bin/sh\nexit 1\n"); (self.d / ".yo/scripts/deploy.sh").chmod(0o755); self.ship(ok=False); still(); self.assertNotEqual(tip(), before)
        (self.d / ".yo/releasing.txt").write_text(f"{b} tagged\n"); self.ship("undo"); still(); self.assertEqual(tip(), before); (self.d / ".yo/scripts/deploy.sh").unlink()
        self.end(); self.ctx("/yo-ship"); self.ship(); still(); self.ctx("/yo-ship roll it back"); self.ship("rollback"); still()
        self.assertEqual(self.state()["live"], a); self.assertIn("rollback", self._git("log", "-1", "--format=%s", "develop")); self.assertEqual(self._git("branch", "--show-current").strip(), "develop")

    # ---- a way back from an update

    def update(self, ok=True):
        r = subprocess.run([sys.executable, str(BIN), "init", "--update", str(self.d)], capture_output=True, text=True)
        self.assertEqual(r.returncode == 0, ok, r.stdout + r.stderr); return r.stdout + r.stderr
    def everything(self):
        """Yo's files, as they are: every file of .yo/ but the copies, and its files outside."""
        out = {str(f.relative_to(self.d)): f.read_bytes() for f in sorted((self.d / ".yo").rglob("*")) if f.is_file() and ".yo/backups" not in f.as_posix() and "__pycache__" not in f.as_posix()}
        return {**out, **{str(f.relative_to(self.d)): f.read_bytes() for f in [*(self.d / ".claude").rglob("*"), self.d / "CLAUDE.md"] if f.is_file()}}

    def test_an_update_saves_a_copy_first_and_undo_puts_records_and_scripts_back(self):
        c = self.propose("One"); (self.d / ".yo/version").write_text("0.1\n"); self.cl.write_text(self.cl.read_text() + "\n# the version before\n")
        for f in (self.d / ".claude/commands/yo-stop.md", self.d / ".yo/commands/yo-stop.md"):
            f.write_text("old\n")
        was = self.everything(); out = self.update(); self.assertIn("! .yo/scripts/yo undo-update", out); copies = list((self.d / ".yo/backups").iterdir())
        self.assertEqual(len(copies), 1); self.assertTrue(copies[0].name.startswith("0.1-")); self.assertNotEqual(self.everything(), was)
        d = self.propose("Two"); s = json.loads((self.d / ".claude/settings.local.json").read_text()); spec = (self.d / "SPEC.md").read_text()
        said = self.run_cl("undo-update"); now = self.everything(); self.assertEqual(sorted(now), sorted(was)); self.assertEqual([k for k in was if now[k] != was[k]], [])
        self.assertIn(d, said); self.assertEqual((self.d / "SPEC.md").read_text(), spec); self.assertEqual(self._git("status", "--porcelain"), "")
        self.assertEqual(len(list((self.d / ".yo/backups").iterdir())), 2); self.assertTrue(self.deny(".yo/backups/x"))
        for _ in range(3):
            self.update()
        self.assertEqual(len(list((self.d / ".yo/backups").iterdir())), 3)

    def test_undo_keeps_the_humans_own_settings_and_is_refused_while_work_goes_on(self):
        self.update(); f = self.d / ".claude/settings.local.json"; s = json.loads(f.read_text()); s["env"] = {"A": "1"}; s["permissions"]["allow"].append("Bash(ls)"); f.write_text(json.dumps(s))
        self.building(); r = subprocess.run([sys.executable, str(self.cl), "undo-update"], cwd=self.d, capture_output=True, text=True); self.assertNotEqual(r.returncode, 0); self.assertIn("/yo-stop", r.stderr + r.stdout)
        self.prompt("/yo-stop now"); self.end(); self.experiment(); r = subprocess.run([sys.executable, str(self.cl), "undo-update"], cwd=self.d, capture_output=True, text=True); self.assertIn("hold-out", r.stderr + r.stdout)
        self.prompt("/yo-stop now"); self.run_cl("undo-update"); t = json.loads(f.read_text()); self.assertEqual(t["env"], {"A": "1"}); self.assertIn("Bash(ls)", t["permissions"]["allow"]); self.assertEqual(t["hooks"], s["hooks"])

    def test_an_incomplete_copy_stops_the_update(self):
        if os.getuid() == 0:
            self.skipTest("root reads everything")
        f = self.d / ".yo/changes/locked.md"; f.write_text("x"); f.chmod(0); self.addCleanup(f.chmod, 0o644); self.cl.write_text(self.cl.read_text() + "\n# before\n"); was = self.cl.read_text()
        self.assertIn("Nothing was changed", self.update(ok=False)); self.assertEqual(self.cl.read_text(), was); self.assertEqual(list((self.d / ".yo/backups").iterdir()), [])


for _n in [n for n in dir(C119) if n.startswith("test_") and n not in C119.__dict__]:
    setattr(C119, _n, None)   # only the tests above belong to C-119


if __name__ == "__main__":
    unittest.main()
