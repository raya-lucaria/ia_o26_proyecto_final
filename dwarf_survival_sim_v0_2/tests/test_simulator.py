import json
import tempfile
import unittest
from pathlib import Path
from copy import deepcopy

from dwarf_sim import SimulationConfig, SurvivalSimulator, make_config
from dwarf_sim.constants import DAYS_PER_YEAR, TICKS_PER_DAY, TICKS_PER_YEAR
from dwarf_sim.runner import evaluate, benchmark


class TestClockAndScenarios(unittest.TestCase):
    def test_time_across_year_boundary(self):
        sim=SurvivalSimulator(make_config(years=2,seed=123,water="abundant"))
        # A direct bounded clock advance is equivalent to daily decisions with WAIT.
        sim.advance_ticks(TICKS_PER_YEAR)
        t=sim.observe()["time"]
        self.assertEqual(sim.day,DAYS_PER_YEAR)
        self.assertEqual(t["absolute_ticks"],TICKS_PER_YEAR)
        self.assertEqual(t["year"],2)
        self.assertEqual(t["year_tick"],0)
        self.assertEqual(t["month"],1)

    def test_invalid_tick_granularity(self):
        sim=SurvivalSimulator(make_config())
        with self.assertRaises(ValueError):sim.advance_ticks(10)

    def test_reproducibility_fixed(self):
        a=SurvivalSimulator(make_config(seed=101,scenario="combined_scarcity"))
        b=SurvivalSimulator(make_config(seed=101,scenario="combined_scarcity"))
        for _ in range(30):
            if a.terminated or a.truncated: break
            oa,ra,ta,xa,ia=a.step({"type":"WAIT"})
            ob,rb,tb,xb,ib=b.step({"type":"WAIT"})
            self.assertEqual(oa,ob)
            self.assertEqual((ra,ta,xa),(rb,tb,xb))
        self.assertEqual(a.snapshot(),b.snapshot())

    def test_random_start_reproducibility_and_variation(self):
        a=SurvivalSimulator(make_config(seed=23,randomized_start=True))
        b=SurvivalSimulator(make_config(seed=23,randomized_start=True))
        c=SurvivalSimulator(make_config(seed=24,randomized_start=True))
        self.assertEqual(a.observe()["inventory"],b.observe()["inventory"])
        self.assertNotEqual(a.observe()["inventory"],c.observe()["inventory"])

    def test_scenario_override(self):
        c=make_config("scarce_drinks",initial={"FOOD":15,"drinks":0})
        self.assertEqual(c.initial["FOOD"],15)
        self.assertEqual(c.initial["drinks"],0)

    def test_bad_config_rejected(self):
        with self.assertRaises(ValueError):make_config(years=-1)
        with self.assertRaises(ValueError):make_config(scenario="unknown")
        with self.assertRaises(ValueError):make_config(initial={"BOGUS":3})
        with self.assertRaises(ValueError):make_config(population=0)


class TestResourcesAndJobs(unittest.TestCase):
    def test_observation_has_all_required_categories(self):
        obs=SurvivalSimulator(make_config()).observe()
        for key in ("time","population","needs","inventory","storage","infrastructure","labor", "production","agriculture","environment"):
            self.assertIn(key,obs)

    def test_barrels_track_occupancy(self):
        sim=SurvivalSimulator(make_config(initial={"drinks":30,"barrels":2}))
        self.assertEqual(sim.drinks(),30)
        self.assertEqual(sim.empty_barrels(),1)
        for _ in range(30):self.assertTrue(sim._take_drink())
        self.assertFalse(sim._take_drink())
        self.assertEqual(sim.empty_barrels(),2)

    def test_brewing_consumes_plants_produces_drinks_and_seeds(self):
        cfg=make_config(years=.2,initial={"drinks":0,"PLANT":8,"SEEDS":2,"barrels":5,"FOOD":60},
                        start_farm_tiles=0,water="abundant")
        sim=SurvivalSimulator(cfg)
        plants=sim.stock("PLANT");seeds=sim.stock("SEEDS")
        self.assertTrue(sim.apply_action({"type":"BREW"})["accepted"])
        for _ in range(10):
            sim.step("WAIT")
            if sim.metrics["jobs_completed"].get("BREW",0): break
        self.assertEqual(sim.metrics["jobs_completed"].get("BREW"),1)
        self.assertEqual(sim.metrics["plants_brewed"],5)
        self.assertEqual(sim.metrics["drinks_produced"],25)
        self.assertEqual(sim.stock("PLANT"),plants-5)
        self.assertEqual(sim.stock("SEEDS"),seeds+5)
        self.assertEqual(sim.drinks(),25)
        self.assertEqual(sim.empty_barrels(),4)
        self.assertEqual(sim.observe()["storage"]["reserved"],0)

    def test_barrel_making_not_instant(self):
        sim=SurvivalSimulator(make_config(years=.25))
        n=sim.observe()["storage"]["total"]
        self.assertTrue(sim.apply_action({"type":"MAKE_BARREL"})["accepted"])
        self.assertEqual(sim.observe()["storage"]["total"],n)
        for _ in range(8):sim.step("WAIT")
        self.assertEqual(sim.observe()["storage"]["total"],n+1)
        self.assertEqual(sim.metrics["material_spent"].get("WOOD"),1)

    def test_no_negative_resources(self):
        sim=SurvivalSimulator(make_config("combined_scarcity",years=.25))
        for _ in range(40):
            if sim.terminated or sim.truncated: break
            sim.step([{"type":"MAKE_BARREL","quantity":4},{"type":"BREW","quantity":5}])
            for b in sim.items:self.assertGreaterEqual(b.quantity,0)
            for c in sim.containers:self.assertGreaterEqual(c.amount,0)

    def test_not_enough_barrels_blocks_brewing(self):
        sim=SurvivalSimulator(make_config(years=.2,initial={"barrels":0,"drinks":0,"FOOD":30},start_farm_tiles=0,water="abundant"))
        sim.apply_action({"type":"BREW"})
        for _ in range(6):sim.step("WAIT")
        self.assertEqual(sim.metrics["jobs_completed"].get("BREW",0),0)
        self.assertEqual(sim.metrics["drinks_produced"],0)

    def test_construction_requires_time(self):
        sim=SurvivalSimulator(make_config(years=.3,start_farm_tiles=0))
        sim.apply_action({"type":"BUILD_STILL"})
        self.assertEqual(sim.infrastructure["STILL"],1)
        for _ in range(14):sim.step("WAIT")
        self.assertEqual(sim.infrastructure["STILL"],2)
        self.assertEqual(sim.metrics["investments_completed"]["BUILD_STILL"],1)

    def test_inaccessible_items_cannot_be_consumed(self):
        sim=SurvivalSimulator(make_config())
        sim.add_item("WOOD","WOOD",20,accessible=False)
        current=sim.stock("WOOD")
        self.assertEqual(sim.stock("WOOD",usable=False),current+20)
        self.assertFalse(sim._take("WOOD",current+1))
        self.assertEqual(sim.stock("WOOD"),current)

    def test_invalid_action_is_rejected_not_executed(self):
        sim=SurvivalSimulator(make_config())
        before=sim.snapshot()
        answer=sim.apply_action({"type":"TELEPORT_DWARF"})
        self.assertFalse(answer["accepted"])
        self.assertEqual(sim.metrics["actions_rejected"],1)
        self.assertEqual(sim.day,0)
        self.assertEqual(sim.stock("WOOD"),sum(b["quantity"] for b in before["items"] if b["type"]=="WOOD"))


