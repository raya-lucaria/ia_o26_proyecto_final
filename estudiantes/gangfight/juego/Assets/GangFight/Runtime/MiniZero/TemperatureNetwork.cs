using System;
using System.Globalization;
using System.IO;

namespace GangFight.MiniZero
{
    // Tiny, dependency-free tanh MLP with independent policy and value heads.
    public sealed class TemperatureNetwork
    {
        public const string Format = "GangFightAlbatross-v1";
        public const int Hidden = 16;
        public const int FeatureCount = 25;
        private const int Outputs = DuelState.ActionCount + 1;
        private readonly float[] input = new float[FeatureCount * Hidden];
        private readonly float[] bias = new float[Hidden];
        private readonly float[] output = new float[Hidden * Outputs];
        private readonly float[] outputBias = new float[Outputs];
        public int Seed, TrainingGames;
        public bool UniformAtZero;

        public TemperatureNetwork(int seed)
        {
            Seed = seed;
            var random = new Random(seed);
            Initialize(input, random, FeatureCount); Initialize(output, random, Hidden);
        }
        public float Predict(float[] observation, float temperature, out float[] policy)
        {
            if (observation.Length != 24 || temperature < 0 || temperature > 10 || float.IsNaN(temperature))
                throw new ArgumentException("Invalid Albatross observation or inverse temperature.");
            var features = new float[25]; Array.Copy(observation, features, 24); features[24] = temperature / 10;
            float value = Evaluate(features, out policy);
            if (UniformAtZero && temperature == 0) for (int a = 0; a < 16; a++) policy[a] = 1f / 16;
            return value;
        }
        public float[] Policy(float[] observation, float temperature) { Predict(observation, temperature, out var p); return p; }
        public float FitConditioned(float[] observation, float temperature, float[] target, float result, float rate = .005f)
        {
            var features = new float[25]; Array.Copy(observation, features, 24); features[24] = temperature / 10;
            return Fit(features, target, result, rate);
        }
        public static TemperatureNetwork FromMiniZero(string source, int seed)
        {
            // Validate the frozen reference and migrate its 24 input weights unchanged.
            GangFight.MiniZero.PolicyValueNetwork.Load(source);
            string[] lines = source.Trim().Split('\n'); int cursor = 3;
            var result = new TemperatureNetwork(seed);
            for (int h = 0; h < Hidden; h++) for (int f = 0; f < 24; f++)
                result.input[h * 25 + f] = float.Parse(lines[cursor++], CultureInfo.InvariantCulture);
            for (int h = 0; h < Hidden; h++) result.input[h * 25 + 24] = 0;
            foreach (float[] group in new[] { result.bias, result.output, result.outputBias })
                for (int i = 0; i < group.Length; i++) group[i] = float.Parse(lines[cursor++], CultureInfo.InvariantCulture);
            return result;
        }
        private static void Initialize(float[] weights, Random random, int fanIn)
        {
            float scale = (float)Math.Sqrt(6f / fanIn);
            for (int i = 0; i < weights.Length; i++) weights[i] = ((float)random.NextDouble() * 2 - 1) * scale;
        }
        private void Forward(float[] features, float[] hidden, float[] probabilities, out float value)
        {
            if (features.Length != FeatureCount) throw new ArgumentException("MiniZero observation contract mismatch.");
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
            writer.WriteLine($"{FeatureCount} {Hidden} {DuelState.ActionCount}");
            writer.WriteLine($"{Seed} {TrainingGames}");
            foreach (float[] group in new[] { input, bias, output, outputBias })
                foreach (float weight in group) writer.WriteLine(weight.ToString("R", CultureInfo.InvariantCulture));
        }
        public static TemperatureNetwork Load(string text)
        {
            using var reader = new StringReader(text);
            if (reader.ReadLine() != Format || reader.ReadLine() != $"{FeatureCount} {Hidden} {DuelState.ActionCount}")
                throw new InvalidDataException("Incompatible MiniZero model format/features/actions.");
            string[] metadata = (reader.ReadLine() ?? "").Split(' ');
            if (metadata.Length != 2 || !int.TryParse(metadata[0], out int seed) ||
                !int.TryParse(metadata[1], out int games) || games < 0) throw new InvalidDataException("Invalid MiniZero training metadata.");
            var network = new TemperatureNetwork(seed) { TrainingGames = games };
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
