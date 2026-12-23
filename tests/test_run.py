"""run.py: where a run is (status), the steps it runs in order and where it stops for a person. The steps' scripts are
replaced by a stand-in that only writes the files each one would, so these tests need no bank and no workbook; the
scripts themselves have their own tests. Everything is written to temp folders."""

import frozen_rules  # noqa: F401  (first: the frozen rule files, tests/fixtures/rules/)
import io
import json
import os
import subprocess
import sys
import tempfile
import time
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
from config import run_file  # noqa: E402
import run  # noqa: E402

# what each step's script leaves in the run folder (the outputs run_steps.json names)
WRITES = {"check_bank_age.py": [], "priority_intake.py": ["priority_intake"], "compute_scope.py": [], "pick_questions.py": [],
          "write_questionnaire.py": ["questionnaire"],
          "read_soa.py": ["soa_read_note"], "prefill.py": ["prefill_note"],
          "score.py": ["csf_profile_draft", "ai_rmf_profile_draft"], "report.py": ["hub"]}


def new_run() -> Path:
    run_dir = Path(tempfile.mkdtemp()) / "Acme_2026-12-10"
    run_dir.mkdir()
    touch(run_dir, "csf_intake", "ai_intake")
    (run_dir / "ai_intake_Acme.json").write_text('{"ai_in_use": "none"}', encoding="utf-8")
    return run_dir


def touch(run_dir: Path, *kinds, later: float = 0) -> None:
    for k in kinds:
        p = run_file(run_dir, k)
        p.parent.mkdir(parents=True, exist_ok=True)
        if not p.exists():
            p.write_text("", encoding="utf-8")
        t = time.time() + later
        os.utime(p, (t, t))


class Stand_in:
    """Replaces run.script: records the calls and writes the files the script would."""

    def __init__(self, run_dir: Path, ready_after_check: bool = True):
        self.run_dir, self.calls, self.ready = run_dir, [], ready_after_check

    def __call__(self, name, *args):
        self.calls.append((name, *map(str, args)))
        if name == "score.py" and "--accept" in args:
            touch(self.run_dir, "csf_profile", "ai_rmf_profile", "profile_data")
        elif name == "check_answers.py":
            touch(self.run_dir, "follow_up")
            if self.ready:
                touch(self.run_dir, "filled_questionnaire")
        else:
            touch(self.run_dir, *WRITES[name])


def opts(**kw):
    base = {"soa": None, "no_soa": True, "answered": False}
    return type("Opts", (), {**base, **kw})()


class Status(unittest.TestCase):
    def state(self, run_dir):
        return {step["id"]: s for step, s in run.states(run_dir)}

    def test_a_new_run_waits_for_the_questionnaire(self):
        run_dir = new_run()
        s = self.state(run_dir)
        self.assertEqual((s["intake"], s["questionnaire"]), ("done", "todo"))
        self.assertEqual(run.first_open(run_dir)[1]["id"], "questionnaire")

    def test_no_soa_is_skipped_and_the_person_steps_done_behind_a_later_step(self):
        run_dir = new_run()
        touch(run_dir, "questionnaire", "prefill_note", "filled_questionnaire")
        s = self.state(run_dir)
        self.assertEqual((s["soa"], s["fill"], s["check"]), ("skipped", "done", "done"))
        self.assertEqual(run.first_open(run_dir)[1]["id"], "score")

    def test_answers_changed_after_scoring_make_the_drafts_out_of_date(self):
        run_dir = new_run()
        touch(run_dir, "questionnaire", "prefill_note", "filled_questionnaire",
              "csf_profile_draft", "ai_rmf_profile_draft")
        touch(run_dir, "filled_questionnaire", later=60)
        self.assertEqual(self.state(run_dir)["score"], "stale")
        self.assertEqual(run.first_open(run_dir)[1]["id"], "score")

    def test_a_copied_run_folder_is_not_out_of_date(self):
        run_dir = new_run()
        touch(run_dir, "questionnaire", "prefill_note", "filled_questionnaire",
              "csf_profile_draft", "ai_rmf_profile_draft")
        ev = run.audit.begin(run.audit.log_in(run_dir), "score")       # the score step's audit line: its input's hash
        ev.finish(inputs=[run_file(run_dir, "filled_questionnaire")],
                  outputs=[run_file(run_dir, k) for k in ("csf_profile_draft", "ai_rmf_profile_draft")])
        touch(run_dir, "filled_questionnaire", later=60)                 # a newer time, the same content (a copy)
        self.assertEqual(self.state(run_dir)["score"], "done")
        run_file(run_dir, "filled_questionnaire").write_text("changed", encoding="utf-8")
        self.assertEqual(self.state(run_dir)["score"], "stale")          # the content changed: out of date

    def test_status_lines(self):
        run_dir = new_run()
        out = io.StringIO()
        with redirect_stdout(out):
            run.show_status(run_dir)
        lines = out.getvalue().splitlines()
        self.assertEqual(len(lines), len(run.STEPS["steps"]))
        self.assertTrue(lines[0].endswith("done") and lines[1].endswith("next"))


