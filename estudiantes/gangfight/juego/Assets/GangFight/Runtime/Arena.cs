using System;
using System.Collections.Generic;
using System.Linq;
using Unity.InferenceEngine;
using Unity.MLAgents;
using UnityEngine;

namespace GangFight
{
    internal readonly struct ArenaEvent
    {
        public readonly string Type;
        public readonly int Slot, Other;
        public readonly float Impulse;
        public readonly bool Knockout;
        // A hit whose strike started in the air: a flying kick, a jumping headbutt or a jumping punch.
        public readonly bool Airborne;
        public readonly Vector3 Position;

        public ArenaEvent(string type, int slot, int other, Vector3 position, float impulse = 0, bool knockout = false,
            bool airborne = false)
        {
            Type = type;
            Slot = slot;
            Other = other;
            Position = position;
            Impulse = impulse;
            Knockout = knockout;
            Airborne = airborne;
        }
    }

    // A source of player commands: keyboard layouts, gamepads or recorded input.
    internal interface ICommandSource
    {
        void Poll();
        FighterCommand Read();
        void Clear();
        // After a pause: keys pressed to work the menu wait until they are let go; keys held through it still count.
        void Resume();
    }

    public sealed class Arena
    {
        internal bool ImmediateGripCleanup => options.ImmediateGripCleanup;
        public const int FloorLayer = 8;
        public const int DecisionPeriod = 2;
        private const float Gamma = .995f;
        private const int ThrownPropTicks = 90;
        private const float MinPropImpactSpeed = 2.5f;
        private const float MinPropImpulse = 4f;
        private const float MinHeldPropSpeed = 2f;
        private const float MinHeldPropImpulse = 2.4f;
        private const float PropImpactScale = .16f;
        private const float PropDamageMultiplier = 1.3f;
        private const int HeldHitCooldownTicks = 18;
        internal enum PropKind { Box, Jug, Other }

        private sealed class PropFlight
        {
            public Fighter Thrower;
            public int ReleaseTick;
            public Vector3 Velocity;
            public int HitSlots;
        }

        private sealed class HeldProp
        {
            public Fighter Holder;
            public Vector3 Center, Velocity, AngularVelocity;
            public readonly int[] CanHitAt = new int[4];
        }

        private readonly Dictionary<Rigidbody, PropFlight> thrownProps = new();
        private readonly Dictionary<Rigidbody, HeldProp> heldProps = new();
        private readonly List<Rigidbody> expiredProps = new();
        private readonly List<(Fighter attacker, Fighter rival, string type, Vector3 direction, bool airborne,
            float impulse, float stagger, Rigidbody prop)> impacts = new();
        private readonly MatchRules rules = new();
        private readonly Fighter[] fighters;
        private readonly FighterAgent[] agents;
        private readonly FighterLook[] looks;
        private readonly BrawlerBot[] brains;
        // Bots genéticos (genetic:Nombre): reglas con genes y maniobras evolucionadas, una por asiento.
        private readonly Genetic.GeneticController[] controllers;
        // Rutina de cargar y lanzar de la CPU difícil para los genomas fusionados (Genome.CpuToss).
        private readonly BrawlerBot[] tossers;
        // Contadores de la ronda por asiento, para el fitness del genético (--gf-mode evolve).
        private readonly Genetic.RoundResult[] stats;
        // Lanzamientos, noqueos y combos de noqueo con eliminación de cada asiento (bonos del fitness).
        private readonly Genetic.CombatTracker[] combat;
        // Azar del bot random: en evolve sale de la semilla de la ronda, igual en todas las arenas.
        private System.Random botRandom;
        private readonly string[] roles;
        private readonly Dictionary<string, ModelAsset> models = new();
        private readonly int[,] rivals;
        private readonly int[] spawnOrder;
        private readonly Stage stage;
        private readonly List<(Rigidbody body, Vector3 position, Quaternion rotation, bool managed, PropKind kind)> props = new();
        private readonly System.Random random;
        private readonly RunOptions options;
        private readonly Action<string> output;
        private readonly ICommandSource[] humans;
        private readonly int[] palettes;
        // The lobby's costume per slot (luchador, color, dough tone); without them each slot wears its palette's original look.
        private readonly Costume[] costumes;
        private readonly CommandReplay replay;
        private float nextRound, potential;
        private int round, roundStart, learnerDecisions, roundDecisions;
        private bool wonPreviousRound;
        private MiniZero.MiniZeroBot miniZero, miniZeroV2, miniZeroV3, miniZeroEdge;
        private JaguarBrain jaguar;
        public bool HasMiniZeroV3 => fighters.Length == 2 && MiniZero.MiniZeroBot.AvailableV3;
        public bool HasMiniZeroV2 => fighters.Length == 2 && MiniZero.MiniZeroBot.AvailableV2;
        internal int ElapsedTicks => Tick - roundStart;
        internal float TimeoutSeconds => options.Timeout;
        internal float RoundFractionRemaining => Mathf.Clamp01(1f - ElapsedTicks / (float)DuelRewards.RoundTicks);
        internal DuelRewards Duel { get; }
        internal EdgeRecoveryTrial Recovery { get; }
        private readonly DuelFallPenalty fallPenalty;
        public bool HasMiniZero => fighters.Length == 2 && MiniZero.MiniZeroBot.Available;

        public GameObject Root { get; }
        public Vector3 Center { get; }
        internal int ArenaIndex { get; }
        internal Transform VisualRoot { get; }
        internal Stage Stage => stage;
        internal Rigidbody PracticeBlock => stage.Block;
        public int Tick { get; private set; }
        public float HalfSize { get; private set; }
        internal float ThrowMultiplier => options.ThrowMultiplier;
        // Full brawler physics: grabbing the scenery, hanging, climbing, wobbling and overhead throws.
        internal bool Brawl => options.Brawl;
        internal bool ControlsLocked { get; set; }
        // Sudden death in play sessions: a growing push away from the centre ends stalled rounds.
        internal float Pressure { get; set; }
        internal event Action<ArenaEvent> Happened;
        internal string RoleOf(int slot) => roles[slot];
        internal bool IsHuman(int slot) => humans != null && slot < humans.Length && humans[slot] != null;
        internal FighterLook LookOf(int slot) => looks?[slot];
        internal BrawlerBot BrainOf(int slot) => brains[slot];
        // Which luchador (palette) each slot wears; slot order by default.
        internal int PaletteOf(int slot) => costumes != null && slot < costumes.Length ? costumes[slot].Fighter
            : palettes != null && slot < palettes.Length ? palettes[slot] : slot;
        internal Costume CostumeOf(int slot) => costumes != null && slot < costumes.Length ? costumes[slot] : new Costume(PaletteOf(slot));

