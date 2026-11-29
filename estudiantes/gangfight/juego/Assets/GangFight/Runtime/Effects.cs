using UnityEngine;

namespace GangFight
{
    // Particle bursts and camera shake driven by arena events. Presentation only.
    internal sealed class Effects
    {
        private readonly ParticleSystem sparks, flashes, dust, splash, rings, confetti, stars;
        private readonly CameraRig rig;
        private Arena arena;

        // The effects of the play session currently on screen, for visuals that react on their own.
        public static Effects Current { get; private set; }

        public Effects(Transform parent, CameraRig rig)
        {
            Current = this;
            this.rig = rig;
            var host = new GameObject("Efectos").transform;
            host.SetParent(parent, false);
            sparks = Burst(host, "Chispas", Visuals.Particles(TextureKit.Sparkle(), true), .35f, .12f, 7, 0, 1.2f);
            flashes = Burst(host, "Destello", Visuals.Particles(TextureKit.SoftDot(), true), .1f, .24f, 0, 0, 0);
            dust = Burst(host, "Polvo", Visuals.Particles(TextureKit.Puff(), false), .7f, .55f, 1.4f, -.15f, .4f);
            splash = Burst(host, "Salpicadura", Visuals.Particles(TextureKit.SoftDot(), false), .9f, .16f, 5.5f, 1.6f, .25f);
            rings = Burst(host, "Ondas", Visuals.Particles(TextureKit.Ring(), false), .9f, .3f, 0, 0, 0);
            confetti = Burst(host, "Confeti", Visuals.Particles(Texture2D.whiteTexture, false), 3.2f, .09f, 7, .55f, 1.6f);
            stars = Burst(host, "Estrellas", Visuals.Particles(TextureKit.Sparkle(), true), .9f, .3f, 3.2f, -.35f, .4f);
            var rotation = confetti.rotationOverLifetime;
            rotation.enabled = true;
            rotation.z = new ParticleSystem.MinMaxCurve(-8, 8);
            var ringSize = rings.sizeOverLifetime;
            ringSize.enabled = true;
            ringSize.size = new ParticleSystem.MinMaxCurve(1, AnimationCurve.EaseInOut(0, .2f, 1, 3.2f));
            var flashSize = flashes.sizeOverLifetime;
            flashSize.enabled = true;
            flashSize.size = new ParticleSystem.MinMaxCurve(1, AnimationCurve.EaseInOut(0, .4f, 1, 1.3f));
            var ringRenderer = rings.GetComponent<ParticleSystemRenderer>();
            ringRenderer.renderMode = ParticleSystemRenderMode.HorizontalBillboard;
        }

        public void Connect(Arena target)
        {
            if (arena != null)
                arena.Happened -= OnEvent;
            arena = target;
            if (arena != null)
                arena.Happened += OnEvent;
        }

        private static ParticleSystem Burst(Transform parent, string name, Material material, float life, float size,
            float speed, float gravity, float sizeVariation)
        {
            var host = new GameObject(name);
            host.transform.SetParent(parent, false);
            var system = host.AddComponent<ParticleSystem>();
            system.Stop(true, ParticleSystemStopBehavior.StopEmittingAndClear);
            var main = system.main;
            main.playOnAwake = false;
            main.loop = false;
            main.startLifetime = new ParticleSystem.MinMaxCurve(life * .6f, life);
            main.startSize = new ParticleSystem.MinMaxCurve(size * (1 - sizeVariation * .5f), size * (1 + sizeVariation * .5f));
            main.startSpeed = new ParticleSystem.MinMaxCurve(speed * .4f, speed);
            main.gravityModifier = gravity;
            main.simulationSpace = ParticleSystemSimulationSpace.World;
            main.maxParticles = 600;
            main.scalingMode = ParticleSystemScalingMode.Hierarchy;
            var emission = system.emission;
            emission.rateOverTime = 0;
            var shape = system.shape;
            shape.shapeType = ParticleSystemShapeType.Sphere;
            shape.radius = .05f;
            var fade = system.colorOverLifetime;
            fade.enabled = true;
            var gradient = new Gradient();
            gradient.SetKeys(new[] { new GradientColorKey(Color.white, 0), new GradientColorKey(Color.white, 1) },
                new[] { new GradientAlphaKey(1, 0), new GradientAlphaKey(.85f, .5f), new GradientAlphaKey(0, 1) });
            fade.color = gradient;
            var renderer = system.GetComponent<ParticleSystemRenderer>();
            renderer.sharedMaterial = material;
            renderer.shadowCastingMode = UnityEngine.Rendering.ShadowCastingMode.Off;
            renderer.receiveShadows = false;
            renderer.sortingFudge = -2;
            system.Play();
            return system;
        }

