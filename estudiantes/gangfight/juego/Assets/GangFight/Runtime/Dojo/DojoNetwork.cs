using System;
using System.IO;
using System.Runtime.InteropServices;

namespace GangFight.Dojo
{
    // Una red densa con activación Swish, evaluada en lote con el álgebra lineal de macOS (Accelerate).
    // Solo la usa el entrenamiento; en la partida la red corre como ONNX (JaguarBrain).
    internal sealed class DojoNetwork
    {
        private sealed class Layer
        {
            public int Inputs, Outputs;
            public float[] Weights, Bias, Result;
        }

        private readonly Layer[] layers;
        private float[] scratch = Array.Empty<float>();
        internal int Inputs => layers[0].Inputs;
        internal int Outputs => layers[^1].Outputs;

        internal DojoNetwork(BinaryReader reader)
        {
            layers = new Layer[reader.ReadInt32()];
            for (int i = 0; i < layers.Length; i++)
            {
                var layer = new Layer { Outputs = reader.ReadInt32(), Inputs = reader.ReadInt32() };
                layer.Weights = Floats(reader, layer.Outputs * layer.Inputs);
                layer.Bias = Floats(reader, layer.Outputs);
                layer.Result = Array.Empty<float>();
                layers[i] = layer;
            }
        }

        internal static DojoNetwork Load(string path)
        {
            using var reader = new BinaryReader(File.OpenRead(path));
            return new DojoNetwork(reader);
        }

        internal static float[] Floats(BinaryReader reader, int count)
        {
            var values = new float[count];
            byte[] raw = reader.ReadBytes(count * 4);
            if (raw.Length != count * 4)
                throw new EndOfStreamException();
            Buffer.BlockCopy(raw, 0, values, 0, raw.Length);
            return values;
        }

        // z = x·Wᵀ + b en cada capa, y Swish (z por su sigmoide) en todas menos la última.
        internal float[] Forward(float[] input, int batch)
        {
            float[] x = input;
            for (int l = 0; l < layers.Length; l++)
            {
                Layer layer = layers[l];
                int size = batch * layer.Outputs;
                if (layer.Result.Length < size)
                    layer.Result = new float[size];
                for (int row = 0; row < batch; row++)
                    Buffer.BlockCopy(layer.Bias, 0, layer.Result, row * layer.Outputs * 4, layer.Outputs * 4);
                cblas_sgemm(101, 111, 112, batch, layer.Outputs, layer.Inputs, 1, x, layer.Inputs, layer.Weights, layer.Inputs,
                    1, layer.Result, layer.Outputs);
                if (l + 1 < layers.Length)
                    Swish(layer.Result, size);
                x = layer.Result;
            }
            return x;
        }

        private void Swish(float[] z, int size)
        {
            if (scratch.Length < size)
                scratch = new float[size];
            float one = 1;
            vDSP_vneg(z, 1, scratch, 1, (UIntPtr)size);
            vvexpf(scratch, scratch, ref size);
            vDSP_vsadd(scratch, 1, ref one, scratch, 1, (UIntPtr)size);
            vDSP_vdiv(scratch, 1, z, 1, z, 1, (UIntPtr)size);
        }

        private const string Accelerate = "/System/Library/Frameworks/Accelerate.framework/Accelerate";
        [DllImport(Accelerate)]
        private static extern void cblas_sgemm(int order, int transA, int transB, int m, int n, int k, float alpha,
            float[] a, int lda, float[] b, int ldb, float beta, float[] c, int ldc);
        [DllImport(Accelerate)]
        private static extern void vvexpf(float[] y, float[] x, ref int n);
        [DllImport(Accelerate)]
        private static extern void vDSP_vneg(float[] a, long ia, float[] c, long ic, UIntPtr n);
        [DllImport(Accelerate)]
        private static extern void vDSP_vsadd(float[] a, long ia, ref float b, float[] c, long ic, UIntPtr n);
        [DllImport(Accelerate)]
        private static extern void vDSP_vdiv(float[] b, long ib, float[] a, long ia, float[] c, long ic, UIntPtr n);
    }
}
