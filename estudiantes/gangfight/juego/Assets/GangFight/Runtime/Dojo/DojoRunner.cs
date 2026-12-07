using System;
using System.Collections.Generic;
using System.Globalization;
using System.IO;
using System.Net.Sockets;
using System.Text;
using Newtonsoft.Json;
using UnityEngine;

namespace GangFight.Dojo
{
    // Un rival de la liga: una "red" guardada por este entrenamiento, una "vieja" del equipo (V4 o V5) o un "bot" del juego.
    internal sealed class Sparring
    {
        public string id, tipo, archivo;
        public float peso;
        internal DojoNetwork Network;
    }

    // Un cruce del torneo de evaluación: A contra B, sin aprender.
    internal sealed class Duel
    {
        public Sparring a, b;
        public int rondas;                  // cuántas faltan por empezar en este proceso
        public float calor = 1;             // 1 sortea con las probabilidades de la red; cerca de 0 elige siempre la mejor
        public int retraso;                 // decisiones que tardan en cumplirse las órdenes de A: 6 son 240 ms, como una persona
    }

    // Lo que el entrenador manda al empezar cada tanda.
    internal sealed class Plan
    {
        public List<Duel> torneo;
        public int pasos = 64;
        public float espejo = .6f;          // rondas contra la versión más reciente de sí misma
        public float ventaja = .1f;         // rondas que empiezan con alguien noqueado, para practicar el remate
        public float muerte = 30;           // segundos antes de la muerte súbita
        public int reflejos;                // decisiones que tardan en cumplirse las órdenes de quien aprende (6 = 240 ms)
        public Prizes premios = new();
        public List<Sparring> liga = new();
        public bool parar;
    }

    // Simulador de entrenamiento sin ML-Agents: muchas arenas por proceso, con la misma física que una partida. Las redes
    // se evalúan aquí mismo en lotes y cada tanda de experiencia viaja al entrenador (training/dojo) por un socket local.
    internal sealed class DojoRunner : MonoBehaviour
    {
        private const float StepSeconds = .02f;
        private const int Magic = 0x4F4A4F44;

        private sealed class Seat
        {
            public int Row;                 // columna en las tablas de recompensa
            public bool Learns;             // sus decisiones sirven para aprender
            public DojoNetwork Network;     // null: bot
            public bool Legacy;             // red anterior del equipo (V4 o V5)
            public float Heat = 1;
            public float Potential;         // ventaja con la que llegó a la decisión anterior
            public bool Playing;
            public int Delay;               // reflejos de persona: decisiones entre decidir y que el luchador lo haga
            public readonly Queue<FighterCommand> Pending = new();
        }

        private sealed class Ring
        {
            public Arena Arena;
            public RunOptions Options;
            public Senses Senses;
            public Judge Judge;
            public Seat[] Seats;
            public string Versus;           // rival de liga cuando un solo asiento aprende en un duelo
            public Duel Duel;               // cruce del torneo que se juega ahora
            public int First;               // asiento del primero del cruce
            public bool Idle;
        }

        // Decisiones de una misma red que se calculan juntas.
        private sealed class Batch
        {
            public float[] Input = Array.Empty<float>();
            public readonly List<(Ring ring, int slot, Senses.View view)> Who = new();
        }

        private Ring[] rings;
        private RunOptions options;
        private System.Random random;
        private ulong noise;
        private TcpClient client;
        private BinaryReader reader;
        private BinaryWriter writer;
        private Plan plan;
        private List<Duel> duels;
        private DojoNetwork current;
        private readonly Dictionary<string, DojoNetwork> loaded = new();
        private readonly Dictionary<DojoNetwork, Batch> batches = new();
        private readonly float[] v4Input = new float[FighterAgent.ObservationCount], v5Input = new float[FighterAgent.ObjectObservationCount];
        private readonly float[] danger = new float[4];
        private int seats, step, rows;
        private float[] observations, logs, rewards, dones;
        private int[] rowStep, rowSeat, directions, buttons;
        private readonly Dictionary<string, float> stats = new();
        private byte[] raw = Array.Empty<byte>();

