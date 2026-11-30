using System;
using System.Collections.Generic;
using UnityEngine;
using UnityEngine.Rendering;
using UnityEngine.Rendering.Universal;

namespace GangFight
{
    // Per-frame animation for stage dressing (swaying lanterns, flickering lights, drifting boats in the
    // distance). Runs on rendered frames, separate from the physics step.
    internal sealed class StageMotion : MonoBehaviour
    {
        private readonly List<Action<float>> updates = new();

        public static StageMotion On(Transform root)
        {
            var motion = root.GetComponent<StageMotion>();
            return motion ? motion : root.gameObject.AddComponent<StageMotion>();
        }

        public void Add(Action<float> update) => updates.Add(update);

        private void Update()
        {
            float t = Time.time;
            for (int i = 0; i < updates.Count; i++)
                updates[i](t);
        }
    }

    // Planar reflection for still water: a second camera mirrored under the surface renders the scene into
    // a texture that the water shader samples (flipped horizontally, see GangFightWater).
    [DefaultExecutionOrder(10000)]
    internal sealed class Mirror : MonoBehaviour
    {
        private static readonly int TextureId = Shader.PropertyToID("_GangFightMirrorTex"), OnId = Shader.PropertyToID("_GangFightMirrorOn");
        public float Height;
        public int Downsample = 2;
        // Batch-mode measurements render offscreen at this size instead of the (tiny) batch screen.
        internal static Vector2Int Reference;
        private Camera mirror;
        private RenderTexture texture;

        public static Mirror Create(Transform parent, float height, int downsample = 2)
        {
            var host = new GameObject("Espejo del agua");
            host.transform.SetParent(parent, false);
            var component = host.AddComponent<Mirror>();
            component.Height = height;
            component.Downsample = downsample;
            return component;
        }

        private void Awake()
        {
            var host = new GameObject("Cámara de reflejo");
            host.transform.SetParent(transform, false);
            mirror = host.AddComponent<Camera>();
            mirror.cullingMask = ~((1 << Visuals.WaterLayer) | (1 << Visuals.InterfaceLayer));
            mirror.clearFlags = CameraClearFlags.Skybox;
            mirror.allowHDR = true;
            mirror.allowMSAA = false;
            mirror.useOcclusionCulling = false;
            UniversalAdditionalCameraData data = mirror.GetUniversalAdditionalCameraData();
            data.renderPostProcessing = false;
            data.renderShadows = false;
            data.requiresColorTexture = false;
            data.requiresDepthTexture = false;
            data.antialiasing = AntialiasingMode.None;
            if (GraphicsSettings.currentRenderPipeline is UniversalRenderPipelineAsset pipeline && pipeline.rendererDataList.Length > 1)
                data.SetRenderer(1);
        }

        private void LateUpdate()
        {
            Camera view = Camera.main;
            if (!view || !mirror)
                return;
            int viewWidth = Reference.x > 0 && !view.targetTexture ? Reference.x : view.pixelWidth;
            int viewHeight = Reference.y > 0 && !view.targetTexture ? Reference.y : view.pixelHeight;
            int width = Mathf.Max(64, viewWidth / Downsample), height = Mathf.Max(64, viewHeight / Downsample);
            if (!texture || texture.width != width || texture.height != height)
            {
                if (texture)
                    texture.Release();
                texture = new RenderTexture(width, height, 24, RenderTextureFormat.DefaultHDR) { name = "Reflejo del agua" };
                mirror.targetTexture = texture;
            }
            mirror.depth = view.depth - 1;
            Transform eye = view.transform;
            Vector3 position = eye.position;
            position.y = 2 * Height - position.y;
            Vector3 forward = eye.forward, up = eye.up;
            forward.y = -forward.y;
            up.y = -up.y;
            mirror.transform.SetPositionAndRotation(position, Quaternion.LookRotation(forward, up));
            mirror.fieldOfView = view.fieldOfView;
            mirror.aspect = (float)viewWidth / viewHeight;
            mirror.nearClipPlane = view.nearClipPlane;
            mirror.farClipPlane = view.farClipPlane;
            mirror.ResetProjectionMatrix();
            // Clip everything under the surface with an oblique near plane.
            Matrix4x4 world = mirror.worldToCameraMatrix;
            Vector3 point = world.MultiplyPoint(new Vector3(0, Height - .03f, 0));
            Vector3 normal = world.MultiplyVector(Vector3.up).normalized;
            mirror.projectionMatrix = mirror.CalculateObliqueMatrix(new Vector4(normal.x, normal.y, normal.z, -Vector3.Dot(point, normal)));
            Shader.SetGlobalTexture(TextureId, texture);
            Shader.SetGlobalFloat(OnId, 1);
            // Batch mode only draws what is requested, so render the reflection before captures.
            if (Application.isBatchMode)
            {
                var request = new RenderPipeline.StandardRequest { destination = texture };
                if (RenderPipeline.SupportsRenderRequest(mirror, request))
                    RenderPipeline.SubmitRenderRequest(mirror, request);
            }
        }

