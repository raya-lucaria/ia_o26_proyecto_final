using UnityEngine;
using UnityEngine.Rendering;
using UnityEngine.Rendering.Universal;

namespace GangFight
{
    // Applies a stage's lighting, sky, fog and post-processing.
    internal static class Atmosphere
    {
        private static Material sky;
        public static Light Sun { get; private set; }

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

            RenderSettings.ambientMode = AmbientMode.Trilight;
            RenderSettings.ambientSkyColor = look.AmbientSky * look.AmbientIntensity;
            RenderSettings.ambientEquatorColor = look.AmbientEquator * look.AmbientIntensity;
            RenderSettings.ambientGroundColor = look.AmbientGround * look.AmbientIntensity;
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
            sky.SetFloat("_Stars", look.Stars);
            sky.SetFloat("_Clouds", look.Clouds);
            sky.SetColor("_CloudColor", look.CloudColor);
            RenderSettings.skybox = sky;
            DynamicGI.UpdateEnvironment();

            Shader.SetGlobalVector("_GangFightSunDirection", look.SunDirection.normalized);
            Shader.SetGlobalColor("_GangFightSunColor", look.SunColor * look.SunIntensity * .6f);
            Shader.SetGlobalVector("_GangFightFog", new Vector4(look.FogDensity * 1.2011f, 0, 0, 0));
            Shader.SetGlobalColor("_GangFightFogColor", look.FogColor);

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
            volume.sharedProfile = profile;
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
            host.AddComponent<AudioListener>();
            return camera;
        }
    }
}
