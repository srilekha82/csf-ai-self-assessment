"""The dependency tree: its checks, expansion and cycles (scripts/dependencies.py), and its harness's hooks
(scripts/dependency_harness.py) on a small tree of its own in a temp folder; the real tree is never written."""
import frozen_rules  # noqa: F401  (first: the frozen rule files, tests/fixtures/rules/)
import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
import config  # noqa: E402
import dependencies as D  # noqa: E402
import dependency_harness as T  # noqa: E402
import harness as H  # noqa: E402

RULES = json.loads(config.ROADMAP_RULES.read_text(encoding="utf-8"))["dependency_rules"]   # the frozen copy
WHY = "uses the output of the prerequisite"


def link(pre, dep, strength="order", framework="csf", **extra):
    """An own-judgement link; strength None: feedback; extra fields replace the why (a NIST-stated link)."""
    kind = {"kind": "dependency", "strength": strength} if strength else {"kind": "feedback"}
    basis = {"basis": "nist_stated", **extra} if "quote" in extra else {"basis": "own_judgement", "why": WHY, **extra}
    return {"framework": framework, "prerequisite": pre, "dependant": dep, **kind, **basis}


def drafted(*links) -> dict:
    return {"links": [{k: v for k, v in x.items() if k != "framework"} for x in links]}


class Checks(unittest.TestCase):
    def refused(self, what, *links):
        found = D.check(list(links), RULES)
        self.assertTrue(any(what in p for p in found), (what, found))

    def test_a_sound_tree_passes(self):
        links = [link("ID.AM", "PR"), link("RS.MA", "RC.RP"), link("PR.DS-11", "RC.RP-03", "move"), link("RC", "ID.IM", None),
                 link("GV.OC", "GV.PO-01", source="csf_outcome", quote="established based on organizational context"),
                 link("MAP", "MEASURE 1", framework="ai_rmf", source="ai_rmf_outcome", quote="enumerated during the Map function"),
                 link("GOVERN", "MANAGE", "parallel", "ai_rmf", source="ai_rmf_profile_template",
                      quote="as defined by the govern function"),
                 link("GV", "ID", "parallel", source="csf_2_0",
                      quote="informs how an organization will implement the other five Functions"),
                 link("MAP", "MANAGE", framework="ai_rmf", source="ai_rmf_1_0",
                      quote="would start with the MAP function and continue to MEASURE or MANAGE")]
        self.assertEqual(D.check(links, RULES), [])

    def test_the_fields_of_a_link(self):
        self.refused("strength 'sometimes'", link("ID.AM", "PR", "sometimes"))
        self.refused("feedback link has no strength", {**link("RC", "ID.IM", None), "strength": "order"})
        self.refused("own_judgement needs why", link("ID.AM", "PR", why=""))
        self.refused("nist_stated needs source", link("ID.AM", "PR", quote="words"))
        self.refused("does not have: level", link("ID.AM", "PR", level="function"))
        self.refused("framework 'iso'", link("ID.AM", "PR", framework="iso"))

    def test_the_two_sides(self):
        self.refused("'ID.ZZ' is not a csf", link("ID.ZZ", "PR"))
        self.refused("'MAP 9.9' is not a ai_rmf", link("MAP 9.9", "MANAGE", framework="ai_rmf"))
        self.refused("'ID.AM-06' is not a csf", link("ID.AM-06", "PR.AA-01"))       # withdrawn in CSF 2.0
        self.refused("overlap", link("ID", "ID.AM-01"))
        self.refused("the same link twice", link("ID.AM", "PR"), link("ID.AM", "PR"))

    def test_a_quote_must_be_in_its_source(self):
        nist = {"framework": "ai_rmf", "quote": "words NIST never wrote"}
        self.refused("quote not found", link("MAP", "MEASURE 1", source="ai_rmf_outcome", **nist))
        self.refused("is not one of", link("MAP", "MEASURE 1", source="a_blog", **nist))
        self.refused("is for ai_rmf", link("ID.AM", "PR", source="ai_rmf_outcome", quote="enumerated"))

    def test_govern_is_parallel_a_move_joins_subcategories_and_nothing_runs_back(self):
        self.refused("parallel is for GV", link("GV", "PR"))
        self.refused("parallel is for GV", link("ID.AM", "PR", "parallel"))
        self.refused("parallel is for GV", link("GV.OC", "GV.RM", "parallel"))
        self.refused("a move joins two subcategories", link("GV.RM", "GV.OV-01", "move"))
        self.refused("GV comes before ID", link("ID.AM", "GV.RM"))
        self.refused("MAP comes before MANAGE", link("MANAGE 1", "MAP 1", framework="ai_rmf"))
        self.assertEqual(D.check([link("MANAGE 4", "MAP", None, "ai_rmf"), link("ID.AM", "GV.RM", None)], RULES), [])

    def test_a_link_is_not_said_twice(self):
        self.refused("ID.AM -> PR already says it", link("ID.AM", "PR"), link("ID.AM", "PR.AA"))
        self.refused("GV -> PR already says it", link("GV", "PR", "parallel"), link("GV.PO", "PR.AA", "parallel"))
        self.refused("RC -> ID.IM already says it", link("RC", "ID.IM", None), link("RC.RP", "ID.IM", None))
        for narrower in (link("ID.AM-05", "PR.AA"), link("ID.AM-05", "PR.AA-01", "move")):   # names one, or moves it
            self.assertEqual(D.check([link("ID.AM", "PR"), narrower], RULES), [])

    def test_a_cycle_is_found_after_expansion_but_a_feedback_link_never_closes_one(self):
        self.refused("cycle", link("ID", "PR"), link("PR.AA-01", "ID.AM-01"))
        self.assertEqual(D.check([link("ID", "PR"), link("PR.AA-01", "ID.AM-01", None)], RULES), [])

    def test_expand_covers_every_subcategory_under_each_side(self):
        pairs = D.expand([link("GV.OC", "GV.RM")], D.subcategories())
        self.assertEqual(len(pairs), 5 * 7)
        self.assertTrue(all(p.startswith("GV.OC-") and d.startswith("GV.RM-") for _, p, d in pairs))


