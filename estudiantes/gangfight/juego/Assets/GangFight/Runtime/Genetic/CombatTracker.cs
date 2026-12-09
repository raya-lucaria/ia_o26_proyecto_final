namespace GangFight.Genetic
{
    /// <summary>
    /// Cuenta, para un luchador, los lanzamientos de rivales, los noqueos (dados y recibidos) y los combos de noqueo con
    /// eliminación.
    /// Recibe ticks de física (50 por segundo). Sin Unity.
    /// </summary>
    public sealed class CombatTracker
    {
        public const int TicksPerSecond = 50;
        /// <summary>Noqueo y lanzamiento a menos de 3 s; el lanzado sale a menos de 3 s del lanzamiento.</summary>
        public const int KoThrowWindow = 3 * TicksPerSecond, ThrowOutWindow = 3 * TicksPerSecond;
        /// <summary>Noqueo y eliminación del mismo rival a menos de 4 s, sin importar cómo salió.</summary>
        public const int KoEjectWindow = 4 * TicksPerSecond;

        private const int Seats = 4;
        private readonly int owner;
        private readonly RoundResult result;
        private readonly long[] koTick = new long[Seats], comboThrowTick = new long[Seats];

        public CombatTracker(int owner, RoundResult result)
        {
            this.owner = owner;
            this.result = result;
            for (int i = 0; i < Seats; i++)
                koTick[i] = comboThrowTick[i] = long.MinValue / 2;
        }

        public void Ko(int victim, int attacker, int tick)
        {
            if (victim == owner)
                result.KnockedOut++;
            if (attacker != owner || !Rival(victim))
                return;
            result.Knockouts++;
            koTick[victim] = tick;
        }

        public void Throw(int thrower, int victim, int tick)
        {
            if (thrower != owner || !Rival(victim))
                return;
            result.RivalThrows++;
            if (tick - koTick[victim] <= KoThrowWindow)
                comboThrowTick[victim] = tick;
        }

        /// <summary><paramref name="credited"/> es el luchador al que se acredita la eliminación, o negativo si nadie.</summary>
        public void Eliminated(int victim, int credited, int tick)
        {
            if (credited != owner || !Rival(victim))
                return;
            result.Ejections++;
            if (tick - comboThrowTick[victim] <= ThrowOutWindow)
                result.KoThrowEjections++;
            else if (tick - koTick[victim] <= KoEjectWindow)
                result.KoEjections++;
        }

        private bool Rival(int slot) => slot >= 0 && slot < Seats && slot != owner;
    }
}