        // Changes what a fighter wears on the spot (the lobby's dressing room).
        internal void Dress(int slot, Costume costume)
        {
            if (costumes == null || slot >= costumes.Length || costumes[slot].Equals(costume))
                return;
            costumes[slot] = costume;
            if (looks == null)
                return;
            looks[slot].Remove();
            looks[slot] = new FighterLook(this, fighters[slot], slot, costume);
            looks[slot].Pop();
        }
        internal int RoundTicks => Tick - roundStart;
        public bool Interrupted => rules.Interrupted;

        internal bool IsCarried(Fighter fighter)
        {
            foreach (Fighter carrier in fighters)
                if (carrier.Lifting && carrier.Holds(fighter, 0) && carrier.Holds(fighter, 1))
                    return true;
            return false;
        }

        public Vector3 FanCenter => stage.FanCenter;
        public Vector3 FanDirection => stage.FanDirection;
        public float FanStrength => stage.FanStrength;
        public bool Finished => rules.Finished;
        public int Winner => rules.Winner;
        public int AliveMask => rules.Remaining;
        public int Round => round;
        public int Count => fighters.Length;
        public Fighter Get(int slot) => fighters[slot];
        internal bool HasModel(string role) => models.ContainsKey(role);
        public string RivalRole => roles[1];

        internal Arena(Transform parent, Vector3 center, RunOptions options, int arenaIndex, Action<string> output,
            ICommandSource[] humans = null, CommandReplay replay = null, int[] palettes = null, Costume[] costumes = null, Action<string> duelOutput = null)
        {
            this.palettes = palettes;
            this.costumes = costumes;
            this.options = options;
            this.humans = humans;
            this.replay = replay;
            this.output = output;
            Center = center;
            ArenaIndex = arenaIndex;
            if (options.DuelProfile.HasValue)
                Duel = new DuelRewards(this, options, duelOutput ?? output);
            if (options.TrackDuelFalls)
                fallPenalty = new DuelFallPenalty();
            if (options.EdgeRecovery != null)
                Recovery = new EdgeRecoveryTrial(this, options, output);
            random = new System.Random(unchecked(options.Seed + arenaIndex * 1087));
            Root = new GameObject($"Arena {arenaIndex + 1}");
            Root.transform.SetParent(parent, false);
            Root.transform.position = center;
            if (Visuals.Enabled)
            {
                VisualRoot = new GameObject("Visuales").transform;
                VisualRoot.SetParent(Root.transform, false);
            }

            stage = Stage.Create(options.Stage);
            stage.Attach(this, Root.transform, options);
            stage.Build();
            if (Visuals.Enabled)
                stage.BuildScenery();

            fighters = new Fighter[options.Fighters];
            agents = new FighterAgent[fighters.Length];
            brains = new BrawlerBot[fighters.Length];
            controllers = new Genetic.GeneticController[fighters.Length];
            tossers = new BrawlerBot[fighters.Length];
            stats = new Genetic.RoundResult[fighters.Length];
            combat = new Genetic.CombatTracker[fighters.Length];
            botRandom = random;
            roles = (string[])options.Roles.Clone();
            spawnOrder = new int[fighters.Length];
            rivals = new int[fighters.Length, fighters.Length - 1];
            foreach (string role in roles)
                LoadModel(role);
            foreach (string role in options.OpponentPool)
                LoadModel(role);
            if (humans != null)
                foreach (string role in FighterAgent.SessionModelRoles)
                    LoadModel(role, required: false);

            for (int i = 0; i < fighters.Length; i++)
            {
                fighters[i] = new Fighter(this, i);
                if (roles[i] == "learn")
                    agents[i] = FighterAgent.Create(this, fighters[i], options.SelfPlay ? i : 0,
                        observesObjects: options.ObservationVersion == 5, observesClock: options.ObservationVersion == 6);
                else
                {
                    string modelRole = roles[i];
                    models.TryGetValue(modelRole, out var model);
                    if (!model && i == 1 && humans != null)
                        foreach (string role in FighterAgent.SessionModelRoles)
                            if (models.TryGetValue(role, out model))
                            {
                                modelRole = role;
                                break;
                            }
                    foreach (string candidate in options.OpponentPool)
                        if (!model && models.TryGetValue(candidate, out ModelAsset alternative))
                        {
                            model = alternative;
                            modelRole = candidate;
                        }
                    if (model)
                        agents[i] = FighterAgent.Create(this, fighters[i], i, model, FighterAgent.IsObjectModel(modelRole), ModelRoles.IsClockModel(modelRole));
                }
                if (roles[i].StartsWith("brawler", StringComparison.Ordinal))
                    brains[i] = new BrawlerBot(this, fighters[i], BrawlerBot.LevelOf(roles[i]), options.Seed + i * 7919);
                LoadGenome(i, roles[i]);
            }
            // Stage ropes (physics material "Cuerda") bounce bodies but let legs slip through, so nobody snags.
            if (options.Brawl)
                foreach (Collider rope in stage.Root.GetComponentsInChildren<Collider>())
                    if (rope.sharedMaterial && rope.sharedMaterial.name == "Cuerda")
                        foreach (Fighter fighter in fighters)
                            foreach (Collider leg in fighter.LegColliders)
                                Physics.IgnoreCollision(rope, leg);
            if (Visuals.Enabled)
            {
                looks = new FighterLook[fighters.Length];
                for (int i = 0; i < fighters.Length; i++)
                    looks[i] = new FighterLook(this, fighters[i], i, CostumeOf(i));
            }
            Reset();
        }

        private void LoadModel(string role, bool required = true)
        {
            if (role == JaguarBrain.Role)
            {
                jaguar = jaguar ? jaguar : JaguarBrain.Attach(this, options.Seed);
                return;
            }
            if (role == "alphatemp" || role == "minizero-edge-policy")
            {
                miniZeroEdge ??= new MiniZero.MiniZeroBot(MiniZero.MiniZeroBot.ResourceEdge);
                return;
            }
            if (role == "minizero-v3-policy")
            {
                miniZeroV3 ??= new MiniZero.MiniZeroBot(MiniZero.MiniZeroBot.ResourceV3);
                return;
            }
            if (role == "minizero-v2-policy")
            {
                miniZeroV2 ??= new MiniZero.MiniZeroBot(MiniZero.MiniZeroBot.ResourceV2);
                return;
            }
            if (role == "minizero" || role == "minizero-policy" || role == "minizero-random")
            {
                miniZero ??= new MiniZero.MiniZeroBot();
                return;
            }
            if (!FighterAgent.IsModelRole(role) || models.ContainsKey(role))
                return;
            var model = FighterAgent.LoadModel(role);
            if (model)
                models.Add(role, model);
            else if (required)
                throw new InvalidOperationException($"Falta el modelo para el rol {role} en Resources.");
        }

