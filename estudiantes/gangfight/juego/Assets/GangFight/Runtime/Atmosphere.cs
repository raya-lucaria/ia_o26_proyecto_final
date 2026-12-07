using System;
using System.Collections.Generic;
using UnityEngine;
using UnityEngine.Rendering;
using UnityEngine.Rendering.Universal;

namespace GangFight
{
    // Applies a stage's lighting, sky, fog, reflections and post-processing.
    internal static class Atmosphere
    {
        private static Material sky;
        private static float lobePeak;
        public static Light Sun { get; private set; }
        // When the last stage finished building (realtime seconds), so measurements can skip its loading hitch.
        public static float StageReadyAt { get; private set; }

        public static void Apply(Ambience look, Transform parent)
        {
            if (!Visuals.Enabled)
                return;
            var sunHost = new GameObject("Sol");
            sunHost.transform.SetParent(parent, false);
            sunHost.transform.rotation = Quaternion.LookRotation(-look.SunDirection.normalized, Vector3.up);
            Sun = sunHost.AddComponent<Light>();
            Sun.type = LightType.Directional;
            Sun.color = look.SunColor;
            Sun.intensity = look.SunIntensity;
            Sun.shadows = LightShadows.Soft;
            Sun.shadowStrength = look.ShadowStrength;
            Sun.shadowBias = .04f;
            Sun.shadowNormalBias = .35f;
            RenderSettings.sun = Sun;

            ApplyAmbient(look);
            RenderSettings.fog = look.FogDensity > 0;
            RenderSettings.fogMode = FogMode.ExponentialSquared;
            RenderSettings.fogDensity = look.FogDensity;
            RenderSettings.fogColor = look.FogColor;

            if (!sky)
                sky = Visuals.Custom("GangFightSky");
            sky.SetColor("_Top", look.SkyTop);
            sky.SetColor("_Horizon", look.SkyHorizon);
            sky.SetColor("_Bottom", look.SkyBottom);
            sky.SetVector("_SunDirection", look.SunDirection.normalized);
            sky.SetColor("_SunColor", look.SunColor);
            sky.SetFloat("_SunSize", look.SunSize);
            sky.SetFloat("_HorizonGlow", look.HorizonGlow);
            sky.SetFloat("_Stars", look.Stars);
            sky.SetFloat("_MilkyWay", look.MilkyWay);
            sky.SetFloat("_Clouds", look.Clouds);
            sky.SetFloat("_CloudScale", look.CloudScale);
            sky.SetColor("_CloudColor", look.CloudColor);
            sky.SetColor("_CloudShade", look.CloudShade);
            sky.SetVector("_MoonDirection", look.MoonDirection.normalized);
            sky.SetColor("_MoonColor", look.MoonColor);
            sky.SetFloat("_MoonSize", look.MoonSize);
            RenderSettings.skybox = sky;

            Shader.SetGlobalVector("_GangFightSunDirection", look.SunDirection.normalized);
            Shader.SetGlobalColor("_GangFightSunColor", look.SunColor * look.SunIntensity * .6f);
            Shader.SetGlobalVector("_GangFightFog", new Vector4(look.FogDensity * 1.2011f, 0, 0, 0));
            Shader.SetGlobalColor("_GangFightFogColor", look.FogColor);
            Shader.SetGlobalFloat("_GangFightMirrorOn", 0);

            Camera view = Camera.main;
            if (view)
            {
                // Water refracts the opaque image and every soft effect fades against the depth buffer.
                UniversalAdditionalCameraData data = view.GetUniversalAdditionalCameraData();
                data.requiresColorTexture = true;
                data.requiresDepthTexture = true;
            }

            var volumeHost = new GameObject("Posproceso");
            volumeHost.transform.SetParent(parent, false);
            var volume = volumeHost.AddComponent<Volume>();
            volume.isGlobal = true;
            volume.priority = 10;
            VolumeProfile profile = ScriptableObject.CreateInstance<VolumeProfile>();
            var tonemapping = profile.Add<Tonemapping>(true);
            tonemapping.mode.Override(TonemappingMode.ACES);
            var bloom = profile.Add<Bloom>(true);
            bloom.intensity.Override(look.Bloom);
            bloom.threshold.Override(look.BloomThreshold);
            bloom.scatter.Override(.68f);
            bloom.tint.Override(look.BloomTint);
            bloom.highQualityFiltering.Override(true);
            if (look.LensDirt > 0)
            {
                bloom.dirtTexture.Override(Surfaces.LensDirt());
                bloom.dirtIntensity.Override(look.LensDirt * 4);
            }
            var color = profile.Add<ColorAdjustments>(true);
            color.postExposure.Override(look.Exposure);
            color.contrast.Override(look.Contrast);
            color.saturation.Override(look.Saturation);
            var vignette = profile.Add<Vignette>(true);
            vignette.intensity.Override(look.Vignette);
            vignette.smoothness.Override(.42f);
            if (Mathf.Abs(look.Temperature) > .01f || Mathf.Abs(look.Tint) > .01f)
            {
                var balance = profile.Add<WhiteBalance>(true);
                balance.temperature.Override(look.Temperature);
                balance.tint.Override(look.Tint);
            }
            var split = profile.Add<SplitToning>(true);
            split.shadows.Override(look.ShadowTone);
            split.highlights.Override(look.HighlightTone);
            split.balance.Override(look.ToneBalance);
            if (look.Grain > 0)
            {
                var grain = profile.Add<FilmGrain>(true);
                grain.type.Override(FilmGrainLookup.Thin2);
                grain.intensity.Override(look.Grain);
                grain.response.Override(.8f);
            }
            if (look.Fringe > 0)
                profile.Add<ChromaticAberration>(true).intensity.Override(look.Fringe);
            if (look.Flares > 0)
            {
                var flares = profile.Add<ScreenSpaceLensFlare>(true);
                flares.intensity.Override(look.Flares);
                flares.firstFlareIntensity.Override(.6f);
                flares.secondaryFlareIntensity.Override(.4f);
                flares.warpedFlareIntensity.Override(.3f);
                flares.streaksIntensity.Override(.4f);
            }
            DepthOfField focus = null;
            if (look.BackgroundBlur > 0)
            {
                focus = profile.Add<DepthOfField>(true);
                focus.mode.Override(DepthOfFieldMode.Gaussian);
                focus.gaussianMaxRadius.Override(Mathf.Lerp(.5f, 1.5f, Mathf.Clamp01(look.BackgroundBlur)));
                focus.highQualitySampling.Override(false);
                focus.gaussianStart.Override(25);
                focus.gaussianEnd.Override(90);
            }
            volume.sharedProfile = profile;
            volumeHost.AddComponent<AtmosphereDriver>().Setup(parent, focus);

            StageMarker marker = parent.GetComponentInChildren<StageMarker>();
            if (marker)
                Finish(marker.Stage, look, parent);
        }

