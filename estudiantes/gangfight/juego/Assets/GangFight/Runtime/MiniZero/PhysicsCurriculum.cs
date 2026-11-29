using System;
using System.Collections.Generic;
using UnityEngine;

namespace GangFight.MiniZero
{
    // V2 initial warm-up. The environment is PhysX; learning is Monte-Carlo actor-critic.
    // Search/model calibration and adversarial self-play are subsequent stages, not claimed here.
    public sealed class PhysicsCurriculum
    {
        [Serializable]
        public sealed class Episode
        {
            public int seed, seat, decisions, hits, own_ko, rival_ko, winner = -1, idle;
            public int own_falls, rival_falls, rival_grabs, grip_associated_expulsions, recoveries;
            public float rival_grip_seconds;
            public bool timeout;
            public float seconds, initial_distance, final_distance, shaped_return, update_loss;
        }
        private sealed class Sample
        {
            internal float[] Features;
            internal int Action;
            internal float Reward, Return;
        }
        [Serializable]
        private sealed class CombatEvent { public string type = ""; public int slot = -1, other = -1; }
        public readonly PolicyValueNetwork Network;
        public PhysicsCurriculum(int seed) { Network = new PolicyValueNetwork(seed); }
        public PhysicsCurriculum(PolicyValueNetwork initial) { Network = initial; }
        public Episode TrainMixed(int episode, int runSeed)
        {
            string[] rivals = { "passive", "chase", "edge", "minizero-v2-policy" };
            var samples = new List<Sample>();
            var result = Play(Network, 200000 + runSeed * 1000 + episode, episode % 2,
                episode < 128 ? 1 : 0, rivals[(episode / 2) % rivals.Length], 20, true, samples, null, true);
            Update(samples, result);
            return result;
        }
        public Episode Train(int episode)
        {
            // Predeclared curriculum; no evaluation seeds used here.
            float distance = episode < 128 ? 1.0f : episode < 256 ? 1.8f : 0;
            var samples = new List<Sample>();
            Episode result = Play(Network, 100001 + episode, episode % 2, distance, "passive", 12, true, samples, null);
            Update(samples, result);
            return result;
        }
        private void Update(List<Sample> samples, Episode result)
        {
            float value = 0;
            for (int i = samples.Count - 1; i >= 0; i--)
            {
                value = Math.Max(-1, Math.Min(1, samples[i].Reward + .97f * value));
                samples[i].Return = value;
            }
            float loss = 0;
            for (int i = samples.Count - 1; i >= 0; i--)
                loss += Network.LearnOutcome(samples[i].Features, samples[i].Action, samples[i].Return);
            Network.TrainingGames++;
            result.update_loss = loss / Math.Max(1, samples.Count);
        }
        public static Episode Evaluate(PolicyValueNetwork network, int seed, int seat, float distance,
            string opponent, Action<string> events) => Play(network, seed, seat, distance, opponent, 30, false, null, events);