        private static void Emit(ParticleSystem system, Vector3 position, int count, Color color, float speedScale = 1)
        {
            var parameters = new ParticleSystem.EmitParams
            {
                position = position,
                startColor = color,
                applyShapeToPosition = true
            };
            if (Mathf.Abs(speedScale - 1) > .01f)
            {
                for (int i = 0; i < count; i++)
                {
                    parameters.velocity = Random.onUnitSphere * (system.main.startSpeed.constantMax * speedScale * Random.Range(.4f, 1));
                    system.Emit(parameters, 1);
                }
                return;
            }
            system.Emit(parameters, count);
        }

        public void Hit(Vector3 position, float strength, bool knockout)
        {
            Emit(sparks, position, Mathf.RoundToInt(8 + strength * 6), new Color(1, .93f, .62f));
            Emit(flashes, position, 1, new Color(1, .8f, .45f, .22f));
            if (knockout)
            {
                Emit(stars, position + Vector3.up * .4f, 18, new Color(1, .88f, .3f));
                Emit(rings, position, 1, new Color(1, .95f, .8f, .8f));
            }
            rig?.Shake(knockout ? .85f : Mathf.Clamp(strength * .22f, .08f, .5f));
        }

        public void Dust(Vector3 feet, float amount)
        {
            Emit(dust, feet, Mathf.RoundToInt(4 + amount * 5), new Color(.95f, .9f, .85f, .55f));
        }

        public void Splash(Vector3 position)
        {
            Emit(splash, position, 46, new Color(.88f, .96f, 1f, .95f));
            Emit(rings, position + Vector3.up * .02f, 2, new Color(.9f, .97f, 1, .7f));
            rig?.Shake(.35f);
        }

        public void Confetti(Vector3 position)
        {
            Color[] colors = { Visuals.Hex("FF5A5F"), Visuals.Hex("FFC93C"), Visuals.Hex("13B5B8"), Visuals.Hex("9B6CF2"), Visuals.Hex("7BD389") };
            foreach (Color color in colors)
                Emit(confetti, position + Vector3.up * 2.5f, 26, color);
        }

        private void OnEvent(ArenaEvent e)
        {
            if (e.Type.EndsWith("_hit", System.StringComparison.Ordinal))
            {
                Fighter victim = e.Other >= 0 ? arena.Get(e.Other) : null;
                Vector3 at = victim != null ? Vector3.Lerp(victim.Position, victim.BodyAt(1).position, .5f) : e.Position;
                Hit(at, Mathf.Clamp(e.Impulse * .35f, .2f, 3), e.Knockout);
            }
            else if (e.Type == "grip_lost")
                Emit(sparks, e.Position, 6, new Color(1, .8f, .5f));
            else if (e.Type == "land")
                Dust(e.Position + Vector3.down * .7f, 1);
            else if (e.Type == "jump" && e.Slot >= 0)
                Dust(arena.Get(e.Slot).Position + Vector3.down * .72f, .3f);
            else if (e.Type == "fell" && arena.Stage is CanalStage canal)
                Splash(new Vector3(e.Position.x, canal.WaterLevel, e.Position.z));
            else if (e.Type == "prop_lost" && arena.Stage is CanalStage water)
                Splash(new Vector3(e.Position.x, water.WaterLevel, e.Position.z));
        }