        private void AssignRole(int slot, string role)
        {
            if (roles[slot] == role)
                return;
            roles[slot] = role;
            if (models.TryGetValue(role, out ModelAsset model))
            {
                bool clock = ModelRoles.IsClockModel(role);
                if (!agents[slot] || agents[slot].ObservesClock != clock ||
                    agents[slot].ObservesObjects != (clock || FighterAgent.IsObjectModel(role)))
                    throw new InvalidOperationException("Un asiento debe conservar su versión de observaciones al rotar modelos.");
                agents[slot].UseModel(model);
            }
            if (role.StartsWith("brawler", StringComparison.Ordinal))
                brains[slot] ??= new BrawlerBot(this, fighters[slot], BrawlerBot.LevelOf(role), options.Seed + slot * 7919);
            LoadGenome(slot, role);
        }

        // El Dojo cambia de rivales entre rondas y mueve él mismo a los luchadores que juegan las redes.
        internal void Recast(int slot, string role)
        {
            if (roles[slot] == role)
                return;
            brains[slot] = null;
            if (!FighterAgent.IsModelRole(role))
                LoadModel(role);
            AssignRole(slot, role);
        }

        internal FighterCommand ScriptedCommand(int slot) =>
            controllers[slot] != null ? GeneticCommand(slot, ElapsedTicks / DecisionPeriod) : Bot(slot);

        // El genoma pelea; si es de los fusionados (Genome.CpuToss) y carga a un rival con las dos manos, la rutina de
        // cargar y lanzar de la CPU difícil toma el control hasta soltarlo. El genoma decide siempre para no perder su ritmo.
        private FighterCommand GeneticCommand(int slot, int decision)
        {
            FighterCommand command = controllers[slot].Decide(BuildPerception(slot), decision);
            if (!controllers[slot].CpuToss)
                return command;
            tossers[slot] ??= new BrawlerBot(this, fighters[slot], 3, ControllerSeed(slot));
            return tossers[slot].CarryAndToss() ?? command;
        }

        private void LoadGenome(int slot, string role) =>
            controllers[slot] = role.StartsWith("genetic:", StringComparison.Ordinal)
                ? new Genetic.GeneticController(Genetic.GenomeLibrary.Load(role.Substring(8)), ControllerSeed(slot))
                : null;

        // Cada ronda y asiento sortean distinto las maniobras con probabilidad, de forma reproducible con --gf-seed.
        private int ControllerSeed(int slot) => unchecked((options.Seed * 7919 + round) * 31 + slot);

        /// <summary>Asigna el genoma que juega en este asiento la próxima ronda (modo evolve).</summary>
        internal void SetGenome(int slot, Genetic.Genome genome, int seed) => controllers[slot] = new Genetic.GeneticController(genome, seed);

        /// <summary>Contadores de la ronda actual para ese asiento, con el uso de maniobras de su controlador.</summary>
        internal Genetic.RoundResult Stats(int slot)
        {
            Genetic.RoundResult result = stats[slot];
            result.ManeuverStarts = controllers[slot] != null
                ? (int[])controllers[slot].ManeuverStarts.Clone()
                : new int[Genetic.Genome.ManeuverSlots];
            return result;
        }

        // Lo que ve el bot genético: posiciones en metros respecto al centro, su rival más cercano y su propio estado.
        internal Genetic.Perception BuildPerception(int slot)
        {
            Fighter me = fighters[slot];
            Fighter target = null;
            float best = float.PositiveInfinity;
            foreach (Fighter rival in fighters)
            {
                if (rival == me || rival.Eliminated)
                    continue;
                float squared = (rival.Position - me.Position).sqrMagnitude;
                if (squared < best)
                {
                    best = squared;
                    target = rival;
                }
            }
            Vector3 self = me.Position - Center;
            var p = new Genetic.Perception
            {
                HasTarget = target != null,
                SelfFromCenterX = self.x,
                SelfFromCenterZ = self.z,
                HalfSize = HalfSize,
                Grounded = me.Grounded,
                SelfKo = me.KoTime > 0,
                LeftGrip = me.LeftGrip,
                RightGrip = me.RightGrip,
                Lifting = me.Lifting,
                CanJump = me.CanJump,
                CanKick = me.CanKick,
                CanHeadbutt = me.CanHeadbutt,
                CanPunchLeft = me.CanPunch(0),
                CanPunchRight = me.CanPunch(1),
            };
            if (target != null)
            {
                Vector3 toRival = target.Position - me.Position, rivalOut = target.Position - Center;
                p.ToRivalX = toRival.x;
                p.ToRivalZ = toRival.z;
                p.RivalFromCenterX = rivalOut.x;
                p.RivalFromCenterZ = rivalOut.z;
                p.RivalKo = target.KoTime > 0;
                p.RivalAirborne = !target.Grounded;
                p.RivalHoldsMe = target.Holds(me, 0) || target.Holds(me, 1);
            }
            return p;
        }

        public Fighter ObservationOpponent(int slot, int index) =>
            index < fighters.Length - 1 ? fighters[rivals[slot, index]] : null;

        public void SetRival(string role)
        {
            if (humans == null)
                return;
            if ((role == "minizero" || role == "minizero-policy" || role == "minizero-random" || role == "minizero-v2-policy" || role == "minizero-v3-policy" || role == "alphatemp" || role == "minizero-edge-policy") && fighters.Length != 2)
                throw new InvalidOperationException("MiniZero solo admite duelos 1v1.");
            LoadModel(role);
            InterruptOpenAgents();
            AssignRole(1, role);
            Reset();
        }

        public void Restart()
        {
            InterruptOpenAgents();
            Reset();
        }

        private void InterruptOpenAgents()
        {
            for (int i = 0; i < agents.Length; i++)
                if (UsesAgent(i) && !fighters[i].Eliminated && !Finished)
                {
                    ApplyDuelPotential(i, true);
                    agents[i].EpisodeInterrupted();
                }
        }

        internal void RegisterProp(Rigidbody body, Vector3 localPosition, Quaternion localRotation, bool managedByStage = false)
        {
            PropKind kind = body.name switch { "Caja" => PropKind.Box, "Cántaro" => PropKind.Jug, _ => PropKind.Other };
            props.Add((body, body.position, body.rotation, managedByStage, kind));
        }

        internal int ObjectCount => props.Count;
        internal Rigidbody ObjectAt(int index) => props[index].body;
        internal PropKind ObjectKindAt(int index) => props[index].kind;

        private int PropIndex(Rigidbody body)
        {
            for (int i = 0; i < props.Count; i++)
                if (props[i].body == body)
                    return i;
            return -1;
        }

        internal bool IsProp(Rigidbody body) => PropIndex(body) >= 0;

        internal bool HeldByAnother(Rigidbody body, Fighter holder)
        {
            foreach (Fighter fighter in fighters)
                if (fighter != holder && fighter.HoldsBody(body))
                    return true;
            return false;
        }