class Next(unittest.TestCase):
    def go(self, run_dir, stand_in, **kw):
        out = io.StringIO()
        with mock.patch.object(run, "script", stand_in), mock.patch("builtins.input", side_effect=[]), \
                redirect_stdout(out):
            run.advance(run_dir, opts(**kw))
        return out.getvalue()

    def test_from_intake_to_the_teams_then_check_score_and_stop_for_review(self):
        run_dir = new_run()
        s = Stand_in(run_dir)
        out = self.go(run_dir, s)
        self.assertEqual([c[0] for c in s.calls], [
            "check_bank_age.py", "priority_intake.py", "compute_scope.py", "pick_questions.py", "write_questionnaire.py",
        "pick_questions.py",
            "write_questionnaire.py", "pick_questions.py", "write_questionnaire.py", "prefill.py"])
        self.assertIn("Stopped at step 5, Teams fill the questionnaire", out)       # not answered yet: waits for the teams
        s.calls.clear()
        out = self.go(run_dir, s, answered=True)
        self.assertEqual(s.calls[0], ("check_answers.py", str(run_dir)))
        self.assertEqual([c[0] for c in s.calls], ["check_answers.py", "score.py"])
        self.assertIn("Stopped at step 8, Review the drafts, then accept", out)       # never accepts on its own

    def test_not_ready_after_the_check_stops_for_the_follow_up(self):
        run_dir = new_run()
        touch(run_dir, "questionnaire", "prefill_note")
        s = Stand_in(run_dir, ready_after_check=False)
        out = self.go(run_dir, s, answered=True)
        self.assertEqual([c[0] for c in s.calls], ["check_answers.py"])
        self.assertIn("Stopped at step 6, Check the answers: Some rows are not ready", out)

    def test_an_soa_is_read_before_the_prefill(self):
        run_dir = new_run()
        touch(run_dir, "questionnaire")
        s = Stand_in(run_dir)
        self.go(run_dir, s, soa="soa.xlsx", no_soa=False)
        self.assertEqual(s.calls[:2], [("read_soa.py", str(run_dir), "soa.xlsx"), ("prefill.py", str(run_dir))])


class Accept(unittest.TestCase):
    def test_accept_only_at_the_review_then_the_reports(self):
        run_dir = new_run()
        with self.assertRaises(SystemExit):                       # the drafts are not there yet
            with redirect_stdout(io.StringIO()):
                run.main(["accept", str(run_dir)])
        touch(run_dir, "questionnaire", "prefill_note", "filled_questionnaire",
              "csf_profile_draft", "ai_rmf_profile_draft")
        s = Stand_in(run_dir)
        with mock.patch.object(run, "script", s), redirect_stdout(io.StringIO()):
            run.main(["accept", str(run_dir)])
        self.assertEqual([c[0] for c in s.calls], ["score.py", "report.py"])
        self.assertEqual(s.calls[0][-1], "--accept")
        self.assertIsNone(run.first_open(run_dir))


