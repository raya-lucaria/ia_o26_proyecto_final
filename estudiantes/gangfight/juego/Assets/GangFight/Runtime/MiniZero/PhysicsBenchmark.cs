using System;
using UnityEngine;

namespace GangFight.MiniZero
{
    // Executes the actual Arena/Fighter/PhysX code; never calls DuelState.Next here.
    public static class PhysicsBenchmark
    {
        public static void Round(int seed, int seat, string role, string opponent, int simulations, Action<string> events)
        {
            SimulationMode previous = Physics.simulationMode;
            bool visuals = Visuals.Suppressed;
            var host = new GameObject("MiniZero measured round (temporary)");
            try
            {
                Visuals.Suppressed = true;
                Physics.simulationMode = SimulationMode.Script;
                var options = new RunOptions { Evaluate = true, Timeout = 30, Seed = seed, SeatOffset = seat,
                    Roles = new[] { role, opponent }, ZeroSimulations = simulations };
                var arena = new Arena(host.transform, new Vector3(0, 0, 100), options, 0, events);
                for (int i = 0; i < 1501 && !arena.Finished; i++)
                {
                    arena.Prepare(); arena.Apply(.02f); Physics.Simulate(.02f); arena.Resolve(.02f);
                }
                if (!arena.Finished) throw new InvalidOperationException("Round did not terminate within the fixed physics budget.");
            }
            finally
            {
                UnityEngine.Object.DestroyImmediate(host);
                Visuals.Suppressed = visuals;
                Physics.simulationMode = previous;
            }
        }
    }
}
