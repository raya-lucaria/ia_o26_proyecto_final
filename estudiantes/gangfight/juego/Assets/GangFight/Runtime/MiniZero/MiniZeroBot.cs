using System;
using System.Diagnostics;
using System.Security.Cryptography;
using System.Text;
using UnityEngine;

namespace GangFight.MiniZero
{
    internal sealed class MiniZeroBot
    {
        internal const string Resource = "Policies/MiniZero/Seed41";
        internal const string ResourceV2 = "Policies/MiniZero/V2Seed42";
        internal const string ResourceEdge = "Policies/AlphaTemp/Response";
        internal const string ResourceTempProxy = "Policies/AlphaTemp/Proxy";
        internal static bool AvailableEdge => Resources.Load<TextAsset>(ResourceEdge) != null && Resources.Load<TextAsset>(ResourceTempProxy) != null;
        internal const string ResourceV3 = "Policies/MiniZero/V3Selected";
        internal static bool AvailableV3 => Resources.Load<TextAsset>(ResourceV3) != null;
        internal static bool AvailableV2 => Resources.Load<TextAsset>(ResourceV2) != null;
        private readonly PolicyValueNetwork network;
        private readonly bool finishingControls;
        private readonly PolicyValueNetwork proxy;
        private readonly AlphaTempRuntime[] adaptive=new AlphaTempRuntime[2];
        private readonly string modelHash;
        private System.Random random;
        private readonly int[] action = new int[2], start = { -1000, -1000 };
        internal static bool Available => Resources.Load<TextAsset>(Resource) != null;
        internal MiniZeroBot(string resource = Resource)
        {
            finishingControls = resource == ResourceEdge;
            var asset = Resources.Load<TextAsset>(resource);
            if (!asset) throw new InvalidOperationException("Falta el modelo MiniZero en Resources/" + resource);
            network = PolicyValueNetwork.Load(asset.text);
            if(finishingControls){var source=Resources.Load<TextAsset>(ResourceTempProxy);if(!source)throw new InvalidOperationException("Falta el proxy de AlphaTemp");proxy=PolicyValueNetwork.Load(source.text);if(network.FeatureCount!=348||proxy.FeatureCount!=347)throw new InvalidOperationException("Arquitectura AlphaTemp incompatible");}
            using var sha = SHA256.Create();
            modelHash = BitConverter.ToString(sha.ComputeHash(Encoding.UTF8.GetBytes(asset.text))).Replace("-", "").ToLowerInvariant();
            if (network.TrainingGames == 0) throw new InvalidOperationException("MiniZero requiere pesos entrenados, no una red aleatoria.");
        }
        internal void Reset(int seed) { start[0] = start[1] = -1000; adaptive[0]=adaptive[1]=null; random = new System.Random(seed); }
        internal FighterCommand Read(Arena arena, int slot, int simulations)
        {
            if (arena.Count != 2) throw new InvalidOperationException("MiniZero v1 solo admite duelos 1v1.");
            if (finishingControls && simulations != 0) throw new InvalidOperationException("AlphaTemp usa su política sin búsqueda planar.");
            var state = CaptureState(arena);
            if (arena.Tick - start[slot] >= 10)
            {
                var watch = Stopwatch.StartNew();
                var search = finishingControls || simulations < 0 ? null : new SimultaneousSearch(network).Run(state, simulations);
                float[] temperaturePolicy=null;
                if(finishingControls){adaptive[slot]??=new AlphaTempRuntime(proxy);float tau=adaptive[slot].Begin(arena,slot);network.Evaluate(AlphaAdaptive.Condition(AlphaObservations.Capture(arena,slot,347),tau),out temperaturePolicy);}
                action[slot] = simulations < 0 ? random.Next(DuelState.ActionCount) : SimultaneousSearch.ArgMax(temperaturePolicy??search.Policy[slot]);
                watch.Stop(); start[slot] = arena.Tick;
                arena.RecordMiniZero(slot, action[slot], simulations, search?.ExpandedNodes ?? 0, watch.Elapsed.TotalMilliseconds, modelHash);
            }
            int phase = (arena.Tick - start[slot]) / Arena.DecisionPeriod;
            return finishingControls ? FinishingControl.Command(action[slot], state.Unit(slot), state.Unit(1 - slot), phase)
                : DuelState.Command(action[slot], state.Unit(slot), state.Unit(1 - slot), phase);
        }
        internal void ObserveApplied(Arena arena){for(int slot=0;slot<2;slot++)adaptive[slot]?.ObserveApplied(arena,slot);}
        internal static DuelState CaptureState(Arena arena) => new DuelState {
            A = Capture(arena, 0), B = Capture(arena, 1), HalfSize = arena.HalfSize,
            Step = arena.ElapsedTicks / 10, Limit = (int)Math.Ceiling(arena.TimeoutSeconds / DuelState.Seconds)
        };
        private static DuelUnit Capture(Arena arena, int slot)
        {
            Fighter f = arena.Get(slot); Vector3 p = f.Position - arena.Center, v = f.Velocity;
            return new DuelUnit { X = p.x, Z = p.z, VX = v.x, VZ = v.z, Stagger = f.Stagger,
                Ko = f.KoTime, Grip = f.LeftGrip || f.RightGrip, Air = f.Grounded ? 0 : .4f };
        }
    }
}
