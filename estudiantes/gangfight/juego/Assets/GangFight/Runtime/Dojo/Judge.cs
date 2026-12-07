using System;
using UnityEngine;

namespace GangFight.Dojo
{
    // Pesos de la recompensa. Ganar vale 1; lo demás son ayudas pequeñas que el entrenador puede bajar con el tiempo.
    internal sealed class Prizes
    {
        // Adelanto por poner en peligro a un rival (Senses.Danger). Se devuelve si se escapa, así que no se puede cosechar.
        public float peligro = .5f, gamma = .995f;
        // Estilo: daño de cada golpe, cuánto crece en cadena, noqueos y remates. Con 0 solo importa ganar.
        public float golpe, ko, remate = .1f, combo = .25f, tablas = -.5f;
        // Premio por cada tipo de golpe nuevo dentro de la misma cadena (puños, cabezazo, patada): combos variados.
        public float variedad;
        // Premio por cada golpe que alarga la cadena, del tercero al duodécimo, también sobre un rival noqueado.
        public float cadena;
        // Costo por segundo de estar a más de 2 m del rival más cercano, completo a partir de 5 m: premia buscar la pelea.
        public float lejos;
        // Premio por metro que avanza hacia un rival que está a más de 1.5 m; alejarse cuesta lo mismo.
        public float iniciativa;
        // Castigo extra para quien cae, gane quien gane: enseña a no arriesgarse de más en la orilla.
        public float caida;
        // Lo que pierde una victoria cuando quien gana también va cayendo: tirarse con el rival no es ganar.
        public float sucia;
        // Premio por cada patada o cabezazo que conecta después de saltar: patadas voladoras y cabezazos en el aire.
        public float vuelo;
        // Premio por cada golpe a un rival que va por el aire con los pies a medio metro o más del suelo: malabares.
        public float malabar;
    }

    // Mira la pelea de una arena, reparte la recompensa de cada decisión y cuenta los combos.
    //
    // Combo: golpes seguidos del mismo luchador al mismo rival, con menos de 1.5 s entre uno y otro y sin recibir golpes
    // de ese rival en medio. Remate: sacar del escenario a alguien que el mismo luchador lanzó en los últimos 2 s o
    // noqueó en los últimos 4 s.
    internal sealed class Judge
    {
        private const int ChainTicks = 75, ThrowTicks = 100, KnockoutTicks = 200;
        // Solo los primeros golpes voladores y malabares de cada ronda cobran premio: así no conviene alargar la pelea
        // pateando a un rival noqueado en lugar de terminarla.
        private const int StyleCap = 6;

        internal struct Tally
        {
            public int Hits, Knockouts, Throws, Lifts, Finishers, BestCombo, Combos, Mixed;
            // Golpes voladores (patada o cabezazo que empezó en el aire) y golpes a un rival en el aire.
            public int Flying, Juggles;
            // Decisiones vividas, distancia sumada al rival más cercano y cuántas pasó casi quieto.
            public int Decisions, Still;
            // Victorias, y cuántas terminaron con piso bajo los pies.
            public int Wins, Clean;
            // Caídas sin ayuda: nadie la lanzó en los últimos 2 s, ni la noqueó en los últimos 4 s, ni le pegó en 1.5 s.
            public int Alone;
            public float Distance;
        }

        private readonly Arena arena;
        private readonly int count;
        private readonly float[] stagger = new float[4];
        private readonly int[,] chain = new int[4, 4], kinds = new int[4, 4], lastHit = new int[4, 4], lastThrow = new int[4, 4], lastKo = new int[4, 4];
        internal readonly float[] Reward = new float[4];
        internal readonly bool[] Done = new bool[4];
        internal readonly Tally[] Tallies = new Tally[4];
        internal Prizes Prizes = new();
        private int alive;

        internal Judge(Arena arena)
        {
            this.arena = arena;
            count = arena.Count;
            arena.Happened += OnEvent;
        }

        internal void StartRound()
        {
            alive = arena.AliveMask;
            Array.Clear(Tallies, 0, 4);
            for (int a = 0; a < 4; a++)
            {
                stagger[a] = 0;
                for (int b = 0; b < 4; b++)
                {
                    chain[a, b] = 0;
                    lastHit[a, b] = lastThrow[a, b] = lastKo[a, b] = -10000;
                }
            }
        }

        internal void StartDecision()
        {
            Array.Clear(Reward, 0, 4);
            Array.Clear(Done, 0, 4);
        }

        internal void BeforeHits()
        {
            for (int i = 0; i < count; i++)
                stagger[i] = arena.Get(i).Stagger;
        }

