Shader "GangFight/CloudSea"
{
    // A sea of clouds seen from above on one big plane: billowy cumulus tops lit by a low sun with soft self
    // shadowing, shaded hollows opening onto deeper haze, gaps between cloud masses, and aerial perspective that
    // warms toward the sun. World space and slowly drifting, so it never repeats.
    Properties
    {
        _Lit ("Cumbres al sol", Color) = (1, 0.88, 0.76, 1)
        _Shade ("Lado en sombra", Color) = (0.6, 0.6, 0.78, 1)
        _Deep ("Hondonadas", Color) = (0.34, 0.38, 0.62, 1)
        _Haze ("Bruma", Color) = (0.93, 0.8, 0.78, 1)
        _HazeSun ("Bruma hacia el sol", Color) = (1, 0.8, 0.55, 1)
        _Scale ("Escala (1/m)", Float) = 0.02
        _Cover ("Cobertura", Float) = 0.6
        _Relief ("Relieve", Float) = 1
        _HazeDensity ("Bruma por metro", Float) = 0.006
        _Drift ("Deriva (m/s)", Vector) = (0.6, 0.2, 0, 0)
    }
    SubShader
    {
        Tags { "RenderType"="Opaque" "Queue"="Geometry+10" }
        CGINCLUDE
        #include "UnityCG.cginc"
        struct appdata { float4 vertex : POSITION; };
        ENDCG

        Pass
        {
            Tags { "LightMode"="UniversalForward" }
            CGPROGRAM
            #pragma vertex vert
            #pragma fragment frag
            #pragma target 3.5

            fixed4 _Lit, _Shade, _Deep, _Haze, _HazeSun;
            float _Scale, _Cover, _Relief, _HazeDensity;
            float4 _Drift;
            float4 _GangFightSunDirection, _GangFightSunColor;

            struct v2f { float4 pos : SV_POSITION; float3 world : TEXCOORD0; };

            v2f vert (appdata v)
            {
                v2f o;
                o.world = mul(unity_ObjectToWorld, v.vertex).xyz;
                o.pos = UnityWorldToClipPos(o.world);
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

            // Puffy cumulus relief: billow noise (rounded tops, creased between them).
            float billows(float2 p)
            {
                float v = 0, a = 0.5, total = 0;
                for (int k = 0; k < 4; k++)
                {
                    v += a * abs(noise2(p) * 2 - 1);
                    total += a;
                    p = p * 2.07 + float2(11.3, 4.7);
                    a *= 0.5;
                }
                return v / total;
            }

            // Height of the cloud top in [0, 1]; mass says whether there is cloud at all (0 in the gaps).
            float tops(float2 p, out float mass)
            {
                float2 warp = float2(noise2(p * 0.55 + 5.2), noise2(p * 0.55 + 1.7)) - 0.5;
                float2 q = p + warp * 0.9;
                float big = noise2(q * 0.95) * 0.6 + noise2(q * 2.1 + 3.3) * 0.4;
                mass = smoothstep(1 - _Cover - 0.12, 1 - _Cover + 0.16, big);
                float puffs = billows(q * 2.6 + 7.1);
                return mass * (0.4 + 0.6 * puffs);
            }

            fixed4 frag (v2f i) : SV_Target
            {
                float2 p = (i.world.xz + _Drift.xy * _Time.y) * _Scale + float2(17.3, 41.7);
                float mass;
                float h = tops(p, mass);
                float e = 0.012;
                float m1, m2;
                float hx = tops(p + float2(e, 0), m1), hz = tops(p + float2(0, e), m2);
                // Slopes in metres: the tops stand about 9 m tall.
                float k = _Scale * 9 * _Relief / e;
                float3 n = normalize(float3(-(hx - h) * k, 1, -(hz - h) * k));
                float3 sun = normalize(_GangFightSunDirection.xyz);
                // Soft self shadow: higher cloud a few metres toward the sun hides this spot.
                float2 toward = normalize(sun.xz + 1e-4);
                float ms;
                float shadow = saturate((tops(p + toward * 0.07, ms) - h) * 3.2) * 0.7;
                float wrap = saturate(dot(n, sun) * 0.6 + 0.4);
                float light = wrap * (1 - shadow);
                float3 sunTint = 0.5 + _GangFightSunColor.rgb * 0.3;
                float3 color = lerp(_Shade.rgb, _Lit.rgb * sunTint, light);
                // Creases between puffs stay darker; the deep layer shows in the gaps between cloud masses.
                color *= lerp(0.72, 1.05, saturate(h / max(0.05, mass)));
                float lower = billows(p * 1.7 + 31.7);
                float3 deep = lerp(_Deep.rgb, _Shade.rgb * 0.9, smoothstep(0.25, 0.75, lower) * 0.7);
                color = lerp(deep, color, smoothstep(0.02, 0.4, mass));

                float3 eye = i.world - _WorldSpaceCameraPos;
                float distance = length(eye);
                float3 view = eye / distance;
                // Silver lining on the edges of cloud masses when looking toward the sun.
                float forward = pow(saturate(dot(view, sun)), 5);
                color += _Lit.rgb * forward * mass * (1 - mass) * 2.2;
                // Aerial perspective, warmer toward the sun.
                float2 flatView = normalize(view.xz + 1e-4);
                float sunward = pow(saturate(dot(flatView, toward)), 4);
                float3 haze = lerp(_Haze.rgb, _HazeSun.rgb, sunward);
                float hazeAmount = 1 - exp(-distance * _HazeDensity);
                color = lerp(color, haze, hazeAmount);
                return fixed4(color, 1);
            }
            ENDCG
        }

        Pass
        {
            Name "DepthOnly"
            Tags { "LightMode"="DepthOnly" }
            ZWrite On
            ColorMask R
            CGPROGRAM
            #pragma vertex vert
            #pragma fragment frag
            struct v2f { float4 pos : SV_POSITION; };
            v2f vert (appdata v) { v2f o; o.pos = UnityObjectToClipPos(v.vertex); return o; }
            fixed4 frag (v2f i) : SV_Target { return 0; }
            ENDCG
        }

        Pass
        {
            Name "DepthNormals"
            Tags { "LightMode"="DepthNormals" }
            ZWrite On
            CGPROGRAM
            #pragma vertex vert
            #pragma fragment frag
            struct v2f { float4 pos : SV_POSITION; };
            v2f vert (appdata v) { v2f o; o.pos = UnityObjectToClipPos(v.vertex); return o; }
            float4 frag (v2f i) : SV_Target { return float4(0, 1, 0, 0); }
            ENDCG
        }
    }
    Fallback Off
}
