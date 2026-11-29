namespace GangFight.MiniZero
{
    public static class PlanningVisuals
    {
        public static bool Suppress() { bool old = Visuals.Suppressed; Visuals.Suppressed = true; return old; }
        public static void Restore(bool old) => Visuals.Suppressed = old;
    }
}
