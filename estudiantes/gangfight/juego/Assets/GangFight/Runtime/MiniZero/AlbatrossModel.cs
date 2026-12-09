using System;
using System.Collections.Generic;
using System.IO;

namespace GangFight.MiniZero
{
    // Small two-stage adaptation of Albatross. Proxy: logit equilibria;
    // response: smooth best responses to frozen proxy; online temperature MLE.
    public static class AlbatrossMath
    {
        public static float[] Softmax(float[] values, float inverseTemperature)
        {
            if (inverseTemperature < 0 || inverseTemperature > 10 || float.IsNaN(inverseTemperature) || values.Length == 0)
                throw new ArgumentException("Invalid logit temperature.");
            float max = float.NegativeInfinity;
            foreach (float value in values)
            { if (float.IsNaN(value) || float.IsInfinity(value)) throw new ArgumentException("Invalid utility."); max = Math.Max(max, value); }
            var p = new float[values.Length]; double total = 0;
            for (int i = 0; i < p.Length; i++) total += p[i] = (float)Math.Exp(inverseTemperature * (values[i] - max));
            for (int i = 0; i < p.Length; i++) p[i] /= (float)total;
            return p;
        }
        public static JointActionSearch.Result LogitEquilibrium(float[,] matrix, float temperature)
        {
            int rows = matrix.GetLength(0), cols = matrix.GetLength(1);
            if (rows == 0 || cols == 0) throw new ArgumentException("Empty matrix.");
            float[] p = new float[rows], q = new float[cols];
            for (int i = 0; i < rows; i++) p[i] = 1f / rows;
            for (int i = 0; i < cols; i++) q[i] = 1f / cols;
            for (int iteration = 0; iteration < 2048; iteration++)
            {
                Utilities(matrix, p, q, out var up, out var uq);
                var bp = Softmax(up, temperature); var bq = Softmax(uq, temperature);
                for (int i = 0; i < rows; i++) p[i] += .01f * (bp[i] - p[i]);
                for (int i = 0; i < cols; i++) q[i] += .01f * (bq[i] - q[i]);
            }
            Utilities(matrix, p, q, out var finalP, out var finalQ);
            var targetP = Softmax(finalP, temperature); var targetQ = Softmax(finalQ, temperature);
            float residual = 0;
            for (int i = 0; i < rows; i++) residual = Math.Max(residual, Math.Abs(p[i] - targetP[i]));
            for (int i = 0; i < cols; i++) residual = Math.Max(residual, Math.Abs(q[i] - targetQ[i]));
            return new JointActionSearch.Result { Policy = new[] { p, q }, Value = Value(matrix, p, q), SolverResidual = residual };
        }
        private static void Utilities(float[,] matrix, float[] p, float[] q, out float[] up, out float[] uq)
        {
            up = new float[p.Length]; uq = new float[q.Length];
            for (int a = 0; a < p.Length; a++) for (int b = 0; b < q.Length; b++)
            { up[a] += matrix[a,b] * q[b]; uq[b] -= matrix[a,b] * p[a]; }
        }
        private static float Value(float[,] matrix, float[] p, float[] q)
        {
            float v = 0; for (int a = 0; a < p.Length; a++) for (int b = 0; b < q.Length; b++) v += p[a] * q[b] * matrix[a,b]; return Math.Max(-1, Math.Min(1, v));
        }
        public static JointActionSearch.Result SmoothResponse(float[,] matrix, float[] proxy, int[] columns)
        {
            float[] q = new float[columns.Length]; float mass = 0;
            for (int b = 0; b < q.Length; b++) mass += q[b] = proxy[columns[b]];
            if (mass <= 0) throw new ArgumentException("Proxy has no support on candidate actions.");
            for (int b = 0; b < q.Length; b++) q[b] /= mass;
            float[] utility = new float[matrix.GetLength(0)];
            for (int a = 0; a < utility.Length; a++) for (int b = 0; b < q.Length; b++) utility[a] += matrix[a,b] * q[b];
            float[] p = Softmax(utility, 10);
            return new JointActionSearch.Result { Policy = new[] { p, q }, Value = Value(matrix, p, q), OpponentCoverage = mass };
        }
    }
    public sealed class TemperatureEstimator
    {
        private readonly Func<float[],float,float[]> predict;
        private readonly int featureCount;
        private readonly Queue<(float[] state, int action)> history = new();
        public int Observations => history.Count;
        public float LikelihoodSpan { get; private set; }
        public TemperatureEstimator(Func<float[],float,float[]> predict,int featureCount=24) { this.predict = predict;this.featureCount=featureCount; }
        public void ObserveCompleted(float[] stateBeforeAction, int action)
        {
            if (stateBeforeAction.Length != featureCount || action < 0 || action >= 16) throw new ArgumentException("Invalid revealed action.");
            history.Enqueue(((float[])stateBeforeAction.Clone(), action));
            if (history.Count > 32) history.Dequeue();
        }
        public float Estimate()
        {
            if (history.Count == 0) return 5;
            double best = double.PositiveInfinity, worst = double.NegativeInfinity; float tau = 5;
            for (int step = 0; step <= 40; step++)
            {
                float candidate = step * .25f; double nll = 0;
                foreach (var sample in history) nll -= Math.Log(Math.Max(1e-8f, predict(sample.state, candidate)[sample.action]));
                if (nll < best) { best = nll; tau = candidate; } worst = Math.Max(worst, nll);
            }
            LikelihoodSpan = (float)(worst - best);
            return LikelihoodSpan < .01f ? 5 : tau;
        }
    }
    [Serializable] public sealed class AlbatrossExample
    {
        public float[] features, policy;
        public float temperature, result;
        public int slot;
    }
    public sealed class AlbatrossSession
    {
        public TemperatureNetwork Proxy, Response;
        private readonly List<AlbatrossExample> proxyReplay = new(), responseReplay = new();
        private readonly Random random = new(71);
        public AlbatrossSession(string source) { Proxy = TemperatureNetwork.FromMiniZero(source, 71); Proxy.UniformAtZero = true; }
        public static string Weights(TemperatureNetwork model) { using var w = new StringWriter(System.Globalization.CultureInfo.InvariantCulture); model.Save(w); return w.ToString(); }
        public void ResumeProxy(string weights, IEnumerable<AlbatrossExample> examples)
        {
            Proxy = TemperatureNetwork.Load(weights); Proxy.UniformAtZero = true;
            proxyReplay.Clear(); proxyReplay.AddRange(examples);
            if (proxyReplay.Count > 4096) proxyReplay.RemoveRange(0, proxyReplay.Count - 4096);
        }
        public void StartResponse(string previousWeights = null)
        {
            Response = TemperatureNetwork.Load(previousWeights ?? Weights(Proxy)); Response.UniformAtZero = false;
            if (previousWeights == null) { Response.Seed = 72; Response.TrainingGames = 0; }
            // Old response targets refer to the previous proxy. Only its weights
            // are continued; fresh targets use the newly frozen opponent model.
            responseReplay.Clear();
        }
        public void Learn(bool proxyStage, List<AlbatrossExample> examples)
        {
            var replay = proxyStage ? proxyReplay : responseReplay; replay.AddRange(examples);
            if (replay.Count > 4096) replay.RemoveRange(0, replay.Count - 4096);
            var model = proxyStage ? Proxy : Response;
            for (int i = 0; i < 128; i++)
            { var e = replay[random.Next(replay.Count)]; model.FitConditioned(e.features, e.temperature, e.policy, e.result); }
            model.TrainingGames++;
        }
    }
    public sealed class AlbatrossContext
    {
        public readonly AlbatrossSession Session;
        public readonly string Stage, Inference;
        public readonly float TrueTemperature;
        public readonly TemperatureEstimator Estimator;
        public float Temperature => Stage == "evaluation" ? Inference == "oracle" ? TrueTemperature : Inference == "adaptive" ? Estimator.Estimate() : 5 : TrueTemperature;
        public AlbatrossContext(AlbatrossSession session, string stage, float temperature, string inference = "fixed")
        {
            if (inference == "oracle" && (stage != "evaluation" || temperature < 0 || temperature > 10 || float.IsNaN(temperature)))
                throw new ArgumentException("Oracle is diagnostic only and requires a known proxy temperature.");
            Session = session; Stage = stage; TrueTemperature = temperature; Inference = inference;
            Estimator = new TemperatureEstimator(session.Proxy.Policy);
        }
    }
}