        private void OnDisable() => Shader.SetGlobalFloat(OnId, 0);

        private void OnDestroy()
        {
            if (texture)
                texture.Release();
        }
    }

    // Particle presets and small animated props for the stages. Presentation only.
    internal static class StageEffects
    {
        private static ParticleSystem System(Transform parent, string name, Vector3 position, Material material, int max)
        {
            var host = new GameObject(name);
            host.transform.SetParent(parent, false);
            host.transform.localPosition = position;
            var system = host.AddComponent<ParticleSystem>();
            system.Stop(true, ParticleSystemStopBehavior.StopEmittingAndClear);
            var main = system.main;
            main.loop = true;
            main.maxParticles = max;
            main.simulationSpace = ParticleSystemSimulationSpace.World;
            main.scalingMode = ParticleSystemScalingMode.Hierarchy;
            var renderer = system.GetComponent<ParticleSystemRenderer>();
            renderer.sharedMaterial = material;
            renderer.shadowCastingMode = ShadowCastingMode.Off;
            renderer.receiveShadows = false;
            return system;
        }

        private static void Fade(ParticleSystem system, float peak = 1, float inTime = .2f, float outTime = .75f)
        {
            var fade = system.colorOverLifetime;
            fade.enabled = true;
            var gradient = new Gradient();
            gradient.SetKeys(new[] { new GradientColorKey(Color.white, 0), new GradientColorKey(Color.white, 1) },
                new[] { new GradientAlphaKey(0, 0), new GradientAlphaKey(peak, inTime), new GradientAlphaKey(peak, outTime), new GradientAlphaKey(0, 1) });
            fade.color = gradient;
        }

        // Dust motes that glint in a light beam or a sunny room.
        public static ParticleSystem Motes(Transform parent, Vector3 center, Vector3 size, Color color, float rate = 20, float scale = 1)
        {
            if (!Visuals.Enabled)
                return null;
            ParticleSystem system = System(parent, "Motas", center, Visuals.Particles(TextureKit.SoftDot(), true), 400);
            var main = system.main;
            main.startLifetime = new ParticleSystem.MinMaxCurve(5, 9);
            main.startSpeed = new ParticleSystem.MinMaxCurve(.02f, .12f);
            main.startSize = new ParticleSystem.MinMaxCurve(.025f * scale, .06f * scale);
            main.startColor = color;
            main.gravityModifier = -.002f;
            var emission = system.emission;
            emission.rateOverTime = rate;
            var shape = system.shape;
            shape.shapeType = ParticleSystemShapeType.Box;
            shape.scale = size;
            var noise = system.noise;
            noise.enabled = true;
            noise.strength = .08f;
            noise.frequency = .4f;
            Fade(system, 1, .25f, .7f);
            system.Play();
            return system;
        }

        // Camera flashes popping in the stands.
        public static ParticleSystem Flashes(Transform parent, Vector3 center, Vector3 size, float rate = 6)
        {
            if (!Visuals.Enabled)
                return null;
            ParticleSystem system = System(parent, "Flashes", center, Visuals.Particles(TextureKit.Sparkle(), true), 60);
            var main = system.main;
            main.startLifetime = new ParticleSystem.MinMaxCurve(.05f, .12f);
            main.startSpeed = 0;
            main.startSize = new ParticleSystem.MinMaxCurve(.35f, .8f);
            main.startColor = new Color(.9f, .95f, 1, 1);
            var emission = system.emission;
            emission.rateOverTime = rate;
            var shape = system.shape;
            shape.shapeType = ParticleSystemShapeType.Box;
            shape.scale = size;
            system.Play();
            return system;
        }