class TestPersistenceAndReports(unittest.TestCase):
    def test_save_load_exact_next_transition(self):
        sim=SurvivalSimulator(make_config(seed=55,years=.7,scenario="scarce_food"))
        for _ in range(10):sim.step({"type":"BREW"})
        with tempfile.TemporaryDirectory() as td:
            path=Path(td)/"session.json";sim.save(path)
            rest=SurvivalSimulator.load(path)
            self.assertEqual(sim.snapshot(),rest.snapshot())
            for _ in range(5):
                self.assertEqual(sim.step("WAIT"),rest.step("WAIT"))

    def test_reports_have_expected_files(self):
        with tempfile.TemporaryDirectory() as td:
            r=evaluate(make_config(years=.05),"threshold",out=td)
            for name in ("report.json","daily.csv","events.jsonl","actions.jsonl","transitions.jsonl","final_state.json"):
                self.assertTrue((Path(td)/name).exists(),name)
            self.assertGreater(r["metrics"]["dwarf_days_alive"],0)
            self.assertEqual(r["meta"]["policy_name"],"threshold")
            self.assertEqual(r["outcome"]["completed_days"],r["metrics"]["first_death_or_horizon_days"])

    def test_custom_policy(self):
        with tempfile.TemporaryDirectory() as td:
            r=evaluate(make_config(years=.03),"examples.my_policy:MyPolicy",out=td)
            self.assertIn("survival_objective_days",r["metrics"])

    def test_benchmark_paired_seeds(self):
        with tempfile.TemporaryDirectory() as td:
            result=benchmark(make_config(years=.04),["wait","threshold"],[13,25],td)
            self.assertEqual(result["runs"],4)
            self.assertTrue((Path(td)/"comparison.csv").exists())


    def test_fast_training_does_not_store_large_logs(self):
        c=make_config(years=.12,record_events=False,record_daily=False,
                      record_transitions=False,record_actions=False)
        sim=SurvivalSimulator(c)
        while not sim.terminated and not sim.truncated:
            sim.step("WAIT")
        self.assertEqual(sim.events,[])
        self.assertEqual(sim.daily,[])
        self.assertEqual(sim.transitions,[])
        self.assertEqual(sim.action_log,[])
        self.assertGreater(sim.metrics["dwarf_days_alive"],0)

    def test_natural_resource_reserves_are_finite(self):
        sim=SurvivalSimulator(make_config(years=.1))
        sim.land_reserves["trees"]=1
        sim._new_job("GATHER_WOOD")
        for _ in range(8):sim.step("WAIT")
        self.assertEqual(sim.land_reserves["trees"],0)
        self.assertLessEqual(sim.metrics["wood_gathered"],1)
        self.assertGreaterEqual(sim.metrics["wood_gathered"],0)

    def test_birth_and_migrant_not_fabricated(self):
        sim=SurvivalSimulator(make_config(years=.10))
        ids=sim.observe()["population"]["original_ids"]
        for _ in range(15):sim.step("WAIT")
        self.assertEqual(sim.observe()["population"]["original_ids"],ids)
        self.assertEqual(len(sim.dwarves),len(ids))

    def test_water_none_leads_to_survival_risk(self):
        sim=SurvivalSimulator(make_config("scarce_drinks",water="none",years=.5,
                                          start_farm_tiles=0,start_stills=0,initial={"drinks":0,"FOOD":80,"PLANT":0}))
        while not (sim.terminated or sim.truncated):sim.step("WAIT")
        self.assertTrue(sim.terminated)
        self.assertEqual(sim.first_death_cause,"dehydration")
        self.assertGreater(sim.metrics["hydration_unmet_dwarf_days"],0)


if __name__=="__main__":unittest.main()
