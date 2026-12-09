using System.Collections.Generic;
using System.IO;
using System.Linq;
using Newtonsoft.Json;
using Newtonsoft.Json.Converters;
using Newtonsoft.Json.Serialization;

namespace GangFight.Genetic
{
    public enum Tri { Any = 0, Yes = 1, No = 2 }

    public enum RelDir { None, Forward, Back, Left, Right, ForwardLeft, ForwardRight }

    public sealed class ManeuverStep
    {
        public RelDir Dir;
        public int Buttons;   // Máscara de FighterButtons, 0..63.
        public int Duration = 1; // Decisiones, 1..6.

        public ManeuverStep Clone() => new ManeuverStep { Dir = Dir, Buttons = Buttons, Duration = Duration };
    }

    public sealed class Maneuver
    {
        public bool Active;
        public float Priority = .5f, DistMin, DistMax = 4, EdgeThreshold = 1, Probability;
        public Tri Airborne, RivalKo, NearEdge, Gripping;
        public int Cooldown;
        public List<ManeuverStep> Steps = new List<ManeuverStep>();

        public Maneuver Clone()
        {
            var copy = (Maneuver)MemberwiseClone();
            copy.Steps = Steps.Select(step => step.Clone()).ToList();
            return copy;
        }

        public static Maneuver Empty() => new Maneuver { Steps = { new ManeuverStep() } };
    }

    public sealed class Genome
    {
        public const int Version = 1, ManeuverSlots = 8, MaxSteps = 10;

        [JsonProperty("version")] private int fileVersion = Version;
        public float[] Base;
        public Maneuver[] Maneuvers;
        /// <summary>
        /// Al cargar a un rival con las dos manos, cede el control a la rutina de cargar y lanzar de la CPU difícil
        /// (BrawlerBot). Los genomas viejos no la traen y juegan como siempre.
        /// </summary>
        public bool CpuToss;

        private static readonly JsonSerializerSettings Settings = new JsonSerializerSettings
        {
            ContractResolver = new DefaultContractResolver { NamingStrategy = new SnakeCaseNamingStrategy() },
            Converters = { new StringEnumConverter() },
            ObjectCreationHandling = ObjectCreationHandling.Replace,
        };

        public float Get(int index) => Base[index];

        public Genome Clone() => new Genome
        {
            Base = (float[])Base.Clone(),
            Maneuvers = Maneuvers.Select(maneuver => maneuver.Clone()).ToArray(),
            CpuToss = CpuToss,
        };

        public static Genome Seed(bool edge) => new Genome
        {
            Base = GeneTable.Base.Select(spec => edge ? spec.Edge : spec.Chase).ToArray(),
            Maneuvers = Enumerable.Range(0, ManeuverSlots).Select(_ => Maneuver.Empty()).ToArray(),
        };

        public string ToJson() => JsonConvert.SerializeObject(this, Formatting.None, Settings);

        /// <summary>Huella del genoma completo: dos genomas con la misma huella juegan exactamente igual.</summary>
        public string Fingerprint()
        {
            using var sha = System.Security.Cryptography.SHA256.Create();
            byte[] hash = sha.ComputeHash(System.Text.Encoding.UTF8.GetBytes(ToJson()));
            return System.BitConverter.ToString(hash, 0, 12).Replace("-", "");
        }

        internal static JsonSerializerSettings JsonSettings => Settings;

        public static Genome FromJson(string json, string sourceName)
        {
            Genome genome;
            try
            {
                genome = JsonConvert.DeserializeObject<Genome>(json, Settings);
            }
            catch (JsonException error)
            {
                throw new InvalidDataException($"Genoma inválido en {sourceName}: {error.Message}", error);
            }
            Validate(genome, sourceName);
            return genome;
        }

        internal static void Validate(Genome genome, string sourceName)
        {
            if (genome == null)
                throw new InvalidDataException($"Genoma vacío en {sourceName}.");
            if (genome.fileVersion != Version)
                throw new InvalidDataException(
                    $"{sourceName} tiene un genoma versión {genome.fileVersion}; se esperaba la versión {Version}.");
            if (genome.Base == null || genome.Base.Length != GeneTable.Base.Length)
                throw new InvalidDataException($"{sourceName} debe tener {GeneTable.Base.Length} genes base.");
            if (genome.Maneuvers == null || genome.Maneuvers.Length != ManeuverSlots ||
                genome.Maneuvers.Any(m => m?.Steps == null || m.Steps.Count < 1 || m.Steps.Count > MaxSteps))
                throw new InvalidDataException(
                    $"{sourceName} debe tener {ManeuverSlots} maniobras de 1 a {MaxSteps} pasos.");
        }
    }
}