class Intake(unittest.TestCase):
    def test_asked_one_question_at_a_time_skipping_what_does_not_apply_and_asking_again(self):
        # 9: not on the menu, asked again; a finance firm without regulated data is checked: "2" answers again
        answers = iter(["Acme", "9", "1", "1", "2", "4", "3", "1", "2", "1", "3", "2", "2 4"])
        out = io.StringIO()
        with mock.patch("builtins.input", side_effect=lambda _: next(answers)), redirect_stdout(out):
            args = run.ask_intake()
        self.assertEqual(args, ["--org", "Acme", "--sector", "1", "--certs", "1", "--data-sensitivity", "2 4",
                                "--business-criticality", "4", "--people-harm", "3", "--supplier-reliance", "1",
                                "--physical-equipment", "2", "--ai-in-use", "1", "--ai-energy", "3"])
        self.assertIn("Not valid", out.getvalue())                         # no AI: role and areas never asked

    def test_an_unlikely_answer_can_be_confirmed(self):
        answers = iter(["Acme", "1", "1", "2", "4", "3", "1", "2", "1", "3", "1"])
        with mock.patch("builtins.input", side_effect=lambda _: next(answers)), redirect_stdout(io.StringIO()):
            args = run.ask_intake()
        self.assertEqual(args[-2:], ["--regulated-check", "1"])

    def test_the_run_folder_from_the_intake_options(self):
        self.assertEqual(run.new_run_dir(["--org", "Acme Ltd", "--date", "2026-12-10", "--runs-dir", "/x"]),
                         Path("/x/Acme_Ltd_2026-12-10"))
        self.assertEqual(run.new_run_dir(["--org=Acme Ltd", "--date=2026-12-10", "--runs-dir=/x"]),
                         Path("/x/Acme_Ltd_2026-12-10"))

    def test_a_failed_step_is_logged_as_an_error(self):
        run_dir = new_run()

        def fails(name, *args):
            raise run.StepFailed(name)
        with mock.patch.object(run, "script", fails), redirect_stdout(io.StringIO()), \
                mock.patch("sys.stderr", io.StringIO()), self.assertRaises(SystemExit) as stop:
            run.main(["next", str(run_dir), "--no-soa"])
        self.assertNotEqual(stop.exception.code, 0)
        last = run.json.loads(run.audit.log_in(run_dir).read_text(encoding="utf-8").splitlines()[-1])
        self.assertEqual((last["step"], last["status"]), ("run", "error"))


    def test_a_folder_without_an_intake_is_refused_and_logged(self):
        run_dir = Path(tempfile.mkdtemp()) / "Acme_2026-12-10"
        run_dir.mkdir()
        with mock.patch("sys.stderr", io.StringIO()), self.assertRaises(SystemExit) as stop:
            run.main(["status", str(run_dir)])
        self.assertNotEqual(stop.exception.code, 0)
        last = run.json.loads(run.audit.log_in(run_dir).read_text(encoding="utf-8").splitlines()[-1])
        self.assertEqual((last["step"], last["status"]), ("run", "error"))

# a finance firm with regulated data and no AI: every intake question answered as an option
ANSWERS = ["--org", "Acme", "--sector", "1", "--certs", "1", "--data-sensitivity", "2 4", "--business-criticality", "4",
           "--people-harm", "3", "--supplier-reliance", "1", "--physical-equipment", "2", "--ai-in-use", "1",
           "--ai-energy", "3", "--date", "2026-12-10"]


class NoTerminal(unittest.TestCase):
    """run.py new as a real command with nobody at the keyboard (stdin closed): every script runs, on the committed
    banks; the frozen metadata.json has an age limit they never reach."""

    def new(self, *args):
        self.runs = Path(tempfile.mkdtemp())
        r = subprocess.run([sys.executable, str(ROOT / "scripts" / "run.py"), "new", *args, "--runs-dir", str(self.runs)],
                           stdin=subprocess.DEVNULL, capture_output=True, text=True, cwd=ROOT)
        self.assertNotIn("Traceback", r.stdout + r.stderr)
        return r, self.runs / "Acme_2026-12-10"

    def test_no_soa_stops_at_the_teams(self):
        r, run_dir = self.new(*ANSWERS, "--no-soa")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn("Stopped at step 5, Teams fill the questionnaire", r.stdout)
        self.assertFalse(run_file(run_dir, "soa_read_note").exists())
        self.assertIn("Version 0.1, questions built ", r.stdout)                  # one line on every run

    def test_an_soa_is_prefilled_then_it_stops_at_the_teams(self):
        r, run_dir = self.new("--soa", "tests/fixtures/sample_soa.xlsx", *ANSWERS)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn("Stopped at step 5, Teams fill the questionnaire", r.stdout)
        self.assertTrue(run_file(run_dir, "soa_read_note").exists())
        self.assertTrue(json.loads(run_file(run_dir, "prefill_cells").read_text(encoding="utf-8")))

    def test_neither_option_stops_at_the_soa_step_and_names_them(self):
        r, run_dir = self.new(*ANSWERS)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn("Stopped at step 3, ISO 27001 SoA", r.stdout)
        self.assertIn("--soa FILE", r.stdout)
        self.assertIn("--no-soa", r.stdout)
        self.assertEqual(run.first_open(run_dir)[1]["id"], "soa")

    def test_no_answers_is_refused_and_makes_no_run(self):
        r, _ = self.new("--no-soa")
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("Without a terminal, give the answers as options", r.stderr)
        self.assertEqual(list(self.runs.iterdir()), [])


