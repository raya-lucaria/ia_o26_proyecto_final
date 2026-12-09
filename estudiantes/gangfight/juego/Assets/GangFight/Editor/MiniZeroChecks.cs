using System;
using UnityEditor;

namespace GangFight.Editor
{
    public static class MiniZeroChecks
    {
        [MenuItem("GangFight/Pruebas/MiniZero en fisica real")]
        public static void Run()
        {
            if (EditorApplication.isPlaying)
                throw new InvalidOperationException("Detén Play antes de ejecutar la comprobación de MiniZero.");
            MiniZero.MiniZeroDiagnostics.Run();
        }
    }
}
