namespace GangFight.Genetic
{
    /// <summary>Rango y semillas de un gen base. En la fase 2 ningún gen está congelado.</summary>
    public readonly struct GeneSpec
    {
        public readonly string Name;
        public readonly float Chase, Edge, Min1, Max1, Min2, Max2;
        public readonly bool Integer, Frozen1;

        public GeneSpec(string name, float chase, float edge, float min1, float max1, float min2, float max2,
            bool integer = false, bool frozen1 = false)
        {
            Name = name;
            Chase = chase;
            Edge = edge;
            Min1 = min1;
            Max1 = max1;
            Min2 = min2;
            Max2 = max2;
            Integer = integer;
            Frozen1 = frozen1;
        }

        public float Min(int phase) => phase <= 1 ? Min1 : Min2;
        public float Max(int phase) => phase <= 1 ? Max1 : Max2;
        public bool Frozen(int phase) => phase <= 1 && Frozen1;
    }

    /// <summary>Genes del comportamiento base, en el orden del genoma. Único lugar para ajustar rangos.</summary>
    public static class GeneTable
    {
        public const int GrabDistance = 0, GrabChance = 1, AttackDistance = 2, HeadbuttDistance = 3, EdgeMargin = 4,
            CarryEdgeMargin = 5, CenterReturn = 6, BeatPeriod = 7, KickPhase = 8, HeadbuttPhase = 9, PunchPhase = 10,
            PunchEnabled = 11, DragWeight = 12, DeadZone = 13, HoldTime = 14;

        // Los genes congelados en la fase 1 usan el rango de la fase 2 para ambas fases:
        // sus semillas difieren entre chase y edge y el congelado ya impide que cambien.
        public static readonly GeneSpec[] Base =
        {
            // Arena.Bot compara la distancia al cuadrado con 1.95, 1.65 y 1.1: las semillas son sus raíces.
            new("grab_distance", 1.3964f, 1.3964f, 1.1f, 1.7f, .5f, 3.5f),
            new("grab_chance", 0, 1, 0, 1, 0, 1, frozen1: true),
            new("attack_distance", 1.2845f, 1.2845f, 1f, 1.6f, .5f, 3.5f),
            new("headbutt_distance", 1.0488f, 1.0488f, .8f, 1.3f, .3f, 2.5f),
            new("edge_margin", .78f, .78f, .5f, 1.1f, 0, 2.5f),
            new("carry_edge_margin", .9f, .9f, .6f, 1.2f, 0, 2.5f),
            new("center_return", 0, 1, 0, 1, 0, 1, frozen1: true),
            new("beat_period", 36, 36, 24, 48, 4, 60, integer: true),
            new("kick_phase", 0, 0, 0, 6, 0, 59, integer: true),
            new("headbutt_phase", 12, 12, 6, 18, 0, 59, integer: true),
            new("punch_phase", 24, 24, 18, 30, 0, 59, integer: true),
            new("punch_enabled", 1, 0, 0, 1, 0, 1, frozen1: true),
            new("drag_weight", 0, 1, 0, 1, 0, 1),
            new("dead_zone", .2f, .2f, .1f, .3f, 0, .6f),
            new("hold_time", 60, 60, 0, 60, 0, 60, integer: true, frozen1: true),
        };
    }
}