        internal void ArmPropThrow(Rigidbody body, Fighter thrower, Vector3 boost)
        {
            if (!Brawl || Finished)
                return;
            int prop = PropIndex(body);
            if (prop < 0)
                return;
            heldProps.Remove(body);
            thrownProps[body] = new PropFlight
            {
                Thrower = thrower,
                ReleaseTick = Tick,
                Velocity = body.linearVelocity + boost
            };
            if (options.TrackProps)
            {
                string details = FormattableString.Invariant($"\"throw_id\":{ElapsedTicks},\"speed\":{thrownProps[body].Velocity.magnitude:R},\"boost\":{boost.magnitude:R}");
                RecordProp("prop_throw", prop, thrower.Slot, -1, details);
            }
        }

        internal void HoldProp(Rigidbody body, Fighter holder)
        {
            if (!Brawl)
                return;

            thrownProps.Remove(body);
            if (!heldProps.ContainsKey(body))
                heldProps[body] = new HeldProp { Holder = holder };
        }

        private void ForgetProp(Rigidbody body)
        {
            thrownProps.Remove(body);
            heldProps.Remove(body);
        }

        internal void RecordFallPressure(int victim, int source, string kind) =>
            fallPenalty?.Record(victim, source, Tick + 1, kind);

        private static bool ExceedsPropThreshold(Collision collision, float speed, float impulse)
        {
            if (collision.impulse.magnitude <= impulse || collision.relativeVelocity.sqrMagnitude < speed * speed)
                return false;
            for (int i = 0; i < collision.contactCount; i++)
                if (Mathf.Abs(Vector3.Dot(collision.relativeVelocity, collision.GetContact(i).normal)) >= speed)
                    return true;
            return false;
        }

        internal void CheckPropImpact(Fighter rival, Collision collision)
        {
            Rigidbody body = collision.rigidbody;
            if (!Brawl || Finished || !body || rival.Eliminated)
                return;

            thrownProps.TryGetValue(body, out PropFlight flight);
            heldProps.TryGetValue(body, out HeldProp held);
            bool observePressure = fallPenalty != null && rival.Slot == 0;
            if ((Duel?.IsPending(rival.Slot) == true || observePressure) && IsProp(body) && !body.isKinematic)
            {
                bool heldOnly = flight == null && held != null;
                float thresholdSpeed = heldOnly ? MinHeldPropSpeed : MinPropImpactSpeed;
                float thresholdImpulse = heldOnly ? MinHeldPropImpulse : MinPropImpulse;
                if (ExceedsPropThreshold(collision, thresholdSpeed, thresholdImpulse))
                {
                    Duel?.Invalidate(rival.Slot, "prop_impact");
                    if (observePressure && held == null && flight == null)
                    {
                        RecordFallPressure(rival.Slot, -1, "ambiguous_prop");
                        Duel.RecordAmbiguousImpact(rival.Slot, collision);
                    }
                }
            }
            if (rival.KoTime > 0 && !observePressure)
                return;

            Fighter attacker = flight?.Thrower ?? held?.Holder;
            if (attacker == null || attacker == rival ||
                (flight != null && (flight.HitSlots & (1 << rival.Slot)) != 0) ||
                (held != null && (held.CanHitAt[rival.Slot] > Tick || HeldByAnother(body, attacker))))
                return;

            float impulse = collision.impulse.magnitude;
            float minSpeed = flight != null ? MinPropImpactSpeed : MinHeldPropSpeed;
            float minImpulse = flight != null ? MinPropImpulse : MinHeldPropImpulse;
            if (impulse <= minImpulse || collision.relativeVelocity.sqrMagnitude < minSpeed * minSpeed)
                return;
            for (int i = 0; i < collision.contactCount; i++)
            {
                ContactPoint contact = collision.GetContact(i);
                Vector3 velocity = flight != null ? flight.Velocity :
                    held.Velocity + Vector3.Cross(held.AngularVelocity, contact.point - held.Center);
                if (Vector3.Dot(velocity, contact.normal) < minSpeed ||
                    Mathf.Abs(Vector3.Dot(collision.relativeVelocity, contact.normal)) < minSpeed)
                    continue;

                if (rival.KoTime > 0)
                {
                    if (observePressure)
                        RecordFallPressure(rival.Slot, attacker.Slot, "prop_impact");
                    break;
                }
                float weight = 1 + Mathf.Clamp((body.mass - 3) * .18f, 0, .8f);
                float damage = Mathf.Min(Fighter.KnockoutThreshold,
                    (impulse - minImpulse) * PropImpactScale * weight * PropDamageMultiplier);
                Vector3 direction = Vector3.ProjectOnPlane(velocity, Vector3.up).normalized;
                QueueImpact(attacker, rival, "prop", direction, !rival.Grounded, impulse, damage, body);
                break;
            }
        }

        private void TrackPropMotion()
        {
            foreach (var (body, flight) in thrownProps)
            {
                if (!body || !body.gameObject.activeInHierarchy || body.isKinematic || Tick - flight.ReleaseTick >= ThrownPropTicks)
                    expiredProps.Add(body);
                else if (Tick != flight.ReleaseTick)
                    flight.Velocity = body.linearVelocity;
            }
            foreach (Rigidbody body in expiredProps)
                thrownProps.Remove(body);
            expiredProps.Clear();

            foreach (var (body, held) in heldProps)
            {
                if (!body || !body.gameObject.activeInHierarchy || body.isKinematic)
                {
                    expiredProps.Add(body);
                    continue;
                }
                if (!held.Holder.HoldsBody(body))
                {
                    Fighter holder = null;
                    foreach (Fighter fighter in fighters)
                        if (fighter.HoldsBody(body))
                        {
                            holder = fighter;
                            break;
                        }
                    if (holder == null)
                    {
                        expiredProps.Add(body);
                        continue;
                    }
                    held.Holder = holder;
                    Array.Clear(held.CanHitAt, 0, held.CanHitAt.Length);
                }
                held.Center = body.worldCenterOfMass;
                held.Velocity = body.linearVelocity;
                held.AngularVelocity = body.angularVelocity;
            }
            foreach (Rigidbody body in expiredProps)
                heldProps.Remove(body);
            expiredProps.Clear();
        }

        public void Reset() => ResetRound(null);

        /// <summary>
        /// Ronda del genético (--gf-mode evolve) con semilla, asiento y ventilador explícitos: la misma disposición
        /// en cualquier arena, para comparar a todos los individuos de una generación en igualdad de condiciones.
        /// La arena ya tiene fijos sus rivales; la ronda debe pedir esos mismos.
        /// </summary>
        internal void Reset(Genetic.RoundSetup setup)
        {
            string[] wanted = setup.Rivals;
            if (wanted.Length != fighters.Length - 1 || wanted.Where((role, i) => roles[i + 1] != role).Any())
                throw new InvalidOperationException(
                    $"La ronda {setup.Opponent} no coincide con los rivales de esta arena ({string.Join("+", roles.Skip(1))}).");
            botRandom = new System.Random(Genetic.Schedule.Hash(setup.Seed, 7));
            ResetRound(setup);
        }