        // Scenery goes on its own layer so the reflection probe sees the place without the fighters,
        // then the probe is captured once.
        private static void Finish(Stage stage, Ambience look, Transform parent)
        {
            foreach (Renderer renderer in stage.Root.GetComponentsInChildren<Renderer>(true))
                if (renderer.gameObject.layer == 0)
                    renderer.gameObject.layer = Visuals.SceneryLayer;
            if (look.Reflections <= 0)
            {
                StageReadyAt = Time.realtimeSinceStartup;
                return;
            }
            if (Surfaces.Deferred)
            {
                // Some of its textures may still be baking on a worker (the title's tour): reflect the place once they are
                // in, unless the stage was put away before that.
                float built = Time.realtimeSinceStartup;
                Surfaces.WhenReady(Surfaces.Needs(false), () =>
                {
                    if (parent && parent.gameObject.activeInHierarchy)
                        Reflect(stage, look, parent, built);
                });
                return;
            }
            Reflect(stage, look, parent, -1);
        }

        // `built`: when a stage whose textures bake in the background was done, so the log can tell the time it held the
        // game from the time it waited for them; -1 for a stage built the usual way.
        private static void Reflect(Stage stage, Ambience look, Transform parent, float built)
        {
            var host = new GameObject("Reflejos");
            host.transform.SetParent(parent, false);
            host.transform.localPosition = look.ProbeOffset;
            var probe = host.AddComponent<ReflectionProbe>();
            probe.size = new Vector3(600, 400, 600);
            probe.boxProjection = false;
            probe.intensity = look.Reflections;
            probe.importance = 1;
            probe.resolution = 256;
            probe.hdr = true;
            probe.clearFlags = ReflectionProbeClearFlags.Skybox;
            probe.cullingMask = 1 << Visuals.SceneryLayer;
            probe.nearClipPlane = .2f;
            probe.farClipPlane = 600;
            // Capture the cubemap right away with a camera (this also works in batch mode, where the engine
            // does not refresh realtime probes), and fall back to a realtime probe if that fails.
            var cube = new RenderTexture(256, 256, 24, RenderTextureFormat.DefaultHDR)
            {
                dimension = TextureDimension.Cube,
                useMipMap = true,
                autoGenerateMips = false,
                name = "Reflejos del escenario"
            };
            var eye = new GameObject("Cámara de reflejos");
            eye.transform.SetParent(host.transform, false);
            var camera = eye.AddComponent<Camera>();
            camera.enabled = false;
            camera.cullingMask = probe.cullingMask;
            camera.clearFlags = CameraClearFlags.Skybox;
            camera.nearClipPlane = .2f;
            camera.farClipPlane = 600;
            camera.allowHDR = true;
            UniversalAdditionalCameraData data = camera.GetUniversalAdditionalCameraData();
            data.renderPostProcessing = false;
            data.antialiasing = AntialiasingMode.None;
            if (GraphicsSettings.currentRenderPipeline is UniversalRenderPipelineAsset pipeline && pipeline.rendererDataList.Length > 1)
                data.SetRenderer(1);
            bool captured = false;
            try
            {
                captured = camera.RenderToCubemap(cube, 63);
            }
            catch (Exception error)
            {
                Debug.LogWarning($"GangFight · reflejos por cámara no disponibles: {error.Message}");
            }
            UnityEngine.Object.Destroy(eye);
            if (captured)
            {
                cube.GenerateMips();
                probe.mode = ReflectionProbeMode.Custom;
                probe.customBakedTexture = cube;
            }
            else
            {
                cube.Release();
                probe.mode = ReflectionProbeMode.Realtime;
                probe.refreshMode = ReflectionProbeRefreshMode.ViaScripting;
                probe.timeSlicingMode = ReflectionProbeTimeSlicingMode.NoTimeSlicing;
                probe.shadowDistance = 0;
                probe.RenderProbe();
            }
            StageReadyAt = Time.realtimeSinceStartup;
            Debug.Log($"GANGFIGHT_STAGE stage={stage.Id} build={(Time.realtimeSinceStartup - stage.AttachedAt) * 1000:F0}ms " +
                $"textures={Surfaces.BakeSeconds * 1000:F0}ms " +
                $"probe={captured} t={Time.realtimeSinceStartup:F2}s" +
                (built > 0 ? $" blocked={(built - stage.AttachedAt) * 1000:F0}ms" : ""));
        }