        // Glowing embers rising from a fire or a lava field.
        public static ParticleSystem Embers(Transform parent, Vector3 center, Vector3 size, float rate = 12, float rise = 1.2f)
        {
            if (!Visuals.Enabled)
                return null;
            ParticleSystem system = System(parent, "Brasas", center, Visuals.Particles(TextureKit.SoftDot(), true), 300);
            var main = system.main;
            main.startLifetime = new ParticleSystem.MinMaxCurve(1.5f, 3.5f);
            main.startSpeed = new ParticleSystem.MinMaxCurve(.3f * rise, 1.2f * rise);
            main.startSize = new ParticleSystem.MinMaxCurve(.03f, .08f);
            main.startColor = new ParticleSystem.MinMaxGradient(new Color(1, .55f, .15f), new Color(1, .82f, .4f));
            main.gravityModifier = -.06f;
            var emission = system.emission;
            emission.rateOverTime = rate;
            var shape = system.shape;
            shape.shapeType = ParticleSystemShapeType.Box;
            shape.scale = size;
            shape.rotation = new Vector3(-90, 0, 0);
            var noise = system.noise;
            noise.enabled = true;
            noise.strength = .6f;
            noise.frequency = .9f;
            Fade(system, 1, .1f, .5f);
            var size2 = system.sizeOverLifetime;
            size2.enabled = true;
            size2.size = new ParticleSystem.MinMaxCurve(1, AnimationCurve.Linear(0, 1, 1, .2f));
            system.Play();
            return system;
        }

        // Ash or snow-like flakes falling slowly over an area.
        public static ParticleSystem Flakes(Transform parent, Vector3 center, Vector3 size, Color color, float rate = 30, float fall = .4f,
            float flakeSize = .05f)
        {
            if (!Visuals.Enabled)
                return null;
            ParticleSystem system = System(parent, "Ceniza", center, Visuals.Particles(TextureKit.SoftDot(), false), 900);
            var main = system.main;
            main.startLifetime = new ParticleSystem.MinMaxCurve(6, 10);
            main.startSpeed = 0;
            main.startSize = new ParticleSystem.MinMaxCurve(flakeSize * .6f, flakeSize * 1.4f);
            main.startColor = color;
            var velocity = system.velocityOverLifetime;
            velocity.enabled = true;
            velocity.space = ParticleSystemSimulationSpace.World;
            velocity.x = new ParticleSystem.MinMaxCurve(-.15f, .3f);
            velocity.y = new ParticleSystem.MinMaxCurve(-fall * 1.3f, -fall * .7f);
            velocity.z = new ParticleSystem.MinMaxCurve(-.15f, .15f);
            var emission = system.emission;
            emission.rateOverTime = rate;
            var shape = system.shape;
            shape.shapeType = ParticleSystemShapeType.Box;
            shape.scale = size;
            var noise = system.noise;
            noise.enabled = true;
            noise.strength = .3f;
            noise.frequency = .3f;
            Fade(system, 1, .1f, .85f);
            system.Play();
            return system;
        }

        // Petals tumbling through the air (cempasúchil, bougainvillea).
        public static ParticleSystem Petals(Transform parent, Vector3 center, Vector3 size, Color a, Color b, float rate = 8)
        {
            if (!Visuals.Enabled)
                return null;
            ParticleSystem system = System(parent, "Pétalos", center, Visuals.Particles(Texture2D.whiteTexture, false), 300);
            var main = system.main;
            main.startLifetime = new ParticleSystem.MinMaxCurve(5, 9);
            main.startSpeed = new ParticleSystem.MinMaxCurve(.05f, .3f);
            main.startSize3D = true;
            main.startSizeX = new ParticleSystem.MinMaxCurve(.05f, .09f);
            main.startSizeY = new ParticleSystem.MinMaxCurve(.03f, .06f);
            main.startSizeZ = 1;
            main.startColor = new ParticleSystem.MinMaxGradient(a, b);
            main.startRotation = new ParticleSystem.MinMaxCurve(0, Mathf.PI * 2);
            main.gravityModifier = .015f;
            var rotation = system.rotationOverLifetime;
            rotation.enabled = true;
            rotation.z = new ParticleSystem.MinMaxCurve(-3, 3);
            var emission = system.emission;
            emission.rateOverTime = rate;
            var shape = system.shape;
            shape.shapeType = ParticleSystemShapeType.Box;
            shape.scale = size;
            var noise = system.noise;
            noise.enabled = true;
            noise.strength = .5f;
            noise.frequency = .35f;
            Fade(system, 1, .05f, .85f);
            system.Play();
            return system;
        }