        private void ResetRound(Genetic.RoundSetup? setup)
        {
            Duel?.CloseRound("reset");
            Duel?.Reset();
            fallPenalty?.Reset();
            roundDecisions = 0;
            round++;
            roundStart = Tick;
            Pressure = 0;
            rules.Start(fighters.Length);
            bool platform = stage is PlatformStage;
            HalfSize = platform ? Mathf.Clamp(Parameter("arena_half_size", options.HalfSize), 2.7f, 8) : stage.HalfSize;
            float fan = platform
                ? Mathf.Clamp(setup.HasValue ? setup.Value.Fan : Parameter("fan_strength", options.FanStrength), 0, 18)
                : 0;
            stage.ResetLayout(HalfSize, fan, setup.HasValue && platform ? setup.Value.FanYawRound : round);
            impacts.Clear();
            thrownProps.Clear();
            heldProps.Clear();
            for (int i = 0; i < stats.Length; i++)
            {
                stats[i] = new Genetic.RoundResult();
                combat[i] = new Genetic.CombatTracker(i, stats[i]);
            }
            // En evolve, la colocación sale de la semilla de la ronda y no del azar acumulado de la arena.
            System.Random layout = setup.HasValue ? new System.Random(setup.Value.Seed) : random;

            int offset = setup.HasValue ? setup.Value.SeatOffset % fighters.Length
                : options.Session || options.InteractiveLayout ? 0 : (round - 1 + options.SeatOffset) % fighters.Length;
            for (int i = 0; i < fighters.Length; i++)
                spawnOrder[i] = (i + offset) % fighters.Length;
            if (options.OpponentPool.Length > 0)
                for (int slot = 1; slot < fighters.Length; slot++)
                    AssignRole(slot, options.OpponentPool[(slot + offset + round / fighters.Length - 1) % options.OpponentPool.Length]);
            float baseAngle = options.Session || options.InteractiveLayout ? Mathf.PI / 3 : (float)layout.NextDouble() * Mathf.PI;
            // Detach every grip before moving any of the bodies it might be connected to.
            foreach (Fighter fighter in fighters)
                fighter.PrepareForRoundReset();
            stage.ResetMotion();
            for (int i = 0; i < fighters.Length; i++)
            {
                var (position, facing) = stage.Spawn(spawnOrder[i], fighters.Length, baseAngle);
                fighters[i].Reset(Center + position, facing);
                for (int j = 0, index = 0; j < fighters.Length; j++)
                    if (i != j)
                        rivals[i, index++] = j;
                for (int j = fighters.Length - 2; j > 0; j--)
                {
                    int swap = layout.Next(j + 1);
                    (rivals[i, j], rivals[i, swap]) = (rivals[i, swap], rivals[i, j]);
                }
            }
            foreach (var prop in props)
            {
                if (prop.managed || !prop.body)
                    continue;
                prop.body.gameObject.SetActive(true);
                prop.body.position = prop.position;
                prop.body.rotation = prop.rotation;
                prop.body.linearVelocity = Vector3.zero;
                prop.body.angularVelocity = Vector3.zero;
            }
            stage.ResetProps();
            Recovery?.Reset(spawnOrder[0]);
            Physics.SyncTransforms();
            if (humans != null)
                foreach (ICommandSource source in humans)
                    source?.Clear();
            for (int i = 0; i < brains.Length; i++)
            {
                // En evolve, las CPU brawler sortean sus ataques con la semilla de la ronda, igual en todas las arenas.
                if (setup.HasValue && brains[i] != null)
                    brains[i] = new BrawlerBot(this, fighters[i], BrawlerBot.LevelOf(roles[i]), Genetic.Schedule.Hash(setup.Value.Seed, 17, i));
                brains[i]?.Reset();
            }
            for (int i = 0; i < controllers.Length; i++)
            {
                // El asiento 0 de evolve ya recibió su genoma y su semilla con SetGenome.
                if (setup.HasValue && i == 0)
                    continue;
                controllers[i]?.Reset(setup.HasValue ? Genetic.Schedule.Hash(setup.Value.Seed, 13, i) : ControllerSeed(i));
                tossers[i]?.Reset();
            }
            if (jaguar)
                jaguar.StartRound();
            miniZero?.Reset(unchecked(options.Seed + round * 1087));
            miniZeroV2?.Reset(unchecked(options.Seed + round * 1087));
            miniZeroV3?.Reset(unchecked(options.Seed + round * 1087));
            miniZeroEdge?.Reset(unchecked(options.Seed + round * 1087));
            nextRound = 0;
            potential = Potential();
            wonPreviousRound = false;
            Record("round_start", -1);
            RecordLayout();
            RecordPropSamples();
        }

        public void Prepare(int manualSlot = -1)
        {
            // Play sessions keep everyone moving after the round is decided, so the winner can celebrate.
            if (Finished && !options.Session || options.Smoke)
                return;
            if ((Tick - roundStart) % DecisionPeriod != 0)
                return;
            ShapeReward(false);
            if (jaguar)
                jaguar.Look();
            for (int i = 0; i < fighters.Length; i++)
            {
                if (fighters[i].Eliminated || i == manualSlot)
                    continue;

                if (i == 0 && Recovery != null && options.EdgeScript)
                    Command(i, Recovery.Reference());
                else if (replay != null)
                    Command(i, replay.Read(Tick - roundStart, i, options.ReplayAgent));
                else if (UsesAgent(i))
                {
                    ApplyDuelPotential(i, false);
                    agents[i].RequestDecision();
                }
                else if (roles[i] == JaguarBrain.Role && !IsHuman(i))
                    Command(i, jaguar.Decide(i));
                else if (controllers[i] != null && !IsHuman(i))
                    Command(i, GeneticCommand(i, (Tick - roundStart) / DecisionPeriod));
                else
                    Command(i, IsHuman(i) ? humans[i].Read() : Bot(i));
            }
        }

        // The lobby: every fighter keeps to its place and the stage stays still (no wind, drifting boats or turning floors,
        // only cloth and lights).
        internal Vector3[] Places;

        public void Apply(float dt)
        {
            if (Places == null)
                stage.Step(dt);
            else
                stage.FollowHost(stage.Clock + dt, dt);
            if (Finished && !options.Session)
                return;
            miniZeroEdge?.ObserveApplied(this);
            Recovery?.ApplyImpulse();
            foreach (Fighter fighter in fighters)
            {
                fighter.Step(dt);
                if (Places != null)
                {
                    Vector3 back = Vector3.ProjectOnPlane(Places[fighter.Slot] - fighter.Position, Vector3.up);
                    for (int i = 0; i < 6 && !fighter.Eliminated; i++)
                        fighter.BodyAt(i).AddForce(back * 60, ForceMode.Acceleration);
                    continue;
                }
                if (!fighter.Eliminated && FanStrength > 0)
                    fighter.ApplyFan(FanCenter, FanDirection, FanStrength);
                // Sudden death ends with the round: the winner keeps celebrating instead of being blown off.
                if (!Finished && !fighter.Eliminated && Pressure > 0)
                {
                    Vector3 outward = Vector3.ProjectOnPlane(fighter.Position - Center, Vector3.up);
                    outward = outward.sqrMagnitude > .01f ? outward.normalized : Vector3.right;
                    fighter.BodyAt(0).AddForce(outward * (Pressure * 16), ForceMode.Acceleration);
                }
            }
            TrackPropMotion();
        }