        internal void Begin(RunOptions runOptions, string[] args)
        {
            options = runOptions;
            random = new System.Random(options.Seed);
            noise = (ulong)options.Seed * 0x9E3779B97F4A7C15UL + 0x1234567;
            Physics.simulationMode = SimulationMode.Script;
            Time.fixedDeltaTime = StepSeconds;
            QualitySettings.vSyncCount = 0;
            Application.targetFrameRate = -1;
            Application.runInBackground = true;

            if (Array.IndexOf(args, "--gf-dojo-check") >= 0)
            {
                new SensesCheck(transform, options).Run();
                enabled = false;
                Application.Quit();
                return;
            }

            string[] stages = RunOptions.Read(args, "--gf-dojo-stages", options.Stage).Split(',');
            string[] crowds = RunOptions.Read(args, "--gf-dojo-fighters", "2").Split(',');
            rings = new Ring[options.Arenas];
            for (int i = 0; i < rings.Length; i++)
            {
                RunOptions own = RunOptions.Parse(args, false);
                own.Stage = stages[i % stages.Length];
                own.Fighters = int.Parse(crowds[(i / stages.Length + i) % crowds.Length], CultureInfo.InvariantCulture);
                own.Roles = new string[own.Fighters];
                Array.Fill(own.Roles, "dojo");
                own.Seed = options.Seed * 1000 + i;
                own.ManualRounds = true;
                own.Arenas = 1;
                own.FanStrength = i % 2 == 0 ? 6 : 0;
                var ring = new Ring { Options = own, Seats = new Seat[own.Fighters] };
                ring.Arena = new Arena(transform, new Vector3(i % 8 * 64, 0, i / 8 * 64), own, i, null);
                ring.Senses = new Senses(ring.Arena);
                ring.Judge = new Judge(ring.Arena);
                for (int slot = 0; slot < own.Fighters; slot++)
                    ring.Seats[slot] = new Seat { Row = seats++ };
                rings[i] = ring;
            }

            client = new TcpClient();
            client.Connect("127.0.0.1", int.Parse(RunOptions.Read(args, "--gf-dojo-port"), CultureInfo.InvariantCulture));
            client.NoDelay = true;
            var stream = new BufferedStream(client.GetStream(), 1 << 20);
            reader = new BinaryReader(stream);
            writer = new BinaryWriter(new BufferedStream(client.GetStream(), 1 << 20));
            Receive();
            foreach (Ring ring in rings)
                StartRound(ring);
        }

        private void Update()
        {
            try
            {
                Decide();
                if (step == plan.pasos)
                {
                    Send();
                    if (!Receive())
                    {
                        Application.Quit();
                        enabled = false;
                        return;
                    }
                    // La última lectura también es la primera de la tanda siguiente.
                    Decide();
                }
                Simulate();
                step++;
            }
            catch (Exception error)
            {
                if (error is not (IOException or SocketException or ObjectDisposedException))
                    Debug.LogException(error);
                enabled = false;
                Application.Quit(1);
            }
        }

        // ---------- Entrenador ----------