        // Ambient light as spherical harmonics: sky from above, ground from below, the horizon in between
        // and a warm bounce coming back from the sunlit side.
        private static void ApplyAmbient(Ambience look)
        {
            float k = look.AmbientIntensity;
            RenderSettings.ambientMode = AmbientMode.Trilight;
            RenderSettings.ambientSkyColor = look.AmbientSky * k;
            RenderSettings.ambientEquatorColor = look.AmbientEquator * k;
            RenderSettings.ambientGroundColor = look.AmbientGround * k;
            Color sky = look.AmbientSky.linear * k, equator = look.AmbientEquator.linear * k, ground = look.AmbientGround.linear * k;
            var sh = new SphericalHarmonicsL2();
            sh.AddAmbientLight(equator);
            AddLobe(ref sh, Vector3.up, sky - equator);
            AddLobe(ref sh, Vector3.down, ground - equator);
            if (look.Bounce.maxColorComponent > .001f)
            {
                Vector3 toward = -look.SunDirection;
                toward.y = Mathf.Abs(toward.y) * .35f + .15f;
                AddLobe(ref sh, toward.normalized, look.Bounce.linear * k);
            }
            RenderSettings.ambientProbe = sh;
        }

        private static void AddLobe(ref SphericalHarmonicsL2 sh, Vector3 direction, Color color)
        {
            if (lobePeak <= 0)
            {
                var probe = new SphericalHarmonicsL2();
                probe.AddDirectionalLight(Vector3.up, Color.white, 1);
                var result = new Color[1];
                probe.Evaluate(new[] { Vector3.up }, result);
                lobePeak = Mathf.Max(.001f, result[0].r);
            }
            sh.AddDirectionalLight(direction, color, 1 / lobePeak);
        }