        public void Resolve(float dt)
        {
            if (Finished)
            {
                Tick++;
                // After the result, play sessions still clear fighters that fall away, for the show only.
                if (options.Session)
                    foreach (Fighter fighter in fighters)
                        if (!fighter.Eliminated && stage.IsOut(fighter.Position))
                        {
                            Vector3 where = fighter.Position;
                            foreach (Fighter other in fighters)
                                other.ReleaseFrom(fighter);
                            // -3 marks a fall after the result, so stats do not count it as a mistake.
                            Notify("fell", fighter.Slot, -3, where);
                            fighter.Eliminate();
                        }
                if (!options.Evaluate && !options.Evolve && !options.Smoke && !options.ManualRounds &&
                    (nextRound += dt) >= (options.Session ? 2.5f : 0))
                    Reset();
                return;
            }

            foreach (var hit in impacts)
            {
                if (hit.prop && thrownProps.TryGetValue(hit.prop, out PropFlight flight))
                    flight.HitSlots |= 1 << hit.rival.Slot;
                else if (hit.prop && heldProps.TryGetValue(hit.prop, out HeldProp held))
                    held.CanHitAt[hit.rival.Slot] = Tick + HeldHitCooldownTicks;
                hit.rival.ApplyHit(hit.attacker, hit.type, hit.direction, hit.airborne, hit.impulse, hit.stagger, hit.prop);
            }
            impacts.Clear();
            Tick++;

            foreach (var prop in props)
            {
                if (!prop.body || !prop.body.gameObject.activeSelf || !stage.IsOut(prop.body.position))
                    continue;
                foreach (Fighter fighter in fighters)
                    fighter.ReleaseBody(prop.body);
                ForgetProp(prop.body);
                prop.body.gameObject.SetActive(false);
                Notify("prop_lost", -1, -1, prop.body.position);
            }
            if (options.TrackProps && ElapsedTicks % 5 == 0)
                RecordPropSamples();

            int fallen = 0;
            foreach (Fighter fighter in fighters)
                if (!fighter.Eliminated && stage.IsOut(fighter.Position))
                    fallen |= 1 << fighter.Slot;
            int timeoutTicks = Duel != null ? DuelRewards.RoundTicks : Mathf.CeilToInt(options.Timeout / dt);
            bool limit = !options.Session && ElapsedTicks >= timeoutTicks;
            rules.Resolve(fallen, limit);
            DuelFallPenalty.Verdict? verdict = null;
            if (Finished && fallPenalty != null)
            {
                Fighter learner = fighters[0], rival = fighters[1];
                int? credit = (fallen & 1) != 0 ? learner.EjectionCredit(Tick) : null;
                verdict = fallPenalty.Classify(Tick, fallen, Winner, rules.Interrupted, credit, learner.KoTime > 0,
                    rival.Holds(learner, 0) || rival.Holds(learner, 1), options.ChargeDuelFalls && roles[0] == "learn");
            }
            Duel?.Expire();
            float bonus = Duel != null && Winner >= 0 ? Duel.Convert(Winner, fighters[1 - Winner]) : 0;
            bool learnerEnded = rules.Finished || (rules.LastEliminated & 1) != 0;
            if (learnerEnded && !fighters[0].Eliminated)
                ShapeReward(!rules.Interrupted);

            for (int i = 0; i < fighters.Length; i++)
            {
                bool fell = (rules.LastEliminated & (1 << i)) != 0;
                if (fighters[i].Eliminated || !UsesAgent(i) || !(fell || Finished))
                    continue;
                ApplyDuelPotential(i, true);
                agents[i].AddReward(rules.Interrupted && Duel != null ? Duel.TimeoutReward : rules.Reward(i));
                if (i == 0 && verdict.HasValue && verdict.Value.Applied != 0)
                    agents[i].AddReward(verdict.Value.Applied);
                if (bonus != 0 && Winner == i)
                    agents[i].AddReward(bonus);
                if (rules.Interrupted && !fell && Duel == null)
                    agents[i].EpisodeInterrupted();
                else
                    agents[i].EndEpisode();
            }

            foreach (Fighter fighter in fighters)
            {
                if ((rules.LastEliminated & (1 << fighter.Slot)) == 0)
                    continue;
                // Para el fitness: cayó y cuántos rivales seguían arriba en ese momento.
                Genetic.RoundResult fallStats = stats[fighter.Slot];
                if (fallStats != null)
                {
                    fallStats.Fell = true;
                    foreach (Fighter other in fighters)
                        if (other != fighter && !other.Eliminated && (rules.LastEliminated & (1 << other.Slot)) == 0)
                            fallStats.RivalsStanding++;
                }
                int credited = fighter.EjectionCredit(Tick);
                // Si lo tocaron varios, el bono va al último que lo tocó; el registro conserva el -2 de ambiguo.
                int bonusCredit = credited == -2 ? fighter.LastToucher(Tick) : credited;
                foreach (Genetic.CombatTracker tracker in combat)
                    tracker?.Eliminated(fighter.Slot, bonusCredit, Tick);
                foreach (Fighter survivor in fighters)
                    survivor.ReleaseFrom(fighter);
                Vector3 where = fighter.Position;
                Record("elimination", fighter.Slot, credited);
                Notify("fell", fighter.Slot, fighter.LastToucher(Tick), where);
                fighter.Eliminate();
            }

            if (Finished && !wonPreviousRound)
            {
                wonPreviousRound = true;
                string outcome = rules.Interrupted ? "timeout" : Winner < 0 ? "draw" : "winner";
                Record(outcome, Winner);
                Duel?.RoundFinished(Winner, rules.Interrupted, fallen, spawnOrder[0], roles[1], roundDecisions, verdict);
                if (Academy.IsInitialized && Academy.Instance.IsCommunicatorOn)
                {
                    var metrics = Academy.Instance.StatsRecorder;
                    metrics.Add("GangFight/Timeout", rules.Interrupted ? 1 : 0);
                    metrics.Add("GangFight/RoundSeconds", (Tick - roundStart) * dt);
                    if (!options.SelfPlay)
                        metrics.Add("GangFight/LearnerWin", Winner == 0 ? 1 : 0);
                }
            }
            Recovery?.Resolve();
        }