        private static float Distance(DuelState state)
        {
            float x = state.A.X - state.B.X, z = state.A.Z - state.B.Z;
            return (float)Math.Sqrt(x * x + z * z);
        }
        private static Episode Play(PolicyValueNetwork network, int seed, int seat, float distance,
            string opponent, float timeout, bool explore, List<Sample> samples, Action<string> events, bool mixedReward = false)
        {
            if (!Application.isPlaying) throw new InvalidOperationException("Real-physics learning requires Play mode for collision callbacks.");
            var result = new Episode { seed = seed, seat = seat };
            var random = new System.Random(unchecked(seed * 17));
            float lastRivalGrip = -100; int eventTick = 0;
            var host = new GameObject("MiniZero V2 episode (temporary)");
            SimulationMode previous = Physics.simulationMode; bool visuals = Visuals.Suppressed;
            try
            {
                Physics.simulationMode = SimulationMode.Script; Visuals.Suppressed = true;
                Action<string> sink = line =>
                {
                    events?.Invoke(line);
                    // Physics events determine reward. No surrogate transition or scripted action labels.
                    var e = JsonUtility.FromJson<CombatEvent>(line);
                    if (e.slot == 0 && e.type.EndsWith("_hit", StringComparison.Ordinal)) result.hits++;
                    if (e.type == "timeout") result.timeout = true;
                    if (e.slot == 0 && e.type == "recovered") result.recoveries++;
                    if (e.slot == 0 && e.other == 1 && (e.type == "grab_left" || e.type == "grab_right"))
                    { result.rival_grabs++; lastRivalGrip = eventTick * .02f; }
                    if (e.type == "elimination")
                    {
                        if (e.slot == 0) result.own_falls++;
                        if (e.slot == 1)
                        {
                            result.rival_falls++;
                            if (eventTick * .02f - lastRivalGrip <= 2) result.grip_associated_expulsions++;
                        }
                    }
                    if (e.type == "ko") { if (e.slot == 0) result.own_ko++; if (e.slot == 1) result.rival_ko++; }
                };
                var options = new RunOptions { Evaluate = true, Seed = seed, SeatOffset = seat, Timeout = timeout,
                    Roles = new[] { "passive", opponent } };
                var arena = new Arena(host.transform, new Vector3(0, 0, 100), options, 0, sink);
                if (distance > 0)
                {
                    Vector3 toward = arena.Get(0).Position - arena.Center; toward.y = 0; toward.Normalize();
                    for (int slot = 0; slot < 2; slot++) arena.Get(slot).PrepareForRoundReset();
                    arena.Get(0).Reset(arena.Center + toward * distance * .5f, -toward);
                    arena.Get(1).Reset(arena.Center - toward * distance * .5f, toward);
                    Physics.SyncTransforms();
                }
                var before = MiniZeroBot.CaptureState(arena);
                result.initial_distance = Distance(before);
                int action = 0, priorHits = 0, ownKo = 0, rivalKo = 0, priorFalls = 0;
                Sample sample = null;
                while (!arena.Finished)
                {
                    int tick = arena.ElapsedTicks, phase = tick / Arena.DecisionPeriod % DuelState.MacroDecisions;
                    if (tick % 10 == 0)
                    {
                        before = MiniZeroBot.CaptureState(arena);
                        float[] features = before.Features(0);
                        network.Evaluate(features, out float[] policy);
                        action = explore ? SimultaneousSearch.Sample(policy, random) : SimultaneousSearch.ArgMax(policy);
                        sample = new Sample { Features = features, Action = action };
                        if (samples != null) samples.Add(sample);
                        result.decisions++; if (action == 0) result.idle++;
                        priorHits = result.hits; ownKo = result.own_ko; rivalKo = result.rival_ko; priorFalls = result.own_falls;
                    }
                    arena.Prepare(0);
                    if (tick % Arena.DecisionPeriod == 0)
                    {
                        var state = MiniZeroBot.CaptureState(arena);
                        arena.Command(0, DuelState.Command(action, state.A, state.B, phase));
                    }
                    eventTick = tick;
                    if (arena.Get(0).HoldsRival(1))
                    { result.rival_grip_seconds += .02f; lastRivalGrip = tick * .02f; }
                    arena.Apply(.02f); Physics.Simulate(.02f); arena.Resolve(.02f);
                    if (arena.ElapsedTicks % 10 == 0 || arena.Finished)
                    {
                        var after = MiniZeroBot.CaptureState(arena);
                        float reward = .12f * (result.hits - priorHits) + .15f * (result.rival_ko - rivalKo)
                            - .15f * (result.own_ko - ownKo) + .04f * (Distance(before) - Distance(after)) - .002f;
                        if (mixedReward)
                            reward = .03f * (result.hits - priorHits) + .05f * (result.rival_ko - rivalKo)
                                - .10f * (result.own_ko - ownKo) - .25f * (result.own_falls - priorFalls)
                                + .01f * (Distance(before) - Distance(after)) - .002f;
                        if (arena.Finished) reward += arena.Winner == 0 ? 1 : arena.Winner == 1 ? -1 : -.10f;
                        sample.Reward = Math.Max(-1, Math.Min(1, reward)); result.shaped_return += sample.Reward;
                    }
                }
                result.winner = arena.Winner; result.seconds = arena.ElapsedTicks * .02f;
                result.final_distance = Distance(MiniZeroBot.CaptureState(arena));
                return result;
            }
            finally
            {
                UnityEngine.Object.DestroyImmediate(host);
                Physics.simulationMode = previous; Visuals.Suppressed = visuals;
            }
        }
    }
}
