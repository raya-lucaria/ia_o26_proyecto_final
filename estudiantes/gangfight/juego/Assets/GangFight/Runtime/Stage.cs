using System;
using System.Collections.Generic;
using UnityEngine;

namespace GangFight
{
    // Lighting, sky and post-processing preset for a stage.
    internal sealed class Ambience
    {
        public Color SkyTop = Visuals.Hex("2E4E8E"), SkyHorizon = Visuals.Hex("F2A57A"), SkyBottom = Visuals.Hex("2A2238");
        public Color SunColor = Visuals.Hex("FFE2B8"), CloudColor = Visuals.Hex("FFD9CF");
        public Vector3 SunDirection = new(.45f, .55f, -.7f);
        public float SunIntensity = 1.7f, SunSize = .03f, Stars, Clouds = .45f, ShadowStrength = .82f;
        // Sky details: shaded cloud undersides, haze toward the sun, the milky way and a moon.
        public Color CloudShade = Visuals.Hex("8C7F99"), MoonColor = Visuals.Hex("E8EEFF");
        public float CloudScale = 1, HorizonGlow = 1, MilkyWay, MoonSize;
        public Vector3 MoonDirection = new(.4f, .5f, .75f);
        public Color AmbientSky = Visuals.Hex("8FA6D6"), AmbientEquator = Visuals.Hex("C99A8C"), AmbientGround = Visuals.Hex("3D3346");
        public float AmbientIntensity = 1;
        // Light bounced off the sunlit ground back onto the shaded sides (cheap global illumination).
        public Color Bounce = Color.black;
        public Color FogColor = Visuals.Hex("D9A08F");
        public float FogDensity = .012f;
        // Environment reflections from a probe captured once the stage is built.
        public float Reflections = 1;
        public Vector3 ProbeOffset = new(0, 1.6f, 0);
        public float Exposure = .1f, Bloom = .55f, BloomThreshold = 1.05f, Saturation = 12, Contrast = 14, Vignette = .26f;
        public float Temperature, Tint;
        public Color BloomTint = Color.white;
        // Cinematic finish: lens dirt under bloom, split toning, a touch of grain and fringe, background blur.
        public float LensDirt = .25f, Grain = .12f, Fringe = .04f, BackgroundBlur, Flares;
        public Color ShadowTone = new(.5f, .5f, .5f), HighlightTone = new(.5f, .5f, .5f);
        public float ToneBalance;
    }

    // Lets the atmosphere find the stage that owns an arena.
    internal sealed class StageMarker : MonoBehaviour
    {
        public Stage Stage;
    }

    // Kinematic bodies that carry fighters: the fighter controller reads this velocity as its floor.
    internal sealed class MovingPlatform : MonoBehaviour
    {
        public Vector3 Velocity, AngularVelocity;
        private Rigidbody body;

        public Vector3 PointVelocity(Vector3 point)
        {
            if (!body)
                body = GetComponent<Rigidbody>();
            Vector3 center = body ? body.position : transform.position;
            return Velocity + Vector3.Cross(AngularVelocity, point - center);
        }

        // Moves the kinematic body to the target pose over one step and records the implied velocity.
        public void MoveTo(Vector3 position, Quaternion rotation, float dt)
        {
            if (!body)
                body = GetComponent<Rigidbody>();
            Velocity = (position - body.position) / dt;
            Quaternion delta = rotation * Quaternion.Inverse(body.rotation);
            delta.ToAngleAxis(out float angle, out Vector3 axis);
            angle = Mathf.DeltaAngle(0, angle);
            AngularVelocity = float.IsFinite(axis.x) ? axis * (angle * Mathf.Deg2Rad / dt) : Vector3.zero;
            body.MovePosition(position);
            body.MoveRotation(rotation);
        }

        public void Teleport(Vector3 position, Quaternion rotation)
        {
            if (!body)
                body = GetComponent<Rigidbody>();
            body.position = position;
            body.rotation = rotation;
            transform.SetPositionAndRotation(position, rotation);
            Velocity = AngularVelocity = Vector3.zero;
        }
    }

    internal abstract class Stage
    {
        public static readonly string[] Ids = RunOptions.StageIds;

