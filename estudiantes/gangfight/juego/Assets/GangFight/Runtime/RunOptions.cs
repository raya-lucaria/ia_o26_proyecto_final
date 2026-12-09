using System;
using System.Globalization;
using System.Linq;

namespace GangFight
{
    internal enum DuelRewardProfile { Control, Tiempo, Lanzamiento, Completa }

    public sealed class RunOptions
    {
        internal static readonly float DefaultHalfSize = 5f * MathF.Sqrt(1.5f);
        internal const float DefaultThrowMultiplier = 1.2f;
        internal const float DefaultBrawlThrowMultiplier = 1.08f;
        internal static readonly string[] StageIds = { "plataforma", "coliseo", "azotea", "trajineras", "templo", "cenote", "volcan", "barranca", "itam" };
        public bool Session, SelfPlay, Evaluate, Smoke, Shaping, RecordCommands;
        // Full brawler physics (scenery grips, hanging, climbing, wobble, overhead throws). Always on when playing.
        public bool Brawl;
        // The play session decides when a finished round restarts.
        public bool ManualRounds;
        public string Stage = "plataforma";
        internal bool ImmediateGripCleanup;
        public int Fighters = 2, Arenas = 1, Seed = 41;
        internal int ObservationVersion = 4;
        internal DuelRewardProfile? DuelProfile;
        internal float DuelGamma = .995f, DuelTimeoutPenalty = -.75f;
        internal float ActivePotential = .02f, KoPotential = .06f, ActiveConversion = .04f, KoConversion = .08f;
        internal string DuelLog;
        internal bool TrackDuelFalls, ChargeDuelFalls, EdgeScript;
        internal string EdgeRecovery;
        internal float EdgeInset, EdgeSpeed, EdgeImpulse;
        internal int EdgeImpulseTick;
        internal int? PlacementSeed;
        internal int PerturbedProp = -1;
        internal bool TrackProps;
        internal string FrameDirectory;
        internal int FrameWidth = 960, FrameHeight = 540;
        public int ZeroSimulations = 32;
        public float HalfSize = DefaultHalfSize, FanStrength, Timeout = 60;
        public float SpawnRadius = 1.85f;
        private float? throwMultiplier;
        public float ThrowMultiplier
        {
            get => throwMultiplier ?? (Brawl ? DefaultBrawlThrowMultiplier : DefaultThrowMultiplier);
            set => throwMultiplier = value;
        }
        public string[] Roles = Array.Empty<string>();
        public string[] OpponentPool = Array.Empty<string>();
        public string EventFile, ReplayFile;
        public bool ReplayAgent, InteractiveLayout;
        public int ReplayRound, SeatOffset;
        public bool BrawlSmoke;
        // Algoritmo genético (--gf-mode evolve): corrida pausable y reanudable en results/<RunId>.
        public bool Evolve, Resume;
        public int Population = 32, Generations = 400, Rounds = 8, Phase1Max = 120, Plateau = 25;
        public string RunId, ResultsDir = "results";
        public string[] SeedGenomes = Array.Empty<string>();
        // Cuatro roles rivales para el calendario del genético; vacío usa chase, edge, random y passive.
        public string[] Rivals = Array.Empty<string>();
        // Fusión con la CPU difícil: los genomas sembrados cargan y lanzan con su rutina (Genome.CpuToss).
        public bool CpuToss;
        // El último de los cuatro rivales solo aparece en su duelo y en un trío (Schedule.Cycle).
        public bool SparseLast;
        // Gimnasio de entrenamiento propio (Runtime/Dojo): simula sin ML-Agents y con la física completa de pelea.
        public bool Dojo;
        public bool Learning => !Session && !Evaluate && !Smoke && !BrawlSmoke && !Evolve && !Dojo;

        /// <summary>Copia con otros roles: en evolve cada arena tiene fijos sus rivales.</summary>
        internal RunOptions WithRoles(string[] roles)
        {
            var copy = (RunOptions)MemberwiseClone();
            copy.Roles = (string[])roles.Clone();
            copy.Fighters = roles.Length;
            return copy;
        }

