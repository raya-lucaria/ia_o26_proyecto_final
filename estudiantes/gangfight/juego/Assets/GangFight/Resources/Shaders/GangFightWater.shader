Shader "GangFight/Water"
{
    Properties
    {
        _Deep ("Profunda", Color) = (0.03, 0.16, 0.2, 1)
        _Shallow ("Somera", Color) = (0.1, 0.42, 0.42, 1)
        _Reflection ("Reflejo de respaldo", Color) = (0.7, 0.6, 0.8, 1)
        _Foam ("Espuma", Color) = (0.9, 0.95, 1, 1)
        _WaveHeight ("Altura de olas", Float) = 0.05
        _WaveScale ("Escala de ondas", Float) = 1
        _Choppy ("Rizado", Float) = 1
        _FoamDistance ("Distancia de espuma", Float) = 0.35
        _Clarity ("Claridad en metros", Float) = 2.5
        _Refraction ("Refracción", Float) = 0.035
        _Distortion ("Distorsión del reflejo", Float) = 0.025
        _ReflectionStrength ("Fuerza del reflejo", Float) = 1
        _Gloss ("Brillo del sol", Float) = 900
        _Opacity ("Opacidad", Float) = 0.86
        _FresnelBias ("Reflejo mínimo", Float) = 0.02
        _Glitter ("Destellos", Float) = 1
    }
    SubShader
    {
        Tags { "Queue"="Transparent-10" "RenderType"="Transparent" "IgnoreProjector"="True" }
        Blend One Zero
        ZWrite On
        Cull Back
        Pass
        {
            CGPROGRAM
            #pragma vertex vert
            #pragma fragment frag
            #include "UnityCG.cginc"

            fixed4 _Deep, _Shallow, _Reflection, _Foam;
            float _WaveHeight, _WaveScale, _Choppy, _FoamDistance, _Opacity, _Clarity, _Refraction, _Distortion, _ReflectionStrength, _Gloss, _FresnelBias, _Glitter;
            float4 _GangFightSunDirection, _GangFightSunColor, _GangFightFog;
            fixed4 _GangFightFogColor;
            float _GangFightMirrorOn;
            sampler2D _GangFightMirrorTex;
            sampler2D _CameraOpaqueTexture;
            UNITY_DECLARE_DEPTH_TEXTURE(_CameraDepthTexture);

            struct appdata { float4 vertex : POSITION; };
            struct v2f
            {
                float4 pos : SV_POSITION;
                float3 world : TEXCOORD0;
                float4 screen : TEXCOORD1;
            };

            float swell(float2 p)
            {
                float t = _Time.y;
                float2 d1 = normalize(float2(1, 0.35)), d2 = normalize(float2(-0.4, 1)), d3 = normalize(float2(0.7, -0.8));
                return sin(dot(p, d1) * 0.9 + t * 1.1) * _WaveHeight + sin(dot(p, d2) * 1.7 + t * 1.6) * _WaveHeight * 0.55 +
                    sin(dot(p, d3) * 3.1 + t * 2.3) * _WaveHeight * 0.25;
            }

            v2f vert (appdata v)
            {
                v2f o;
                float3 world = mul(unity_ObjectToWorld, v.vertex).xyz;
                world.y += swell(world.xz);
                o.world = world;
                o.pos = UnityWorldToClipPos(world);
                o.screen = ComputeScreenPos(o.pos);
                COMPUTE_EYEDEPTH(o.screen.z);
                return o;
            }

            float hash21(float2 p)
            {
                p = frac(p * float2(123.34, 456.21));
                p += dot(p, p + 45.32);
                return frac(p.x * p.y);
            }

            float noise2(float2 p)
            {
                float2 i = floor(p), f = frac(p);
                f = f * f * (3 - 2 * f);
                return lerp(lerp(hash21(i), hash21(i + float2(1, 0)), f.x), lerp(hash21(i + float2(0, 1)), hash21(i + float2(1, 1)), f.x), f.y);
            }

            // Slope of many small directional waves plus the swell: the detail that sells the surface.
            float2 slope(float2 p)
            {
                static const float2 dirs[8] =
                {
                    float2(0.94, 0.33), float2(-0.37, 0.93), float2(0.66, -0.75), float2(-0.86, -0.5),
                    float2(0.2, 0.98), float2(0.99, -0.12), float2(-0.6, 0.8), float2(0.45, 0.89)
                };
                static const float freqs[8] = { 1.7, 2.3, 3.4, 4.9, 6.7, 9.1, 12.8, 17.3 };
                static const float speeds[8] = { 1.3, 1.6, 2.0, 2.4, 2.9, 3.4, 4.1, 4.8 };
                float t = _Time.y;
                float2 g = 0;
                for (int k = 0; k < 8; k++)
                {
                    float f = freqs[k] * _WaveScale;
                    float a = 0.018 / (1 + k * 0.6) * _Choppy;
                    g += dirs[k] * cos(dot(p, dirs[k]) * f + t * speeds[k]) * a * f;
                }
                float2 q = p * 3.1 * _WaveScale;
                float e = 0.05;
                float n0 = noise2(q + t * 0.4), nx = noise2(q + float2(e, 0) + t * 0.4), nz = noise2(q + float2(0, e) + t * 0.4);
                g += float2(nx - n0, nz - n0) / e * 0.012 * _Choppy;
                return g;
            }

            fixed4 frag (v2f i) : SV_Target
            {
                float2 g = slope(i.world.xz);
                float3 n = normalize(float3(-g.x, 1, -g.y));
                float3 view = normalize(_WorldSpaceCameraPos - i.world);
                float nv = saturate(dot(n, view));
                float fresnel = _FresnelBias + (1 - _FresnelBias) * pow(1 - nv, 5);

                float2 uv = i.screen.xy / i.screen.w;
                float surfaceDepth = i.screen.z;
                float sceneDepth = LinearEyeDepth(SAMPLE_DEPTH_TEXTURE(_CameraDepthTexture, uv));
                float thickness = max(0, sceneDepth - surfaceDepth);

                // Refraction: bend the view of what lies below, but never pull in things above the water.
                float2 bent = uv + n.xz * _Refraction * saturate(thickness * 1.5);
                float bentDepth = LinearEyeDepth(SAMPLE_DEPTH_TEXTURE(_CameraDepthTexture, bent));
                if (bentDepth < surfaceDepth)
                {
                    bent = uv;
                    bentDepth = sceneDepth;
                }
                float3 below = tex2D(_CameraOpaqueTexture, bent).rgb;
                float path = max(0, bentDepth - surfaceDepth);
                // Absorption: red goes first, so deep water turns to the deep color.
                float3 absorb = exp(-path / max(0.05, _Clarity) * float3(2.2, 1.0, 0.75));
                float3 transmitted = below * _Shallow.rgb * 1.6 * absorb + _Deep.rgb * (1 - absorb.g);

                // Reflection: the planar mirror when a stage has one, otherwise the reflection probe.
                float3 r = reflect(-view, n);
                float3 env = DecodeHDR(UNITY_SAMPLE_TEXCUBE(unity_SpecCube0, r), unity_SpecCube0_HDR);
                env = lerp(_Reflection.rgb, env, 0.85);
                if (_GangFightMirrorOn > 0.5)
                {
                    float2 mirrorUv = float2(1 - uv.x, uv.y) + n.xz * _Distortion;
                    env = tex2D(_GangFightMirrorTex, mirrorUv).rgb;
                }
                float3 color = lerp(transmitted, env * _ReflectionStrength, fresnel);

                // Sun glitter.
                float3 sun = normalize(_GangFightSunDirection.xyz);
                float spec = (pow(saturate(dot(r, sun)), _Gloss) * 2.5 + pow(saturate(dot(r, sun)), _Gloss * 0.08) * 0.04) * _Glitter;
                color += _GangFightSunColor.rgb * spec;

                // Foam where the water meets hulls, posts and banks.
                float foamNoise = noise2(i.world.xz * 5 + _Time.y * 0.5) * 0.6 + noise2(i.world.xz * 13 - _Time.y * 0.8) * 0.4;
                float edge = saturate(1 - thickness / max(0.01, _FoamDistance));
                float foam = smoothstep(0.45, 0.85, edge * (0.55 + foamNoise * 0.8));
                color = lerp(color, _Foam.rgb * (0.6 + 0.4 * saturate(_GangFightSunColor.rgb + 0.4)), foam * 0.85);

                float distance = length(_WorldSpaceCameraPos - i.world);
                float fog = saturate(exp2(-pow(_GangFightFog.x * distance, 2)));
                color = lerp(_GangFightFogColor.rgb, color, fog);
                return fixed4(color, 1);
            }
            ENDCG
        }
    }
    Fallback Off
}