        // Rising smoke: incense, chimneys, the volcano vent or a torch.
        public static ParticleSystem Smoke(Transform parent, Vector3 position, Color color, float rate = 4, float size = 1, float rise = .6f,
            float life = 6)
        {
            if (!Visuals.Enabled)
                return null;
            ParticleSystem system = System(parent, "Humo", position, Visuals.Particles(TextureKit.Puff(), false), 200);
            var main = system.main;
            main.startLifetime = new ParticleSystem.MinMaxCurve(life * .7f, life);
            main.startSpeed = new ParticleSystem.MinMaxCurve(rise * .6f, rise);
            main.startSize = new ParticleSystem.MinMaxCurve(size * .5f, size);
            main.startColor = color;
            main.startRotation = new ParticleSystem.MinMaxCurve(0, Mathf.PI * 2);
            main.gravityModifier = -.01f;
            var emission = system.emission;
            emission.rateOverTime = rate;
            var shape = system.shape;
            shape.shapeType = ParticleSystemShapeType.Cone;
            shape.angle = 8;
            shape.radius = size * .2f;
            shape.rotation = new Vector3(-90, 0, 0);
            var grow = system.sizeOverLifetime;
            grow.enabled = true;
            grow.size = new ParticleSystem.MinMaxCurve(1, AnimationCurve.EaseInOut(0, .4f, 1, 2.4f));
            var rotation = system.rotationOverLifetime;
            rotation.enabled = true;
            rotation.z = new ParticleSystem.MinMaxCurve(-.4f, .4f);
            var noise = system.noise;
            noise.enabled = true;
            noise.strength = .25f;
            noise.frequency = .25f;
            Fade(system, 1, .15f, .5f);
            system.Play();
            return system;
        }

        // Candle or torch flame: a small additive flicker with a warm core.
        public static ParticleSystem Flame(Transform parent, Vector3 position, float size = .12f, float rate = 22)
        {
            if (!Visuals.Enabled)
                return null;
            ParticleSystem system = System(parent, "Llama", position, Visuals.Particles(TextureKit.Puff(), true), 40);
            var main = system.main;
            main.startLifetime = new ParticleSystem.MinMaxCurve(.25f, .5f);
            main.startSpeed = new ParticleSystem.MinMaxCurve(size * 2, size * 4);
            main.startSize = new ParticleSystem.MinMaxCurve(size * .7f, size * 1.2f);
            main.startColor = new ParticleSystem.MinMaxGradient(new Color(1, .75f, .35f), new Color(1, .5f, .15f));
            main.simulationSpace = ParticleSystemSimulationSpace.Local;
            var emission = system.emission;
            emission.rateOverTime = rate;
            var shape = system.shape;
            shape.shapeType = ParticleSystemShapeType.Sphere;
            shape.radius = size * .15f;
            var grow = system.sizeOverLifetime;
            grow.enabled = true;
            grow.size = new ParticleSystem.MinMaxCurve(1, AnimationCurve.Linear(0, 1, 1, .1f));
            Fade(system, .9f, .1f, .5f);
            system.Play();
            return system;
        }

        // A burst for splashes and lava hits that stages trigger themselves.
        public static ParticleSystem Burst(Transform parent, string name, Texture2D sprite, bool additive, float life, float size, float speed,
            float gravity)
        {
            if (!Visuals.Enabled)
                return null;
            ParticleSystem system = System(parent, name, Vector3.zero, Visuals.Particles(sprite, additive), 400);
            var main = system.main;
            main.loop = false;
            main.playOnAwake = false;
            main.startLifetime = new ParticleSystem.MinMaxCurve(life * .6f, life);
            main.startSpeed = new ParticleSystem.MinMaxCurve(speed * .4f, speed);
            main.startSize = new ParticleSystem.MinMaxCurve(size * .6f, size * 1.3f);
            main.gravityModifier = gravity;
            var emission = system.emission;
            emission.rateOverTime = 0;
            var shape = system.shape;
            shape.shapeType = ParticleSystemShapeType.Hemisphere;
            shape.radius = .2f;
            shape.rotation = new Vector3(-90, 0, 0);
            Fade(system, 1, .02f, .6f);
            system.Play();
            return system;
        }