        internal void UpdateVisuals(float dt)
        {
            if (looks == null)
                return;
            foreach (FighterLook look in looks)
                look.Update(dt);
        }

        private FighterCommand Bot(int slot)
        {
            string role = roles[slot];
            if (brains[slot] != null && role.StartsWith("brawler", StringComparison.Ordinal))
                return brains[slot].Think();
            if (role == "alphatemp" || role == "minizero-edge-policy")
                return miniZeroEdge.Read(this, slot, 0);
            if (role == "minizero-v3-policy")
                return miniZeroV3.Read(this, slot, 0);
            if (role == "minizero-v2-policy")
                return miniZeroV2.Read(this, slot, 0);
            if (role == "minizero" || role == "minizero-policy" || role == "minizero-random")
                return miniZero.Read(this, slot, role == "minizero-random" ? -1 : role == "minizero-policy" ? 0 : options.ZeroSimulations);
            if (role == "passive")
                return default;
            if (role == "random")
                return new FighterCommand(botRandom.Next(-1, 2), botRandom.Next(-1, 2), (FighterButtons)botRandom.Next(64));

            Fighter fighter = fighters[slot];
            Fighter target = null;
            float distance = float.PositiveInfinity;
            foreach (Fighter rival in fighters)
            {
                if (rival == fighter || rival.Eliminated)
                    continue;
                float squared = (rival.Position - fighter.Position).sqrMagnitude;
                if (squared >= distance)
                    continue;
                target = rival;
                distance = squared;
            }

            if (target == null)
                return default;
            Vector3 move = target.Position - fighter.Position;
            FighterButtons buttons = 0;
            if (role == "edge")
            {
                Vector3 center = Center - fighter.Position;
                if (fighter.LeftGrip || fighter.RightGrip)
                {
                    Vector3 edge = target.Position - Center;
                    move = edge.sqrMagnitude > .5f ? edge : -center;
                    if (Mathf.Max(Mathf.Abs(center.x), Mathf.Abs(center.z)) < HalfSize - .9f)
                        buttons |= FighterButtons.LeftGrip | FighterButtons.RightGrip;
                    else
                        move = center;
                }
                else if (Mathf.Max(Mathf.Abs(center.x), Mathf.Abs(center.z)) > HalfSize - .78f)
                    move = center;
                else if (distance < 1.95f)
                    buttons |= FighterButtons.LeftGrip | FighterButtons.RightGrip;
            }
            int beat = ((Tick - roundStart) / DecisionPeriod) % 36;
            if (distance < 1.65f)
            {
                if (beat == 0)
                    buttons |= FighterButtons.Kick;
                if (beat == 12 && distance < 1.1f)
                    buttons |= FighterButtons.Headbutt;
                if (beat == 24 && role == "chase")
                    buttons |= FighterButtons.LeftGrip;
            }
            return new FighterCommand(Math.Abs(move.x) > .20f ? Math.Sign(move.x) : 0,
                Math.Abs(move.z) > .20f ? Math.Sign(move.z) : 0, buttons);
        }

        private bool UsesAgent(int i) =>
            agents[i] && (roles[i] == "learn" || FighterAgent.IsModelRole(roles[i]));

        private float Parameter(string key, float defaultValue) =>
            options.Learning ? Academy.Instance.EnvironmentParameters.GetWithDefault(key, defaultValue) : defaultValue;

        private float Potential()
        {
            Vector3 p = fighters[1].Position - Center;
            return Mathf.Clamp01(Mathf.Max(Mathf.Abs(p.x), Mathf.Abs(p.z)) / HalfSize);
        }

        private void ApplyDuelPotential(int slot, bool terminal)
        {
            if (Duel == null)
                return;
            float reward = Duel.Shape(slot, terminal);
            if (reward != 0)
                agents[slot].AddReward(reward);
        }

        private void ShapeReward(bool terminal)
        {
            if (!options.Shaping || fighters[0].Eliminated)
                return;
            float next = terminal ? 0 : Potential();
            if (Tick > roundStart)
                agents[0].AddReward(.10f * (Gamma * next - potential));
            potential = next;
        }

        internal Action<int, FighterCommand> CommandObserver;
        internal void Command(int slot, FighterCommand command)
        {
            if (ControlsLocked)
                command = default;
            // The victory pose opens both hands, so a winner hanging from the edge keeps playing instead of
            // dropping off the stage during the celebration.
            if (Finished && options.Session && slot == Winner && !fighters[slot].Hanging)
            {
                // Victory pose: arms up and a little hop now and then.
                int beat = (Tick - roundStart) % 60;
                command = new FighterCommand(0, 0, FighterButtons.RaiseArms | (beat < 4 ? FighterButtons.Jump : 0));
            }
            // Observers (MiniZero's control history) see the command the fighter actually receives.
            CommandObserver?.Invoke(slot, command);
            fighters[slot].SetCommand(command);
            if (roles[slot] == "learn")
            {
                learnerDecisions++;
                roundDecisions++;
                if (Duel != null && (roundDecisions % 128) == 0)
                    RecordDuelProgress();
            }
            if (options.RecordCommands)
            {
                Vector3 position = fighters[slot].Position - Center;
                output($"{{\"type\":\"command\",\"arena\":{Root.GetInstanceID()},\"round\":{round}," +
                    $"\"combat_version\":{FighterCommand.CombatVersion},\"elapsed_ticks\":{Tick - roundStart},\"slot\":{slot}," +
                    $"\"x\":{command.X},\"z\":{command.Z},\"buttons\":{(int)command.Buttons}," +
                    FormattableString.Invariant($"\"position\":[{position.x:R},{position.y:R},{position.z:R}]}}"));
            }
        }

        internal void RecordMiniZero(int slot, int action, int simulations, int nodes, double milliseconds, string modelHash)
        {
            output?.Invoke(FormattableString.Invariant(
                $"{{\"type\":\"minizero_decision\",\"round\":{round},\"elapsed_ticks\":{ElapsedTicks},\"slot\":{slot},\"action\":{action},\"simulations\":{simulations},\"expanded_nodes\":{nodes},\"milliseconds\":{milliseconds:R},\"model_sha256\":\"{modelHash}\"}}"));
        }

        internal void CancelPlayerInput(int slot)
        {
            if (IsHuman(slot))
                humans[slot].Clear();
        }

        internal void QueueImpact(Fighter attacker, Fighter rival, string type, Vector3 direction, bool airborne,
            float impulse, float stagger, Rigidbody prop = null)
        {
            if (Finished)
                return;

            // A prop can touch multiple limbs in one physics step. Keep the strongest contact for that fighter.
            var hit = (attacker, rival, type, direction, airborne, impulse, stagger, prop);
            if (prop)
                for (int i = 0; i < impacts.Count; i++)
                {
                    if (impacts[i].prop != prop || impacts[i].rival != rival)
                        continue;
                    if (impulse > impacts[i].impulse)
                        impacts[i] = hit;
                    return;
                }
            impacts.Add(hit);
        }

