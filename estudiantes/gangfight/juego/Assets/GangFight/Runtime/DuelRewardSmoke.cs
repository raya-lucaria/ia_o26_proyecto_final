using System;
using System.Collections.Generic;
using System.Linq;
using UnityEngine;

namespace GangFight
{
    internal static class DuelRewardSmoke
    {
        internal static void Run(Transform parent)
        {
            foreach (DuelRewardProfile profile in Enum.GetValues(typeof(DuelRewardProfile)))
            {
                var events = new List<string>();
                var options = new RunOptions
                {
                    Smoke = true, Brawl = true, Timeout = 45, DuelProfile = profile,
                    Roles = new[] { "passive", "passive" }
                };
                var arena = new Arena(parent, new Vector3(0, 0, -84), options, 0, events.Add);
                Fighter player = arena.Get(0), rival = arena.Get(1);
                DuelRewards duel = arena.Duel;
                bool shaping = profile is DuelRewardProfile.Lanzamiento or DuelRewardProfile.Completa;
                var inputs = new float[FighterAgent.ClockObservationCount];
                Require(FighterAgent.WriteObservations(arena, player, inputs) == inputs.Length &&
                    inputs[inputs.Length - 1] == 1, "clock starts at one in V6");
                duel.Throw(player, rival, Vector3.forward);
                float entry = duel.Shape(0, false);
                Require(Mathf.Approximately(entry, shaping ? .995f * .02f : 0), "active throw potential");
                duel.Invalidate(1, "regrab");
                float exit = duel.Shape(0, false);
                Require(Mathf.Abs(entry + .995f * exit) < 1e-7f, "discounted potential cancels");
                Require(duel.Convert(0, rival) == 0, "invalidated launch cannot convert");
                rival.ApplyHit(player, "test", Vector3.forward, false, 1, 10);
                Require(rival.KoTime > 0, "test victim is down");
                duel.Throw(player, rival, Vector3.forward);
                Require(events.Any(line => line.Contains("\"was_ko\":true")), "KO sampled at throw");
                Require(Mathf.Approximately(duel.Shape(0, false), shaping ? .995f * .06f : 0), "KO throw potential");
                float conversion = duel.Convert(0, rival);
                Require(Mathf.Approximately(conversion, profile == DuelRewardProfile.Completa ? .08f : 0), "KO conversion");
                Require(duel.Convert(0, rival) == 0, "conversion pays once");
                Require(Mathf.Approximately(duel.Shape(0, true), shaping ? -.06f : 0), "terminal clears potential");
                Require(duel.Shape(0, true) == 0, "potential clears once");

                arena.Reset();
                for (int i = 0; i < 2249; i++)
                    arena.Resolve(.02f);
                Require(!arena.Finished && arena.RoundFractionRemaining > 0, "round open on penultimate tick");
                arena.Resolve(.02f);
                Require(arena.Finished && arena.Winner < 0 && arena.RoundFractionRemaining == 0,
                    $"clock ends at 45 s (tick {arena.ElapsedTicks}, winner {arena.Winner})");
                Require(events.Count(line => line.Contains("\"type\":\"duel_round\"") &&
                    line.Contains("\"timeout\":true")) == 1, "timeout recorded once");
                Require(duel.TimeoutReward == (profile == DuelRewardProfile.Control ? 0 : -.75f), "profile timeout");
                arena.Reset();
                for (int i = 0; i < 2249; i++)
                    arena.Resolve(.02f);
                rival.SetTestPosition(arena.Center + Vector3.down * 10);
                arena.Resolve(.02f);
                Require(arena.Winner == 0, "fall has priority over the last tick");
                arena.Root.SetActive(false);
                UnityEngine.Object.Destroy(arena.Root);
            }
            CheckFallPenalty(parent);
            new BrawlSmoke(parent).CheckDuelRelease();
            CheckStableSupport(parent, "plataforma");
            CheckStableSupport(parent, "cenote");
            Debug.Log("GANGFIGHT_DUEL_REWARD_OK");
        }

