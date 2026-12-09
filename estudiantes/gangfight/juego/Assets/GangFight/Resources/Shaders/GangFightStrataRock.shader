Shader "GangFight/StrataRock"
{
    // World-space rock and ground for large procedural landforms (canyon walls, rock towers, pyramids):
    // triplanar rock tinted by horizontal strata bands from a height gradient, ground (soil, grass, moss) on
    // surfaces that face up, dark varnish streaks down steep faces, sky occlusion that deepens toward the bottom
    // of a gorge, and aerial perspective with a height mist that warms toward the sun. Lit by URP: main light
    // with soft shadows, additional lights, ambient probe, reflection probe and screen-space occlusion.
    // uv1 (optional, from MeshKit.Combine extras or the stage meshes): x = baked occlusion, y = ground bias,
    // z = brightness variation, w = strata offset in metres.
    Properties
    {
        _RockMap ("Roca (albedo + suavidad)", 2D) = "grey" {}
        _RockNormal ("Roca (normales)", 2D) = "bump" {}
        _GroundMap ("Suelo (albedo + suavidad)", 2D) = "grey" {}
        _GroundNormal ("Suelo (normales)", 2D) = "bump" {}
        _StrataMap ("Estratos (gradiente en altura)", 2D) = "white" {}
        _GroundTint ("Tinte de suelo", Color) = (1, 1, 1, 1)
        _Scales ("Metros por mosaico: roca, variación, suelo, ruido", Vector) = (6, 23, 4, 18)
        _Strata ("Estratos: y inferior, y superior, ondulación, inclinación", Vector) = (-100, 20, 1.5, 0)
        _Ground ("Suelo: inicio, ancho, ruido, fuerza", Vector) = (0.6, 0.18, 0.35, 1)
        _Streaks ("Escurrimientos: fuerza, escala, macro, relieve", Vector) = (0.35, 1, 0.35, 1)
        _Gorge ("Garganta: y sin sol, y con sol, ambiente al fondo, sombra", Vector) = (-1000, -999, 1, 0)
        _GorgeTint ("Tinte del fondo", Color) = (0.75, 0.85, 1, 1)
        _Haze ("Neblina: y base, caída, densidad, brillo al sol", Vector) = (-60, 20, 0, 6)
        _HazeColor ("Neblina", Color) = (0.7, 0.75, 0.85, 1)
        _GlowColor ("Bruma hacia el sol (a = fuerza)", Color) = (1, 0.8, 0.55, 0)
        _RockOffset ("Desplazamiento de la roca", Vector) = (0, 0, 0, 0)
    }
    SubShader
    {
        Tags { "RenderType"="Opaque" "RenderPipeline"="UniversalPipeline" "Queue"="Geometry" }

        HLSLINCLUDE
        #include "Packages/com.unity.render-pipelines.universal/ShaderLibrary/Core.hlsl"

        CBUFFER_START(UnityPerMaterial)
            float4 _RockMap_ST;
            half4 _GroundTint, _GorgeTint, _HazeColor, _GlowColor;
            float4 _Scales, _Strata, _Ground, _Streaks, _Gorge, _Haze, _RockOffset;
        CBUFFER_END
        ENDHLSL

        Pass
        {
            Name "ForwardLit"
            Tags { "LightMode"="UniversalForward" }
            Cull Back
            ZWrite On

            HLSLPROGRAM
            #pragma target 3.5
            #pragma vertex vert
            #pragma fragment frag
            #pragma multi_compile _ _MAIN_LIGHT_SHADOWS _MAIN_LIGHT_SHADOWS_CASCADE _MAIN_LIGHT_SHADOWS_SCREEN
            #pragma multi_compile _ _ADDITIONAL_LIGHTS
            #pragma multi_compile_fragment _ _ADDITIONAL_LIGHT_SHADOWS
            #pragma multi_compile_fragment _ _SHADOWS_SOFT _SHADOWS_SOFT_LOW _SHADOWS_SOFT_MEDIUM _SHADOWS_SOFT_HIGH
            #pragma multi_compile_fragment _ _SCREEN_SPACE_OCCLUSION

            #include "Packages/com.unity.render-pipelines.universal/ShaderLibrary/Lighting.hlsl"

            TEXTURE2D(_RockMap); SAMPLER(sampler_RockMap);
            TEXTURE2D(_RockNormal);
            TEXTURE2D(_GroundMap); SAMPLER(sampler_GroundMap);
            TEXTURE2D(_GroundNormal);
            TEXTURE2D(_StrataMap); SAMPLER(sampler_StrataMap);
            float4 _GangFightSunDirection, _GangFightSunColor, _GangFightFog;
            half4 _GangFightFogColor;

            struct Attributes
            {
                float4 positionOS : POSITION;
                float3 normalOS : NORMAL;
                float4 extra : TEXCOORD1;
            };

            struct Varyings
            {
                float4 positionCS : SV_POSITION;
                float3 positionWS : TEXCOORD0;
                float3 normalWS : TEXCOORD1;
                float4 extra : TEXCOORD2;
            };

            Varyings vert(Attributes v)
            {
                Varyings o;
                VertexPositionInputs p = GetVertexPositionInputs(v.positionOS.xyz);
                o.positionCS = p.positionCS;
                o.positionWS = p.positionWS;
                o.normalWS = TransformObjectToWorldNormal(v.normalOS);
                o.extra = v.extra;
                return o;
            }

            float hash13(float3 p)
            {
                p = frac(p * 0.1031);
                p += dot(p, p.zyx + 31.32);
                return frac((p.x + p.y) * p.z);
            }

            float noise3(float3 x)
            {
                float3 i = floor(x);
                float3 f = frac(x);
                f = f * f * (3 - 2 * f);
                return lerp(lerp(lerp(hash13(i), hash13(i + float3(1, 0, 0)), f.x),
                                 lerp(hash13(i + float3(0, 1, 0)), hash13(i + float3(1, 1, 0)), f.x), f.y),
                            lerp(lerp(hash13(i + float3(0, 0, 1)), hash13(i + float3(1, 0, 1)), f.x),
                                 lerp(hash13(i + float3(0, 1, 1)), hash13(i + float3(1, 1, 1)), f.x), f.y), f.z);
            }

            half3 DecodeNormal(half4 packed)
            {
                half3 n;
                n.xy = packed.rg * 2 - 1;
                n.z = sqrt(saturate(1 - dot(n.xy, n.xy)));
                return n;
            }

            half4 frag(Varyings i) : SV_Target
            {
                float3 P = i.positionWS;
                half3 Ng = normalize(i.normalWS);
                float3 toCamera = _WorldSpaceCameraPos - P;
                float distance = length(toCamera);
                half3 V = toCamera / max(distance, 1e-4);

                // ---- Rock: triplanar, tinted by strata ----
                // Sharp blend weights so most pixels sample one or two projections only.
                float3 w = pow(abs(Ng), 6);
                w /= (w.x + w.y + w.z);
                w = saturate((w - 0.04) / 0.92);
                w /= (w.x + w.y + w.z);
                float tile = 1 / _Scales.x;
                float3 T = P + _RockOffset.xyz;
                half relief = _Streaks.w;
                half4 rock = 0;
                half3 blended = 0;
                [branch] if (w.x > 0)
                {
                    float2 uv = T.zy * tile;
                    rock += SAMPLE_TEXTURE2D(_RockMap, sampler_RockMap, uv) * w.x;
                    half3 n = DecodeNormal(SAMPLE_TEXTURE2D(_RockNormal, sampler_RockMap, uv));
                    n = half3(n.xy * relief + Ng.zy, n.z * Ng.x);
                    blended += n.zyx * w.x;
                }
                [branch] if (w.y > 0)
                {
                    float2 uv = T.xz * tile + 0.37;
                    rock += SAMPLE_TEXTURE2D(_RockMap, sampler_RockMap, uv) * w.y;
                    half3 n = DecodeNormal(SAMPLE_TEXTURE2D(_RockNormal, sampler_RockMap, uv));
                    n = half3(n.xy * relief + Ng.xz, n.z * Ng.y);
                    blended += n.xzy * w.y;
                }
                [branch] if (w.z > 0)
                {
                    float2 uv = T.xy * tile;
                    rock += SAMPLE_TEXTURE2D(_RockMap, sampler_RockMap, uv) * w.z;
                    half3 n = DecodeNormal(SAMPLE_TEXTURE2D(_RockNormal, sampler_RockMap, uv));
                    n = half3(n.xy * relief + Ng.xy, n.z * Ng.z);
                    blended += n.xyz * w.z;
                }
                half3 rockNormal = normalize(blended);

                // Large-scale variation so the tiles never read, and dark varnish streaks down steep faces.
                float macro = noise3(P / _Scales.y);
                float steep = saturate(1 - abs(Ng.y) * 1.6);
                float streak = noise3(float3(P.x * 0.45, P.y * 0.035, P.z * 0.45) * _Streaks.y);
                streak = smoothstep(0.55, 0.85, streak) * steep * _Streaks.x;

                float warp = (noise3(float3(P.x, 0, P.z) / 37) - 0.5) * _Strata.z + i.extra.w + P.x * _Strata.w;
                float band = (P.y + warp - _Strata.x) / (_Strata.y - _Strata.x);
                half3 strata = SAMPLE_TEXTURE2D(_StrataMap, sampler_StrataMap, float2(band, 0.5)).rgb;
                half3 albedo = strata * rock.rgb * 2;
                albedo *= lerp(1 - _Streaks.z, 1 + _Streaks.z * 0.6, macro) * (1 + i.extra.z);
                albedo *= 1 - streak;
                half smoothness = rock.a * (1 - streak * 0.3);

                // ---- Ground on surfaces that face up ----
                half3 N = rockNormal;
                float cover = Ng.y + i.extra.y + _Ground.z * 0.5;
                [branch] if (cover > _Ground.x && _Ground.w > 0)
                {
                    float patch = noise3(P / _Scales.w);
                    cover = Ng.y + (patch - 0.5) * _Ground.z + i.extra.y;
                    cover = smoothstep(_Ground.x, _Ground.x + _Ground.y, cover) * _Ground.w;
                    // Ground hugs the rock texture: it fills the low spots first.
                    cover = saturate(cover * 1.25 - (rock.a - 0.25) * 0.4 * (1 - cover));
                    float2 uvG = P.xz / _Scales.z;
                    half4 ground = SAMPLE_TEXTURE2D(_GroundMap, sampler_GroundMap, uvG) * _GroundTint;
                    half3 nG = DecodeNormal(SAMPLE_TEXTURE2D(_GroundNormal, sampler_GroundMap, uvG));
                    nG = half3(nG.xy + Ng.xz, nG.z * Ng.y);
                    albedo = lerp(albedo, ground.rgb, cover);
                    N = normalize(lerp(rockNormal, normalize(nG.xzy), cover));
                    smoothness = lerp(smoothness, ground.a, cover);
                }
                else
                    cover = 0;
                half occlusion = saturate(1 - i.extra.x);

                // ---- Gorge: less sky and less sun toward the bottom ----
                float open = saturate((P.y - _Gorge.x) / max(0.01, _Gorge.y - _Gorge.x));
                open = open * open * (3 - 2 * open);
                half3 ambientScale = lerp(_GorgeTint.rgb * _Gorge.z, 1, open);
                half sunScale = lerp(1 - _Gorge.w, 1, open);

                // ---- Lighting ----
                BRDFData brdf;
                half alpha = 1;
                InitializeBRDFData(albedo, 0, half3(0, 0, 0), smoothness, alpha, brdf);
                float2 screenUV = GetNormalizedScreenSpaceUV(i.positionCS);
                AmbientOcclusionFactor ao = CreateAmbientOcclusionFactor(screenUV, occlusion);
                half4 shadowMask = half4(1, 1, 1, 1);
                float4 shadowCoord = TransformWorldToShadowCoord(P);
                Light mainLight = GetMainLight(shadowCoord, P, shadowMask);
                mainLight.shadowAttenuation *= sunScale;
                mainLight.color *= ao.directAmbientOcclusion;
                half3 bakedGI = SampleSHPixel(half3(0, 0, 0), N) * ambientScale;
                half3 color = GlobalIllumination(brdf, bakedGI, ao.indirectAmbientOcclusion, P, N, V);
                color += LightingPhysicallyBased(brdf, mainLight, N, V);
                #if defined(_ADDITIONAL_LIGHTS)
                    InputData inputData = (InputData)0;
                    inputData.positionWS = P;
                    inputData.normalizedScreenSpaceUV = screenUV;
                    uint lightCount = GetAdditionalLightsCount();
                    LIGHT_LOOP_BEGIN(lightCount)
                        Light light = GetAdditionalLight(lightIndex, P, shadowMask);
                        color += LightingPhysicallyBased(brdf, light, N, V) * ao.directAmbientOcclusion;
                    LIGHT_LOOP_END
                #endif

                // ---- Aerial perspective: the stage fog, mist that pools low, warmer toward the sun ----
                float f = _GangFightFog.x * distance;
                float fog = 1 - exp2(-f * f);
                float k = 1 / max(0.01, _Haze.y);
                float h0 = (_WorldSpaceCameraPos.y - _Haze.x) * k, h1 = (P.y - _Haze.x) * k;
                float rise = h1 - h0;
                float layer = abs(rise) > 1e-3 ? (exp(-max(-8, h0)) - exp(-max(-8, h1))) / rise : exp(-max(-8, h0));
                float mist = 1 - exp(-_Haze.z * max(0, layer) * distance);
                float toSun = pow(saturate(dot(-V, normalize(_GangFightSunDirection.xyz))), _Haze.w) * _GlowColor.a;
                half3 mistColor = lerp(_HazeColor.rgb, _GlowColor.rgb, toSun);
                color = lerp(color, mistColor, saturate(mist));
                half3 fogColor = lerp(_GangFightFogColor.rgb, _GlowColor.rgb, toSun * 0.6);
                color = lerp(color, fogColor, saturate(fog));
                return half4(color, 1);
            }
            ENDHLSL
        }

        Pass
        {
            Name "ShadowCaster"
            Tags { "LightMode"="ShadowCaster" }
            ZWrite On
            ZTest LEqual
            ColorMask 0
            Cull Back

            HLSLPROGRAM
            #pragma target 3.5
            #pragma vertex vert
            #pragma fragment frag
            #pragma multi_compile_vertex _ _CASTING_PUNCTUAL_LIGHT_SHADOW
            #include "Packages/com.unity.render-pipelines.universal/ShaderLibrary/Shadows.hlsl"

            float3 _LightDirection;
            float3 _LightPosition;

            struct Attributes { float4 positionOS : POSITION; float3 normalOS : NORMAL; };
            struct Varyings { float4 positionCS : SV_POSITION; };

            Varyings vert(Attributes v)
            {
                Varyings o;
                float3 positionWS = TransformObjectToWorld(v.positionOS.xyz);
                float3 normalWS = TransformObjectToWorldNormal(v.normalOS);
                #if defined(_CASTING_PUNCTUAL_LIGHT_SHADOW)
                    float3 lightDirection = normalize(_LightPosition - positionWS);
                #else
                    float3 lightDirection = _LightDirection;
                #endif
                o.positionCS = ApplyShadowClamping(TransformWorldToHClip(ApplyShadowBias(positionWS, normalWS, lightDirection)));
                return o;
            }

            half4 frag(Varyings i) : SV_Target { return 0; }
            ENDHLSL
        }

        Pass
        {
            Name "DepthOnly"
            Tags { "LightMode"="DepthOnly" }
            ZWrite On
            ColorMask R
            Cull Back

            HLSLPROGRAM
            #pragma target 3.5
            #pragma vertex vert
            #pragma fragment frag

            struct Attributes { float4 positionOS : POSITION; };
            struct Varyings { float4 positionCS : SV_POSITION; };

            Varyings vert(Attributes v)
            {
                Varyings o;
                o.positionCS = TransformObjectToHClip(v.positionOS.xyz);
                return o;
            }

            half frag(Varyings i) : SV_Target { return i.positionCS.z; }
            ENDHLSL
        }

        Pass
        {
            Name "DepthNormals"
            Tags { "LightMode"="DepthNormals" }
            ZWrite On
            Cull Back

            HLSLPROGRAM
            #pragma target 3.5
            #pragma vertex vert
            #pragma fragment frag

            struct Attributes { float4 positionOS : POSITION; float3 normalOS : NORMAL; };
            struct Varyings { float4 positionCS : SV_POSITION; half3 normalWS : TEXCOORD0; };

            Varyings vert(Attributes v)
            {
                Varyings o;
                o.positionCS = TransformObjectToHClip(v.positionOS.xyz);
                o.normalWS = TransformObjectToWorldNormal(v.normalOS);
                return o;
            }

            half4 frag(Varyings i) : SV_Target
            {
                return half4(NormalizeNormalPerPixel(i.normalWS), 0);
            }
            ENDHLSL
        }
    }
    Fallback Off
}