        public static Stage Create(string id) => id switch
        {
            "coliseo" => new RingStage(),
            "azotea" => new RooftopStage(),
            "trajineras" => new CanalStage(),
            "templo" => new TempleStage(),
            "cenote" => new CenoteStage(),
            "volcan" => new VolcanoStage(),
            "barranca" => new CanyonStage(),
            "itam" => new ItamStage(),
            _ => new PlatformStage()
        };

        public static string TitleOf(string id) => id switch
        {
            "coliseo" => "Coliseo de Lucha",
            "azotea" => "Azotea al Atardecer",
            "trajineras" => "Trajineras de Noche",
            "templo" => "Templo del Sol",
            "cenote" => "Cenote Sagrado",
            "volcan" => "Volcán de Paricutín",
            "barranca" => "Barranca del Cobre",
            "itam" => "Plaza Roja · ITAM",
            _ => "Plataforma de Pruebas"
        };

        public static string BlurbOf(string id) => id switch
        {
            "coliseo" => "Cuerdas elásticas y un foso oscuro. Levanta a tu rival por encima de la tercera cuerda.",
            "azotea" => "Tinacos, antenas y un tablón sobre el callejón. Cuélgate del borde si te avientan.",
            "trajineras" => "Tres trajineras que se mecen sobre el canal. Salta entre ellas sin caer al agua.",
            "templo" => "Una piedra tallada gira sobre la pirámide y sus pilares te empujan. Trepa desde los escalones.",
            "cenote" => "Un muelle sobre agua turquesa bajo un rayo de sol. Salta a los columpios o a la repisa; si caes al agua, fuera.",
            "volcan" => "Ruinas de una iglesia en un mar de lava. Cuando el volcán retumba llueven piedras ardientes; agárralas y aviéntalas.",
            "barranca" => "Un puente colgante entre dos riscos sobre el cañón. El viento lo mece; avienta a tus rivales por debajo de la cuerda.",
            "itam" => "Un templete en la Plaza Roja del ITAM después del aguacero. Si caes a los adoquines quedas fuera; agárrate del borde y vuelve a subir.",
            _ => "La arena donde entrena la IA: plataforma cuadrada, ventilador y bloque de práctica."
        };

        protected Arena arena;
        protected Transform root;
        protected RunOptions options;
        protected readonly List<Rigidbody> props = new();
        protected float clock;

        public abstract string Id { get; }
        public string Title => TitleOf(Id);
        // Height, relative to the arena center, below which a fighter is out of the round.
        public virtual float KillHeight => -2;
        // Characteristic half extent used for observations, bots and the camera.
        public virtual float HalfSize => 6;
        public virtual float FanStrength => 0;
        public virtual Vector3 FanCenter => arena.Center;
        public virtual Vector3 FanDirection => Vector3.forward;
        public virtual Rigidbody Block => null;
        public IReadOnlyList<Rigidbody> Props => props;
        public virtual Ambience Ambience => new();
        // Direction from the action toward the camera, before distance is applied.
        public virtual Vector3 CameraDirection => new Vector3(0, .62f, -1).normalized;
        public virtual float CameraDistanceScale => 1;
        // How far, in degrees, the menu camera swings to each side while orbiting; narrow places swing less.
        public virtual float OrbitSwing => 28;
        public Transform Root => root;
        internal Vector3 Center => arena.Center;

        public void Attach(Arena owner, Transform parent, RunOptions runOptions)
        {
            arena = owner;
            options = runOptions;
            root = new GameObject($"Escenario · {Title}").transform;
            root.SetParent(parent, false);
            if (Visuals.Enabled)
                root.gameObject.AddComponent<StageMarker>().Stage = this;
            AttachedAt = Time.realtimeSinceStartup;
        }

        // When the stage started building, to report how long dressing it took.
        internal float AttachedAt { get; private set; }

        // Water that ends the round on contact, for splash effects and sounds.
        internal virtual bool HasWater => false;

        public abstract void Build();

        // Visual-only dressing, built only when a graphics device exists.
        public virtual void BuildScenery() { }

        // Training arena layout hook: the platform receives the curriculum size and fan strength.
        public virtual void ResetLayout(float halfSize, float fanStrength, int round) { }

        public virtual void ResetProps() { }

        public virtual void ResetMotion() => clock = 0;

        public virtual void Step(float dt) => clock += dt;

        internal float Clock => clock;

