using System;
using System.Collections.Generic;
using System.Diagnostics;
using UnityEngine;
using UnityEngine.SceneManagement;

namespace GangFight.MiniZero
{
    // Offline reference: reconstruct the complete command history in a separate
    // PhysX scene. No incomplete pose-only snapshot and no live-world simulation.
    public sealed class PhysicsLookahead : IDisposable
    {
        private readonly struct Frame
        {
            internal readonly int Tick, Slot;
            internal readonly FighterCommand Command;
            internal Frame(int tick, int slot, FighterCommand command) { Tick = tick; Slot = slot; Command = command; }
        }
        private sealed class World : IDisposable
        {
            internal Arena Arena;
            private Scene scene;
            private PhysicsScene physics;
            private AsyncOperation unloading;
            internal bool CleanupPending => unloading != null && !unloading.isDone;
            private GameObject host;
            private readonly int seed, seat;
            private readonly string opponent;
            private readonly float timeout;
            internal World(int seed, int seat, string opponent, float timeout)
            {
                this.seed = seed; this.seat = seat; this.opponent = opponent; this.timeout = timeout;
                Reset(null);
            }
            internal void Reset(Action<string> events)
            {
                if (host) UnityEngine.Object.DestroyImmediate(host);
                if (scene.IsValid() && scene.isLoaded) unloading = SceneManager.UnloadSceneAsync(scene);
                scene = SceneManager.CreateScene("MiniZero isolated " + Guid.NewGuid().ToString("N"),
                    new CreateSceneParameters(LocalPhysicsMode.Physics3D));
                physics = scene.GetPhysicsScene();
                Scene previous = SceneManager.GetActiveScene();
                try
                {
                    SceneManager.SetActiveScene(scene);
                    host = new GameObject("Replay reference world");
                    var options = new RunOptions { Evaluate = true, Seed = seed, SeatOffset = seat, Timeout = timeout,
                        Roles = new[] { "passive", opponent }, ImmediateGripCleanup = true };
                    Arena = new Arena(host.transform, Vector3.zero, options, 0, events);
                    if (Arena.Root.scene != scene) throw new InvalidOperationException("Arena escaped isolated physics scene.");
                }
                finally { SceneManager.SetActiveScene(previous); }
            }
            internal void Step()
            {
                Arena.Apply(.02f); physics.Simulate(.02f);
                for (int slot = 0; slot < 2; slot++) Arena.Get(slot).FlushBrokenGrips();
                Arena.Resolve(.02f);
            }
            public void Dispose()
            {
                if (host) UnityEngine.Object.DestroyImmediate(host);
                if (scene.IsValid() && scene.isLoaded) unloading = SceneManager.UnloadSceneAsync(scene);
            }
        }
        [Serializable] public sealed class Metrics
        {
            public int seed, seat, winner = -1, decisions, oracle_evaluations, gate_failures, budget_fallbacks,
                hits, own_falls, rival_falls, rival_grabs, grip_associated_expulsions;
            public int first_gate_tick = -1, replay_retries;
            public float max_accepted_position_error, max_accepted_velocity_error, max_accepted_angle_error;
            public float seconds, replay_max_position_error, replay_max_velocity_error, replay_max_angle_error;
            public double selection_ms, max_selection_ms, selection_compute_ms;
            public int max_loaded_scenes, solver_failures, observed_actions, albatross_examples;
            public double opponent_nll, temperature_sum;
            public float final_temperature, min_opponent_coverage = 1;
            public int conditioned_action_disagreements;
            public double temperature_absolute_error;
            public int continuation_prefix_checks;
            public float continuation_prefix_max_position_error;
        }
        [Serializable] private sealed class Event { public string type = ""; public int slot = -1, other = -1; }
        private sealed class Example { internal float[] Features, Policy; internal int Slot; }
        private readonly List<Frame> history = new();
        private readonly World live, shadow;
        private readonly PolicyValueNetwork network;
        private readonly AlbatrossContext albatross;
        public Action<ResponseRoot> ResponseRootSink;
        public int[] ResponseRootHorizons = {20};
        public bool ResponseInteractionCollection, ResponseReplanComparison;
        public int ResponseContinuationSamples=1, ResponseMaximumRootStates=2;
        public Func<int,int,int,ResponseRoot> ResponseFocusedReference;
        public int ResponseCollectionProfile;
        private int responseRootStates, lastResponseRootTick=-10000;
        [Serializable] public sealed class ResponseRoot
        {
            public int seed, seat, tick, horizon_ticks, interaction_flags;
            public int continuation_samples=1, baseline_sample_count, collection_profile;
            public int[] focus_actions;
            public float[] base_payoffs;
            public float cached_feature_error;
            public float distance, edge_clearance;
            public string split, continuation_mode;
            public float[] target_temperatures, payoff_samples;
            public float[] features, opponent_features, payoffs, proxy_policies, target_policies, target_values;
        }
        private float activeTemperature = 5;
        private readonly int seed;
        private float lastGrip = -100;
        public readonly Metrics Measurement;
        private bool[] gripA, gripB;
        private Fighter.BodyState[] bodiesA, bodiesB;
        private const int Candidates = 4, HorizonTicks = 20;
        private const double SelectionBudgetMs = 2000; // offline ceiling; boundary checked between complete branches
        public PhysicsLookahead(PolicyValueNetwork network, int seed, int seat, string opponent, float timeout = 8,
            Action<string> events = null, AlbatrossContext albatross = null)
        {
            if (!Application.isPlaying) throw new InvalidOperationException("Lookahead needs Play mode for contact callbacks.");
            this.network = network; this.albatross = albatross; this.seed = seed; Measurement = new Metrics { seed = seed, seat = seat };
            live = new World(seed, seat, opponent, timeout);
            shadow = new World(seed, seat, opponent, timeout);
            live.Reset(line =>
            {
                events?.Invoke(line); var e = JsonUtility.FromJson<Event>(line);
                if (e.slot == 0 && e.type.EndsWith("_hit", StringComparison.Ordinal)) Measurement.hits++;
                if (e.slot == 0 && e.other == 1 && (e.type == "grab_left" || e.type == "grab_right"))
                { Measurement.rival_grabs++; lastGrip = live.Arena.ElapsedTicks * .02f; }
                if (e.type == "elimination")
                {
                    if (e.slot == 0) Measurement.own_falls++;
                    if (e.slot == 1)
                    {
                        Measurement.rival_falls++;
                        if (live.Arena.ElapsedTicks * .02f - lastGrip <= 2) Measurement.grip_associated_expulsions++;
                    }
                }
            });
            live.Arena.CommandObserver = (slot, command) => history.Add(new Frame(live.Arena.ElapsedTicks, slot, command));
        }
        private void Replay()
        {
            // A rejected reconstruction never contributes a payoff. Retry with a fresh
            // scene; all tolerances stay unchanged. Fail closed after three attempts.
            for (int attempt = 0; ; attempt++)
            {
                try { ReplayOnce(); return; }
                catch (ReplayMismatchException) when (attempt < 2) { Measurement.replay_retries++; }
            }
        }
        private void ReplayOnce()
        {
            shadow.Reset(null); int frame = 0;
            while (shadow.Arena.ElapsedTicks < live.Arena.ElapsedTicks && !shadow.Arena.Finished)
            {
                int tick = shadow.Arena.ElapsedTicks;
                while (frame < history.Count && history[frame].Tick == tick)
                { var f = history[frame++]; shadow.Arena.Command(f.Slot, f.Command); }
                shadow.Step();
            }
            CheckReplay();
        }
        private static Fighter.BodyState[] Bodies(Arena arena)
        {
            var all = new Fighter.BodyState[12];
            for (int slot = 0; slot < 2; slot++) for (int limb = 0; limb < 6; limb++) all[slot * 6 + limb] = arena.Get(slot).ReadBody(limb);
            return all;
        }
        private static bool[] Grips(Arena arena) => new[] { arena.Get(0).LeftGrip, arena.Get(0).RightGrip,
            arena.Get(1).LeftGrip, arena.Get(1).RightGrip, arena.Get(0).HoldsRival(1), arena.Get(1).HoldsRival(0) };
        private void CheckReplay()
        {
            bodiesA = Bodies(live.Arena); bodiesB = Bodies(shadow.Arena); gripA = Grips(live.Arena); gripB = Grips(shadow.Arena);
            float position = 0, velocity = 0, angle = 0, angularVelocity = 0; bool discrete = true;
            for (int i = 0; i < bodiesA.Length; i++)
            {
                position = Math.Max(position, Vector3.Distance(bodiesA[i].Position, bodiesB[i].Position));
                velocity = Math.Max(velocity, Vector3.Distance(bodiesA[i].Velocity, bodiesB[i].Velocity));
                angle = Math.Max(angle, Quaternion.Angle(bodiesA[i].Rotation, bodiesB[i].Rotation));
                angularVelocity = Math.Max(angularVelocity, Vector3.Distance(bodiesA[i].AngularVelocity, bodiesB[i].AngularVelocity));
            }
            for (int i = 0; i < gripA.Length; i++) discrete &= gripA[i] == gripB[i];
            for (int slot = 0; slot < 2; slot++)
            {
                var a = live.Arena.Get(slot); var b = shadow.Arena.Get(slot);
                discrete &= Math.Abs(a.KoTime - b.KoTime) <= .001f && Math.Abs(a.Stagger - b.Stagger) <= .001f;
                for (int attack = 0; attack < Fighter.AttackCount; attack++)
                { var x = a.ReadAttack(attack); var y = b.ReadAttack(attack); discrete &= x.Phase == y.Phase && Math.Abs(x.Progress - y.Progress) < .001f; }
            }
            Measurement.replay_max_position_error = Math.Max(Measurement.replay_max_position_error, position);
            Measurement.replay_max_velocity_error = Math.Max(Measurement.replay_max_velocity_error, velocity);
            Measurement.replay_max_angle_error = Math.Max(Measurement.replay_max_angle_error, angle);
            if (float.IsNaN(position) || float.IsNaN(velocity) || float.IsNaN(angle) || float.IsNaN(angularVelocity) ||
                position > .02f || velocity > .10f || angle > 2 || angularVelocity > .50f || !discrete ||
                live.Arena.Finished != shadow.Arena.Finished || live.Arena.ElapsedTicks != shadow.Arena.ElapsedTicks)
                throw new ReplayMismatchException();
            Measurement.max_accepted_position_error = Math.Max(Measurement.max_accepted_position_error, position);
            Measurement.max_accepted_velocity_error = Math.Max(Measurement.max_accepted_velocity_error, velocity);
            Measurement.max_accepted_angle_error = Math.Max(Measurement.max_accepted_angle_error, angle);
        }
        private sealed class ReplayMismatchException : Exception { }
        private sealed class SelectionBudgetException : Exception { }
        private float EvaluatePair(int first, int second) => EvaluatePairHorizons(first,second,new[]{HorizonTicks})[0];
        private Fighter.BodyState[] lastRolloutPrefix;
        private bool[] lastRolloutPrefixGrips;
        private float[] EvaluatePairHorizons(int first,int second,int[] horizons,bool replan=false,float continuationTau=5,int replica=0)
        {
            Replay();int origin=shadow.Arena.ElapsedTicks;var values=new float[horizons.Length];
            lastRolloutPrefix=null;lastRolloutPrefixGrips=null;
            int currentFirst=first,currentSecond=second;
            var continuationRandom=new System.Random(unchecked(seed*31+origin*7919+first*101+second*997+replica*104729));
            for(int h=0;h<horizons.Length;h++)
            {
              while (!shadow.Arena.Finished && shadow.Arena.ElapsedTicks-origin<horizons[h])
              {
                int tick = shadow.Arena.ElapsedTicks;
                if (tick % Arena.DecisionPeriod == 0)
                {
                    DuelState s = MiniZeroBot.CaptureState(shadow.Arena);
                    int elapsed=tick-origin;
                    int phase=elapsed/Arena.DecisionPeriod%DuelState.MacroDecisions;
                    if(replan && elapsed>=10 && elapsed%10==0)
                    {
                        currentFirst=SimultaneousSearch.ArgMax(albatross.Session.Response.Policy(s.Features(0),continuationTau));
                        currentSecond=SimultaneousSearch.Sample(albatross.Session.Proxy.Policy(s.Features(1),continuationTau),continuationRandom);
                    }
                    shadow.Arena.Command(0,DuelState.Command(currentFirst,s.A,s.B,phase));
                    shadow.Arena.Command(1,DuelState.Command(currentSecond,s.B,s.A,phase));
                }
                shadow.Step();
                if(shadow.Arena.ElapsedTicks-origin==10)
                {lastRolloutPrefix=Bodies(shadow.Arena);lastRolloutPrefixGrips=Grips(shadow.Arena);}
              }
              values[h]=ReadLeafValue();
            }
            if(lastRolloutPrefix==null){lastRolloutPrefix=Bodies(shadow.Arena);lastRolloutPrefixGrips=Grips(shadow.Arena);}
            Measurement.oracle_evaluations++;return values;
        }
        private float ReadLeafValue()
        {
            if (shadow.Arena.Finished) return shadow.Arena.Winner == 0 ? 1 : shadow.Arena.Winner == 1 ? -1 : 0;
            var state = MiniZeroBot.CaptureState(shadow.Arena);
            if (albatross != null)
            {
                if (albatross.Stage == "proxy")
                    return .5f * (albatross.Session.Proxy.Predict(state.Features(0), activeTemperature, out _) -
                        albatross.Session.Proxy.Predict(state.Features(1), activeTemperature, out _));
                return albatross.Session.Response.Predict(state.Features(0), activeTemperature, out _);
            }
            return .5f * (network.Evaluate(state.Features(0), out _) - network.Evaluate(state.Features(1), out _));
        }
        private JointActionSearch.Result Search(string mode)
        {
            DuelState state = MiniZeroBot.CaptureState(live.Arena);
            network.Evaluate(state.Features(0), out var p0); network.Evaluate(state.Features(1), out var p1);
            var fallback = new JointActionSearch.Result { Policy = new[] { p0, p1 } };
            if (mode == "policy") return fallback;
            if (mode == "planar")
            {
                var result = new SimultaneousSearch(network, 2).Run(state, 16);
                return new JointActionSearch.Result { Policy = result.Policy, Evaluations = 16 };
            }
            if (mode != "physx") throw new ArgumentException("Unknown lookahead mode.");
            var before = Bodies(live.Arena); var watch = Stopwatch.StartNew();
            try
            {
                return JointActionSearch.Run(p0, p1, Candidates, new System.Random(unchecked(seed * 31 + live.Arena.ElapsedTicks)),
                    (a, b) => { if (watch.Elapsed.TotalMilliseconds > SelectionBudgetMs) throw new SelectionBudgetException(); return EvaluatePair(a, b); });
            }
            catch (ReplayMismatchException)
            {
                if (Measurement.first_gate_tick < 0) Measurement.first_gate_tick = live.Arena.ElapsedTicks;
                Measurement.gate_failures++; return fallback;
            }
            catch (SelectionBudgetException) { Measurement.budget_fallbacks++; return fallback; }
            finally
            {
                var after = Bodies(live.Arena);
                for (int i = 0; i < before.Length; i++)
                    if (before[i].Position != after[i].Position || before[i].Velocity != after[i].Velocity || before[i].Rotation != after[i].Rotation)
                        throw new InvalidOperationException("Lookahead modified the live world.");
            }
        }
        public int ElapsedTicks => live.Arena.ElapsedTicks;
        public bool CleanupPending => live.CleanupPending || shadow.CleanupPending;
        private IEnumerator<object> WaitForCleanup()
        {
            var watch = Stopwatch.StartNew();
            while (CleanupPending)
            {
                if (watch.Elapsed.TotalSeconds > 15) throw new TimeoutException("La descarga de escenas no terminó en 15 segundos.");
                yield return null;
            }
        }
        // One complete joint-action pair per MoveNext. Unity gets a frame to unload
        // the old scene before the next pair; scene count does not grow per rollout.
        private IEnumerator<object> SearchSteps(string mode, Action<JointActionSearch.Result> receive)
        {
            if (albatross != null)
            {
                activeTemperature = albatross.Temperature;
                Measurement.temperature_sum += activeTemperature;
                Measurement.final_temperature = activeTemperature;
            }
            if (mode == "albatross-policy")
            {
                if (ResponseRootSink != null && ShouldCollectResponseRoot())
                    using (var audit = CollectResponseRoot()) while (audit.MoveNext()) yield return null;
                var s = MiniZeroBot.CaptureState(live.Arena);
                albatross.Session.Response.Predict(s.Features(0), activeTemperature, out var own);
                // Diagnostic only: compare both policies on the same visited state.
                // Neither metric changes the actor or reveals tau to the MLE.
                var fixedPolicy = albatross.Session.Response.Policy(s.Features(0), 5);
                if (SimultaneousSearch.ArgMax(own) != SimultaneousSearch.ArgMax(fixedPolicy)) Measurement.conditioned_action_disagreements++;
                if (albatross.TrueTemperature >= 0) Measurement.temperature_absolute_error += Math.Abs(activeTemperature - albatross.TrueTemperature);
                receive(new JointActionSearch.Result { Policy = new[] { own, albatross.Session.Proxy.Policy(s.Features(1), activeTemperature) } });
                yield break;
            }
            if (mode != "physx" && mode != "albatross") { receive(Search(mode)); yield break; }
            DuelState state = MiniZeroBot.CaptureState(live.Arena);
            network.Evaluate(state.Features(0), out var p0); network.Evaluate(state.Features(1), out var p1);
            if (albatross != null)
            {
                if (albatross.Stage == "proxy") p0 = albatross.Session.Proxy.Policy(state.Features(0), activeTemperature);
                else p0 = albatross.Session.Response.Policy(state.Features(0), activeTemperature);
                p1 = albatross.Session.Proxy.Policy(state.Features(1), activeTemperature);
            }
            var fallback = new JointActionSearch.Result { Policy = new[] { p0, p1 } };
            var random = new System.Random(unchecked(seed * 31 + live.Arena.ElapsedTicks));
            int[] aa = JointActionSearch.Shortlist(p0, Candidates, random), bb = JointActionSearch.Shortlist(p1, Candidates, random);
            var matrix = new float[Candidates, Candidates]; var before = Bodies(live.Arena);
            bool rejected = false; double compute = 0;
            try
            {
                for (int a = 0; a < Candidates && !rejected; a++)
                    for (int b = 0; b < Candidates && !rejected; b++)
                    {
                        using (var cleanup = WaitForCleanup()) while (cleanup.MoveNext()) yield return null;
                        Measurement.max_loaded_scenes = Math.Max(Measurement.max_loaded_scenes, SceneManager.sceneCount);
                        var watch = Stopwatch.StartNew();
                        try
                        {
                            if (compute >= SelectionBudgetMs) throw new SelectionBudgetException();
                            matrix[a,b] = EvaluatePair(aa[a], bb[b]);
                        }
                        catch (ReplayMismatchException)
                        {
                            if (Measurement.first_gate_tick < 0) Measurement.first_gate_tick = live.Arena.ElapsedTicks;
                            Measurement.gate_failures++; rejected = true;
                        }
                        catch (SelectionBudgetException) { Measurement.budget_fallbacks++; rejected = true; }
                        finally { compute += watch.Elapsed.TotalMilliseconds; }
                        yield return null;
                    }
            }
            finally
            {
                Measurement.selection_compute_ms += compute;
                var after = Bodies(live.Arena);
                for (int i = 0; i < before.Length; i++)
                    if (before[i].Position != after[i].Position || before[i].Velocity != after[i].Velocity || before[i].Rotation != after[i].Rotation)
                        throw new InvalidOperationException("Cooperative search modified the live world.");
            }
            if (rejected) { receive(fallback); yield break; }
            var solved = albatross == null ? JointActionSearch.Solve(matrix) : albatross.Stage == "proxy"
                ? AlbatrossMath.LogitEquilibrium(matrix, activeTemperature)
                : AlbatrossMath.SmoothResponse(matrix, p1, bb);
            if (solved.SolverResidual > .01f) { Measurement.solver_failures++; receive(fallback); yield break; }
            if (albatross != null && albatross.Stage != "proxy")
                Measurement.min_opponent_coverage = Math.Min(Measurement.min_opponent_coverage, solved.OpponentCoverage);
            float[][] policy = { new float[16], new float[16] };
            for (int i = 0; i < Candidates; i++)
            { policy[0][aa[i]] = solved.Policy[0][i]; policy[1][bb[i]] = solved.Policy[1][i]; }
            if (albatross != null && albatross.Stage == "proxy" && activeTemperature == 0)
                for (int slot = 0; slot < 2; slot++) for (int i = 0; i < 16; i++) policy[slot][i] = 1f / 16;
            receive(new JointActionSearch.Result { Policy = policy, Evaluations = Candidates * Candidates, Value = solved.Value });
        }
        public static readonly float[] ResponseTemperatures = { 0, 1, 2, 5, 8, 10 };
        private int InteractionFlags(DuelState s,out float distance,out float edge)
        {
            distance=(float)Math.Sqrt((s.A.X-s.B.X)*(s.A.X-s.B.X)+(s.A.Z-s.B.Z)*(s.A.Z-s.B.Z));
            edge=Math.Min(s.HalfSize-Math.Max(Math.Abs(s.A.X),Math.Abs(s.A.Z)),s.HalfSize-Math.Max(Math.Abs(s.B.X),Math.Abs(s.B.Z)));
            int flags=0;
            if(distance<=2.2f)flags|=1;
            if(edge<=1.2f)flags|=2;
            if(live.Arena.Get(0).HoldsRival(1)||live.Arena.Get(1).HoldsRival(0))flags|=4;
            if(s.A.Ko>0||s.B.Ko>0||s.A.Stagger>.15f||s.B.Stagger>.15f)flags|=8;
            return flags;
        }
        private bool ShouldCollectResponseRoot()
        {
            int tick=live.Arena.ElapsedTicks;
            if((tick+ResponseRootHorizons[ResponseRootHorizons.Length-1])*.02f>=live.Arena.TimeoutSeconds)return false;
            if(ResponseFocusedReference!=null)return ResponseFocusedReference(seed,Measurement.seat,tick)!=null;
            if(!ResponseInteractionCollection)return tick%80==0;
            if(responseRootStates>=ResponseMaximumRootStates || tick<100 || tick-lastResponseRootTick<100)return false;
            return InteractionFlags(MiniZeroBot.CaptureState(live.Arena),out _,out _)!=0;
        }
        private IEnumerator<object> CollectResponseRoot()
        {
            if(ResponseFocusedReference!=null)
            {using(var focused=CollectFocusedRoot())while(focused.MoveNext())yield return null;yield break;}
            if(ResponseReplanComparison)
            {using(var comparison=CompareContinuations())while(comparison.MoveNext())yield return null;yield break;}
            if(albatross==null || albatross.Stage!="evaluation" || activeTemperature!=5)
                throw new InvalidOperationException("Response roots require a frozen fixed-temperature collector.");
            var state=MiniZeroBot.CaptureState(live.Arena);
            int flags=InteractionFlags(state,out float distance,out float edge);
            var roots=new ResponseRoot[ResponseRootHorizons.Length];
            for(int h=0;h<roots.Length;h++)roots[h]=new ResponseRoot {seed=seed,seat=Measurement.seat,tick=live.Arena.ElapsedTicks,
                horizon_ticks=ResponseRootHorizons[h],interaction_flags=flags,distance=distance,edge_clearance=edge,
                features=state.Features(0),opponent_features=state.Features(1),payoffs=new float[256],
                proxy_policies=new float[96],target_policies=new float[96],target_values=new float[6]};
            var before=Bodies(live.Arena);double compute=0;bool rejected=false;
            try
            {
                for(int a=0;a<16&&!rejected;a++)for(int b=0;b<16&&!rejected;b++)
                {
                    using(var cleanup=WaitForCleanup())while(cleanup.MoveNext())yield return null;
                    Measurement.max_loaded_scenes=Math.Max(Measurement.max_loaded_scenes,SceneManager.sceneCount);
                    var watch=Stopwatch.StartNew();
                    try
                    {
                        if(compute>=(ResponseInteractionCollection?30000:16000))throw new SelectionBudgetException();
                        var values=EvaluatePairHorizons(a,b,ResponseRootHorizons);
                        for(int h=0;h<roots.Length;h++)roots[h].payoffs[a*16+b]=values[h];
                    }
                    catch(ReplayMismatchException)
                    {if(Measurement.first_gate_tick<0)Measurement.first_gate_tick=live.Arena.ElapsedTicks;Measurement.gate_failures++;rejected=true;}
                    catch(SelectionBudgetException){Measurement.budget_fallbacks++;rejected=true;}
                    finally{compute+=watch.Elapsed.TotalMilliseconds;}
                    yield return null;
                }
            }
            finally
            {
                Measurement.selection_compute_ms+=compute;var after=Bodies(live.Arena);
                for(int i=0;i<before.Length;i++)
                    if(before[i].Position!=after[i].Position||before[i].Velocity!=after[i].Velocity||before[i].Rotation!=after[i].Rotation)
                        throw new InvalidOperationException("Root collection changed live physics.");
            }
            if(rejected)yield break;
            var columns=new int[16];for(int i=0;i<16;i++)columns[i]=i;
            foreach(var root in roots)
            {
                var matrix=new float[16,16];for(int a=0;a<16;a++)for(int b=0;b<16;b++)matrix[a,b]=root.payoffs[a*16+b];
                for(int t=0;t<6;t++)
                {
                    var q=albatross.Session.Proxy.Policy(root.opponent_features,ResponseTemperatures[t]);
                    var solved=AlbatrossMath.SmoothResponse(matrix,q,columns);
                    Array.Copy(q,0,root.proxy_policies,t*16,16);Array.Copy(solved.Policy[0],0,root.target_policies,t*16,16);root.target_values[t]=solved.Value;
                }
                ResponseRootSink(root);
            }
            responseRootStates++;lastResponseRootTick=live.Arena.ElapsedTicks;
        }
        private void CheckContinuationPrefix(Fighter.BodyState[] expected,bool[] grips)
        {
            float position=0,velocity=0,angle=0,angular=0;
            for(int i=0;i<expected.Length;i++)
            {
                position=Math.Max(position,Vector3.Distance(expected[i].Position,lastRolloutPrefix[i].Position));
                velocity=Math.Max(velocity,Vector3.Distance(expected[i].Velocity,lastRolloutPrefix[i].Velocity));
                angle=Math.Max(angle,Quaternion.Angle(expected[i].Rotation,lastRolloutPrefix[i].Rotation));
                angular=Math.Max(angular,Vector3.Distance(expected[i].AngularVelocity,lastRolloutPrefix[i].AngularVelocity));
            }
            bool same=true;for(int i=0;i<grips.Length;i++)same&=grips[i]==lastRolloutPrefixGrips[i];
            Measurement.continuation_prefix_checks++;
            Measurement.continuation_prefix_max_position_error=Math.Max(Measurement.continuation_prefix_max_position_error,position);
            if(!same || float.IsNaN(position) || float.IsNaN(velocity) || float.IsNaN(angle) || float.IsNaN(angular) || position>.02f || velocity>.10f || angle>2 || angular>.50f)
                throw new ReplayMismatchException();
        }
        private IEnumerator<object> CompareContinuations()
        {
            if(albatross==null || albatross.Stage!="evaluation" || activeTemperature!=5)
                throw new InvalidOperationException("Continuation comparison needs frozen diagnostic policies.");
            var state=MiniZeroBot.CaptureState(live.Arena);int flags=InteractionFlags(state,out float distance,out float edge);
            int samples=ResponseContinuationSamples;
            if(samples<1 || samples>8)throw new ArgumentException("Use 1..8 continuation samples.");
            var roots=new ResponseRoot[2];
            for(int mode=0;mode<2;mode++)roots[mode]=new ResponseRoot {seed=seed,seat=Measurement.seat,tick=live.Arena.ElapsedTicks,
                horizon_ticks=60,collection_profile=ResponseCollectionProfile,interaction_flags=flags,distance=distance,edge_clearance=edge,
                continuation_mode=mode==0?"hold":"replan",continuation_samples=mode==0?1:samples,
                payoff_samples=mode==0?Array.Empty<float>():new float[samples*512],target_temperatures=new float[]{0,10},
                features=state.Features(0),opponent_features=state.Features(1),payoffs=new float[mode==0?256:512],
                proxy_policies=new float[32],target_policies=new float[32],target_values=new float[2]};
            var before=Bodies(live.Arena);double compute=0;bool rejected=false;
            try
            {
                for(int a=0;a<16&&!rejected;a++)for(int b=0;b<16&&!rejected;b++)
                {
                    Fighter.BodyState[] prefix=null;bool[] grips=null;
                    for(int branch=0;branch<1+2*samples&&!rejected;branch++)
                    {
                        using(var cleanup=WaitForCleanup())while(cleanup.MoveNext())yield return null;
                        Measurement.max_loaded_scenes=Math.Max(Measurement.max_loaded_scenes,SceneManager.sceneCount);
                        var watch=Stopwatch.StartNew();
                        try
                        {
                            if(compute>=90000*samples)throw new SelectionBudgetException();
                            int replica=branch==0?0:(branch-1)/2,t=branch==0?0:(branch-1)%2;
                            float payoff=EvaluatePairHorizons(a,b,new[]{60},branch>0,t==0?0:10,replica)[0];
                            if(branch==0){prefix=lastRolloutPrefix;grips=lastRolloutPrefixGrips;roots[0].payoffs[a*16+b]=payoff;}
                            else
                            {
                                CheckContinuationPrefix(prefix,grips);
                                int index=t*256+a*16+b;
                                roots[1].payoff_samples[replica*512+index]=payoff;
                                roots[1].payoffs[index]+=payoff/samples;
                            }
                        }
                        catch(ReplayMismatchException)
                        {if(Measurement.first_gate_tick<0)Measurement.first_gate_tick=live.Arena.ElapsedTicks;Measurement.gate_failures++;rejected=true;}
                        catch(SelectionBudgetException){Measurement.budget_fallbacks++;rejected=true;}
                        finally{compute+=watch.Elapsed.TotalMilliseconds;}
                        yield return null;
                    }
                }
            }
            finally
            {
                Measurement.selection_compute_ms+=compute;var after=Bodies(live.Arena);
                for(int i=0;i<before.Length;i++)
                    if(before[i].Position!=after[i].Position||before[i].Velocity!=after[i].Velocity||before[i].Rotation!=after[i].Rotation)
                        throw new InvalidOperationException("Continuation comparison changed the live world.");
            }
            if(rejected)yield break;
            var columns=new int[16];for(int i=0;i<16;i++)columns[i]=i;
            foreach(var root in roots)
            {
                for(int t=0;t<2;t++)
                {
                    var matrix=new float[16,16];int offset=root.continuation_mode=="hold"?0:t*256;
                    for(int a=0;a<16;a++)for(int b=0;b<16;b++)matrix[a,b]=root.payoffs[offset+a*16+b];
                    var q=albatross.Session.Proxy.Policy(root.opponent_features,root.target_temperatures[t]);
                    var solved=AlbatrossMath.SmoothResponse(matrix,q,columns);
                    Array.Copy(q,0,root.proxy_policies,t*16,16);Array.Copy(solved.Policy[0],0,root.target_policies,t*16,16);root.target_values[t]=solved.Value;
                }
                ResponseRootSink(root);
            }
            responseRootStates++;lastResponseRootTick=live.Arena.ElapsedTicks;
        }
        private IEnumerator<object> CollectFocusedRoot()
        {
            if(albatross==null || albatross.Stage!="evaluation" || activeTemperature!=5)throw new InvalidOperationException("Focused data requires frozen fixed-temperature collection.");
            var reference=ResponseFocusedReference(seed,Measurement.seat,live.Arena.ElapsedTicks);
            if(reference==null || reference.focus_actions==null || reference.focus_actions.Length<1 || reference.focus_actions.Length>6)
                throw new InvalidOperationException("Invalid focused planning reference.");
            var unique=new HashSet<int>();foreach(int action in reference.focus_actions)
                if(action<0 || action>=16 || !unique.Add(action))throw new InvalidOperationException("Focused actions must be unique and valid.");
            var state=MiniZeroBot.CaptureState(live.Arena);var f=state.Features(0);var opponent=state.Features(1);
            float error=0;for(int i=0;i<24;i++){error=Math.Max(error,Math.Abs(f[i]-reference.features[i]));error=Math.Max(error,Math.Abs(opponent[i]-reference.opponent_features[i]));}
            if(error>.0001f){Measurement.gate_failures++;Measurement.first_gate_tick=live.Arena.ElapsedTicks;yield break;}
            int flags=InteractionFlags(state,out float distance,out float edge);
            var root=new ResponseRoot{seed=seed,seat=Measurement.seat,tick=live.Arena.ElapsedTicks,horizon_ticks=60,
                continuation_mode="focused",target_temperatures=new float[]{0,10},features=f,opponent_features=opponent,
                continuation_samples=4,baseline_sample_count=4,focus_actions=(int[])reference.focus_actions.Clone(),
                base_payoffs=(float[])reference.payoffs.Clone(),payoffs=(float[])reference.payoffs.Clone(),payoff_samples=new float[2048],
                proxy_policies=new float[32],target_policies=new float[32],target_values=new float[2],
                interaction_flags=flags,distance=distance,edge_clearance=edge,cached_feature_error=error};
            var before=Bodies(live.Arena);double compute=0;bool rejected=false;
            try
            {
                foreach(int a in root.focus_actions)
                {
                    if(rejected)break;
                    for(int b=0;b<16&&!rejected;b++)
                    {
                        Fighter.BodyState[] prefix=null;bool[] grips=null;
                        for(int branch=0;branch<8&&!rejected;branch++)
                        {
                            using(var cleanup=WaitForCleanup())while(cleanup.MoveNext())yield return null;
                            Measurement.max_loaded_scenes=Math.Max(Measurement.max_loaded_scenes,SceneManager.sceneCount);
                            var watch=Stopwatch.StartNew();
                            try
                            {
                                if(compute>=180000)throw new SelectionBudgetException();
                                int replica=branch/2,t=branch%2,index=t*256+a*16+b;
                                float payoff=EvaluatePairHorizons(a,b,new[]{60},true,t==0?0:10,replica+4)[0];
                                if(branch==0){prefix=lastRolloutPrefix;grips=lastRolloutPrefixGrips;}
                                else CheckContinuationPrefix(prefix,grips);
                                root.payoff_samples[replica*512+index]=payoff;
                            }
                            catch(ReplayMismatchException)
                            {if(Measurement.first_gate_tick<0)Measurement.first_gate_tick=live.Arena.ElapsedTicks;Measurement.gate_failures++;rejected=true;}
                            catch(SelectionBudgetException){Measurement.budget_fallbacks++;rejected=true;}
                            finally{compute+=watch.Elapsed.TotalMilliseconds;}
                            yield return null;
                        }
                    }
                }
            }
            finally
            {
                Measurement.selection_compute_ms+=compute;var after=Bodies(live.Arena);
                for(int i=0;i<before.Length;i++)
                    if(before[i].Position!=after[i].Position||before[i].Velocity!=after[i].Velocity||before[i].Rotation!=after[i].Rotation)
                        throw new InvalidOperationException("Focused planning changed live physics.");
            }
            if(rejected)yield break;
            var columns=new int[16];for(int b=0;b<16;b++)columns[b]=b;
            for(int t=0;t<2;t++)
            {
                foreach(int a in root.focus_actions)for(int b=0;b<16;b++)
                {
                    int index=t*256+a*16+b;float sum=4*root.base_payoffs[index];
                    for(int r=0;r<4;r++)sum+=root.payoff_samples[r*512+index];root.payoffs[index]=sum/8;
                }
                var matrix=new float[16,16];for(int a=0;a<16;a++)for(int b=0;b<16;b++)matrix[a,b]=root.payoffs[t*256+a*16+b];
                var q=albatross.Session.Proxy.Policy(opponent,t==0?0:10);var solved=AlbatrossMath.SmoothResponse(matrix,q,columns);
                Array.Copy(q,0,root.proxy_policies,t*16,16);Array.Copy(solved.Policy[0],0,root.target_policies,t*16,16);root.target_values[t]=solved.Value;
            }
            ResponseRootSink(root);responseRootStates++;lastResponseRootTick=live.Arena.ElapsedTicks;
        }
        public IEnumerator<object> RunSteps(string mode, bool selfplay = false, Action<string> examples = null, bool updateWeights = true)
        {
            var samples = new List<Example>(); var random = new System.Random(unchecked(seed * 19)); int a = 0, b = 0;
            var opponentRandom = new System.Random(unchecked(seed * 29));
            var albatrossSamples = new List<AlbatrossExample>();
            float[] revealedState = null; float revealedProbability = 1; int revealedAction = -1;
            using (var cleanup = WaitForCleanup()) while (cleanup.MoveNext()) yield return null;
            while (!live.Arena.Finished)
            {
                int tick = live.Arena.ElapsedTicks;
                if (tick % 10 == 0)
                {
                    JointActionSearch.Result target = null; var watch = Stopwatch.StartNew();
                    using (var search = SearchSteps(mode, value => target = value)) while (search.MoveNext()) yield return null;
                    watch.Stop(); Measurement.decisions++;
                    Measurement.selection_ms += watch.Elapsed.TotalMilliseconds;
                    Measurement.max_selection_ms = Math.Max(Measurement.max_selection_ms, watch.Elapsed.TotalMilliseconds);
                    bool mixed = (mode == "physx" || mode == "albatross") && target.Evaluations == Candidates * Candidates;
                    a = selfplay || mixed ? SimultaneousSearch.Sample(target.Policy[0], random) : SimultaneousSearch.ArgMax(target.Policy[0]);
                    if(ResponseCollectionProfile!=0)
                    {
                        if(ResponseCollectionProfile==1)a=tick/10%3==0?10:tick/10%3==1?11:9;
                        else if(ResponseCollectionProfile==2)a=live.Arena.Get(0).HoldsRival(1)?13:12;
                        else if(ResponseCollectionProfile==3)a=DuelState.RecoveryCollectionAction(MiniZeroBot.CaptureState(live.Arena),tick);
                        else if(ResponseCollectionProfile==4)
                        {network.Evaluate(MiniZeroBot.CaptureState(live.Arena).Features(0),out var collectedPolicy);a=SimultaneousSearch.ArgMax(collectedPolicy);}
                        else throw new ArgumentException("Unknown response collection profile.");
                    }
                    if (albatross != null && albatross.Stage != "evaluation")
                    {
                        var s = MiniZeroBot.CaptureState(live.Arena);
                        for (int slot = 0; slot < (albatross.Stage == "proxy" ? 2 : 1); slot++)
                            albatrossSamples.Add(new AlbatrossExample { features = s.Features(slot), policy = target.Policy[slot],
                                temperature = activeTemperature, result = slot == 0 ? target.Value : -target.Value, slot = slot });
                    }
                    if (selfplay)
                    {
                        b = SimultaneousSearch.Sample(target.Policy[1], albatross == null ? random : opponentRandom);
                        var s = MiniZeroBot.CaptureState(live.Arena);
                        for (int slot = 0; slot < 2; slot++) samples.Add(new Example { Features = s.Features(slot), Policy = target.Policy[slot], Slot = slot });
                    }
                }
                if (tick % 10 == 0 && albatross != null)
                {
                    var s = MiniZeroBot.CaptureState(live.Arena);
                    // Actor has committed its action already. The opponent's action is
                    // revealed to the estimator only after the macro has finished below.
                    revealedState = s.Features(1);
                    if (albatross.Stage != "proxy")
                    {
                        if (albatross.TrueTemperature >= 0)
                            b = SimultaneousSearch.Sample(albatross.Session.Proxy.Policy(revealedState, albatross.TrueTemperature), opponentRandom);
                        else { network.Evaluate(revealedState, out var rival); b = SimultaneousSearch.ArgMax(rival); }
                    }
                    revealedAction = b;
                    revealedProbability = albatross.Session.Proxy.Policy(revealedState, activeTemperature)[b];
                }
                if (!selfplay && albatross == null) live.Arena.Prepare(0);
                if (tick % Arena.DecisionPeriod == 0)
                {
                    var s = MiniZeroBot.CaptureState(live.Arena); int phase = tick / Arena.DecisionPeriod % DuelState.MacroDecisions;
                    live.Arena.Command(0, DuelState.Command(a, s.A, s.B, phase));
                    if (selfplay || albatross != null) live.Arena.Command(1, DuelState.Command(b, s.B, s.A, phase));
                }
                if (live.Arena.Get(0).HoldsRival(1)) lastGrip = tick * .02f;
                live.Step();
                if (albatross != null && live.Arena.ElapsedTicks % 10 == 0 && revealedState != null)
                {
                    albatross.Estimator.ObserveCompleted(revealedState, revealedAction);
                    Measurement.observed_actions++; Measurement.opponent_nll -= Math.Log(Math.Max(1e-8f, revealedProbability));
                    revealedState = null;
                }
                // At most one real physics step between yields; stopping from the menu
                // cannot be held behind an entire multi-second self-play episode.
                yield return null;
            }
            Measurement.winner = live.Arena.Winner; Measurement.seconds = live.Arena.ElapsedTicks * .02f;
            if (albatross != null && albatross.Stage != "evaluation" && Measurement.gate_failures == 0 &&
                Measurement.budget_fallbacks == 0 && Measurement.solver_failures == 0)
            {
                albatross.Session.Learn(albatross.Stage == "proxy", albatrossSamples);
                Measurement.albatross_examples = albatrossSamples.Count;
                foreach (var example in albatrossSamples) examples?.Invoke(JsonUtility.ToJson(example));
            }
            if (albatross == null && selfplay && updateWeights && Measurement.gate_failures == 0 && Measurement.budget_fallbacks == 0)
            {
                float result = Measurement.winner == 0 ? 1 : Measurement.winner == 1 ? -1 : 0;
                foreach (var sample in samples)
                {
                    float z = sample.Slot == 0 ? result : -result;
                    network.Fit(sample.Features, sample.Policy, z, .003f);
                    examples?.Invoke(JsonUtility.ToJson(new TrainingRow { features = sample.Features, policy = sample.Policy, result = z }));
                }
                network.TrainingGames++;
            }
        }
        [Serializable] private sealed class TrainingRow { public float[] features, policy; public float result; }
        public void Dispose() { live.Dispose(); shadow.Dispose(); }
    }
}