class TheHarness(unittest.TestCase):
    TREE = [link("ID.AM", "PR"), link("GV", "PR", "parallel"), link("PR.PS-04", "DE.CM"), link("ID.AM", "DE.CM-01"),
            link("MAP", "MEASURE", framework="ai_rmf")]

    def setUp(self):
        self.addCleanup(setattr, config, "DEPENDENCIES", config.DEPENDENCIES)
        config.DEPENDENCIES = Path(tempfile.mkdtemp()) / "dependencies.json"
        self.save(self.TREE)

    def save(self, links):
        config.DEPENDENCIES.write_text(json.dumps({"description": "test", "links": links}), encoding="utf-8")

    def test_an_item_is_a_category_or_a_function_with_the_links_into_it(self):
        self.assertEqual(len(T.all_ids()), 51)
        self.assertEqual(T.current("DE.CM"), (drafted(self.TREE[2], self.TREE[3]), "human"))
        self.assertEqual(T.current("PR"), (drafted(*self.TREE[:2]), "human"))
        self.assertEqual(T.current("PR.AA"), ({"links": []}, "human"))
        self.assertEqual(T.missing_ids(), [])
        self.save([*self.TREE, link("ID.AM", "PR.AA")])                            # already said by ID.AM -> PR
        self.assertEqual(T.missing_ids(), ["PR.AA"])

    def test_the_agents_input(self):
        h, batch = H.Harness(T.NAME), T.prepare(["PR.AA", "PR"])
        self.assertEqual(set(batch["context"]["outcomes"]), {"csf"})               # only the framework asked about
        self.assertIn("PR.AA-01", batch["context"]["outcomes"]["csf"]["PR"]["categories"]["PR.AA"]["subcategories"])
        self.assertEqual(set(batch["context"]["sources"]["csf"]), {"csf_2_0", "csf_outcome"})
        self.assertEqual(batch["items"]["PR.AA"]["other_links"], {"PR": ["ID.AM -> PR (order)", "GV -> PR (parallel)"]})
        value = T.current("PR.AA")[0]
        shown = H.eval_item(h, batch["items"]["PR.AA"], value, T.views(batch, {"PR.AA": value})["PR.AA"])
        self.assertEqual(shown["input"], {"item": "PR.AA", "framework": "csf"})     # which item, and nothing stored
        named = T.prepare(["MAP 3"])["items"]["MAP 3"]["named_in_text"]
        self.assertIn(("MAP 3.5", "ai_rmf_outcome"), {(n["subcategory"], n["source"]) for n in named})

    def test_a_draft_is_checked_in_the_whole_tree(self):
        self.assertEqual(T.validate({}, {"PR.AA": drafted(link("ID.AM-05", "PR.AA-05"))}), [])
        self.assertIn("already says it", T.validate({}, {"PR.AA": drafted(link("ID.AM", "PR.AA"))})[0])
        self.assertIn("cycle", T.validate({}, {"ID.AM": drafted(link("PR.AA", "ID.AM"))})[0])
        self.assertIn("ID.AM -> DE.CM-01: ID.AM -> DE", T.validate({}, {"DE": drafted(link("ID.AM", "DE"))})[0])
        self.assertIn("not a link into PR.AA", T.validate({}, {"PR.AA": drafted(link("ID.AM", "PR.DS"))})[0])
        for bad in (None, [], {}, {"links": None}, {"links": ["x"]}, {"links": [], "note": "x"}):
            self.assertTrue(T.validate({}, {"PR.AA": bad}), bad)
        self.assertTrue(T.validate({}, {"PR.ZZ": {"links": []}}))

    def test_store_changes_one_item_only(self):
        T.store({"DE.CM": {"value": drafted(link("PR.PS-04", "DE.CM")), "decided_by": "human"}})
        self.assertEqual({D.label(x) for x in D.load()}, {"ID.AM -> PR", "GV -> PR", "PR.PS-04 -> DE.CM", "MAP -> MEASURE"})
        self.assertEqual(json.loads(config.DEPENDENCIES.read_text(encoding="utf-8"))["description"], "test")
        T.store({"DE.CM": {"value": {"links": []}, "decided_by": "human"}})
        self.assertEqual(T.current("DE.CM")[0], {"links": []})

    def test_every_change_waits_for_a_person_who_sees_what_changes(self):
        self.assertTrue(H.Harness(T.NAME).always_review)
        self.assertEqual(T.flags("PR", T.current("PR")[0]), [])
        said = " ".join(T.flags("PR", drafted(link("ID.AM", "PR", why="another reason"), link("ID.RA", "PR"))))
        for part in ("adds ID.RA -> PR (order)", "drops GV -> PR (parallel)", "changes ID.AM -> PR (order)"):
            self.assertIn(part, said)
        self.assertIn(f"ID.AM -> PR (order): {WHY}", T.show(T.current("PR")[0]))
        self.assertEqual(T.show({"links": []}), T.LABELS["no_links"])

    def test_a_case_never_goes_with_one_that_shows_its_item_unchanged(self):
        seen = T.views({}, {"PR.AA": {"links": []}})["PR.AA"]
        self.assertTrue(T.eval_apart(seen, "PR", drafted(self.TREE[0])))
        self.assertFalse(T.eval_apart(seen, "PR", T.current("PR")[0]))
        self.assertFalse(T.eval_apart(seen, "DE.CM", {"links": []}))

    def test_a_planted_mistake_is_made_only_where_it_fits(self):
        value = T.current("PR")[0]
        self.assertEqual(T._planted(value, {"drop": ["GV -> PR"]}), drafted(self.TREE[0]))
        feedback = T._planted(value, {"set": {"ID.AM -> PR": {"kind": "feedback", "strength": None}}})["links"][0]
        self.assertEqual((feedback["kind"], "strength" in feedback), ("feedback", False))
        self.assertIsNone(T._planted(value, {"drop": ["ID.RA -> PR"]}))
        self.assertIsNone(T._planted(value, {"add": drafted(link("ID.AM", "PR"))["links"]}))
        self.assertEqual(value, T.current("PR")[0])                                # the original is not touched


if __name__ == "__main__":
    unittest.main()
