using System;
using System.Collections.Generic;

namespace GangFight.MiniZero
{
    // Decoupled PUCT: both players select without observing the other's current action.
    // A joint-action child advances time once. This is an adaptation, not turn-based AlphaZero.
    public sealed class SimultaneousSearch
    {
        private sealed class Node
        {
            internal DuelState State;
            internal float[][] Prior;
            internal readonly int[][] N = { new int[16], new int[16] };
            internal readonly float[][] W = { new float[16], new float[16] };
            internal readonly Dictionary<int, Node> Children = new();
            internal int Visits;
        }
        public sealed class Result
        {
            public float[][] Policy;
            public int ExpandedNodes;
        }
        private readonly PolicyValueNetwork network;
        private readonly int depth;
        public SimultaneousSearch(PolicyValueNetwork network, int depth = 8)
        {
            this.network = network ?? throw new ArgumentNullException(nameof(network));
            if (depth < 1) throw new ArgumentOutOfRangeException(nameof(depth));
            this.depth = depth;
        }
        public Result Run(DuelState state, int simulations, Random exploration = null)
        {
            if (state.Terminal || simulations < 0) throw new ArgumentException("Search needs a live state and nonnegative budget.");
            var root = new Node { State = state };
            Expand(root);
            if (exploration != null)
                for (int slot = 0; slot < 2; slot++)
                {
                    // Dirichlet(.3), applied only during self-play at the root.
                    float[] noise = new float[16]; float sum = 0;
                    for (int a = 0; a < 16; a++) sum += noise[a] = (float)Gamma(exploration, .3);
                    for (int a = 0; a < 16; a++) root.Prior[slot][a] = .75f * root.Prior[slot][a] + .25f * noise[a] / sum;
                }
            int expanded = 1;
            for (int i = 0; i < simulations; i++) Visit(root, 0, ref expanded);
            var policy = new float[2][];
            for (int slot = 0; slot < 2; slot++)
            {
                policy[slot] = new float[16];
                for (int a = 0; a < 16; a++) policy[slot][a] = simulations == 0
                    ? root.Prior[slot][a] : (float)root.N[slot][a] / simulations;
            }
            return new Result { Policy = policy, ExpandedNodes = expanded };
        }
        private float Visit(Node node, int level, ref int expanded)
        {
            if (node.State.Terminal) return node.State.Result;
            if (node.Prior == null) { expanded++; return Expand(node); }
            if (level >= depth) return Value(node.State);
            int a = Select(node, 0), b = Select(node, 1), key = a * 16 + b;
            if (!node.Children.TryGetValue(key, out Node child))
                node.Children[key] = child = new Node { State = node.State.Next(a, b) };
            float value = Visit(child, level + 1, ref expanded);
            node.N[0][a]++; node.N[1][b]++;
            node.W[0][a] += value; node.W[1][b] -= value; node.Visits++;
            return value;
        }
        private static int Select(Node node, int slot)
        {
            double best = double.NegativeInfinity; int chosen = 0;
            for (int a = 0; a < 16; a++)
            {
                int n = node.N[slot][a];
                double q = n > 0 ? node.W[slot][a] / n : 0;
                double score = q + 1.5 * node.Prior[slot][a] * Math.Sqrt(node.Visits + 1) / (1 + n);
                if (score > best) { best = score; chosen = a; }
            }
            return chosen;
        }
        private float Expand(Node node)
        {
            float v0 = network.Evaluate(node.State.Features(0), out float[] p0);
            float v1 = network.Evaluate(node.State.Features(1), out float[] p1);
            node.Prior = new[] { p0, p1 };
            return (v0 - v1) * .5f;
        }
        private float Value(DuelState state) => (network.Evaluate(state.Features(0), out _) -
            network.Evaluate(state.Features(1), out _)) * .5f;
        public static int ArgMax(float[] policy)
        {
            int best = 0; for (int i = 1; i < policy.Length; i++) if (policy[i] > policy[best]) best = i;
            return best;
        }
        public static int Sample(float[] policy, Random random)
        {
            double value = random.NextDouble();
            for (int i = 0; i < policy.Length; i++) { value -= policy[i]; if (value <= 0) return i; }
            return policy.Length - 1;
        }
        private static double Gamma(Random random, double shape)
        {
            if (shape < 1) return Gamma(random, shape + 1) * Math.Pow(Math.Max(1e-15, random.NextDouble()), 1 / shape);
            double d = shape - 1.0 / 3, c = 1 / Math.Sqrt(9 * d);
            while (true)
            {
                double x = Math.Sqrt(-2 * Math.Log(Math.Max(1e-15, random.NextDouble()))) * Math.Cos(2 * Math.PI * random.NextDouble());
                double v = 1 + c * x;
                if (v <= 0) continue;
                v = v * v * v;
                double u = Math.Max(1e-15, random.NextDouble());
                if (Math.Log(u) < .5 * x * x + d * (1 - v + Math.Log(v))) return d * v;
            }
        }
    }
}