        // A torch flame: rising additive sparks and a soft glow.
        public static void Fire(Transform parent, Vector3 localPosition)
        {
            if (!Visuals.Enabled)
                return;
            var host = new GameObject("Fuego");
            host.transform.SetParent(parent, false);
            host.transform.localPosition = localPosition;
            var system = host.AddComponent<ParticleSystem>();
            system.Stop(true, ParticleSystemStopBehavior.StopEmittingAndClear);
            var main = system.main;
            main.loop = true;
            main.startLifetime = new ParticleSystem.MinMaxCurve(.35f, .7f);
            main.startSpeed = new ParticleSystem.MinMaxCurve(.4f, 1.1f);
            main.startSize = new ParticleSystem.MinMaxCurve(.18f, .38f);
            main.startColor = new ParticleSystem.MinMaxGradient(Visuals.Hex("FFB347"), Visuals.Hex("FF6A1F"));
            main.simulationSpace = ParticleSystemSimulationSpace.World;
            main.maxParticles = 80;
            main.gravityModifier = -.25f;
            var emission = system.emission;
            emission.rateOverTime = 36;
            var shape = system.shape;
            shape.shapeType = ParticleSystemShapeType.Cone;
            shape.angle = 12;
            shape.radius = .1f;
            shape.rotation = new Vector3(-90, 0, 0);
            var size = system.sizeOverLifetime;
            size.enabled = true;
            size.size = new ParticleSystem.MinMaxCurve(1, AnimationCurve.Linear(0, 1, 1, .15f));
            var fade = system.colorOverLifetime;
            fade.enabled = true;
            var gradient = new Gradient();
            gradient.SetKeys(new[] { new GradientColorKey(Color.white, 0), new GradientColorKey(new Color(1, .5f, .3f), 1) },
                new[] { new GradientAlphaKey(.9f, 0), new GradientAlphaKey(.6f, .5f), new GradientAlphaKey(0, 1) });
            fade.color = gradient;
            var renderer = system.GetComponent<ParticleSystemRenderer>();
            renderer.sharedMaterial = Visuals.Particles(TextureKit.Puff(), true);
            renderer.shadowCastingMode = UnityEngine.Rendering.ShadowCastingMode.Off;
            system.Play();
        }

        // Slow glowing motes drifting over the canal.
        public static void Fireflies(Transform parent)
        {
            var host = new GameObject("Luciérnagas");
            host.transform.SetParent(parent, false);
            host.transform.localPosition = new Vector3(0, 1.5f, 0);
            var system = host.AddComponent<ParticleSystem>();
            system.Stop(true, ParticleSystemStopBehavior.StopEmittingAndClear);
            var main = system.main;
            main.loop = true;
            main.startLifetime = new ParticleSystem.MinMaxCurve(4, 8);
            main.startSpeed = new ParticleSystem.MinMaxCurve(.05f, .3f);
            main.startSize = new ParticleSystem.MinMaxCurve(.06f, .14f);
            main.startColor = new Color(1, .86f, .45f, .9f);
            main.maxParticles = 160;
            var emission = system.emission;
            emission.rateOverTime = 18;
            var shape = system.shape;
            shape.shapeType = ParticleSystemShapeType.Box;
            shape.scale = new Vector3(40, 3, 26);
            var noise = system.noise;
            noise.enabled = true;
            noise.strength = .35f;
            noise.frequency = .25f;
            var fade = system.colorOverLifetime;
            fade.enabled = true;
            var gradient = new Gradient();
            gradient.SetKeys(new[] { new GradientColorKey(Color.white, 0), new GradientColorKey(Color.white, 1) },
                new[] { new GradientAlphaKey(0, 0), new GradientAlphaKey(1, .3f), new GradientAlphaKey(.2f, .6f), new GradientAlphaKey(1, .8f), new GradientAlphaKey(0, 1) });
            fade.color = gradient;
            var renderer = system.GetComponent<ParticleSystemRenderer>();
            renderer.sharedMaterial = Visuals.Particles(TextureKit.SoftDot(), true);
            renderer.shadowCastingMode = UnityEngine.Rendering.ShadowCastingMode.Off;
            system.Play();
        }