        // Network play: the joining computer follows the host's stage clock and runs only the visual part of
        // Step (cloth, lights, fan blades). Moving bodies arrive with the host's snapshots. The lobby's still stage uses it too.
        internal virtual void FollowHost(float hostClock, float dt) => clock = hostClock;

        // Spawn point relative to the arena center for seat `order` of `count`.
        public virtual (Vector3 position, Vector3 facing) Spawn(int order, int count, float baseAngle)
        {
            float angle = baseAngle + order * (2 * Mathf.PI / count);
            var away = new Vector3(Mathf.Sin(angle), 0, -Mathf.Cos(angle));
            return (away * Mathf.Min(options.SpawnRadius, HalfSize * .48f), -away);
        }

        public virtual bool IsOut(Vector3 position) => position.y < arena.Center.y + KillHeight;

        protected Rigidbody Prop(string name, Vector3 position, Vector3 size, float mass, Material material,
            float radius = .05f, Quaternion? rotation = null, bool visual = true)
        {
            var host = new GameObject(name);
            host.transform.SetParent(root, false);
            host.transform.SetLocalPositionAndRotation(position, rotation ?? Quaternion.identity);
            host.AddComponent<BoxCollider>().size = size;
            var body = host.AddComponent<Rigidbody>();
            body.mass = mass;
            body.linearDamping = .05f;
            body.angularDamping = .2f;
            body.collisionDetectionMode = CollisionDetectionMode.ContinuousSpeculative;
            props.Add(body);
            arena.RegisterProp(body, position, rotation ?? Quaternion.identity);
            if (visual && Visuals.Enabled)
                Visuals.Mesh(name, MeshKit.RoundedBox(size, radius), Smoothing.Follow(body, arena.VisualRoot, name), Vector3.zero, Vector3.one, material);
            return body;
        }

        protected Rigidbody Platform(string name, Vector3 position, Quaternion rotation)
        {
            var host = new GameObject(name);
            host.transform.SetParent(root, false);
            host.transform.SetLocalPositionAndRotation(position, rotation);
            host.layer = Arena.FloorLayer;
            var body = host.AddComponent<Rigidbody>();
            body.isKinematic = true;
            body.interpolation = RigidbodyInterpolation.None;
            host.AddComponent<MovingPlatform>();
            return body;
        }

        protected static BoxCollider Solid(Transform parent, string name, Vector3 center, Vector3 size,
            Quaternion? rotation = null, int layer = Arena.FloorLayer, PhysicsMaterial material = null)
        {
            var host = new GameObject(name);
            host.transform.SetParent(parent, false);
            host.transform.SetLocalPositionAndRotation(center, rotation ?? Quaternion.identity);
            host.layer = layer;
            var box = host.AddComponent<BoxCollider>();
            box.size = size;
            if (material)
                box.sharedMaterial = material;
            return box;
        }

        // ---------- Dressing helpers ----------

        protected Transform Group(string name, Transform parent = null)
        {
            var group = new GameObject(name).transform;
            group.SetParent(parent ? parent : root, false);
            return group;
        }

        // A bevelled box without a collider. With tile > 0 its UVs are in metres divided by tile.
        protected static MeshRenderer Box(Transform parent, string name, Vector3 center, Vector3 size, Material material, float radius = .03f,
            Quaternion? rotation = null, float tile = 0, bool shadows = true, int segments = 3) =>
            Visuals.Mesh(name, MeshKit.RoundedBox(size, radius, segments, tile), parent, center, rotation ?? Quaternion.identity, Vector3.one, material, shadows);

        protected static void Light(Transform parent, string name, Vector3 position, Color color, float intensity,
            float range, LightType type = LightType.Point, Vector3? direction = null, float angle = 50, bool shadows = false)
        {
            if (!Visuals.Enabled)
                return;
            var host = new GameObject(name);
            host.transform.SetParent(parent, false);
            host.transform.localPosition = position;
            if (direction.HasValue)
                host.transform.rotation = Quaternion.LookRotation(direction.Value);
            var light = host.AddComponent<Light>();
            light.type = type;
            light.color = color;
            light.intensity = intensity;
            light.range = range;
            light.spotAngle = angle;
            light.innerSpotAngle = angle * .55f;
            light.shadows = shadows ? LightShadows.Soft : LightShadows.None;
        }
    }
}