        private bool Receive()
        {
            if (reader.ReadInt32() != Magic)
                throw new InvalidDataException("El entrenador habla otro protocolo.");
            plan = JsonConvert.DeserializeObject<Plan>(Encoding.UTF8.GetString(reader.ReadBytes(reader.ReadInt32())));
            if (plan.parar)
                return false;
            var next = new DojoNetwork(reader);
            // La versión nueva hereda los búferes de la anterior.
            if (current != null && batches.Remove(current, out Batch reused))
                batches[next] = reused;
            current = next;
            foreach (Sparring rival in plan.liga)
                if (rival.tipo != "bot" && !loaded.TryGetValue(rival.archivo, out rival.Network))
                    rival.Network = DojoNetwork.Load(rival.archivo);
            if (plan.torneo != null)
            {
                foreach (Duel duel in plan.torneo)
                    foreach (Sparring rival in new[] { duel.a, duel.b })
                        if (rival.tipo != "bot" && !loaded.TryGetValue(rival.archivo, out rival.Network))
                            loaded[rival.archivo] = rival.Network = DojoNetwork.Load(rival.archivo);
                duels ??= plan.torneo;
                return Resize();
            }
            // Solo se conservan las redes de la liga actual; una que siga a media ronda vive hasta que termine.
            loaded.Clear();
            foreach (Sparring rival in plan.liga)
                if (rival.Network != null)
                    loaded[rival.archivo] = rival.Network;
            // Quien juega con la versión actual estrena los pesos nuevos en cuanto llegan.
            foreach (Ring ring in rings)
            {
                ring.Judge.Prizes = plan.premios;
                foreach (Seat seat in ring.Seats)
                    if (seat.Learns)
                        seat.Network = current;
            }
            return Resize();
        }

        private bool Resize()
        {
            int size = (plan.pasos + 1) * seats;
            if (observations == null || rowStep.Length < size)
            {
                observations = new float[size * Senses.Count];
                logs = new float[size];
                rowStep = new int[size];
                rowSeat = new int[size];
                directions = new int[size];
                buttons = new int[size];
            }
            rewards = new float[plan.pasos * seats];
            dones = new float[plan.pasos * seats];
            step = rows = 0;
            return true;
        }

        private void Send()
        {
            string report = JsonConvert.SerializeObject(stats);
            stats.Clear();
            byte[] text = Encoding.UTF8.GetBytes(report);
            writer.Write(Magic);
            writer.Write(plan.pasos);
            writer.Write(seats);
            writer.Write(rows);
            writer.Write(Senses.Count);
            writer.Write(text.Length);
            writer.Write(text);
            Write(observations, rows * Senses.Count);
            Write(rowStep, rows);
            Write(rowSeat, rows);
            Write(directions, rows);
            Write(buttons, rows);
            Write(logs, rows);
            Write(rewards, rewards.Length);
            Write(dones, dones.Length);
            writer.Flush();
        }

        private void Write(Array values, int count)
        {
            if (raw.Length < count * 4)
                raw = new byte[count * 4];
            Buffer.BlockCopy(values, 0, raw, 0, count * 4);
            writer.Write(raw, 0, count * 4);
        }

        // ---------- Rondas ----------

        // Torneo: el siguiente cruce con rondas pendientes; los lados se sortean.
        private void StartDuel(Ring ring)
        {
            Duel duel = null;
            foreach (Duel candidate in duels)
                if (candidate.rondas > 0 && (duel == null || candidate.rondas > duel.rondas))
                    duel = candidate;
            ring.Duel = duel;
            ring.Idle = duel == null;
            if (ring.Idle)
                return;
            duel.rondas--;
            ring.First = random.Next(2);
            for (int slot = 0; slot < 2; slot++)
            {
                Sparring who = slot == ring.First ? duel.a : duel.b;
                Seat seat = ring.Seats[slot];
                seat.Learns = false;
                seat.Network = who.Network;
                seat.Legacy = who.tipo == "vieja";
                seat.Heat = who.tipo == "red" ? duel.calor : 1;
                seat.Delay = slot == ring.First ? duel.retraso : 0;
                seat.Pending.Clear();
                ring.Arena.Recast(slot, who.tipo == "bot" ? who.archivo : "dojo");
            }
            ring.Arena.Reset();
            ring.Senses.Reset();
            ring.Judge.StartRound();
        }