        internal static RunOptions Parse(string[] args, bool inPlayScene)
        {
            var options = new RunOptions();
            string mode = Read(args, "--gf-mode", inPlayScene ? "play" : "passive");
            options.Session = mode == "play";
            options.Evaluate = mode == "evaluate";
            options.Smoke = mode == "smoke";
            options.BrawlSmoke = mode == "brawlsmoke";
            options.Dojo = mode == "dojo";
            options.SelfPlay = mode == "selfplay";
            options.Evolve = mode == "evolve";
            options.EventFile = Read(args, "--gf-events");
            options.ReplayFile = Read(args, "--gf-replay");
            options.ReplayAgent = Array.IndexOf(args, "--gf-replay-agent") >= 0;
            options.InteractiveLayout = options.ReplayFile != null;
            options.SeatOffset = Integer(args, "--gf-seat-offset", 0, 0, 3);
            options.ReplayRound = Integer(args, "--gf-replay-round", 0, 0, int.MaxValue);
            options.RecordCommands = Array.IndexOf(args, "--gf-record-commands") >= 0;
            options.Shaping = Array.IndexOf(args, "--gf-shaping") >= 0;
            options.Seed = Integer(args, "--gf-seed", 41, int.MinValue, int.MaxValue);
            options.ObservationVersion = Integer(args, "--gf-observations", 4, 4, 6);
            string profile = Read(args, "--gf-duel-reward");
            options.DuelProfile = profile switch
            {
                null => null,
                "control" => DuelRewardProfile.Control,
                "tiempo" => DuelRewardProfile.Tiempo,
                "lanzamiento" => DuelRewardProfile.Lanzamiento,
                "completa" => DuelRewardProfile.Completa,
                _ => throw new ArgumentException($"Perfil de recompensa desconocido: {profile}.")
            };
            options.DuelGamma = Number(args, "--gf-duel-gamma", options.DuelGamma, .001f, 1);
            options.DuelTimeoutPenalty = Number(args, "--gf-duel-timeout-penalty", options.DuelTimeoutPenalty, -1, 0);
            options.ActivePotential = Number(args, "--gf-duel-active-potential", options.ActivePotential, 0, 1);
            options.KoPotential = Number(args, "--gf-duel-ko-potential", options.KoPotential, 0, 1);
            options.ActiveConversion = Number(args, "--gf-duel-active-conversion", options.ActiveConversion, 0, 1);
            options.KoConversion = Number(args, "--gf-duel-ko-conversion", options.KoConversion, 0, 1);
            options.DuelLog = Read(args, "--gf-duel-log");
            options.ChargeDuelFalls = Array.IndexOf(args, "--gf-charge-duel-falls") >= 0;
            options.TrackDuelFalls = options.ChargeDuelFalls || Array.IndexOf(args, "--gf-track-duel-falls") >= 0;
            options.EdgeRecovery = Read(args, "--gf-edge-recovery");
            options.EdgeScript = Array.IndexOf(args, "--gf-edge-script") >= 0;
            options.EdgeInset = Number(args, "--gf-edge-inset", .1f, -.5f, 1.5f);
            options.EdgeSpeed = Number(args, "--gf-edge-speed", 1.6f, 0, 6);
            options.EdgeImpulse = Number(args, "--gf-edge-impulse", 1.2f, 0, 6);
            options.EdgeImpulseTick = Integer(args, "--gf-edge-impulse-tick", 0, 0, 20);
            if (Array.IndexOf(args, "--gf-placement-seed") >= 0)
                options.PlacementSeed = Integer(args, "--gf-placement-seed", 0, int.MinValue, int.MaxValue);
            options.PerturbedProp = Integer(args, "--gf-perturb-prop-id", -1, 0, 2);
            options.TrackProps = Array.IndexOf(args, "--gf-track-props") >= 0;
            options.FrameDirectory = Read(args, "--gf-frame-dir");
            options.FrameWidth = Integer(args, "--gf-frame-width", options.FrameWidth, 320, 1920);
            options.FrameHeight = Integer(args, "--gf-frame-height", options.FrameHeight, 180, 1080);
            options.Arenas = Integer(args, "--gf-arenas", options.Evolve ? 8 : 1, 1, options.Dojo ? 64 : 8);
            options.Timeout = Number(args, "--gf-timeout", options.Evolve ? 30 : 60, 1, 600);
            options.HalfSize = Number(args, "--gf-half-size", DefaultHalfSize, 2.7f, 8);
            options.SpawnRadius = Number(args, "--gf-spawn-radius", options.SpawnRadius, .5f, 3.84f);
            options.FanStrength = Number(args, "--gf-fan", options.Session || options.InteractiveLayout ? 6 : 0, 0, 18);
            options.Stage = Read(args, "--gf-stage", "plataforma");
            if (Array.IndexOf(StageIds, options.Stage) < 0)
                throw new ArgumentException($"Escenario desconocido: {options.Stage}. Usa {string.Join(", ", StageIds)}.");
            if (options.PerturbedProp >= 0 && (options.Stage != "cenote" || !options.PlacementSeed.HasValue))
                throw new ArgumentException("--gf-perturb-prop-id requiere Cenote y --gf-placement-seed.");
            options.Brawl = options.Session || options.BrawlSmoke || options.Dojo || Array.IndexOf(args, "--gf-brawl") >= 0;
            options.ThrowMultiplier = Number(args, "--gf-throw-multiplier", options.ThrowMultiplier, 1, 3);
            if (options.Shaping && mode != "passive")
                throw new ArgumentException("--gf-shaping requiere --gf-mode passive.");

            switch (mode)
            {
                case "play":
                    options.Roles = new[] { "keyboard" }.Concat(
                        Read(args, "--gf-opponents", "passive").Split(',')).ToArray();
                    break;
                case "smoke":
                    options.Roles = new[] { "passive", "passive", "passive", "passive" };
                    options.Arenas = 2;
                    break;
                case "brawlsmoke":
                    options.Roles = new[] { "passive", "passive" };
                    break;
                case "dojo":
                    options.Roles = new[] { "dojo", "dojo" };
                    break;
                case "selfplay":
                    options.Roles = new[] { "learn", "learn" };
                    break;
                case "evaluate":
                    options.Roles = Read(args, "--gf-roles", "chase,edge").Split(',');
                    break;
                case "ffa":
                    options.Roles = new[] { "learn" }.Concat(
                        Read(args, "--gf-opponents", "chase,edge").Split(',')).ToArray();
                    options.OpponentPool = Read(args, "--gf-opponent-pool", "").Split(
                        ',', StringSplitOptions.RemoveEmptyEntries);
                    break;
                case "evolve":
                    options.RunId = Read(args, "--gf-run-id");
                    if (string.IsNullOrWhiteSpace(options.RunId))
                        throw new ArgumentException("--gf-mode evolve requiere --gf-run-id.");
                    options.ResultsDir = Read(args, "--gf-results", "results");
                    options.Resume = Array.IndexOf(args, "--gf-resume") >= 0;
                    options.Population = Integer(args, "--gf-population", 32, 2, 1024);
                    options.Generations = Integer(args, "--gf-generations", 400, 1, 100000);
                    options.Rounds = Integer(args, "--gf-rounds", 8, 1, 64);
                    options.Phase1Max = Integer(args, "--gf-phase1", 120, 0, 100000);
                    options.Plateau = Integer(args, "--gf-plateau", 25, 1, 100000);
                    options.SeedGenomes = Read(args, "--gf-seed-genomes", "").Split(',', StringSplitOptions.RemoveEmptyEntries);
                    options.Rivals = Read(args, "--gf-rivals", "").Split(',', StringSplitOptions.RemoveEmptyEntries);
                    options.CpuToss = Array.IndexOf(args, "--gf-cpu-toss") >= 0;
                    options.SparseLast = Array.IndexOf(args, "--gf-sparse-last") >= 0;
                    if (options.Rivals.Length is not (0 or 4) || options.Rivals.Any(role => !ValidRole(role) || role is "keyboard" or "learn" or "genetic"))
                        throw new ArgumentException("--gf-rivals necesita cuatro roles de bots o modelos.");
                    if (options.Rivals.Any(IsMiniZero))
                        throw new ArgumentException("MiniZero solo juega duelos; no sirve como rival en rondas de 3 y 4.");
                    // Cada arena recibe sus rivales fijos al crearse (GangFightGame); este par solo valida el modo.
                    options.Roles = new[] { "genetic", "chase" };
                    break;
                case "passive":
                case "random":
                case "chase":
                case "edge":
                    options.Roles = new[] { "learn", mode };
                    break;
                default:
                    throw new ArgumentException($"Modo desconocido: {mode}.");
            }

            options.ZeroSimulations = Integer(args, "--gf-zero-simulations", 32, 1, 512);
            options.Fighters = options.Roles.Length;
            if (!options.Evolve && (Array.IndexOf(args, "--gf-seed-genomes") >= 0 || Array.IndexOf(args, "--gf-rivals") >= 0))
                throw new ArgumentException("--gf-seed-genomes y --gf-rivals solo existen en --gf-mode evolve.");
            if (options.Roles.Any(role => role == "genetic") && !options.Evolve)
                throw new ArgumentException("El rol genetic sin nombre solo existe en --gf-mode evolve; usa genetic:Nombre.");
            bool zero = options.Roles.Concat(options.OpponentPool).Any(role => IsMiniZero(role) && role != "alphatemp" && role != "minizero-edge-policy");
            if (zero && options.Fighters != 2)
                throw new ArgumentException("MiniZero v1 requiere un duelo de dos luchadores.");
            if (zero && options.Evaluate && options.FanStrength != 0)
                throw new ArgumentException("El benchmark MiniZero v1 requiere --gf-fan 0.");
            if (options.Fighters is < 2 or > 4 || options.Roles.Any(role => !ValidRole(role)))
                throw new ArgumentException("La arena acepta dos a cuatro roles válidos.");
            if (options.Roles.Skip(1).Concat(options.OpponentPool)
                .Any(role => !ValidRole(role) || role == "keyboard" || role == "learn" && !options.SelfPlay) ||
                options.Evaluate && options.Roles[0] is "learn" or "keyboard")
                throw new ArgumentException("Usa bots o modelos en los roles de evaluación y de rivales.");
            if (options.Evaluate || options.Session)
                options.Arenas = 1;
            if (options.Evaluate && string.IsNullOrEmpty(options.EventFile))
                throw new ArgumentException("--gf-mode evaluate requiere --gf-events.");
            if (options.RecordCommands && string.IsNullOrEmpty(options.EventFile))
                throw new ArgumentException("--gf-record-commands requiere --gf-events.");
            if (options.TrackProps && (!options.Evaluate || string.IsNullOrEmpty(options.EventFile)))
                throw new ArgumentException("--gf-track-props requiere --gf-mode evaluate y --gf-events.");
            if (options.FrameDirectory != null && !options.Evaluate)
                throw new ArgumentException("--gf-frame-dir requiere --gf-mode evaluate.");
            if (options.ReplayFile != null && !options.Evaluate)
                throw new ArgumentException("--gf-replay requiere --gf-mode evaluate.");
            if (options.DuelProfile.HasValue && (!options.Brawl || options.Fighters != 2 || options.Shaping ||
                options.Timeout != 45 || options.Stage is not ("plataforma" or "cenote") ||
                mode is not ("evaluate" or "ffa") || mode == "ffa" && options.ObservationVersion != 6))
                throw new ArgumentException("El piloto de recompensas requiere duelo Brawl con reloj de 45 s.");
            if (options.TrackDuelFalls && (options.DuelProfile != DuelRewardProfile.Completa ||
                options.ChargeDuelFalls && mode != "ffa"))
                throw new ArgumentException("El cargo de caídas requiere entrenar con Recompensa completa.");
            if (options.EdgeRecovery != null && (!options.Evaluate || options.Stage != "plataforma" ||
                options.DuelProfile != DuelRewardProfile.Completa || options.EdgeRecovery is not ("free" or "impulse") ||
                options.SeatOffset > 1 || options.Roles[1] != "passive" ||
                (options.EdgeScript && options.Roles[0] != "passive")))
                throw new ArgumentException("El banco requiere una evaluación de duelo en Plataforma con rival pasivo.");
            bool requestsClockPolicy = options.Roles.Concat(options.OpponentPool).Any(ModelRoles.IsClockModel);
            if ((options.ObservationVersion == 6 || (!options.Session && requestsClockPolicy)) && !options.DuelProfile.HasValue)
                throw new ArgumentException("Las observaciones V6 requieren un perfil de recompensas.");
            return options;
        }