class OldQuestions(unittest.TestCase):
    """After check_bank_age.py warned (tool_version.json too_old), run.py asks: check for a newer version, or carry on."""

    def go(self, answers, latest=None, too_old=True):
        run_dir = new_run()
        run_file(run_dir, "tool_version").write_text(json.dumps({"too_old": too_old}), encoding="utf-8")
        self.stand_in, out = Stand_in(run_dir), io.StringIO()
        with mock.patch.object(run, "script", self.stand_in), mock.patch("builtins.input", side_effect=answers), \
                mock.patch.object(run, "latest_version", return_value=latest) as self.lookup, redirect_stdout(out):
            run.advance(run_dir, opts())
        return out.getvalue()

    def test_carry_on(self):
        self.assertIn("Stopped at step 5", self.go(["2"]))
        self.lookup.assert_not_called()                                 # looked up only when the person asks

    def test_no_terminal_carries_on(self):
        self.assertIn("Stopped at step 5", self.go(EOFError))
        self.lookup.assert_not_called()

    def test_a_newer_version_stops_before_the_questionnaire(self):
        out = self.go(["1"], latest="0.2")
        self.assertIn("Version 0.2 is available", out)
        self.assertIn("Stopped at step 2", out)
        self.assertEqual([c[0] for c in self.stand_in.calls], ["check_bank_age.py"])

    def test_without_a_newer_version_it_asks_again(self):
        for latest, says in (("0.1", "This is the latest version"), (None, "Could not look up")):
            with self.subTest(latest=latest):
                out = self.go(["9", "1", "2"], latest=latest)
                self.assertIn("Not valid", out)
                self.assertIn(says, out)
                self.assertIn("Stopped at step 5", out)

    def test_recent_questions_ask_nothing(self):
        self.assertIn("Stopped at step 5", self.go([], too_old=False))


class CheckUpdate(unittest.TestCase):
    def go(self, reply):
        out, log = io.StringIO(), Path(tempfile.mkdtemp()) / "audit.jsonl"
        with mock.patch.object(run, "DATA_AUDIT", log), redirect_stdout(out), \
                mock.patch.object(run.urllib.request, "urlopen", side_effect=[reply]) as self.urlopen:
            run.main(["check-update"])
        self.assertEqual(json.loads(log.read_text(encoding="utf-8"))["status"], "ok")
        return out.getvalue()

    def test_a_newer_version_is_named(self):
        self.assertIn("Version 0.2 is available", self.go(io.BytesIO(b'{"tag_name": "v0.2"}')))
        self.assertEqual(self.urlopen.call_args.args,                   # the address only: nothing is sent
                         ("https://api.github.com/repos/srilekha82/csf-ai-self-assessment/releases/latest",))

    def test_the_same_version_is_the_latest(self):
        self.assertIn("This is the latest version", self.go(io.BytesIO(b'{"tag_name": "v0.1.0"}')))

    def test_offline_or_an_unknown_answer_shows_the_link(self):
        for reply in (OSError("offline"), io.BytesIO(b"{}"), io.BytesIO(b"<html>"), io.BytesIO(b'{"tag_name": "nightly"}')):
            out = self.go(reply)
            self.assertIn("Could not look up", out)
            self.assertIn("/releases", out)


if __name__ == "__main__":
    unittest.main()