        private void CloseDuel(Ring ring)
        {
            Arena arena = ring.Arena;
            string key = $"{ring.Duel.a.id}|{ring.Duel.b.id}|{arena.Stage.Id}";
            Judge.Tally tally = ring.Judge.Tallies[ring.First], other = ring.Judge.Tallies[1 - ring.First];
            Count($"{key}|rondas", 1);
            Count($"{key}|gana", arena.Winner == ring.First ? 1 : 0);
            Count($"{key}|pierde", arena.Winner == 1 - ring.First ? 1 : 0);
            Count($"{key}|segundos", arena.RoundTicks * StepSeconds);
            Count($"{key}|golpes", tally.Hits);
            Count($"{key}|recibidos", other.Hits);
            Count($"{key}|ko", tally.Knockouts);
            Count($"{key}|combos3", tally.Combos);
            Count($"{key}|mejor_combo", tally.BestCombo);
            Count($"{key}|alzadas", tally.Lifts);
            Count($"{key}|lanzamientos", tally.Throws);
            Count($"{key}|remates", tally.Finishers);
            Count($"{key}|variados", tally.Mixed);
            Count($"{key}|vuelos", tally.Flying);
            Count($"{key}|malabares", tally.Juggles);
            Count($"{key}|solas", tally.Alone);
            Count($"{key}|limpias", tally.Clean);
            Count($"{key}|decisiones", tally.Decisions);
            Count($"{key}|distancia", tally.Distance);
            Count($"{key}|quieto", tally.Still);
        }

        private void StartRound(Ring ring)
        {
            if (duels != null)
            {
                StartDuel(ring);
                return;
            }
            Arena arena = ring.Arena;
            ring.Versus = null;
            int count = ring.Seats.Length;
            bool mirror = plan.liga.Count == 0 || random.NextDouble() < plan.espejo;
            int learner = random.Next(count);
            for (int slot = 0; slot < count; slot++)
            {
                Seat seat = ring.Seats[slot];
                // En peleas de 3 y 4, la mitad de los asientos restantes también aprende.
                seat.Learns = mirror || slot == learner || count > 2 && random.Next(2) == 0;
                seat.Delay = seat.Learns ? plan.reflejos : 0;
                seat.Pending.Clear();
                seat.Legacy = false;
                seat.Network = current;
                string role = "dojo";
                if (!seat.Learns)
                {
                    Sparring rival = Draw();
                    seat.Network = rival.Network;
                    seat.Legacy = rival.tipo == "vieja";
                    if (rival.tipo == "bot")
                        role = rival.archivo;
                    if (count == 2)
                        ring.Versus = rival.id;
                }
                arena.Recast(slot, role);
            }
            if (arena.Stage.Id == "plataforma")
            {
                ring.Options.SpawnRadius = .6f + 2.4f * (float)random.NextDouble();
                ring.Options.FanStrength = random.Next(2) * 6;
            }
            arena.Reset();
            foreach (Seat seat in ring.Seats)
                seat.Playing = false;
            if (random.NextDouble() < plan.ventaja)
                arena.Get(random.Next(count)).ReceiveImpact(10);
            ring.Senses.Reset();
            ring.Judge.StartRound();
        }

        private Sparring Draw()
        {
            float total = 0;
            foreach (Sparring rival in plan.liga)
                total += rival.peso;
            double pick = random.NextDouble() * total;
            foreach (Sparring rival in plan.liga)
                if ((pick -= rival.peso) <= 0)
                    return rival;
            return plan.liga[^1];
        }

        private void Count(string key, float value)
        {
            stats.TryGetValue(key, out float total);
            stats[key] = total + value;
        }

