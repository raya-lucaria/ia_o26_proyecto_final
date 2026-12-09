using System;
using System.Collections.Generic;
using UnityEngine;

namespace GangFight.MiniZero
{
    public static class MiniZeroDiagnostics
    {
        public static void Run()
        {
            var host = new GameObject("MiniZero validation (temporary)");
            SimulationMode previous = Physics.simulationMode;
            try
            {
                Physics.simulationMode = SimulationMode.Script;
                var options = new RunOptions { Evaluate = true, Timeout = 30,
                    Roles = new[] { "minizero", "edge" }, RecordCommands = true };
                var events = new List<string>();
                var arena = new Arena(host.transform, new Vector3(0, 0, 100), options, 0, events.Add);
                for (int i = 0; i < 100 && !arena.Finished; i++)
                {
                    arena.Prepare(); arena.Apply(.02f); Physics.Simulate(.02f); arena.Resolve(.02f);
                }
                if (!events.Exists(e => e.Contains("\"type\":\"minizero_decision\"")) ||
                    !events.Exists(e => e.Contains("\"type\":\"command\"")))
                    throw new InvalidOperationException("MiniZero no produjo controles y telemetría en PhysX.");
                Debug.Log("GANGFIGHT_MINIZERO_UNITY_OK (integration only; not a win-rate benchmark)");
            }
            finally
            {
                Physics.simulationMode = previous;
                UnityEngine.Object.DestroyImmediate(host);
            }
        }
    }
}
