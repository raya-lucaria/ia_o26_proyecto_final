using System;

namespace GangFight.MiniZero
{
    // Finite-horizon simultaneous root search, not full MCTS or Gumbel AlphaZero.
    // Every shortlisted pair is evaluated; regret matching returns mixed strategies.
    public static class JointActionSearch
    {
        public sealed class Result
        {
            public float[][] Policy;
            public int Evaluations;
            public float Value, SolverResidual, OpponentCoverage;
        }
        public static Result Run(float[] priorA, float[] priorB, int candidates, Random random,
            Func<int, int, float> evaluate, int iterations = 512)
        {
            if (evaluate == null) throw new ArgumentNullException(nameof(evaluate));
            int[] actionsA = Shortlist(priorA, candidates, random), actionsB = Shortlist(priorB, candidates, random);
            var payoff = new float[candidates, candidates];
            for (int a = 0; a < candidates; a++)
                for (int b = 0; b < candidates; b++)
                {
                    float value = evaluate(actionsA[a], actionsB[b]);
                    if (float.IsNaN(value) || float.IsInfinity(value) || Math.Abs(value) > 1.00001f)
                        throw new ArgumentException("Payoff must be finite and in [-1,1].");
                    payoff[a, b] = value;
                }
            Result result = Solve(payoff, iterations);
            float[][] policy = { new float[priorA.Length], new float[priorB.Length] };
            for (int i = 0; i < candidates; i++)
            { policy[0][actionsA[i]] = result.Policy[0][i]; policy[1][actionsB[i]] = result.Policy[1][i]; }
            result.Policy = policy; result.Evaluations = candidates * candidates;
            return result;
        }
        // The greedy prior action is retained. Other candidates use weighted sampling
        // without replacement. This is a heuristic shortlist, not a Gumbel guarantee.
        public static int[] Shortlist(float[] prior, int count, Random random)
        {
            if (prior == null || count < 1 || count > prior.Length || random == null)
                throw new ArgumentException("Invalid shortlist.");
            float sum = 0;
            foreach (float p in prior)
            { if (p < 0 || float.IsNaN(p) || float.IsInfinity(p)) throw new ArgumentException("Invalid prior."); sum += p; }
            if (sum <= 0) throw new ArgumentException("Empty prior.");
            var chosen = new bool[prior.Length]; var result = new int[count];
            result[0] = SimultaneousSearch.ArgMax(prior); chosen[result[0]] = true;
            for (int i = 1; i < count; i++)
            {
                double total = 0;
                for (int a = 0; a < prior.Length; a++) if (!chosen[a]) total += prior[a] + .01;
                double draw = random.NextDouble() * total; int action = -1;
                for (int a = 0; a < prior.Length; a++)
                    if (!chosen[a]) { action = a; draw -= prior[a] + .01; if (draw <= 0) break; }
                result[i] = action; chosen[action] = true;
            }
            return result;
        }
        public static Result Solve(float[,] payoff, int iterations = 512)
        {
            int rows = payoff.GetLength(0), cols = payoff.GetLength(1);
            if (rows == 0 || cols == 0 || iterations < 1) throw new ArgumentException("Invalid matrix game.");
            foreach (float entry in payoff)
                if (float.IsNaN(entry) || float.IsInfinity(entry) || Math.Abs(entry) > 1.00001f)
                    throw new ArgumentException("Invalid matrix payoff.");
            float[] ra = new float[rows], rb = new float[cols], totalA = new float[rows], totalB = new float[cols];
            for (int i = 0; i < iterations; i++)
            {
                float[] a = Strategy(ra), b = Strategy(rb);
                float[] qa = new float[rows], qb = new float[cols]; float v = 0;
                for (int x = 0; x < rows; x++) for (int y = 0; y < cols; y++)
                { qa[x] += payoff[x, y] * b[y]; qb[y] -= payoff[x, y] * a[x]; v += a[x] * b[y] * payoff[x, y]; }
                for (int x = 0; x < rows; x++) { ra[x] += qa[x] - v; totalA[x] += a[x] / iterations; }
                for (int y = 0; y < cols; y++) { rb[y] += qb[y] + v; totalB[y] += b[y] / iterations; }
            }
            float value = 0;
            for (int a = 0; a < rows; a++) for (int b = 0; b < cols; b++) value += totalA[a] * totalB[b] * payoff[a, b];
            return new Result { Policy = new[] { totalA, totalB }, Value = value };
        }
        private static float[] Strategy(float[] regret)
        {
            var p = new float[regret.Length]; float sum = 0;
            for (int a = 0; a < p.Length; a++) sum += p[a] = Math.Max(0, regret[a]);
            for (int a = 0; a < p.Length; a++) p[a] = sum > 0 ? p[a] / sum : 1f / p.Length;
            return p;
        }
    }
}
