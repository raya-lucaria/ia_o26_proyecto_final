using Unity.InferenceEngine;
using UnityEngine;

namespace GangFight
{
    // La red Jaguar dentro de una partida: siente la pelea (Senses), corre el ONNX y devuelve los controles.
    // Se entrena en Runtime/Dojo y training/dojo; docs/Jaguar.md explica cómo y por qué.
    internal sealed class JaguarBrain : MonoBehaviour
    {
        internal const string Role = "jaguar";
        private const string Resource = "Policies/Jaguar/Jaguar";
        // Qué tanto sortea entre sus opciones: 1 usa las probabilidades tal cual y cerca de 0 repite siempre la mejor, que
        // es más fácil de leer para una persona.
        private const float Heat = .4f;

        private Arena arena;
        private Senses senses;
        private Worker worker;
        private Tensor<float> input;
        private readonly float[] values = new float[Senses.Count];
        private System.Random random;

        internal static bool Available => Resources.Load<ModelAsset>(Resource) != null;

        internal static JaguarBrain Attach(Arena arena, int seed)
        {
            var model = Resources.Load<ModelAsset>(Resource);
            if (!model)
                throw new System.InvalidOperationException($"Falta la red Jaguar en Resources/{Resource}.onnx.");
            var brain = new GameObject("Red Jaguar").AddComponent<JaguarBrain>();
            brain.transform.SetParent(arena.Root.transform, false);
            brain.arena = arena;
            brain.senses = new Senses(arena);
            brain.worker = new Worker(ModelLoader.Load(model), BackendType.CPU);
            brain.input = new Tensor<float>(new TensorShape(1, Senses.Count));
            brain.random = new System.Random(seed);
            return brain;
        }

        internal void StartRound() => senses.Reset();

        // Una lectura de la arena sirve para todos los luchadores que juegan con esta red.
        internal void Look() => senses.Capture();

        internal FighterCommand Decide(int slot)
        {
            Senses.View view = senses.Write(slot, values, 0);
            input.Upload(values);
            worker.Schedule(input);
            float[] output = ((Tensor<float>)worker.PeekOutput()).DownloadToArray();
            Senses.AddInertia(values, 0, output, 0);
            return Senses.Decode(Pick(output), Press(output), view);
        }

        private int Pick(float[] output)
        {
            float top = float.NegativeInfinity, total = 0;
            for (int i = 0; i < Senses.Directions; i++)
                top = Mathf.Max(top, output[i]);
            for (int i = 0; i < Senses.Directions; i++)
                total += Mathf.Exp((output[i] - top) / Heat);
            float left = (float)random.NextDouble() * total;
            for (int i = 0; i < Senses.Directions; i++)
                if ((left -= Mathf.Exp((output[i] - top) / Heat)) < 0)
                    return i;
            return Senses.Directions - 1;
        }

        private int Press(float[] output)
        {
            int pressed = 0;
            for (int i = 0; i < Senses.Buttons; i++)
                if (random.NextDouble() < 1 / (1 + Mathf.Exp(-output[Senses.Directions + i] / Heat)))
                    pressed |= 1 << i;
            return pressed;
        }

        private void OnDestroy()
        {
            worker?.Dispose();
            input?.Dispose();
        }
    }
}