        // Wind streaks for rooftop gusts; the stage aims the emitter and sets its rate.
        public static ParticleSystem Gust(Transform parent)
        {
            var host = new GameObject("Ráfaga");
            host.transform.SetParent(parent, false);
            var system = host.AddComponent<ParticleSystem>();
            system.Stop(true, ParticleSystemStopBehavior.StopEmittingAndClear);
            var main = system.main;
            main.loop = true;
            main.startLifetime = new ParticleSystem.MinMaxCurve(.9f, 1.4f);
            main.startSpeed = new ParticleSystem.MinMaxCurve(13, 18);
            main.startSize = new ParticleSystem.MinMaxCurve(.04f, .08f);
            main.simulationSpace = ParticleSystemSimulationSpace.World;
            main.maxParticles = 400;
            var emission = system.emission;
            emission.rateOverTime = 0;
            var shape = system.shape;
            shape.shapeType = ParticleSystemShapeType.Box;
            shape.scale = new Vector3(14, 3, .5f);
            var fade = system.colorOverLifetime;
            fade.enabled = true;
            var gradient = new Gradient();
            gradient.SetKeys(new[] { new GradientColorKey(Color.white, 0), new GradientColorKey(Color.white, 1) },
                new[] { new GradientAlphaKey(0, 0), new GradientAlphaKey(.5f, .25f), new GradientAlphaKey(0, 1) });
            fade.color = gradient;
            var renderer = system.GetComponent<ParticleSystemRenderer>();
            renderer.renderMode = ParticleSystemRenderMode.Stretch;
            renderer.lengthScale = 10;
            renderer.velocityScale = .08f;
            renderer.sharedMaterial = Visuals.Particles(TextureKit.SoftDot(), true, new Color(1, .93f, .85f, .55f));
            renderer.shadowCastingMode = UnityEngine.Rendering.ShadowCastingMode.Off;
            system.Play();
            return system;
        }

        // Continuous streaks for the platform fan.
        public static ParticleSystem Wind(Transform parent, Vector3 localPosition)
        {
            var host = new GameObject("Viento");
            host.transform.SetParent(parent, false);
            host.transform.localPosition = localPosition;
            var system = host.AddComponent<ParticleSystem>();
            system.Stop(true, ParticleSystemStopBehavior.StopEmittingAndClear);
            var main = system.main;
            main.loop = true;
            main.startLifetime = .55f;
            main.startSpeed = 5.5f;
            main.startSize = new ParticleSystem.MinMaxCurve(.03f, .06f);
            main.simulationSpace = ParticleSystemSimulationSpace.Local;
            main.maxParticles = 200;
            var emission = system.emission;
            emission.rateOverTime = 55;
            var shape = system.shape;
            shape.shapeType = ParticleSystemShapeType.Cone;
            shape.angle = 4;
            shape.radius = .48f;
            var fade = system.colorOverLifetime;
            fade.enabled = true;
            var gradient = new Gradient();
            gradient.SetKeys(new[] { new GradientColorKey(Color.white, 0), new GradientColorKey(Color.white, 1) },
                new[] { new GradientAlphaKey(0, 0), new GradientAlphaKey(.55f, .2f), new GradientAlphaKey(0, 1) });
            fade.color = gradient;
            var renderer = system.GetComponent<ParticleSystemRenderer>();
            renderer.renderMode = ParticleSystemRenderMode.Stretch;
            renderer.lengthScale = 6;
            renderer.velocityScale = .12f;
            renderer.sharedMaterial = Visuals.Particles(TextureKit.SoftDot(), true, new Color(.8f, .97f, 1, .6f));
            renderer.shadowCastingMode = UnityEngine.Rendering.ShadowCastingMode.Off;
            system.Play();
            return system;
        }
    }
}