        private static bool IsMiniZero(string role) =>
            role is "minizero" or "minizero-policy" or "minizero-random" or "minizero-v2-policy" or "minizero-v3-policy"
                or "alphatemp" or "minizero-edge-policy";

        private static bool ValidRole(string role) => role is
            "keyboard" or "learn" or "dojo" or "passive" or "random" or "chase" or "edge" or "brawler" or "genetic" or
            "brawler:1" or "brawler:2" or "brawler:3" or "minizero" or "minizero-policy" or "minizero-random" or
            "minizero-v2-policy" or "minizero-v3-policy" or "alphatemp" or "minizero-edge-policy" or "jaguar" ||
            ModelRoles.IsModelRole(role) ||
            // Bot de reglas con genes evolucionados: carga Resources/Genomes/<Nombre>.json.
            role.StartsWith("genetic:", StringComparison.Ordinal) && role.Length > 8;

        internal static string Read(string[] args, string key, string fallback = null)
        {
            int index = Array.IndexOf(args, key);
            if (index < 0)
                return fallback;
            if (index + 1 >= args.Length || args[index + 1].StartsWith("--", StringComparison.Ordinal))
                throw new ArgumentException($"Falta el valor de {key}.");
            return args[index + 1];
        }

        private static int Integer(string[] args, string key, int fallback, int min, int max)
        {
            string value = Read(args, key);
            if (value == null)
                return fallback;
            if (!int.TryParse(value, NumberStyles.Integer, CultureInfo.InvariantCulture, out int number) ||
                number < min || number > max)
                throw new ArgumentException($"Valor inválido de {key}: {value}.");
            return number;
        }

        private static float Number(string[] args, string key, float fallback, float min, float max)
        {
            string value = Read(args, key);
            if (value == null)
                return fallback;
            if (!float.TryParse(value, NumberStyles.Float, CultureInfo.InvariantCulture, out float number) ||
                float.IsNaN(number) || number < min || number > max)
                throw new ArgumentException($"Valor inválido de {key}: {value}.");
            return number;
        }
    }
}
