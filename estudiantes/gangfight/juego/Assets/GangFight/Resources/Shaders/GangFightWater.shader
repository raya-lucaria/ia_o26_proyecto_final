Shader "GangFight/Water"
{
    Properties
    {
        _Deep ("Profunda", Color) = (0.03, 0.16, 0.2, 1)
        _Shallow ("Somera", Color) = (0.1, 0.42, 0.42, 1)
        _Reflection ("Reflejo", Color) = (0.7, 0.6, 0.8, 1)
        _Foam ("Espuma", Color) = (0.9, 0.95, 1, 1)
        _WaveHeight ("Altura de olas", Float) = 0.05
        _FoamDistance ("Distancia de espuma", Float) = 0.35
        _Opacity ("Opacidad", Float) = 0.86
    }
    SubShader
    {
        Tags { "Queue"="Transparent-10" "RenderType"="Transparent" "IgnoreProjector"="True" }
        Blend SrcAlpha OneMinusSrcAlpha
        ZWrite Off
        Cull Back
        Pass
        {
            CGPROGRAM
            #pragma vertex vert
            #pragma fragment frag
            #include "UnityCG.cginc"

            fixed4 _Deep, _Shallow, _Reflection, _Foam;
            float _WaveHeight, _FoamDistance, _Opacity;
            float4 _GangFightSunDirection, _GangFightSunColor, _GangFightFog;
            fixed4 _GangFightFogColor;
            UNITY_DECLARE_DEPTH_TEXTURE(_CameraDepthTexture);

            struct appdata { float4 vertex : POSITION; };
            struct v2f
            {
                float4 pos : SV_POSITION;
                float3 world : TEXCOORD0;
                float4 screen : TEXCOORD1;
                float3 normal : TEXCOORD2;
            };

            float3 waves(float2 p, out float3 normal)
            {
                float t = _Time.y;
                float2 d1 = normalize(float2(1, 0.35)), d2 = normalize(float2(-0.4, 1)), d3 = normalize(float2(0.7, -0.8));
                float f1 = 0.9, f2 = 1.7, f3 = 3.1;
                float a1 = _WaveHeight, a2 = _WaveHeight * 0.55, a3 = _WaveHeight * 0.25;
                float s1 = dot(p, d1) * f1 + t * 1.1, s2 = dot(p, d2) * f2 + t * 1.6, s3 = dot(p, d3) * f3 + t * 2.3;
                float h = sin(s1) * a1 + sin(s2) * a2 + sin(s3) * a3;
                float2 grad = d1 * cos(s1) * a1 * f1 + d2 * cos(s2) * a2 * f2 + d3 * cos(s3) * a3 * f3;
                normal = normalize(float3(-grad.x, 1, -grad.y));
                return float3(0, h, 0);
            }

            v2f vert (appdata v)
            {
                v2f o;
                float3 world = mul(unity_ObjectToWorld, v.vertex).xyz;
                float3 n;
                world += waves(world.xz, n);
                o.world = world;
                o.normal = n;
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

            fixed4 frag (v2f i) : SV_Target
            {
                float3 n = normalize(i.normal);
                float2 ripple = float2(noise2(i.world.xz * 2.2 + _Time.y * 0.35), noise2(i.world.xz * 2.2 - _Time.y * 0.3)) - 0.5;
                n = normalize(n + float3(ripple.x, 0, ripple.y) * 0.06);
                float3 view = normalize(_WorldSpaceCameraPos - i.world);
                float fresnel = pow(1 - saturate(dot(n, view)), 4);

                float sceneDepth = LinearEyeDepth(SAMPLE_DEPTH_TEXTURE_PROJ(_CameraDepthTexture, UNITY_PROJ_COORD(i.screen)));
                float difference = max(0, sceneDepth - i.screen.z);
                float shore = saturate(difference / 1.6);
                float3 water = lerp(_Shallow.rgb, _Deep.rgb, shore);
                water = lerp(water, _Reflection.rgb, saturate(fresnel * 0.85 + 0.08));

                float3 sun = normalize(_GangFightSunDirection.xyz);
                float spec = pow(saturate(dot(reflect(-view, n), sun)), 700) * 0.9;
                water += _GangFightSunColor.rgb * spec;

                float foamNoise = noise2(i.world.xz * 6 + _Time.y * 0.6);
                float foam = saturate(1 - difference / max(0.01, _FoamDistance));
                foam = smoothstep(0.35, 0.9, foam + foamNoise * 0.35 * foam);
                water = lerp(water, _Foam.rgb, foam * 0.9);

                float alpha = lerp(_Opacity * 0.55, _Opacity, shore) + foam * 0.3 + fresnel * 0.2;

                float distance = length(_WorldSpaceCameraPos - i.world);
                float fog = saturate(exp2(-pow(_GangFightFog.x * distance, 2)));
                water = lerp(_GangFightFogColor.rgb, water, fog);
                return fixed4(water, saturate(alpha));
            }
            ENDCG
        }
    }
    Fallback Off
}