        private void OnEvent(ArenaEvent e)
        {
            int tick = arena.RoundTicks;
            if (e.Type.EndsWith("_hit", StringComparison.Ordinal))
            {
                if (e.Slot < 0 || e.Other < 0)
                    return;
                float now = e.Knockout ? 1 : arena.Get(e.Other).Stagger;
                float damage = Mathf.Max(0, now - stagger[e.Other]);
                stagger[e.Other] = e.Knockout ? 0 : now;
                bool chained = tick - lastHit[e.Slot, e.Other] <= ChainTicks && chain[e.Slot, e.Other] > 0;
                int combo = chain[e.Slot, e.Other] = chained ? chain[e.Slot, e.Other] + 1 : 1;
                lastHit[e.Slot, e.Other] = tick;
                chain[e.Other, e.Slot] = 0;
                int kind = e.Type switch { "punch_left_hit" => 1, "punch_right_hit" => 2, "headbutt_hit" => 4, "kick_hit" => 8, _ => 16 };
                int before = chained ? kinds[e.Slot, e.Other] : 0;
                kinds[e.Slot, e.Other] = before | kind;
                if (before != 0 && (before & kind) == 0)
                {
                    Tallies[e.Slot].Mixed++;
                    Reward[e.Slot] += Prizes.variedad;
                    Reward[e.Other] -= Prizes.variedad;
                }
                ref Tally tally = ref Tallies[e.Slot];
                tally.Hits++;
                if (e.Airborne && (kind is 4 or 8) && ++tally.Flying <= StyleCap)
                {
                    Reward[e.Slot] += Prizes.vuelo;
                    Reward[e.Other] -= Prizes.vuelo;
                }
                if (Aloft(arena.Get(e.Other)) && ++tally.Juggles <= StyleCap)
                {
                    Reward[e.Slot] += Prizes.malabar;
                    Reward[e.Other] -= Prizes.malabar;
                }
                tally.BestCombo = Math.Max(tally.BestCombo, combo);
                if (combo == 3)
                    tally.Combos++;
                Reward[e.Slot] += Prizes.golpe * damage * (1 + Prizes.combo * Math.Min(combo - 1, 4));
                Reward[e.Other] -= Prizes.golpe * damage;
                if (combo is >= 3 and <= 12)
                {
                    Reward[e.Slot] += Prizes.cadena;
                    Reward[e.Other] -= Prizes.cadena;
                }
            }
            else if (e.Type == "ko" && e.Other >= 0)
            {
                Tallies[e.Other].Knockouts++;
                lastKo[e.Other, e.Slot] = tick;
                Reward[e.Other] += Prizes.ko;
                Reward[e.Slot] -= Prizes.ko;
            }
            else if (e.Type == "throw" && e.Other >= 0)
            {
                Tallies[e.Slot].Throws++;
                lastThrow[e.Slot, e.Other] = tick;
            }
            else if (e.Type == "lift_with_grip" && e.Other >= 0)
                Tallies[e.Slot].Lifts++;
        }

        // Va por el aire de verdad: no pisa, no se agarra de nada y tiene los pies a medio metro o más del piso que hay
        // debajo. El centro del cuerpo queda a 0.75 m de los pies.
        private bool Aloft(Fighter fighter)
        {
            if (fighter.Grounded || fighter.Hanging || fighter.Eliminated)
                return false;
            return arena.Root.scene.GetPhysicsScene().Raycast(fighter.Position + Vector3.up * .3f, Vector3.down, out RaycastHit hit, 4.3f,
                1 << Arena.FloorLayer, QueryTriggerInteraction.Ignore) && fighter.Position.y - hit.point.y > 1.25f;
        }

        // Tiene piso debajo o está colgado de algo: va a seguir en el escenario cuando celebre.
        private bool Standing(Fighter fighter) => fighter.Hanging ||
            arena.Root.scene.GetPhysicsScene().Raycast(fighter.Position + Vector3.up * .3f, Vector3.down, out RaycastHit hit, 3.5f,
                1 << Arena.FloorLayer, QueryTriggerInteraction.Ignore) &&
            hit.point.y > arena.Center.y + arena.Stage.KillHeight + .3f;

        // Después de cada paso de física: caídas, remates y final de la ronda.
        internal void AfterStep()
        {
            int now = arena.AliveMask;
            int fallen = alive & ~now;
            if (fallen != 0)
            {
                int tick = arena.RoundTicks;
                float share = 1f / (count - 1);
                for (int i = 0; i < count; i++)
                {
                    if ((fallen & (1 << i)) == 0)
                        continue;
                    Done[i] = true;
                    Reward[i] -= Prizes.caida;
                    bool pushed = false;
                    for (int j = 0; j < count; j++)
                        pushed |= j != i && (tick - lastThrow[j, i] <= ThrowTicks || tick - lastKo[j, i] <= KnockoutTicks ||
                            tick - lastHit[j, i] <= ChainTicks);
                    if (!pushed)
                        Tallies[i].Alone++;
                    for (int j = 0; j < count; j++)
                    {
                        if ((now & (1 << j)) == 0)
                            continue;
                        Reward[j] += share;
                        Reward[i] -= share;
                        if (tick - lastThrow[j, i] <= ThrowTicks || tick - lastKo[j, i] <= KnockoutTicks)
                        {
                            Tallies[j].Finishers++;
                            Reward[j] += Prizes.remate * share;
                        }
                    }
                }
                // Caer juntos no es ganar: los dos pierden algo.
                if (now == 0)
                    for (int i = 0; i < count; i++)
                        if ((fallen & (1 << i)) != 0)
                            Reward[i] += Prizes.tablas;
            }
            alive = now;
            if (!arena.Finished)
                return;
            if (arena.Winner >= 0)
            {
                ref Tally tally = ref Tallies[arena.Winner];
                tally.Wins++;
                if (Standing(arena.Get(arena.Winner)))
                    tally.Clean++;
                else
                    Reward[arena.Winner] -= Prizes.sucia;
            }
            // Quien sigue en pie sin ser el ganador se quedó sin tiempo.
            for (int i = 0; i < count; i++)
                if ((now & (1 << i)) != 0)
                {
                    Done[i] = true;
                    if (arena.Winner != i)
                        Reward[i] += Prizes.tablas;
                }
        }
    }
}
