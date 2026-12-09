using System;
using UnityEngine;

namespace GangFight.Dojo
{
    // Comprueba la simetría de los sentidos: la misma escena girada o en espejo debe verse idéntica para la red, y un
    // comando dado en la vista girada debe volver al rumbo y a la mano correctos. --gf-mode dojo --gf-dojo-check
    internal sealed class SensesCheck
    {
        private readonly Arena arena;
        private readonly Senses senses;

        internal SensesCheck(Transform parent, RunOptions options)
        {
            options.FanStrength = 0;
            options.ManualRounds = true;
            arena = new Arena(parent, Vector3.zero, options, 0, null);
            arena.PracticeBlock.gameObject.SetActive(false);
            senses = new Senses(arena);
        }

        internal void Run()
        {
            var random = new System.Random(7);
            float worst = 0;
            for (int scene = 0; scene < 40; scene++)
            {
                Vector3 a = Point(random, 2.5f), b = a + Point(random, 2);
                Vector3 facingA = Point(random, 1).normalized, facingB = Point(random, 1).normalized;
                float[] first = null;
                for (int turn = 0; turn < 8; turn++)
                {
                    arena.Get(0).Reset(Turn(a, turn) + Vector3.up * .04f, Turn(facingA, turn));
                    arena.Get(1).Reset(Turn(b, turn) + Vector3.up * .04f, Turn(facingB, turn));
                    Physics.SyncTransforms();
                    senses.Reset();
                    senses.Capture();
                    var values = new float[Senses.Count];
                    Senses.View view = senses.Write(0, values, 0);
                    Require(view.In(view.Out(new Vector3(1, 2, 3))) == new Vector3(1, 2, 3), "ida y vuelta");
                    Vector3 rival = view.In(arena.Get(1).Position - arena.Get(0).Position);
                    Require(rival.x >= -1e-4f && rival.z >= rival.x - 1e-4f, "el rival queda al frente");
                    if (first == null)
                        first = values;
                    else
                        for (int i = 0; i < values.Length; i++)
                        {
                            if (i == Senses.NextKickInput)
                                continue;
                            float gap = Mathf.Abs(values[i] - first[i]);
                            worst = Mathf.Max(worst, gap);
                            Require(gap < .002f, $"escena {scene}, giro {turn}: la entrada {i} vale {values[i]} y debería valer {first[i]}");
                        }

                    // "Al frente con la mano izquierda" en la vista girada: rumbo al rival y, en el espejo, la otra mano.
                    FighterCommand command = Senses.Decode(1, (int)FighterButtons.LeftGrip, view);
                    Vector3 forward = view.Out(Vector3.forward);
                    Require(command.X == Mathf.RoundToInt(forward.x) && command.Z == Mathf.RoundToInt(forward.z), "rumbo");
                    Require(command.Has(view.Mirrored ? FighterButtons.RightGrip : FighterButtons.LeftGrip), "mano");
                }
            }
            Debug.Log($"GANGFIGHT_JAGUAR_SENSES_OK diferencia máxima {worst:F6}");
        }

        private static Vector3 Point(System.Random random, float size) =>
            new(((float)random.NextDouble() * 2 - 1) * size, 0, ((float)random.NextDouble() * 2 - 1) * size);

        // Las ocho formas de girar y reflejar un cuadrado.
        private static Vector3 Turn(Vector3 v, int turn)
        {
            if ((turn & 1) != 0)
                v.x = -v.x;
            if ((turn & 2) != 0)
                v.z = -v.z;
            return (turn & 4) != 0 ? new Vector3(v.z, v.y, v.x) : v;
        }

        private static void Require(bool condition, string what)
        {
            if (!condition)
                throw new InvalidOperationException($"Senses: falla {what}.");
        }
    }
}