        private void CloseRound(Ring ring)
        {
            Arena arena = ring.Arena;
            int count = ring.Seats.Length;
            string prefix = count == 2 ? "duelo" : "grupo";
            Count($"{prefix}/rondas", 1);
            Count($"{prefix}/segundos", arena.RoundTicks * StepSeconds);
            Count($"{prefix}/sin_ganador", arena.Winner < 0 ? 1 : 0);
            Count($"{prefix}/muerte_subita", arena.Pressure > 0 ? 1 : 0);
            for (int slot = 0; slot < count; slot++)
            {
                if (!ring.Seats[slot].Learns)
                    continue;
                Judge.Tally tally = ring.Judge.Tallies[slot];
                Count($"{prefix}/asientos", 1);
                Count($"{prefix}/golpes", tally.Hits);
                Count($"{prefix}/ko", tally.Knockouts);
                Count($"{prefix}/lanzamientos", tally.Throws);
                Count($"{prefix}/alzadas", tally.Lifts);
                Count($"{prefix}/combos3", tally.Combos);
                Count($"{prefix}/mejor_combo", tally.BestCombo);
                Count($"{prefix}/remates", tally.Finishers);
                Count($"{prefix}/variados", tally.Mixed);
                Count($"{prefix}/vuelos", tally.Flying);
                Count($"{prefix}/malabares", tally.Juggles);
                Count($"{prefix}/solas", tally.Alone);
                Count($"{prefix}/victorias", tally.Wins);
                Count($"{prefix}/limpias", tally.Clean);
                Count($"{prefix}/decisiones", tally.Decisions);
                Count($"{prefix}/distancia", tally.Distance);
                Count($"{prefix}/quieto", tally.Still);
                if (ring.Versus == null)
                    continue;
                string key = $"liga/{ring.Versus}";
                Count($"{key}/rondas", 1);
                Count($"{key}/gana", arena.Winner == slot ? 1 : arena.Winner < 0 ? .5f : 0);
                Count($"escenario/{arena.Stage.Id}/rondas", 1);
                Count($"escenario/{arena.Stage.Id}/gana", arena.Winner == slot ? 1 : arena.Winner < 0 ? .5f : 0);
            }
        }

        // ---------- Decisiones ----------

        private void Decide()
        {
            foreach (Batch batch in batches.Values)
                batch.Who.Clear();
            foreach (Ring ring in rings)
            {
                if (ring.Idle)
                    continue;
                ring.Senses.Capture();
                PayAdvance(ring);
                for (int slot = 0; slot < ring.Seats.Length; slot++)
                {
                    if (ring.Arena.Get(slot).Eliminated)
                        continue;
                    Seat seat = ring.Seats[slot];
                    if (seat.Network == null)
                    {
                        if (step < plan.pasos)
                            ring.Arena.Command(slot, ring.Arena.ScriptedCommand(slot));
                        continue;
                    }
                    if (step == plan.pasos && !seat.Learns)
                        continue;
                    if (!batches.TryGetValue(seat.Network, out Batch batch))
                        batches[seat.Network] = batch = new Batch();
                    int width = seat.Network.Inputs;
                    int at = batch.Who.Count * width;
                    if (batch.Input.Length < at + width)
                        Array.Resize(ref batch.Input, Math.Max(at + width, batch.Input.Length * 2));
                    Senses.View view = default;
                    if (seat.Legacy)
                    {
                        float[] input = width == v4Input.Length ? v4Input : v5Input;
                        FighterAgent.WriteObservations(ring.Arena, ring.Arena.Get(slot), input);
                        Buffer.BlockCopy(input, 0, batch.Input, at * 4, width * 4);
                    }
                    else
                        view = ring.Senses.Write(slot, batch.Input, at);
                    batch.Who.Add((ring, slot, view));
                }
            }

            DojoNetwork retired = null;
            foreach (var (network, batch) in batches)
            {
                if (batch.Who.Count == 0)
                {
                    if (network != current && !loaded.ContainsValue(network))
                        retired = network;
                    continue;
                }
                if (step == plan.pasos)
                {
                    // Al cerrar la tanda solo hace falta lo que ve quien aprende, para estimar cuánto vale seguir.
                    for (int i = 0; i < batch.Who.Count; i++)
                        Remember(batch, i, 0, 0, 0);
                    continue;
                }
                float[] logits = network.Forward(batch.Input, batch.Who.Count);
                for (int i = 0; i < batch.Who.Count; i++)
                {
                    var (ring, slot, view) = batch.Who[i];
                    Seat seat = ring.Seats[slot];
                    if (seat.Legacy)
                    {
                        ring.Arena.Command(slot, Delayed(seat, LegacyCommand(logits, i * 18)));
                        continue;
                    }
                    Senses.AddInertia(batch.Input, i * Senses.Count, logits, i * Senses.Outputs);
                    if (seat.Heat != 1)
                        for (int k = i * Senses.Outputs; k < (i + 1) * Senses.Outputs; k++)
                            logits[k] /= seat.Heat;
                    int direction = Pick(logits, i * Senses.Outputs, Senses.Directions, out float log);
                    int pressed = Press(logits, i * Senses.Outputs + Senses.Directions, ref log);
                    ring.Arena.Command(slot, Delayed(seat, Senses.Decode(direction, pressed, view)));
                    if (seat.Learns)
                        Remember(batch, i, direction, pressed, log);
                }
            }
            if (retired != null)
                batches.Remove(retired);
        }

