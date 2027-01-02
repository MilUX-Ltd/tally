"""Acceptance tests: money.json, where UK defence contract money goes.

Standard library only. Run with:

    python3 -m unittest discover -s tests -t .

These tests are the contract for money.json (see docs/money-data.md) and for the rules in
scripts/build_money.py. They need no network. Do not edit these tests to make a build pass;
raise the problem instead.
"""

import datetime
import importlib.util
import json
import re
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
MONEY = ROOT / "money.json"
TALLY = ROOT / "tally-data.json"
BUILDER = ROOT / "scripts" / "build_money.py"

REGIONS = {
    "North East", "North West", "Yorkshire and The Humber", "East Midlands", "West Midlands",
    "East of England", "London", "South East", "South West", "Scotland", "Wales",
    "Northern Ireland",
}
TOP_KEYS = {
    "generated", "attribution", "sources", "period", "years", "regions", "overseas",
    "unplaced", "companies", "excluded",
}
ATTRIBUTION = "Contains public sector information licensed under the Open Government Licence v3.0."


def load_builder():
    spec = importlib.util.spec_from_file_location("build_money", BUILDER)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


class MoneyJson(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.raw = MONEY.read_bytes()
        cls.doc = json.loads(cls.raw)
        cls.names = {c["name"] for c in json.loads(TALLY.read_text(encoding="utf-8"))["companies"]}

    def test_shape(self):
        d = self.doc
        self.assertEqual(set(d), TOP_KEYS)
        self.assertEqual(d["attribution"], ATTRIBUTION)
        # The period starts on 1 January 2023 at the earliest; a build whose fetch was cut
        # short starts later and says so in its period.
        start = datetime.date.fromisoformat(d["period"]["from"])
        end = datetime.date.fromisoformat(d["period"]["to"])
        self.assertGreaterEqual(start, datetime.date(2023, 1, 1))
        self.assertLessEqual(start, end)
        datetime.date.fromisoformat(d["generated"])
        self.assertEqual(d["years"], list(range(start.year, end.year + 1)))
        self.assertTrue(set(d["sources"]) <= {"Contracts Finder", "Find a Tender"})
        self.assertEqual(set(d["excluded"]), {"frameworks", "non_gbp"})

    def test_compact_sorted_and_small(self):
        self.assertLess(len(self.raw), 1_600_000)
        text = self.raw.decode("utf-8").rstrip("\n")
        self.assertEqual(text, json.dumps(self.doc, sort_keys=True, separators=(",", ":"),
                                          ensure_ascii=False))

    def test_regions_and_overseas(self):
        years = {str(y) for y in self.doc["years"]}
        self.assertEqual(set(self.doc["regions"]), years)
        self.assertEqual(set(self.doc["overseas"]), years)
        self.assertEqual(set(self.doc["unplaced"]), years)
        for y, regs in self.doc["regions"].items():
            self.assertTrue(set(regs) <= REGIONS, set(regs) - REGIONS)
            for r in regs.values():
                # Amended under D-96j1u: the four supplier-size fields join the region contract.
                self.assertEqual(set(r), {"value", "count", "tally_value", "tally_count", "top",
                                          "sme_value", "sme_count", "large_value", "large_count"})
                self.assertLessEqual(r["tally_value"], r["value"])
                self.assertLessEqual(r["tally_count"], r["count"])
                self.check_top(r["top"])
        for y, cs in self.doc["overseas"].items():
            for name, c in cs.items():
                self.assertNotIn(name.lower(), {"uk", "united kingdom", "england"})
                self.assertEqual(set(c), {"value", "count", "top"})
                self.check_top(c["top"])
        for u in self.doc["unplaced"].values():
            self.assertEqual(set(u), {"value", "count"})

    def check_top(self, top):
        self.assertLessEqual(len(top), 5)
        for t in top:
            self.assertEqual(set(t), {"name", "value", "count", "tally"})
            self.assertIsInstance(t["value"], int)
            self.assertTrue(t["name"])
            if t["tally"] is not None:
                self.assertIn(t["tally"], self.names)

    def test_companies(self):
        for name, awards in self.doc["companies"].items():
            self.assertIn(name, self.names)
            for a in awards:
                self.assertEqual(set(a), {"date", "value", "buyer", "title", "url"})
                datetime.date.fromisoformat(a["date"])
                self.assertGreaterEqual(a["date"], self.doc["period"]["from"])
                self.assertLessEqual(a["date"], self.doc["period"]["to"])
                self.assertIsInstance(a["value"], int)
                self.assertTrue(a["url"] is None or a["url"].startswith("https://"))

    def test_every_award_has_a_title(self):
        for name, awards in self.doc["companies"].items():
            for a in awards:
                self.assertTrue(a["title"].strip(), f"blank title on an award to {name}: {a['url']}")

    def test_no_personal_data(self):
        text = self.raw.decode("utf-8")
        self.assertIsNone(re.search(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9-]+\.[A-Za-z]{2,}", text))
        self.assertNotIn("linkedin.com/in/", text.lower())


class MultipliedValues(unittest.TestCase):
    """Find a Tender multiplies a yearly or monthly value by the number of periods, and MOD
    buyers enter the total there (found 27 December 2026)."""

    @classmethod
    def setUpClass(cls):
        cls.b = load_builder()

    def fts(self, amount, days, basis="32009L0081"):
        return {"ocid": "ocds-h6vhtk-1", "id": "000001-2025", "date": "2025-11-03",
                "buyer": {"name": "Ministry of Defence"},
                "tender": {"title": "Asset management", "legalBasis": {"id": basis}},
                "parties": [{"id": "S1", "name": "Example Ltd"}],
                "awards": [{"id": "A1", "status": "active", "suppliers": [{"id": "S1"}]}],
                "contracts": [{"id": "A1", "awardID": "A1", "dateSigned": "2025-09-30",
                               "value": {"amount": amount, "currency": "GBP"},
                               "period": {"durationInDays": days} if days else {}}]}

    def cf(self, amount):
        return {"ocid": "ocds-b5fd17-1", "id": "x", "date": "2025-11-03",
                "buyer": {"name": "Ministry of Defence"}, "tender": {"title": "Asset management"},
                "parties": [{"id": "S1", "name": "Example Limited"}],
                "awards": [{"id": "C1", "status": "active", "date": "2025-09-30",
                            "value": {"amount": amount, "currency": "GBP"},
                            "suppliers": [{"id": "S1"}]}]}

    def values(self, **pages):
        with tempfile.TemporaryDirectory() as d:
            for folder, release in pages.items():
                (Path(d) / folder).mkdir()
                (Path(d) / folder / "p.json").write_text(json.dumps({"releases": [release]}),
                                                         encoding="utf-8")
            rows, _ = self.b.extract(d, datetime.date(2026, 12, 23), lambda m: None)
            return [r["value"] for r in rows]

    def test_the_total_is_restored(self):
        # The IBM contract: £188,497,635.24 published as 66 months' worth.
        self.assertEqual(self.values(fts=self.fts(12440843925.84, 1980)), [188497635.24])
        self.assertEqual(self.values(fts=self.fts(514800000, 2920)), [64350000])

    def test_contracts_finder_can_bear_out_the_multiplied_value(self):
        self.assertEqual(self.values(fts=self.fts(2500000, 730), cf=self.cf(2750000)), [2500000])
        self.assertEqual(self.values(fts=self.fts(2500000, 730), cf=self.cf(1300000)), [1250000])

    def test_an_award_shared_by_two_suppliers_is_compared_as_a_whole(self):
        def shared(release):
            pair = [{"id": "A", "name": "Alpha Ltd"}, {"id": "B", "name": "Bravo Ltd"}]
            release["parties"] = pair
            release["awards"][0]["suppliers"] = [{"id": p["id"]} for p in pair]
            return release

        def total(contracts_finder):
            return sum(self.values(fts=shared(self.fts(2500000, 730)), cf=shared(self.cf(contracts_finder))))

        self.assertEqual(total(2500000), 2500000)
        # Twice the published total does not bear it out, although each supplier's share equals it.
        self.assertEqual(total(5000000), 1250000)

    def test_other_values_are_untouched(self):
        self.assertEqual(self.values(fts=self.fts(1000, None)), [1000])
        self.assertEqual(self.values(fts=self.fts(1000, 365)), [1000])
        self.assertEqual(self.values(fts=self.fts(1000, 100)), [1000])
        self.assertEqual(self.values(fts=self.fts(1000, 730, basis="32014L0024")), [1000])


class Rules(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.b = load_builder()

    def test_award_title_never_blank(self):
        title = self.b.award_title
        self.assertEqual(title({"tender": {"title": " Radar  spares "}}, {}), "Radar spares")
        self.assertEqual(title({"tender": {"title": "Tender"}}, {"title": "Award"}), "Award")
        # Find a Tender often leaves every title empty and describes the purchase instead.
        self.assertEqual(title({"tender": {"description": "Provision of licences"}},
                               {"title": None, "description": ""}, [{"title": None}]),
                         "Provision of licences")
        self.assertEqual(title({"tender": {}}, {}, [{"title": "Contract title"}]), "Contract title")
        self.assertEqual(title({"id": "079274-2025-abc", "tender": {}}, {}),
                         "Award notice 079274-2025")
        self.assertEqual(title({}, {}), "Award notice")

    def test_allowlist(self):
        allow = self.b.ALLOW_RE
        for name in ["Ministry of Defence", "MINISTRY OF DEFENCE", "MOD Corsham",
                     "Defence Equipment & Support", "Defence Science and Technology Laboratory",
                     "Submarine Delivery Agency", "UK Hydrographic Office", "Royal Navy",
                     "AWE plc", "Atomic Weapons Establishment", "Single Source Regulations Office",
                     "Defence Infrastructure Organisation", "Dstl"]:
            self.assertTrue(allow.search(name), name)
        for name in ["Ministry of Justice", "Modern Housing Ltd", "Nuclear Restoration Services",
                     "Home Office", "Civil Nuclear Police Authority", "Department for Transport"]:
            self.assertFalse(allow.search(name), name)

    def test_frameworks(self):
        f = self.b.is_framework
        self.assertTrue(f({"tender": {"techniques": {"hasFrameworkAgreement": True}}}))
        self.assertTrue(f({"tender": {"techniques": {"hasDynamicPurchasingSystem": True}}}))
        self.assertFalse(f({"tender": {"procurementMethodDetails": "Call-off from a framework agreement"}}))
        self.assertFalse(f({"tender": {"procurementMethodDetails": "Call-off from a dynamic purchasing system"}}))
        self.assertFalse(f({"tender": {"procurementMethodDetails": "Open procedure"}}))
        self.assertFalse(f({"tender": {"procurementMethodRationale": "The contract is based on a framework agreement"}}))
        self.assertTrue(f({"tender": {"title": "Engineering Services Framework"}}))
        self.assertTrue(f({"tender": {}}, {"suppliers": [{}, {}, {}]}))

    def test_frameworks_named_only_in_the_description(self):
        def f(text, details="Restricted procedure (above threshold)"):
            return self.b.is_framework({"tender": {"title": "Repairs", "description": text,
                                                   "procurementMethodDetails": details}})
        for text in ("The Authority has awarded a 5 year Framework Agreement to X Limited for repairs",
                     "has awarded a two (2) year Framework Agreement with options",
                     "Contract Award Notice for a four-year Framework for the Collection of Waste",
                     "has awarded a single source\nframework contract to X for track",
                     "intends to place a seven-year Framework Agreement with X Limited",
                     "The framework agreement has a duration of 5 years",
                     "Single Source Extension to the Framework Agreement SFA 0001"):
            self.assertTrue(f(text), text)
        for text in ("Competition held via the Global Bulk Fuels Framework Agreement",
                     "This Contract was awarded through the pre-existing fuel framework agreement",
                     "placed through the Global Bulk Fuel Services framework is a pre-existing fuel framework.",
                     "Contract Award Notice for a contract placed on the Network Services 3 Framework (RM6116).",
                     "a Contract Award notice for a Document System Contract (CCS Framework, G-Cloud 14)",
                     "awarded a call off contract via the G-Cloud 14 Framework Agreement",
                     "awarded a contract under a framework agreement"):
            self.assertFalse(f(text), text)
        self.assertFalse(f("has awarded a 5 year Framework Agreement", "Call-off from a framework agreement"))

    def test_the_checked_list_covers_find_a_tender(self):
        row = {"source": "fts", "url": "https://www.find-tender.service.gov.uk/Notice/010149-2023",
               "typed": 5.0, "stated": 0, "implausible": False, "ocid": "o", "award": "a",
               "date": "2023-03-16", "value": 5.0, "sharers": 1}
        rep = {"checked": [], "held": []}
        self.assertEqual(self.b.hold_back([row], {("010149-2023", 5.0): None}, rep), [])
        self.assertEqual((len(rep["checked"]), len(rep["held"])), (1, 0))

    def test_names(self):
        n = self.b.norm_name
        self.assertEqual(n("BAE Systems (UK) Limited"), n("BAE Systems"))
        self.assertEqual(n("AtkinsRéalis UK Ltd"), n("AtkinsRealis"))
        self.assertEqual(n("Smith & Sons Holdings PLC"), "smith and sons")
        self.assertEqual(self.b.norm_ch("1549447"), "01549447")
        self.assertEqual(self.b.norm_ch("SC123456"), "SC123456")
        self.assertIsNone(self.b.norm_ch("n/a"))

    def test_naming_rule(self):
        ok = self.b.nameable
        self.assertTrue(ok("Acme Engineering Ltd", None))
        self.assertTrue(ok("Saab AB", None))
        self.assertTrue(ok("Rheinmetall GmbH", None))
        self.assertTrue(ok("University of Bath", None))
        self.assertTrue(ok("J Smith", "01234567"))
        self.assertFalse(ok("John Smith", None))
        self.assertFalse(ok("J Smith Plumbing", None))

    def test_places(self):
        self.assertEqual(self.b.find_postcode("26 Finsbury Square, London, EC2A 1DS"), "EC2A 1DS")
        self.assertTrue(self.b.is_uk("United Kingdom"))
        self.assertFalse(self.b.is_uk("United States"))
        self.assertEqual(self.b.country_label("USA"), "United States")



class SupplierSize(unittest.TestCase):
    """The share to small and medium-sized firms (D-96j1u)."""

    @classmethod
    def setUpClass(cls):
        cls.doc = json.loads(MONEY.read_bytes())
        cls.b = load_builder()

    def test_sme_fields(self):
        known = 0
        for regs in self.doc["regions"].values():
            for r in regs.values():
                for k in ("sme_value", "sme_count", "large_value", "large_count"):
                    self.assertIsInstance(r[k], int)
                    self.assertGreaterEqual(r[k], 0)
                self.assertLessEqual(r["sme_value"] + r["large_value"], r["value"] + 1)
                self.assertLessEqual(r["sme_count"] + r["large_count"], r["count"])
                known += r["sme_count"] + r["large_count"]
        self.assertGreater(known, 0, "no supplier size is known anywhere")

    def test_supplier_scale(self):
        rec = self.b.supplier_record
        self.assertEqual(rec({"name": "A Ltd", "details": {"scale": "sme"}})["scale"], "sme")
        self.assertEqual(rec({"name": "A Ltd", "details": {"scale": " Large "}})["scale"], "large")
        self.assertIsNone(rec({"name": "A Ltd", "details": {}})["scale"])
        self.assertIsNone(rec({"name": "A Ltd"})["scale"])
        self.assertIsNone(rec({"name": "A Ltd", "details": {"scale": "micro?"}})["scale"])

    def test_scale_filled_from_same_supplier(self):
        rows = [
            {"name": "Alpha Systems Ltd", "ch": "01234567", "scale": "sme"},
            {"name": "ALPHA SYSTEMS LIMITED", "ch": "01234567", "scale": None},
            {"name": "Beta Engineering Ltd", "ch": None, "scale": "large"},
            {"name": "Beta Engineering Limited", "ch": None, "scale": None},
            {"name": "Gamma Ltd", "ch": None, "scale": None},
        ]
        self.b.fill_scale(rows)
        self.assertEqual([r["scale"] for r in rows], ["sme", "sme", "large", "large", None])
        # A supplier that declared both sizes keeps each notice's own, and fills nothing.
        mixed = [
            {"name": "Delta Ltd", "ch": "07654321", "scale": "sme"},
            {"name": "Delta Ltd", "ch": "07654321", "scale": "large"},
            {"name": "Delta Ltd", "ch": "07654321", "scale": None},
        ]
        self.b.fill_scale(mixed)
        self.assertEqual([r["scale"] for r in mixed], ["sme", "large", None])

    def test_scale_not_borrowed_across_companies(self):
        # Two companies whose names normalise alike but whose Companies House numbers differ.
        rows = [
            {"name": "Apex Engineering Group", "ch": "02222222", "scale": "sme"},
            {"name": "Apex Engineering Ltd", "ch": "01111111", "scale": None},
            {"name": "Apex Engineering Limited", "ch": None, "scale": None},
        ]
        self.b.fill_scale(rows)
        self.assertEqual([r["scale"] for r in rows], [None if i else "sme" for i in range(3)])


class AwardValues(unittest.TestCase):
    """Awards a buyer mistyped or published twice (found 27 December 2026)."""

    @classmethod
    def setUpClass(cls):
        cls.b = load_builder()

    def release(self, notice, published, awarded, contract, title="Licences and support",
                supplier="Example Labs Ltd", awards=1):
        return {
            "ocid": "ocds-b5fd17-" + notice, "id": notice, "date": published,
            "buyer": {"name": "Ministry of Defence"},
            "tender": {"title": title, "value": {"amount": contract, "currency": "GBP"},
                       "procurementMethodDetails": "Call-off from a framework agreement"},
            "parties": [{"id": "S1", "name": supplier, "address": {"postalCode": "BS1 2LZ"}}],
            "awards": [{"id": f"{notice}-{i}", "status": "active", "date": "2024-03-28T00:00:00Z",
                        "value": {"amount": awarded, "currency": "GBP"},
                        "suppliers": [{"id": "S1", "name": supplier}]} for i in range(awards)],
        }

    def extract(self, *releases, folder="cf"):
        with tempfile.TemporaryDirectory() as d:
            (Path(d) / folder).mkdir()
            (Path(d) / folder / "page.json").write_text(json.dumps({"releases": list(releases)}),
                                                        encoding="utf-8")
            return self.b.extract(d, datetime.date(2026, 12, 23), lambda m: None)

    def test_value_typed_a_hundred_times_too_high(self):
        # The case behind the rule: a £5,788,245 contract with an award of £578,824,500.
        rows, rep = self.extract(self.release("a", "2024-05-24", 578824500, 5788245))
        self.assertEqual([r["value"] for r in rows], [5788245])
        self.assertEqual(len(rep["pence_slips"]), 1)

    def test_other_differences_are_reported_and_left_alone(self):
        rows, rep = self.extract(self.release("a", "2024-05-24", 3000000, 150000),
                                 self.release("b", "2024-05-24", 450000, 240000, title="Survey"))
        self.assertEqual(sorted(r["value"] for r in rows), [450000, 3000000])
        self.assertEqual(rep["pence_slips"], [])
        self.assertEqual(len(rep["far_above"]), 1)

    def test_no_contract_value_changes_nothing(self):
        for contract in (None, 0):
            rows, _ = self.extract(self.release("a", "2024-05-24", 5000, contract))
            self.assertEqual([r["value"] for r in rows], [5000])

    def test_a_republished_notice_counts_once(self):
        # Withdrawn and republished the next day; the feed carries both, neither marked. The
        # first repeats the wrong value as the contract value, so only the later one shows it.
        rows, rep = self.extract(self.release("a", "2024-05-23", 578824500, 578824500),
                                 self.release("b", "2024-05-24", 578824500, 5788245))
        self.assertEqual([(r["value"], r["ocid"]) for r in rows], [(5788245, "ocds-b5fd17-b")])
        self.assertEqual(len(rep["republished"]), 1)

    def test_different_awards_are_all_kept(self):
        first = self.release("a", "2024-05-23", 1000, 1000)
        rows, _ = self.extract(first, self.release("b", "2024-05-24", 1000, 1000, title="Spares"),
                               self.release("c", "2024-05-24", 1001, 1001),
                               self.release("d", "2024-05-24", 1000, 1000, supplier="Other Ltd"))
        self.assertEqual(len(rows), 4)
        # Two awards on one notice are the buyer's own statement of two awards.
        rows, _ = self.extract(self.release("e", "2024-05-23", 1000, 1000, awards=2))
        self.assertEqual(len(rows), 2)

    def both_services(self, fts, *cf):
        """Rows when one notice is on Find a Tender and the others on Contracts Finder.
        Each is (award date, value, title)."""
        with tempfile.TemporaryDirectory() as d:
            for folder, items in (("fts", [fts]), ("cf", cf)):
                releases = []
                for i, (day, value, title) in enumerate(items):
                    r = self.release(f"{folder}{i}", day, value, value, title=title)
                    r["awards"][0]["date"] = day + "T00:00:00Z"
                    releases.append(r)
                (Path(d) / folder).mkdir()
                (Path(d) / folder / "page.json").write_text(json.dumps({"releases": releases}),
                                                            encoding="utf-8")
            return self.b.extract(d, datetime.date(2026, 12, 23), lambda m: None)[0]

    def test_one_contract_dated_differently_on_each_service_counts_once(self):
        # The case behind the rule: £141,820,283 dated 20 March 2024 on one, 25 March on the other.
        for fts, cf in (
            (("2024-03-20", 141820283, "Instrumented Live Training Direct Fire Weapons Effect Simulator"),
             ("2024-03-25", 141820283, "*FOR TRANSPARENCY PURPOSES ONLY* Instrumented Live Training Direct Fire")),
            (("2024-10-08", 40980000, "Project JUNO"), ("2024-11-05", 40980000, "707730450 - Project JUNO")),
        ):
            rows = self.both_services(fts, cf)
            self.assertEqual([r["source"] for r in rows], ["fts"])

    def test_separate_contracts_of_the_same_value_are_kept(self):
        fts = ("2024-11-05", 7000000, "Pyramid TIKAL Stage 4 Support Contract")
        for cf in (("2025-02-18", 7000000, "Lifejackets, Buoyancy Aids and Flotation Devices"),
                   ("2025-02-18", 6900000, "Pyramid TIKAL Stage 4 Support Contract"),
                   ("2025-06-18", 7000000, "Pyramid TIKAL Stage 4 Support Contract")):
            self.assertEqual(len(self.both_services(fts, cf)), 2, cf)

    def test_rules_are_for_contracts_finder_only(self):
        rows, _ = self.extract(self.release("a", "2025-05-23", 1000, 10),
                               self.release("b", "2025-05-24", 1000, 10), folder="fts")
        self.assertEqual([r["value"] for r in rows], [1000, 1000])


class RefreshPlan(unittest.TestCase):
    """The weekly refresh (Matt, 20 November 2026: "needs to be regularly updated")."""

    def test_recent_windows_come_first_for_both_services(self):
        b = load_builder()
        today = datetime.date(2026, 11, 19)
        plan = b.fetch_plan(datetime.date(2023, 1, 1), datetime.date(2025, 2, 24), today, recent_days=14)
        kinds = [k for k, _ in plan]
        self.assertEqual(kinds, ["cf", "fts", "cf", "fts"])
        cut = datetime.datetime.combine(today - datetime.timedelta(days=14), datetime.time())
        self.assertTrue(plan[0][1] and all(w[1] > cut for w in plan[0][1]))
        self.assertTrue(plan[1][1] and all(w[1] > cut for w in plan[1][1]))
        self.assertTrue(all(w[1] <= cut for w in plan[2][1]))
        # The same windows the build checks for coverage, so a refresh can be read back.
        self.assertEqual(set(plan[0][1]) | set(plan[2][1]), set(b.day_windows(datetime.date(2023, 1, 1), today)))
        self.assertEqual(set(plan[1][1]) | set(plan[3][1]),
                         set(b.week_windows(datetime.date(2025, 2, 24), today)))

    def test_cold_cache_rebuilds_the_published_period_before_backfill(self):
        b = load_builder()
        today = datetime.date(2026, 11, 22)
        keep = datetime.date(2026, 4, 16)
        plan = b.fetch_plan(datetime.date(2023, 1, 1), datetime.date(2025, 2, 24), today, keep_from=keep)
        self.assertEqual([k for k, _ in plan], ["cf", "fts", "cf", "fts", "cf", "fts"])
        start = datetime.datetime.combine(keep, datetime.time())
        self.assertTrue(plan[2][1] and all(w[1] > start for w in plan[2][1]))
        self.assertTrue(plan[3][1] and all(w[1] > start for w in plan[3][1]))
        self.assertTrue(all(w[1] <= start for w in plan[4][1] + plan[5][1]))
        every = [w for k, ws in plan if k == "cf" for w in ws]
        self.assertEqual(len(every), len(set(every)))
        self.assertEqual(set(every), set(b.day_windows(datetime.date(2023, 1, 1), today)))

    def test_refresh_never_counts_a_partial_day(self):
        b = load_builder()
        self.assertEqual(b.last_complete_day(datetime.date(2026, 11, 20)), datetime.date(2026, 11, 19))

    def test_refresh_never_shortens_the_period(self):
        b = load_builder()
        old = {"period": {"from": "2026-04-16", "to": "2026-11-20"}}
        b.check_period(old, {"period": {"from": "2026-04-16", "to": "2026-11-27"}})
        b.check_period(old, {"period": {"from": "2026-01-02", "to": "2026-11-27"}})
        with self.assertRaises(SystemExit):
            b.check_period(old, {"period": {"from": "2026-05-01", "to": "2026-11-27"}})
        with self.assertRaises(SystemExit):
            b.check_period(old, {"period": {"from": "2026-04-16", "to": "2026-11-13"}})


class SupplierNames(unittest.TestCase):
    """supplier-names.json: legal names credited to the company Tally lists."""

    @classmethod
    def setUpClass(cls):
        cls.b = load_builder()
        cls.entries = json.loads((ROOT / "supplier-names.json").read_text(encoding="utf-8"))["names"]
        cls.names, cls.by_ch, cls.by_norm = cls.b.load_tally()
        cls.checked = cls.b.load_supplier_names(cls.names)

    def match(self, name, ch=None):
        return self.b.match_tally({"name": name, "ch": ch}, self.by_ch, self.by_norm, self.checked)[0]

    def test_every_entry_is_complete_and_unique(self):
        for e in self.entries:
            self.assertEqual(set(e), {"name", "companies_house", "tally", "why"})
            self.assertEqual(self.b.norm_ch(e["companies_house"]), e["companies_house"])
            self.assertTrue(e["why"].strip())
        for key in (lambda e: e["companies_house"], lambda e: self.b.norm_name(e["name"])):
            self.assertEqual(len({key(e) for e in self.entries}), len(self.entries))

    def test_an_entry_never_contradicts_a_company_page(self):
        for e in self.entries:
            self.assertIn(self.by_ch.get(e["companies_house"], e["tally"]), {e["tally"]})
            self.assertIn(self.by_norm.get(self.b.norm_name(e["name"]), e["tally"]), {e["tally"]})

    def test_awards_reach_the_company_tally_lists(self):
        for name, tally in {
            "BAE Systems Surface Ships Ltd": "BAE Systems plc",
            "Leonardo UK LTD": "Leonardo S.p.A.",
            "Raytheon Systems Limited": "Raytheon UK",
            "Smiths Detection Watford Limited": "Smiths Detection",
        }.items():
            if tally in self.names:
                self.assertEqual(self.match(name), tally)

    def test_a_different_company_number_is_never_overridden(self):
        self.assertIsNone(self.match("Leonardo Limited", "01234567"))

    def test_a_delisted_company_is_skipped(self):
        self.assertEqual(self.b.load_supplier_names(set()), ({}, {}))


class HeldBackAwards(unittest.TestCase):
    """Awards far above their notice's own contract value wait for a person to check them."""

    @classmethod
    def setUpClass(cls):
        cls.b = load_builder()

    def release(self, notice, awarded, contract, published="2025-09-08", suppliers=("Example Radios Ltd",)):
        link = "https://www.contractsfinder.service.gov.uk/Notice/" + notice
        return {
            "ocid": "ocds-b5fd17-" + notice, "id": notice, "date": published,
            "buyer": {"name": "Ministry of Defence"},
            "tender": {"title": "Ear defenders", "value": {"amount": contract, "currency": "GBP"},
                       "procurementMethodDetails": "Call-off from a framework agreement"},
            "parties": [{"id": n, "name": n, "address": {"postalCode": "BS1 2LZ"}} for n in suppliers],
            "awards": [{"id": notice + "-1", "status": "active", "date": "2025-09-01T00:00:00Z",
                        "value": {"amount": awarded, "currency": "GBP"},
                        "documents": [{"documentType": "awardNotice", "url": link}],
                        "suppliers": [{"id": n, "name": n} for n in suppliers]}],
        }

    def extract(self, *releases, checks=None):
        with tempfile.TemporaryDirectory() as d:
            (Path(d) / "cf").mkdir()
            (Path(d) / "cf" / "page.json").write_text(json.dumps({"releases": list(releases)}),
                                                      encoding="utf-8")
            return self.b.extract(d, datetime.date(2026, 12, 23), lambda m: None, checks=checks)

    def test_an_implausible_award_is_not_counted(self):
        # The case behind the rule: £4,107,287,400 awarded against a £4,072,874 contract value.
        rows, rep = self.extract(self.release("a", 4107287400, 4072874), self.release("b", 5000, 5000))
        self.assertEqual([r["value"] for r in rows], [5000])
        self.assertEqual(len(rep["held"]), 1)
        self.assertNotIn("Example Radios", rep["held"][0])

    def test_a_placeholder_contract_value_holds_nothing_back(self):
        # Buyers type £1 as the contract value of real awards, such as a £40m weapons contract.
        rows, rep = self.extract(self.release("a", 40000000, 1))
        self.assertEqual([r["value"] for r in rows], [40000000])
        self.assertEqual(rep["held"], [])

    def test_smaller_differences_and_smaller_awards_are_counted(self):
        rows, rep = self.extract(self.release("a", 50000000, 2789777), self.release("b", 667426, 1667))
        self.assertEqual(sorted(r["value"] for r in rows), [667426, 50000000])
        self.assertEqual((len(rep["held"]), len(rep["far_above"])), (0, 2))

    def test_a_checked_award_is_counted_at_the_checked_value(self):
        two = self.release("a", 7213965.38, 1762.24, suppliers=("One Ltd", "Two Ltd"))
        rows, rep = self.extract(two, checks={("a", 7213965.38): 7213965.38})
        self.assertAlmostEqual(sum(r["value"] for r in rows), 7213965.38)
        self.assertEqual((len(rows), len(rep["held"]), len(rep["checked"])), (2, 0, 1))
        rows, _ = self.extract(two, checks={("a", 7213965.38): 7000000.0})
        self.assertEqual([r["value"] for r in rows], [3500000, 3500000])

    def test_the_list_corrects_an_award_that_was_not_held(self):
        # £485m awarded on a £48.5m contract is below the hold-back limit, but known to be wrong.
        rows, rep = self.extract(self.release("a", 485000000, 48500000), checks={("a", 485000000.0): 48500000.0})
        self.assertEqual([r["value"] for r in rows], [48500000])
        self.assertEqual((len(rep["held"]), len(rep["checked"])), (0, 1))

    def test_the_list_can_leave_a_duplicate_out(self):
        rows, rep = self.extract(self.release("a", 149000000, 1490000000), self.release("b", 1490000000, 1490000000),
                                 checks={("a", 149000000.0): None})
        self.assertEqual([r["value"] for r in rows], [1490000000])
        self.assertEqual((len(rep["held"]), len(rep["checked"])), (0, 1))

    def test_a_notice_changed_since_its_check_is_held_again(self):
        rows, rep = self.extract(self.release("a", 9000000000, 4072874), checks={("a", 41072874.0): 41072874.0})
        self.assertEqual((rows, len(rep["held"])), ([], 1))

    def test_an_earlier_copy_does_not_slip_through(self):
        # The first copy repeats the wrong value as the contract value, so it looks consistent.
        rows, rep = self.extract(self.release("a", 4107287400, 4107287400, "2025-09-07"),
                                 self.release("b", 4107287400, 4072874, "2025-09-08"))
        self.assertEqual((rows, len(rep["held"])), ([], 1))

    def test_the_checked_list(self):
        doc = json.loads((ROOT / "award-checks.json").read_text(encoding="utf-8"))
        self.assertEqual(set(doc), {"last_checked", "note", "checked"})
        for e in doc["checked"]:
            self.assertEqual(set(e), {"notice", "awarded", "count", "why"})
            self.assertRegex(e["notice"], r"^([0-9a-f-]{36}|[0-9]{6}-[0-9]{4})$")
            if e["count"] is not None:
                self.assertGreaterEqual(e["count"], 0)
            self.assertTrue(e["why"].strip())
        self.assertEqual(len(self.b.load_award_checks()), len(doc["checked"]))



if __name__ == "__main__":
    unittest.main()