        public static Camera CreateCamera(Transform parent)
        {
            var host = new GameObject("Cámara") { tag = "MainCamera" };
            host.transform.SetParent(parent, false);
            var camera = host.AddComponent<Camera>();
            camera.clearFlags = CameraClearFlags.Skybox;
            camera.fieldOfView = 38;
            camera.nearClipPlane = .1f;
            camera.farClipPlane = 600;
            camera.allowHDR = true;
            camera.allowMSAA = true;
            var data = camera.GetUniversalAdditionalCameraData();
            data.renderPostProcessing = true;
            data.antialiasing = AntialiasingMode.None;
            data.renderShadows = true;
            data.requiresDepthTexture = true;
            data.requiresColorTexture = true;
            host.AddComponent<AudioListener>();
            return camera;
        }
    }

    // Keeps the background blur focused on the action and, with --gf-perf, reports frame times. In batch mode
    // nothing is drawn unless requested, so perf runs render the main view at 1080p with 4x MSAA every frame and
    // wait for the GPU, which gives a pessimistic frame time.
    [DefaultExecutionOrder(20000)]
    internal sealed class AtmosphereDriver : MonoBehaviour
    {
        private Transform center;
        private DepthOfField focus;
        private static readonly bool Perf = Array.IndexOf(Environment.GetCommandLineArgs(), "--gf-perf") >= 0;
        private static RenderTexture perfTarget;
        private readonly List<float> frames = new();
        private float perfStart = -1;

        public void Setup(Transform arena, DepthOfField depthOfField)
        {
            center = arena;
            focus = depthOfField;
        }

        private void LateUpdate()
        {
            Camera view = Camera.main;
            if (focus != null && view && center)
            {
                float distance = Vector3.Distance(view.transform.position, center.position + Vector3.up);
                focus.gaussianStart.value = distance + 9;
                focus.gaussianEnd.value = distance + 60;
            }
            if (!Perf)
                return;
            if (Application.isBatchMode && view && !view.targetTexture)
            {
                if (!perfTarget)
                    perfTarget = new RenderTexture(1920, 1080, 24, RenderTextureFormat.ARGB32) { antiAliasing = 4, name = "Medición" };
                Mirror.Reference = new Vector2Int(1920, 1080);
                var request = new RenderPipeline.StandardRequest { destination = perfTarget };
                if (RenderPipeline.SupportsRenderRequest(view, request))
                    RenderPipeline.SubmitRenderRequest(view, request);
                UnityEngine.Rendering.AsyncGPUReadback.Request(perfTarget, 0, 0, 1, 0, 1, 0, 1).WaitForCompletion();
            }
            if (perfStart < 0)
                perfStart = Time.realtimeSinceStartup;
            // Skip the first second while shaders and probes warm up.
            if (Time.realtimeSinceStartup - perfStart > 1)
                frames.Add(Time.unscaledDeltaTime);
            if (frames.Count >= 240)
            {
                frames.Sort();
                float sum = 0;
                foreach (float f in frames)
                    sum += f;
                float mean = sum / frames.Count;
                Debug.Log($"GANGFIGHT_PERF stage={transform.parent?.GetComponentInChildren<StageMarker>()?.Stage.Id} " +
                    $"fps={1 / mean:F1} ms={mean * 1000:F2} p95={frames[(int)(frames.Count * .95f)] * 1000:F2} " +
                    $"size={(view && view.targetTexture ? view.targetTexture.width : perfTarget ? perfTarget.width : view ? view.pixelWidth : 0)}");
                frames.Clear();
            }
        }
    }
}