        // La orden de ahora se cumple seat.Delay decisiones después; mientras tanto se cumple la de antes. Al empezar la
        // ronda el luchador espera quieto ese rato.
        private static FighterCommand Delayed(Seat seat, FighterCommand command)
        {
            if (seat.Delay <= 0)
                return command;
            seat.Pending.Enqueue(command);
            return seat.Pending.Count > seat.Delay ? seat.Pending.Dequeue() : default;
        }

        // Recompensa por diferencia de potencial: r += peso · (γ Φ(s') − Φ(s)), con Φ = peligro del rival − mi peligro.
        private void PayAdvance(Ring ring)
        {
            int count = ring.Seats.Length, alive = 0;
            float total = 0;
            for (int slot = 0; slot < count; slot++)
            {
                danger[slot] = ring.Arena.Get(slot).Eliminated ? 0 : ring.Senses.Danger(slot);
                total += danger[slot];
                alive += ring.Arena.Get(slot).Eliminated ? 0 : 1;
            }
            Prizes prizes = ring.Judge.Prizes;
            for (int slot = 0; slot < count; slot++)
            {
                Seat seat = ring.Seats[slot];
                if (ring.Arena.Get(slot).Eliminated)
                    continue;
                float potential = (total - danger[slot]) / Math.Max(1, alive - 1) - danger[slot];
                float distance = ring.Senses.NearestRival(slot);
                ref Judge.Tally tally = ref ring.Judge.Tallies[slot];
                if (ring.Arena.Get(slot).KoTime <= 0)
                {
                    tally.Decisions++;
                    tally.Distance += distance;
                    if (ring.Arena.Get(slot).Velocity.sqrMagnitude < .16f)
                        tally.Still++;
                }
                if (seat.Playing && step > 0 && distance > 1.5f && ring.Arena.Get(slot).KoTime <= 0)
                    rewards[(step - 1) * seats + seat.Row] += Arena.DecisionPeriod * StepSeconds *
                        (prizes.iniciativa * Mathf.Clamp(ring.Senses.Advance(slot), -5, 5) - prizes.lejos * Mathf.Clamp01((distance - 2) / 3));
                if (seat.Playing && step > 0)
                    rewards[(step - 1) * seats + seat.Row] += prizes.peligro * (prizes.gamma * potential - seat.Potential);
                seat.Potential = potential;
                seat.Playing = true;
            }
        }

        private void Remember(Batch batch, int index, int direction, int pressed, float log)
        {
            var (ring, slot, _) = batch.Who[index];
            Buffer.BlockCopy(batch.Input, index * Senses.Count * 4, observations, rows * Senses.Count * 4, Senses.Count * 4);
            rowStep[rows] = step;
            rowSeat[rows] = ring.Seats[slot].Row;
            directions[rows] = direction;
            buttons[rows] = pressed;
            logs[rows++] = log;
        }