        private static void CheckFallPenalty(Transform parent)
        {
            var penalty = new DuelFallPenalty();
            Require(penalty.Classify(201, 1, 1, false, -1, false, false, true).Applied == -.25f,
                "charge a sole fall without contact");
            foreach (string kind in new[] { "hit", "throw", "prop_impact", "grip", "ambiguous_prop" })
            {
                penalty.Reset();
                penalty.Record(0, kind == "ambiguous_prop" ? -1 : 1, 0, kind);
                Require(penalty.Classify(200, 1, 1, false, -1, false, false, true).Applied == 0,
                    $"pressure inclusive at 200 ticks ({kind})");
                Require(penalty.Classify(201, 1, 1, false, -1, false, false, true).Applied == -.25f,
                    $"pressure expired at 201 ticks ({kind})");
            }
            penalty.Reset();
            penalty.Record(0, 1, 970, "throw");
            Require(penalty.Classify(1078, 1, 1, false, -1, false, false, true).Applied == 0,
                "the archived rival throw outlives scoreboard credit");
            var observation = penalty.Classify(1171, 1, 1, false, -1, false, false, false);
            Require(observation.Hypothetical == -.25f && observation.Applied == 0, "record-only evaluation");
            Require(penalty.Classify(1171, 1, 1, false, -2, false, false, true).Applied == 0, "ambiguous credit");
            Require(penalty.Classify(1171, 1, 1, false, -1, true, false, true).Applied == 0, "KO");
            Require(penalty.Classify(1171, 1, 1, false, -1, false, true, true).Applied == 0, "held");
            Require(penalty.Classify(1171, 3, -1, false, -1, false, false, true).Applied == 0, "double fall");
            Require(penalty.Classify(1171, 0, -1, true, null, false, false, true).Applied == 0, "timeout");

            var events = new List<string>();
            var options = new RunOptions
            {
                Smoke = true, Brawl = true, Timeout = 45, DuelProfile = DuelRewardProfile.Completa,
                TrackDuelFalls = true, Roles = new[] { "passive", "passive" }
            };
            var arena = new Arena(parent, new Vector3(0, 0, -84), options, 0, events.Add);
            arena.Get(0).SetTestPosition(arena.Center + Vector3.down * 10);
            arena.QueueImpact(arena.Get(1), arena.Get(0), "test", Vector3.forward, false, 1, 0);
            arena.Resolve(.02f);
            Require(events.Any(line => line.Contains("\"last_pressure\":\"hit\"") &&
                line.Contains("\"pressure_age_ticks\":0") && line.Contains("\"fall_eligible\":false")),
                "same-step impact is recorded before the fall");
            arena.Reset();
            events.Clear();
            for (int i = 0; i < 2249; i++)
                arena.Resolve(.02f);
            arena.Get(0).SetTestPosition(arena.Center + Vector3.down * 10);
            arena.Resolve(.02f);
            Require(events.Count(line => line.Contains("\"fall_eligible\":true") &&
                line.Contains("\"fall_charge_hypothetical\":-0.25")) == 1, "fall on final tick wins over timeout");
            arena.Root.SetActive(false);
            UnityEngine.Object.Destroy(arena.Root);
        }

        private static void CheckStableSupport(Transform parent, string stage)
        {
            var events = new List<string>();
            var options = new RunOptions
            {
                Smoke = true, Brawl = true, Stage = stage, Timeout = 45,
                DuelProfile = DuelRewardProfile.Completa, Roles = new[] { "passive", "passive" }
            };
            var arena = new Arena(parent, new Vector3(0, 0, -84), options, 0, events.Add);
            var separate = new Arena(parent, new Vector3(42, 0, -84), options, 1, null);
            Fighter victim = arena.Get(1);
            if (stage == "cenote")
            {
                MovingPlatform swing = arena.Root.GetComponentsInChildren<MovingPlatform>()[0];
                victim.Reset(swing.transform.position + Vector3.up * .02f, Vector3.forward);
                Physics.SyncTransforms();
            }
            victim.ReceiveImpact(Fighter.KnockoutThreshold);
            for (int i = 0; i < 55; i++)
            {
                arena.Apply(.02f);
                Physics.Simulate(.02f);
                arena.Resolve(.02f);
            }
            Require(victim.KoTime > 0, "victim is still in KO after settling");
            arena.Duel.Throw(arena.Get(0), victim, Vector3.up);
            separate.Duel.Throw(separate.Get(0), separate.Get(1), Vector3.up);
            for (int i = 0; i < 25 && arena.Duel.IsPending(1); i++)
            {
                arena.Apply(.02f);
                Physics.Simulate(.02f);
                arena.Resolve(.02f);
            }
            Require(events.Any(line => line.Contains("\"reason\":\"stable_support\"")), $"physical KO support in {stage}");
            Require(separate.Duel.IsPending(1), "arenas track launches independently");
            arena.Root.SetActive(false);
            separate.Root.SetActive(false);
            UnityEngine.Object.Destroy(arena.Root);
            UnityEngine.Object.Destroy(separate.Root);
        }

        private static void Require(bool condition, string meaning)
        {
            if (!condition)
                throw new InvalidOperationException($"GangFight duel smoke: {meaning}");
        }
    }
}