        public static void Emit(ParticleSystem system, Vector3 position, int count, Color color)
        {
            if (!system)
                return;
            var parameters = new ParticleSystem.EmitParams { position = position, startColor = color, applyShapeToPosition = true };
            system.Emit(parameters, count);
        }

        // Birds circling far away: two-quad wings flapping around a slow orbit.
        public static void Flock(Transform parent, Vector3 center, float radius, float height, int count, Color color, int seed, float size = .5f)
        {
            if (!Visuals.Enabled)
                return;
            var random = new System.Random(seed);
            Material paint = Visuals.Paint(color, .1f);
            Mesh wing = MeshKit.RoundedBox(new Vector3(size, .02f, size * .32f), .005f);
            Mesh body = MeshKit.Capsule(size * .08f, size * .3f, 8, 3);
            var birds = new List<(Transform bird, Transform left, Transform right, float phase, float speed, float orbit, float lift)>();
            for (int i = 0; i < count; i++)
            {
                var bird = new GameObject("Pájaro").transform;
                bird.SetParent(parent, false);
                Visuals.Mesh("Cuerpo", body, bird, Vector3.zero, Quaternion.Euler(90, 0, 0), Vector3.one, paint, false);
                var left = new GameObject("Ala").transform;
                left.SetParent(bird, false);
                Visuals.Mesh("Ala", wing, left, new Vector3(-size * .5f, 0, 0), Quaternion.identity, Vector3.one, paint, false);
                var right = new GameObject("Ala").transform;
                right.SetParent(bird, false);
                Visuals.Mesh("Ala", wing, right, new Vector3(size * .5f, 0, 0), Quaternion.identity, Vector3.one, paint, false);
                birds.Add((bird, left, right, (float)random.NextDouble() * 6.28f, .08f + (float)random.NextDouble() * .06f,
                    radius * (.6f + (float)random.NextDouble() * .5f), height + (float)random.NextDouble() * 4));
            }
            StageMotion.On(parent).Add(t =>
            {
                foreach (var (bird, left, right, phase, speed, orbit, lift) in birds)
                {
                    float a = t * speed + phase;
                    var p = center + new Vector3(Mathf.Cos(a) * orbit, lift + Mathf.Sin(a * 2.3f) * 1.2f, Mathf.Sin(a) * orbit);
                    var heading = new Vector3(-Mathf.Sin(a), 0, Mathf.Cos(a));
                    bird.localPosition = p;
                    bird.localRotation = Quaternion.LookRotation(heading) * Quaternion.Euler(0, 0, -18);
                    float flap = Mathf.Sin(t * 9 + phase * 5) * (Mathf.Sin(t * .7f + phase) > -.2f ? 38 : 6);
                    left.localRotation = Quaternion.Euler(0, 0, flap);
                    right.localRotation = Quaternion.Euler(0, 0, -flap);
                }
            });
        }

        // Light flicker for candles, torches and braziers.
        public static void Flicker(Transform parent, Light light, float baseIntensity, float amount, float speed, float seed)
        {
            if (!light)
                return;
            StageMotion.On(parent).Add(t =>
                light.intensity = baseIntensity * (1 + (Mathf.PerlinNoise(t * speed, seed) - .5f) * 2 * amount));
        }

        // Point light helper that returns the light (Stage.Light only creates it).
        public static Light Lamp(Transform parent, string name, Vector3 position, Color color, float intensity, float range,
            bool shadows = false)
        {
            if (!Visuals.Enabled)
                return null;
            var host = new GameObject(name);
            host.transform.SetParent(parent, false);
            host.transform.localPosition = position;
            var light = host.AddComponent<Light>();
            light.type = LightType.Point;
            light.color = color;
            light.intensity = intensity;
            light.range = range;
            light.shadows = shadows ? LightShadows.Soft : LightShadows.None;
            return light;
        }