        private float Random01()
        {
            noise ^= noise << 13;
            noise ^= noise >> 7;
            noise ^= noise << 17;
            return (noise >> 40) * (1f / (1 << 24));
        }

        // Sortea una opción con las probabilidades del softmax y devuelve también su logaritmo.
        private int Pick(float[] logits, int at, int count, out float log)
        {
            float top = float.NegativeInfinity, total = 0;
            for (int i = 0; i < count; i++)
                top = Math.Max(top, logits[at + i]);
            for (int i = 0; i < count; i++)
                total += MathF.Exp(logits[at + i] - top);
            float left = Random01() * total;
            int pick = count - 1;
            for (int i = 0; i < count; i++)
                if ((left -= MathF.Exp(logits[at + i] - top)) < 0)
                {
                    pick = i;
                    break;
                }
            log = logits[at + pick] - top - MathF.Log(total);
            return pick;
        }

        // Cada botón es un volado independiente con la probabilidad que da la sigmoide.
        private int Press(float[] logits, int at, ref float log)
        {
            int pressed = 0;
            for (int i = 0; i < Senses.Buttons; i++)
            {
                float z = logits[at + i];
                bool down = Random01() < 1 / (1 + MathF.Exp(-z));
                if (down)
                    pressed |= 1 << i;
                float signed = down ? -z : z;
                log -= signed > 20 ? signed : MathF.Log(1 + MathF.Exp(signed));
            }
            return pressed;
        }

        private FighterCommand LegacyCommand(float[] logits, int at)
        {
            int x = Pick(logits, at, 3, out _), z = Pick(logits, at + 3, 3, out _);
            FighterButtons pressed = 0;
            for (int i = 0; i < 6; i++)
                if (Pick(logits, at + 6 + i * 2, 2, out _) == 1)
                    pressed |= (FighterButtons)(1 << i);
            return new FighterCommand(FighterCommand.DecodeAxis(x), FighterCommand.DecodeAxis(z), pressed);
        }

        // ---------- Física ----------

        private void Simulate()
        {
            foreach (Ring ring in rings)
                ring.Judge.StartDecision();
            for (int tick = 0; tick < Arena.DecisionPeriod; tick++)
            {
                foreach (Ring ring in rings)
                {
                    ring.Arena.Pressure = Mathf.Clamp01((ring.Arena.RoundTicks * StepSeconds - plan.muerte) / 20);
                    ring.Arena.Apply(StepSeconds);
                }
                Physics.Simulate(StepSeconds);
                foreach (Ring ring in rings)
                {
                    if (ring.Arena.Finished || ring.Idle)
                        continue;
                    ring.Judge.BeforeHits();
                    ring.Arena.Resolve(StepSeconds);
                    ring.Judge.AfterStep();
                }
            }
            foreach (Ring ring in rings)
            {
                for (int slot = 0; slot < ring.Seats.Length; slot++)
                {
                    int cell = step * seats + ring.Seats[slot].Row;
                    rewards[cell] = ring.Judge.Reward[slot];
                    dones[cell] = ring.Judge.Done[slot] ? 1 : 0;
                    if (!ring.Judge.Done[slot])
                        continue;
                    // El final ya se pagó completo: se devuelve el adelanto.
                    rewards[cell] -= ring.Judge.Prizes.peligro * ring.Seats[slot].Potential;
                    ring.Seats[slot].Playing = false;
                }
                if (!ring.Arena.Finished || ring.Idle)
                    continue;
                if (ring.Duel != null)
                    CloseDuel(ring);
                else
                    CloseRound(ring);
                StartRound(ring);
            }
        }

        private void OnDestroy() => client?.Close();
    }
}
