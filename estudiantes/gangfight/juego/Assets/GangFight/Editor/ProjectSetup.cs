using System;
using System.IO;
using System.Linq;
using System.Reflection;
using UnityEditor;
using UnityEngine;
using UnityEngine.Rendering;
using UnityEngine.Rendering.Universal;

namespace GangFight.Editor
{
    // Prepares the render pipeline, color space, input handling and the material templates that the
    // procedural game builds at runtime. Running it again only fills in what is missing.
    public static class ProjectSetup
    {
        private const string SettingsFolder = "Assets/GangFight/Settings";
        private const string MaterialFolder = "Assets/GangFight/Resources/Materials";
        private const string PipelinePath = SettingsFolder + "/GangFightURP.asset";
        private const string RendererPath = SettingsFolder + "/GangFightRenderer.asset";
        // A light renderer without ambient occlusion for the planar water reflection camera.
        private const string MirrorRendererPath = SettingsFolder + "/GangFightMirrorRenderer.asset";

        [MenuItem("GangFight/Configurar gráficos y controles")]
        public static void Apply()
        {
            Directory.CreateDirectory(SettingsFolder);
            Directory.CreateDirectory(MaterialFolder);

            var renderer = AssetDatabase.LoadAssetAtPath<UniversalRendererData>(RendererPath);
            if (!renderer)
            {
                renderer = ScriptableObject.CreateInstance<UniversalRendererData>();
                renderer.postProcessData = (PostProcessData)typeof(PostProcessData)
                    .GetMethod("GetDefaultPostProcessData", BindingFlags.Static | BindingFlags.NonPublic)
                    .Invoke(null, null);
                AssetDatabase.CreateAsset(renderer, RendererPath);
                ResourceReloader.ReloadAllNullIn(renderer, UniversalRenderPipelineAsset.packagePath);
            }
            if (!renderer.rendererFeatures.Any(feature => feature is ScreenSpaceAmbientOcclusion))
            {
                var occlusion = ScriptableObject.CreateInstance<ScreenSpaceAmbientOcclusion>();
                occlusion.name = "Oclusión ambiental";
                AssetDatabase.AddObjectToAsset(occlusion, renderer);
                renderer.rendererFeatures.Add(occlusion);
                var settings = new SerializedObject(occlusion);
                settings.FindProperty("m_Settings.Intensity").floatValue = 1.35f;
                settings.FindProperty("m_Settings.Radius").floatValue = .32f;
                settings.FindProperty("m_Settings.DirectLightingStrength").floatValue = .18f;
                settings.FindProperty("m_Settings.Falloff").floatValue = 60;
                settings.ApplyModifiedPropertiesWithoutUndo();
                EditorUtility.SetDirty(renderer);
                AssetDatabase.SaveAssets();
                typeof(ScriptableRendererData).GetMethod("ValidateRendererFeatures",
                    BindingFlags.Instance | BindingFlags.NonPublic)?.Invoke(renderer, null);
                EditorUtility.SetDirty(renderer);
            }

            var mirror = AssetDatabase.LoadAssetAtPath<UniversalRendererData>(MirrorRendererPath);
            if (!mirror)
            {
                mirror = ScriptableObject.CreateInstance<UniversalRendererData>();
                mirror.postProcessData = renderer.postProcessData;
                AssetDatabase.CreateAsset(mirror, MirrorRendererPath);
                ResourceReloader.ReloadAllNullIn(mirror, UniversalRenderPipelineAsset.packagePath);
                EditorUtility.SetDirty(mirror);
            }

            var pipeline = AssetDatabase.LoadAssetAtPath<UniversalRenderPipelineAsset>(PipelinePath);
            if (!pipeline)
            {
                pipeline = UniversalRenderPipelineAsset.Create(renderer);
                AssetDatabase.CreateAsset(pipeline, PipelinePath);
            }
            pipeline.supportsHDR = true;
            pipeline.msaaSampleCount = 4;
            pipeline.renderScale = 1;
            pipeline.supportsCameraDepthTexture = true;
            pipeline.mainLightShadowmapResolution = 4096;
            pipeline.shadowDistance = 55;
            pipeline.shadowCascadeCount = 2;
            pipeline.cascade2Split = .28f;
            pipeline.shadowDepthBias = .6f;
            pipeline.shadowNormalBias = .55f;
            pipeline.maxAdditionalLightsCount = 8;
            pipeline.additionalLightsShadowmapResolution = 2048;
            pipeline.colorGradingMode = ColorGradingMode.HighDynamicRange;
            var pipelineSettings = new SerializedObject(pipeline);
            pipelineSettings.FindProperty("m_SoftShadowQuality").intValue = 3;
            pipelineSettings.FindProperty("m_SoftShadowsSupported").boolValue = true;
            pipelineSettings.FindProperty("m_MainLightShadowsSupported").boolValue = true;
            pipelineSettings.FindProperty("m_AdditionalLightsRenderingMode").intValue = (int)LightRenderingMode.PerPixel;
            pipelineSettings.FindProperty("m_AdditionalLightShadowsSupported").boolValue = true;
            SerializedProperty renderers = pipelineSettings.FindProperty("m_RendererDataList");
            if (renderers.arraySize < 2)
                renderers.arraySize = 2;
            renderers.GetArrayElementAtIndex(0).objectReferenceValue = renderer;
            renderers.GetArrayElementAtIndex(1).objectReferenceValue = mirror;
            pipelineSettings.ApplyModifiedPropertiesWithoutUndo();
            EditorUtility.SetDirty(pipeline);

            GraphicsSettings.defaultRenderPipeline = pipeline;
            for (int level = 0; level < QualitySettings.names.Length; level++)
            {
                QualitySettings.SetQualityLevel(level, false);
                QualitySettings.renderPipeline = null;
            }
            QualitySettings.SetQualityLevel(QualitySettings.names.Length - 1, false);
            Type globalSettings = typeof(UniversalRenderPipelineAsset).Assembly
                .GetType("UnityEngine.Rendering.Universal.UniversalRenderPipelineGlobalSettings");
            globalSettings?.GetMethod("Ensure", BindingFlags.Static | BindingFlags.NonPublic | BindingFlags.Public)
                ?.Invoke(null, new object[] { true });

            PlayerSettings.colorSpace = ColorSpace.Linear;
            var player = new SerializedObject(Unsupported.GetSerializedAssetInterfaceSingleton("PlayerSettings"));
            player.FindProperty("activeInputHandler").intValue = 2;
            player.ApplyModifiedPropertiesWithoutUndo();

            var graphics = new SerializedObject(AssetDatabase.LoadAllAssetsAtPath("ProjectSettings/GraphicsSettings.asset")[0]);
            graphics.FindProperty("m_FogStripping").intValue = 1;
            graphics.FindProperty("m_FogKeepLinear").boolValue = true;
            graphics.FindProperty("m_FogKeepExp").boolValue = true;
            graphics.FindProperty("m_FogKeepExp2").boolValue = true;
            graphics.ApplyModifiedPropertiesWithoutUndo();

            Template("Lit", "Universal Render Pipeline/Lit", material =>
            {
                material.SetFloat("_Smoothness", .32f);
                material.enableInstancing = true;
            });
            Template("LitEmissive", "Universal Render Pipeline/Lit", material =>
            {
                material.SetFloat("_Smoothness", .4f);
                material.EnableKeyword("_EMISSION");
                material.SetColor("_EmissionColor", Color.white);
                material.globalIlluminationFlags = MaterialGlobalIlluminationFlags.None;
            });
            Template("LitTransparent", "Universal Render Pipeline/Lit", material =>
            {
                material.SetFloat("_Surface", 1);
                material.SetFloat("_Blend", 0);
                material.SetFloat("_Smoothness", .85f);
                material.SetOverrideTag("RenderType", "Transparent");
                material.SetFloat("_SrcBlend", (float)BlendMode.SrcAlpha);
                material.SetFloat("_DstBlend", (float)BlendMode.OneMinusSrcAlpha);
                material.SetFloat("_SrcBlendAlpha", (float)BlendMode.One);
                material.SetFloat("_DstBlendAlpha", (float)BlendMode.OneMinusSrcAlpha);
                material.SetFloat("_ZWrite", 0);
                material.EnableKeyword("_SURFACE_TYPE_TRANSPARENT");
                material.renderQueue = (int)RenderQueue.Transparent;
                material.SetShaderPassEnabled("DepthOnly", false);
                material.SetShaderPassEnabled("ShadowCaster", false);
            });
            // Procedural PBR surfaces: normal map, smoothness from the albedo alpha, optional metal or emission.
            // The keywords live on these templates so the player build keeps the matching shader variants.
            Template("LitSurface", "Universal Render Pipeline/Lit", material =>
            {
                material.SetFloat("_Smoothness", 1);
                material.SetFloat("_SmoothnessTextureChannel", 1);
                material.EnableKeyword("_NORMALMAP");
                material.EnableKeyword("_SMOOTHNESS_TEXTURE_ALBEDO_CHANNEL_A");
                material.enableInstancing = true;
            });
            Template("LitSurfaceMetal", "Universal Render Pipeline/Lit", material =>
            {
                material.SetFloat("_Smoothness", 1);
                material.SetFloat("_Metallic", 1);
                material.EnableKeyword("_NORMALMAP");
                material.EnableKeyword("_METALLICSPECGLOSSMAP");
                material.enableInstancing = true;
            });
            Template("LitSurfaceEmissive", "Universal Render Pipeline/Lit", material =>
            {
                material.SetFloat("_Smoothness", 1);
                material.SetFloat("_SmoothnessTextureChannel", 1);
                material.EnableKeyword("_NORMALMAP");
                material.EnableKeyword("_SMOOTHNESS_TEXTURE_ALBEDO_CHANNEL_A");
                material.EnableKeyword("_EMISSION");
                material.SetColor("_EmissionColor", Color.white);
                material.globalIlluminationFlags = MaterialGlobalIlluminationFlags.None;
            });
            Template("LitFoliage", "Universal Render Pipeline/Lit", material =>
            {
                material.SetFloat("_AlphaClip", 1);
                material.SetFloat("_Cutoff", .45f);
                material.SetFloat("_Cull", 0);
                material.SetFloat("_Smoothness", .12f);
                material.EnableKeyword("_ALPHATEST_ON");
                material.SetOverrideTag("RenderType", "TransparentCutout");
                material.renderQueue = (int)RenderQueue.AlphaTest;
                material.doubleSidedGI = true;
                material.enableInstancing = true;
            });
            // The luchadores' gummy candy: plain for the jelly body and costume, mapped for masks with glossy eyes.
            Template("Gummy", "GangFight/Gummy", material =>
            {
                material.EnableKeyword("_EMISSION");
                material.SetColor("_EmissionColor", Color.black);
                material.globalIlluminationFlags = MaterialGlobalIlluminationFlags.None;
            });
            Template("GummyMapped", "GangFight/Gummy", material =>
            {
                material.EnableKeyword("_EMISSION");
                material.EnableKeyword("_NORMALMAP");
                material.EnableKeyword("_SMOOTHNESS_TEXTURE_ALBEDO_CHANNEL_A");
                material.SetColor("_EmissionColor", Color.black);
                material.globalIlluminationFlags = MaterialGlobalIlluminationFlags.None;
            });
            Template("Unlit", "Universal Render Pipeline/Unlit", material => material.enableInstancing = true);
            Template("ParticleAdditive", "Universal Render Pipeline/Particles/Unlit", material =>
            {
                material.SetFloat("_Surface", 1);
                material.SetFloat("_Blend", 2);
                material.SetOverrideTag("RenderType", "Transparent");
                material.SetFloat("_SrcBlend", (float)BlendMode.SrcAlpha);
                material.SetFloat("_DstBlend", (float)BlendMode.One);
                material.SetFloat("_ZWrite", 0);
                material.EnableKeyword("_SURFACE_TYPE_TRANSPARENT");
                material.renderQueue = (int)RenderQueue.Transparent;
            });
            Template("ParticleAlpha", "Universal Render Pipeline/Particles/Unlit", material =>
            {
                material.SetFloat("_Surface", 1);
                material.SetFloat("_Blend", 0);
                material.SetOverrideTag("RenderType", "Transparent");
                material.SetFloat("_SrcBlend", (float)BlendMode.SrcAlpha);
                material.SetFloat("_DstBlend", (float)BlendMode.OneMinusSrcAlpha);
                material.SetFloat("_ZWrite", 0);
                material.EnableKeyword("_SURFACE_TYPE_TRANSPARENT");
                material.renderQueue = (int)RenderQueue.Transparent;
            });

            AssetDatabase.SaveAssets();
            AssetDatabase.Refresh();
            Debug.Log("GANGFIGHT_SETUP_OK");
        }

        private static void Template(string name, string shaderName, Action<Material> configure)
        {
            string path = $"{MaterialFolder}/{name}.mat";
            var material = AssetDatabase.LoadAssetAtPath<Material>(path);
            Shader shader = Shader.Find(shaderName);
            if (!shader)
                throw new InvalidOperationException($"No se encontró el shader {shaderName}.");
            if (!material)
            {
                material = new Material(shader) { name = name };
                AssetDatabase.CreateAsset(material, path);
            }
            material.shader = shader;
            configure(material);
            EditorUtility.SetDirty(material);
        }
    }
}
