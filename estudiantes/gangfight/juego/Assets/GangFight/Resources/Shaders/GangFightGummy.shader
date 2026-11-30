Shader "GangFight/Gummy"
{
    // The luchadores are gummy candy: URP's physically based lighting plus light that scatters through the
    // jelly. Past the terminator the lit side wraps around in the candy's own deeper color, thin parts glow
    // when the sun is behind them and a soft fresnel sheen picks up the sky. The same shader dresses the mask,
    // trunks and boots with the scattering turned down, so the whole fighter is lit as one material family.
    // Smoothness can come from the albedo alpha (glossy eyes on a satin mask) and the mask has a normal map
    // for its seams and stitching.
    Properties
    {
        [MainTexture] _BaseMap("Color", 2D) = "white" {}
        [MainColor] _BaseColor("Tinte", Color) = (1, 1, 1, 1)
        _Smoothness("Brillo", Range(0, 1)) = 0.6
        _Metallic("Metálico", Range(0, 1)) = 0
        _BumpMap("Normales", 2D) = "bump" {}
        _BumpScale("Relieve", Float) = 1
        [HDR] _EmissionColor("Destello", Color) = (0, 0, 0, 1)
        _Scatter("Color de dispersión", Color) = (1, 0.35, 0.25, 1)
        _Translucency("Contraluz", Range(0, 3)) = 0.8
        _Wrap("Luz envolvente", Range(0, 1)) = 0.5
        _Rim("Brillo de orilla", Range(0, 2)) = 0.35
        _Inner("Luz interior", Range(0, 1)) = 0.15
        _Sparkle("Destello húmedo", Range(0, 2)) = 0.8

        // Lit inputs the shared passes expect.
        [HideInInspector] _Cutoff("Alpha Cutoff", Range(0, 1)) = 0.5
        [HideInInspector] _SpecColor("Specular", Color) = (0.2, 0.2, 0.2)
        [HideInInspector] _MetallicGlossMap("Metallic", 2D) = "white" {}
        [HideInInspector] _SpecGlossMap("Specular", 2D) = "white" {}
        [HideInInspector] _OcclusionStrength("Occlusion", Range(0, 1)) = 1
        [HideInInspector] _OcclusionMap("Occlusion", 2D) = "white" {}
        [HideInInspector] _EmissionMap("Emission", 2D) = "white" {}
        [HideInInspector] _Parallax("Scale", Range(0.005, 0.08)) = 0.005
        [HideInInspector] _ParallaxMap("Height Map", 2D) = "black" {}
        [HideInInspector] _DetailMask("Detail Mask", 2D) = "white" {}
        [HideInInspector] _DetailAlbedoMapScale("Scale", Range(0, 2)) = 1
        [HideInInspector] _DetailAlbedoMap("Detail Albedo", 2D) = "linearGrey" {}
        [HideInInspector] _DetailNormalMapScale("Scale", Range(0, 2)) = 1
        [HideInInspector] _DetailNormalMap("Normal Map", 2D) = "bump" {}
        [HideInInspector] _ClearCoatMask("_ClearCoatMask", Float) = 0
        [HideInInspector] _ClearCoatSmoothness("_ClearCoatSmoothness", Float) = 0
        [HideInInspector] _Surface("__surface", Float) = 0
        [HideInInspector] _Cull("__cull", Float) = 2
        [HideInInspector] _AlphaClip("__clip", Float) = 0
        [HideInInspector] _ReceiveShadows("Receive Shadows", Float) = 1
        [HideInInspector] _WorkflowMode("WorkflowMode", Float) = 1
        [HideInInspector] _QueueOffset("Queue offset", Float) = 0
    }

    SubShader
    {
        Tags { "RenderType" = "Opaque" "RenderPipeline" = "UniversalPipeline" "UniversalMaterialType" = "Lit" "Queue" = "Geometry" }
        LOD 300

        Pass
        {
            Name "ForwardLit"
            Tags { "LightMode" = "UniversalForward" }
            Cull Back
            ZWrite On

            HLSLPROGRAM
            #pragma target 3.5
            #pragma vertex LitPassVertex
            #pragma fragment GummyFragment

            #pragma shader_feature_local _NORMALMAP
            #pragma shader_feature_local_fragment _EMISSION
            #pragma shader_feature_local_fragment _SMOOTHNESS_TEXTURE_ALBEDO_CHANNEL_A

            #pragma multi_compile _ _MAIN_LIGHT_SHADOWS _MAIN_LIGHT_SHADOWS_CASCADE _MAIN_LIGHT_SHADOWS_SCREEN
            #pragma multi_compile _ _ADDITIONAL_LIGHTS_VERTEX _ADDITIONAL_LIGHTS
            #pragma multi_compile _ EVALUATE_SH_MIXED EVALUATE_SH_VERTEX
            #pragma multi_compile_fragment _ _ADDITIONAL_LIGHT_SHADOWS
            #pragma multi_compile_fragment _ _REFLECTION_PROBE_BLENDING
            #pragma multi_compile_fragment _ _REFLECTION_PROBE_BOX_PROJECTION
            #pragma multi_compile_fragment _ _REFLECTION_PROBE_ATLAS
            #pragma multi_compile_fragment _ _SHADOWS_SOFT _SHADOWS_SOFT_LOW _SHADOWS_SOFT_MEDIUM _SHADOWS_SOFT_HIGH
            #pragma multi_compile_fragment _ _SCREEN_SPACE_OCCLUSION
            #pragma multi_compile_fragment _ _LIGHT_COOKIES
            #pragma multi_compile _ _CLUSTER_LIGHT_LOOP
            #include_with_pragmas "Packages/com.unity.render-pipelines.universal/ShaderLibrary/Fog.hlsl"
            #pragma multi_compile_instancing

            #include "Packages/com.unity.render-pipelines.universal/Shaders/LitInput.hlsl"
            #include "Packages/com.unity.render-pipelines.universal/Shaders/LitForwardPass.hlsl"

            // Outside the Lit constant buffer: these few materials skip the SRP batcher, which is fine for fighters.
            half4 _Scatter;
            half _Translucency, _Wrap, _Rim, _Inner, _Sparkle;

            // Light from one source that scatters through the jelly: wrap past the terminator and glow from behind.
            half3 Scatter(Light light, half3 normal, half3 view, half3 tint)
            {
                half ndl = dot(normal, light.direction);
                half wrap = saturate((ndl + _Wrap) / (1 + _Wrap)) - saturate(ndl);
                // Jelly carries light into its own shadow a little, so shadows soften instead of going hard.
                half shadow = lerp(0.35, 1, light.shadowAttenuation);
                half3 bent = normalize(light.direction + normal * 0.4);
                half back = pow(saturate(dot(view, -bent)), 3) * _Translucency;
                return light.color * light.distanceAttenuation * (wrap * shadow + back * lerp(0.25, 1, light.shadowAttenuation)) * tint;
            }

            void GummyFragment(Varyings input, out half4 outColor : SV_Target0)
            {
                UNITY_SETUP_INSTANCE_ID(input);
                SurfaceData surfaceData;
                InitializeStandardLitSurfaceData(input.uv, surfaceData);
                InputData inputData;
                InitializeInputData(input, surfaceData.normalTS, inputData);
                InitializeBakedGIData(input, inputData);

                half4 color = UniversalFragmentPBR(inputData, surfaceData);

                half3 normal = inputData.normalWS;
                half3 view = inputData.viewDirectionWS;
                half3 tint = _Scatter.rgb * surfaceData.albedo;
                Light mainLight = GetMainLight(inputData.shadowCoord, inputData.positionWS, inputData.shadowMask);
                half3 extra = Scatter(mainLight, normal, view, tint);
                // A tight wet glint over the broad highlight, only where the surface is glossy (the candy, the eyes).
                half3 halfway = SafeNormalize(mainLight.direction + view);
                half glint = pow(saturate(dot(normal, halfway)), 220) * _Sparkle * pow(surfaceData.smoothness, 6);
                extra += mainLight.color * mainLight.distanceAttenuation * mainLight.shadowAttenuation * glint * 3;
                #if defined(_ADDITIONAL_LIGHTS)
                uint pixelLightCount = GetAdditionalLightsCount();
                LIGHT_LOOP_BEGIN(pixelLightCount)
                    Light light = GetAdditionalLight(lightIndex, inputData.positionWS, inputData.shadowMask);
                    extra += Scatter(light, normal, view, tint) * 0.8;
                LIGHT_LOOP_END
                #endif
                // Ambient light seems to come from inside the candy, and a fresnel sheen rims the silhouette.
                half3 sky = SampleSH(normal);
                half facing = saturate(dot(normal, view));
                half fresnel = pow(1 - facing, 4);
                extra += sky * tint * _Inner;
                extra += sky * fresnel * _Rim * lerp(half3(1, 1, 1), surfaceData.albedo * 1.4, 0.4);
                color.rgb += extra;
                color.rgb = MixFog(color.rgb, inputData.fogCoord);
                outColor = half4(color.rgb, 1);
            }
            ENDHLSL
        }

        UsePass "Universal Render Pipeline/Lit/SHADOWCASTER"
        UsePass "Universal Render Pipeline/Lit/DEPTHONLY"
        UsePass "Universal Render Pipeline/Lit/DEPTHNORMALS"
    }
    FallBack "Universal Render Pipeline/Lit"
}
