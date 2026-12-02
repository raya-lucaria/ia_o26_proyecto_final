using System;
using System.Globalization;
using System.Linq;

namespace GangFight
{
    public sealed class RunOptions
    {
        internal static readonly float DefaultHalfSize = 5f * MathF.Sqrt(1.5f);
        internal const float DefaultThrowMultiplier = 1.2f;
        internal const float DefaultBrawlThrowMultiplier = 1.1f;
        internal static readonly string[] StageIds = { "plataforma", "coliseo", "azotea", "trajineras", "templo", "cenote", "volcan", "barranca", "itam" };
        public bool Session, SelfPlay, Evaluate, Smoke, Shaping, RecordCommands;
        // Full brawler physics (scenery grips, hanging, climbing, wobble, overhead throws). Always on when playing.
        public bool Brawl;
        // The play session decides when a finished round restarts.
        public bool ManualRounds;
        public string Stage = "plataforma";
        internal bool ImmediateGripCleanup;
        public int Fighters = 2, Arenas = 1, Seed = 41;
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
        public bool Learning => !Session && !Evaluate && !Smoke && !BrawlSmoke;

        internal static RunOptions Parse(string[] args, bool inPlayScene)
        {
            var options = new RunOptions();
            string mode = Read(args, "--gf-mode", inPlayScene ? "play" : "passive");
            options.Session = mode == "play";
            options.Evaluate = mode == "evaluate";
            options.Smoke = mode == "smoke";
            options.BrawlSmoke = mode == "brawlsmoke";
            options.SelfPlay = mode == "selfplay";
            options.EventFile = Read(args, "--gf-events");
            options.ReplayFile = Read(args, "--gf-replay");
            options.ReplayAgent = Array.IndexOf(args, "--gf-replay-agent") >= 0;
            options.InteractiveLayout = options.ReplayFile != null;
            options.SeatOffset = Integer(args, "--gf-seat-offset", 0, 0, 3);
            options.ReplayRound = Integer(args, "--gf-replay-round", 0, 0, int.MaxValue);
            options.RecordCommands = Array.IndexOf(args, "--gf-record-commands") >= 0;
            options.Shaping = Array.IndexOf(args, "--gf-shaping") >= 0;
            options.Seed = Integer(args, "--gf-seed", 41, int.MinValue, int.MaxValue);
            options.Arenas = Integer(args, "--gf-arenas", 1, 1, 8);
            options.Timeout = Number(args, "--gf-timeout", 60, 1, 600);
            options.HalfSize = Number(args, "--gf-half-size", DefaultHalfSize, 2.7f, 8);
            options.SpawnRadius = Number(args, "--gf-spawn-radius", options.SpawnRadius, .5f, 3.84f);
            options.FanStrength = Number(args, "--gf-fan", options.Session || options.InteractiveLayout ? 6 : 0, 0, 18);
            options.Stage = Read(args, "--gf-stage", "plataforma");
            if (Array.IndexOf(StageIds, options.Stage) < 0)
                throw new ArgumentException($"Escenario desconocido: {options.Stage}. Usa {string.Join(", ", StageIds)}.");
            options.Brawl = options.Session || options.BrawlSmoke || Array.IndexOf(args, "--gf-brawl") >= 0;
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
            bool zero = options.Roles.Concat(options.OpponentPool).Any(role => role == "minizero" || role == "minizero-policy" || role == "minizero-random" || role == "minizero-v2-policy" || role == "minizero-v3-policy");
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
            if (options.ReplayFile != null && !options.Evaluate)
                throw new ArgumentException("--gf-replay requiere --gf-mode evaluate.");
            return options;
        }

        private static bool ValidRole(string role) => role is
            "keyboard" or "learn" or "passive" or "random" or "chase" or "edge" or "brawler" or
            "brawler:1" or "brawler:2" or "brawler:3" or "minizero" or "minizero-policy" or "minizero-random" or
            "minizero-v2-policy" or "minizero-v3-policy" ||
            role.StartsWith("model:", StringComparison.Ordinal) && role.Length > 6 ||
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
