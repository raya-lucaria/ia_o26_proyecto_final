using System;
using System.Globalization;
using System.IO;

namespace GangFight.MiniZero
{
    // Tiny, dependency-free tanh MLP with independent policy and value heads.
    public sealed class PolicyValueNetwork
    {
        public const string Format = "GangFightMiniZero-v1";
        public const int Hidden = 16;
        private const int Outputs = DuelState.ActionCount + 1;
        private readonly float[] input = new float[DuelState.FeatureCount * Hidden];
        private readonly float[] bias = new float[Hidden];
        private readonly float[] output = new float[Hidden * Outputs];
        private readonly float[] outputBias = new float[Outputs];
        public int Seed, TrainingGames;

        public PolicyValueNetwork(int seed)
        {
            Seed = seed;
            var random = new Random(seed);
            Initialize(input, random, DuelState.FeatureCount); Initialize(output, random, Hidden);
        }
        private static void Initialize(float[] weights, Random random, int fanIn)
        {
            float scale = (float)Math.Sqrt(6f / fanIn);
            for (int i = 0; i < weights.Length; i++) weights[i] = ((float)random.NextDouble() * 2 - 1) * scale;
        }
        private void Forward(float[] features, float[] hidden, float[] probabilities, out float value)
        {
            if (features.Length != DuelState.FeatureCount) throw new ArgumentException("MiniZero observation contract mismatch.");
            for (int h = 0; h < Hidden; h++)
            {
                float sum = bias[h];
                for (int f = 0; f < features.Length; f++) sum += input[h * features.Length + f] * features[f];
                hidden[h] = (float)Math.Tanh(sum);
            }
            float max = float.NegativeInfinity;
            for (int o = 0; o < Outputs; o++)
            {
                float sum = outputBias[o];
                for (int h = 0; h < Hidden; h++) sum += output[o * Hidden + h] * hidden[h];
                probabilities[o] = sum;
                if (o < DuelState.ActionCount) max = Math.Max(max, sum);
            }
            value = (float)Math.Tanh(probabilities[DuelState.ActionCount]);
            float total = 0;
            for (int a = 0; a < DuelState.ActionCount; a++) total += probabilities[a] = (float)Math.Exp(probabilities[a] - max);
            for (int a = 0; a < DuelState.ActionCount; a++) probabilities[a] /= total;
        }
        public float Evaluate(float[] features, out float[] policy)
        {
            var p = new float[Outputs];
            Forward(features, new float[Hidden], p, out float value);
            policy = new float[DuelState.ActionCount]; Array.Copy(p, policy, policy.Length);
            return value;
        }
        public float Fit(float[] features, float[] target, float result, float rate = .01f)
        {
            if (target == null || target.Length != DuelState.ActionCount || float.IsNaN(result) || result < -1 || result > 1 ||
                float.IsNaN(rate) || float.IsInfinity(rate) || rate <= 0) throw new ArgumentException("Invalid training target.");
            float targetSum = 0;
            foreach (float probability in target)
            {
                if (float.IsNaN(probability) || float.IsInfinity(probability) || probability < 0)
                    throw new ArgumentException("Invalid target probability.");
                targetSum += probability;
            }
            if (Math.Abs(targetSum - 1) > .0001f) throw new ArgumentException("Training policy must sum to one.");
            var hidden = new float[Hidden]; var p = new float[Outputs];
            Forward(features, hidden, p, out float value);
            var gradient = new float[Outputs];
            float loss = (value - result) * (value - result);
            for (int a = 0; a < DuelState.ActionCount; a++)
            {
                gradient[a] = p[a] - target[a];
                loss -= target[a] * (float)Math.Log(Math.Max(1e-8f, p[a]));
            }
            gradient[DuelState.ActionCount] = 2 * (value - result) * (1 - value * value);
            Update(features, hidden, gradient, rate);
            return loss;
        }
        // V2 warm-up: Monte-Carlo actor-critic on REAL PhysX returns; not an AlphaZero search target.
        public float LearnOutcome(float[] features, int action, float targetReturn, float rate = .005f, float entropy = .02f)
        {
            if (action < 0 || action >= DuelState.ActionCount || float.IsNaN(targetReturn) || targetReturn < -1 || targetReturn > 1)
                throw new ArgumentException("Invalid real-physics outcome.");
            var hidden = new float[Hidden]; var p = new float[Outputs];
            Forward(features, hidden, p, out float value);
            float advantage = Math.Max(-1, Math.Min(1, targetReturn - value));
            float sumLog = 0;
            for (int a = 0; a < DuelState.ActionCount; a++) sumLog += p[a] * (float)Math.Log(Math.Max(1e-8f, p[a]));
            var gradient = new float[Outputs];
            for (int a = 0; a < DuelState.ActionCount; a++)
                gradient[a] = advantage * (p[a] - (a == action ? 1 : 0)) +
                    entropy * p[a] * ((float)Math.Log(Math.Max(1e-8f, p[a])) - sumLog);
            gradient[DuelState.ActionCount] = 2 * (value - targetReturn) * (1 - value * value);
            float loss = -advantage * (float)Math.Log(Math.Max(1e-8f, p[action])) +
                (value - targetReturn) * (value - targetReturn) + entropy * sumLog;
            Update(features, hidden, gradient, rate);
            return loss;
        }
        private void Update(float[] features, float[] hidden, float[] gradient, float rate)
        {
            var dh = new float[Hidden];
            for (int o = 0; o < Outputs; o++)
            {
                for (int h = 0; h < Hidden; h++)
                {
                    int i = o * Hidden + h;
                    dh[h] += gradient[o] * output[i];
                    output[i] -= rate * Clip(gradient[o] * hidden[h] + .0001f * output[i]);
                }
                outputBias[o] -= rate * Clip(gradient[o]);
            }
            for (int h = 0; h < Hidden; h++)
            {
                float d = dh[h] * (1 - hidden[h] * hidden[h]);
                for (int f = 0; f < features.Length; f++)
                {
                    int i = h * features.Length + f;
                    input[i] -= rate * Clip(d * features[f] + .0001f * input[i]);
                }
                bias[h] -= rate * Clip(d);
            }
        }
        private static float Clip(float x) => Math.Max(-5, Math.Min(5, x));
        public void Save(TextWriter writer)
        {
            writer.WriteLine(Format);
            writer.WriteLine($"{DuelState.FeatureCount} {Hidden} {DuelState.ActionCount}");
            writer.WriteLine($"{Seed} {TrainingGames}");
            foreach (float[] group in new[] { input, bias, output, outputBias })
                foreach (float weight in group) writer.WriteLine(weight.ToString("R", CultureInfo.InvariantCulture));
        }
        public static PolicyValueNetwork Load(string text)
        {
            using var reader = new StringReader(text);
            if (reader.ReadLine() != Format || reader.ReadLine() != $"{DuelState.FeatureCount} {Hidden} {DuelState.ActionCount}")
                throw new InvalidDataException("Incompatible MiniZero model format/features/actions.");
            string[] metadata = (reader.ReadLine() ?? "").Split(' ');
            if (metadata.Length != 2 || !int.TryParse(metadata[0], out int seed) ||
                !int.TryParse(metadata[1], out int games) || games < 0) throw new InvalidDataException("Invalid MiniZero training metadata.");
            var network = new PolicyValueNetwork(seed) { TrainingGames = games };
            foreach (float[] group in new[] { network.input, network.bias, network.output, network.outputBias })
                for (int i = 0; i < group.Length; i++)
                {
                    if (!float.TryParse(reader.ReadLine(), NumberStyles.Float, CultureInfo.InvariantCulture, out float value) ||
                        float.IsNaN(value) || float.IsInfinity(value)) throw new InvalidDataException("Invalid/missing MiniZero weight.");
                    group[i] = value;
                }
            if (reader.ReadToEnd().Trim().Length != 0) throw new InvalidDataException("Unexpected MiniZero weights.");
            return network;
        }
    }
}