        internal void RecordImpact(string type, int slot, int other, bool airborne, float impulse,
            float before, float after, bool knockout, Rigidbody prop = null)
        {
            if (slot >= 0 && slot < stats.Length && stats[slot] != null && type.EndsWith("_hit", StringComparison.Ordinal))
            {
                Genetic.RoundResult s = stats[slot];
                s.Hits++;
                if (airborne)
                    s.AirHits++;
                if (type.StartsWith("punch_", StringComparison.Ordinal))
                    s.Punches++;
                else if (type == "kick_hit")
                    s.Kicks++;
                else if (type == "headbutt_hit")
                    s.Headbutts++;
            }
            string propDetails = "";
            if (options.TrackProps && prop)
            {
                propDetails = $",{PropFields(PropIndex(prop))}";
                propDetails += thrownProps.TryGetValue(prop, out var flight)
                    ? $",\"throw_id\":{flight.ReleaseTick - roundStart}"
                    : ",\"held\":true";
            }
            output?.Invoke(FormattableString.Invariant(
                $"{{\"type\":\"{type}\",\"arena\":{Root.GetInstanceID()},\"round\":{round},\"tick\":{Tick},\"elapsed_ticks\":{Tick - roundStart},\"slot\":{slot},\"other\":{other},\"airborne\":{(airborne ? "true" : "false")},\"impulse\":{impulse:R},\"stagger_before\":{before:R},\"stagger_after\":{after:R},\"ko\":{(knockout ? "true" : "false")}{propDetails}}}"));
            if (Happened != null)
                Happened(new ArenaEvent(type, slot, other, PositionOf(other >= 0 ? other : slot), impulse, knockout, airborne));
        }

        internal void RecordPropGrab(Rigidbody body, int slot, int hand, bool alreadyHeld)
        {
            if (!options.TrackProps)
                return;
            int prop = PropIndex(body);
            if (prop < 0)
                return;
            int mask = PropHeldMask(body);
            int previous = alreadyHeld ? mask : mask & ~(1 << slot);
            RecordProp("prop_grab", prop, slot, -1, $"\"hand\":{hand},\"held_mask_before\":{previous}");
        }

        private int PropHeldMask(Rigidbody body)
        {
            int mask = 0;
            foreach (Fighter fighter in fighters)
                if (fighter.HoldsBody(body))
                    mask |= 1 << fighter.Slot;
            return mask;
        }

        private string PropFields(int index)
        {
            string kind = props[index].kind switch { PropKind.Box => "box", PropKind.Jug => "jug", _ => "other" };
            return $"\"prop_id\":{index},\"prop_kind\":\"{kind}\"";
        }

        private void RecordPropSamples()
        {
            if (!options.TrackProps)
                return;
            for (int i = 0; i < props.Count; i++)
            {
                Rigidbody body = props[i].body;
                if (!body || !body.gameObject.activeInHierarchy)
                    continue;
                Vector3 point = body.worldCenterOfMass - Center;
                string details = FormattableString.Invariant($"\"position\":[{point.x:R},{point.y:R},{point.z:R}],\"held_mask\":{PropHeldMask(body)}");
                RecordProp("prop_sample", i, -1, -1, details);
            }
        }

        private void RecordProp(string type, int prop, int slot, int other, string details) =>
            output?.Invoke($"{{\"type\":\"{type}\",\"arena\":{Root.GetInstanceID()},\"round\":{round},\"tick\":{Tick}," +
                $"\"elapsed_ticks\":{ElapsedTicks},\"slot\":{slot},\"other\":{other},{PropFields(prop)},{details}}}");

        internal void RecordDuelProgress()
        {
            if (Duel != null && !Finished && roundDecisions > 0)
                Duel.RoundProgress(spawnOrder[0], roles[1], roundDecisions);
        }

        internal int TakeLearnerDecisions()
        {
            int count = learnerDecisions;
            learnerDecisions = 0;
            return count;
        }

        private void RecordLayout()
        {
            if (output != null)
                output($"{{\"type\":\"layout\",\"arena\":{Root.GetInstanceID()},\"round\":{round}," +
                    $"\"order\":[{string.Join(",", spawnOrder)}]}}");
        }

        public void Record(string type, int slot, int other = -1)
        {
            // "ko" llega con la víctima en slot y el atacante en other; "throw" con el lanzador y el lanzado.
            if (type == "ko" || type == "throw")
                foreach (Genetic.CombatTracker tracker in combat)
                    if (type == "ko")
                        tracker?.Ko(slot, other, Tick);
                    else
                        tracker?.Throw(slot, other, Tick);
            if (slot >= 0 && slot < stats.Length && stats[slot] != null)
            {
                Genetic.RoundResult s = stats[slot];
                switch (type)
                {
                    case "grab_left":
                    case "grab_right": s.Grabs++; break;
                    case "throw": s.Throws++; break;
                    case "jump": s.Jumps++; break;
                    case "elimination" when other == -1: s.SelfEjection = true; break;
                }
            }
            if (output != null)
                output($"{{\"type\":\"{type}\",\"arena\":{Root.GetInstanceID()},\"round\":{round}," +
                    $"\"tick\":{Tick},\"elapsed_ticks\":{Tick - roundStart},\"slot\":{slot},\"other\":{other}}}");
            if (Happened != null)
                Happened(new ArenaEvent(type, slot, other, PositionOf(slot)));
        }

        private Vector3 PositionOf(int slot) => slot >= 0 && slot < fighters.Length ? fighters[slot].Position : Center;

        // Presentation-only events: they never reach the event log.
        internal void Notify(string type, int slot, int other, Vector3 position, float impulse = 0) =>
            Happened?.Invoke(new ArenaEvent(type, slot, other, position, impulse));

        // ---------- Network play ----------
        private Rigidbody[] netBodies;

        // Every rigidbody of this arena in hierarchy order: the same list on two computers that built the same match.
        internal Rigidbody[] NetBodies => netBodies ??= Root.GetComponentsInChildren<Rigidbody>(true);

        // A fingerprint of that list, so two builds with different stages refuse to pair their bodies.
        internal uint NetBodyHash()
        {
            uint hash = 2166136261;
            foreach (Rigidbody body in NetBodies)
                foreach (char c in body.name)
                    hash = (hash ^ c) * 16777619;
            return (hash ^ (uint)NetBodies.Length) * 16777619;
        }

        // An event the host saw, played on the joining computer for its sounds, sparks and camera shakes.
        internal void Replay(ArenaEvent e) => Happened?.Invoke(e);

        // The joining computer shows the host's result instead of resolving falls itself.
        internal void MirrorRules(bool finished, int winner, int remaining) => rules.Restore(remaining, winner, finished);
    }
}