        // Big soft puffs (clouds, fog banks, plumes) in one mesh with the GangFightPuff shader.
        public static MeshRenderer Puffs(Transform parent, string key, IList<Vector4> puffs, Color lit, Color shade, float opacity = .9f,
            float softness = 2, Color? glow = null, float glowBelow = 0, Vector3? sortDirection = null, float wrap = .5f)
        {
            if (!Visuals.Enabled)
                return null;
            Material material = Visuals.Custom("GangFightPuff");
            material.SetColor("_Lit", lit);
            material.SetColor("_Shade", shade);
            material.SetColor("_Glow", glow ?? Color.black);
            material.SetFloat("_GlowBelow", glowBelow);
            material.SetFloat("_Opacity", opacity);
            material.SetFloat("_Softness", softness);
            material.SetFloat("_Wrap", wrap);
            MeshRenderer renderer = Visuals.Mesh(key, MeshKit.Puffs(key, puffs, sortDirection ?? new Vector3(0, -.5f, 1).normalized), parent,
                Vector3.zero, Vector3.one, material, false);
            renderer.receiveShadows = false;
            return renderer;
        }

        // A drifting mist layer.
        public static MeshRenderer Mist(Transform parent, Vector3 position, Vector2 size, Color color, float density = .5f, float scale = .12f,
            float speed = .05f, float softness = 1.2f)
        {
            if (!Visuals.Enabled)
                return null;
            Material material = Visuals.Custom("GangFightMist");
            material.SetColor("_Color", color);
            material.SetFloat("_Density", density);
            material.SetFloat("_Scale", scale);
            material.SetFloat("_Speed", speed);
            material.SetFloat("_Softness", softness);
            material.SetVector("_Size", new Vector4(size.x, size.y, 0, 0));
            material.SetFloat("_EdgeFade", Mathf.Min(size.x, size.y) * .1f);
            MeshRenderer renderer = Visuals.Mesh("Neblina", MeshKit.Grid(size.x, size.y, 1), parent, position, Vector3.one, material, false);
            renderer.receiveShadows = false;
            renderer.gameObject.layer = Visuals.WaterLayer;
            return renderer;
        }

        // A volumetric-looking light beam cone from `from` toward `to`.
        public static MeshRenderer Shaft(Transform parent, Vector3 from, Vector3 to, float radius, Color color, float intensity,
            float dust = .5f, float softness = .8f)
        {
            if (!Visuals.Enabled)
                return null;
            Material material = Visuals.Custom("GangFightShaft");
            material.SetColor("_Color", color);
            material.SetFloat("_Intensity", intensity);
            material.SetFloat("_Dust", dust);
            material.SetFloat("_Softness", softness);
            Vector3 direction = to - from;
            MeshRenderer renderer = Visuals.Mesh("Haz de luz", MeshKit.Shaft(), parent, from, Quaternion.FromToRotation(Vector3.down, direction.normalized),
                new Vector3(radius, direction.magnitude, radius), material, false);
            renderer.receiveShadows = false;
            renderer.gameObject.layer = Visuals.WaterLayer;
            return renderer;
        }

        // Rippling underwater light projected on the scenery inside a box.
        public static MeshRenderer Caustics(Transform parent, Vector3 center, Vector3 size, float waterLevel, Color color, float intensity,
            float scale = .35f, float depth = 6, float above = .35f)
        {
            if (!Visuals.Enabled)
                return null;
            Material material = Visuals.Custom("GangFightCaustics");
            material.SetColor("_Color", color);
            material.SetFloat("_Intensity", intensity);
            material.SetTexture("_Pattern", Surfaces.Caustics());
            material.SetFloat("_Scale", scale);
            material.SetFloat("_WaterLevel", waterLevel);
            material.SetFloat("_Depth", depth);
            material.SetFloat("_Above", above);
            MeshRenderer renderer = Visuals.Mesh("Cáusticas", MeshKit.RoundedBox(Vector3.one, .001f, 1), parent, center, size, material, false);
            renderer.receiveShadows = false;
            renderer.gameObject.layer = Visuals.WaterLayer;
            return renderer;
        }
    }
}
