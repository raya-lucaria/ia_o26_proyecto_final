Shader "GangFight/Cumulus"
{
    // Camera-facing puffs that build cumulus heads over the sea of clouds. Each puff knows the height span of its
    // cloud (uv2), so tops catch the low sun while bases stay cool and shaded. The shape always fades out well inside
    // the quad, so no straight edges show. Aerial perspective matches the cloud sea.
    Properties
    {
        _Lit ("Lado al sol", Color) = (1, 0.9, 0.8, 1)
        _Shade ("Sombra", Color) = (0.62, 0.62, 0.8, 1)
        _Under ("Base", Color) = (0.46, 0.48, 0.7, 1)
        _Haze ("Bruma", Color) = (0.93, 0.8, 0.78, 1)
        _HazeSun ("Bruma hacia el sol", Color) = (1, 0.8, 0.55, 1)
        _HazeDensity ("Bruma por metro", Float) = 0.006
        _Opacity ("Opacidad", Float) = 0.95
        _Softness ("Suavidad contra la escena", Float) = 3
        _NearFade ("Desvanecer cerca de la cámara", Float) = 6
        _Wrap ("Luz envolvente", Float) = 0.6
    }
    SubShader
    {
        Tags { "Queue"="Transparent" "RenderType"="Transparent" "IgnoreProjector"="True" }
        Blend SrcAlpha OneMinusSrcAlpha
        ZWrite Off
        Cull Off
        Pass
        {
            CGPROGRAM
            #pragma vertex vert
            #pragma fragment frag
            #pragma target 3.5
            #include "UnityCG.cginc"

            fixed4 _Lit, _Shade, _Under, _Haze, _HazeSun;
            float _HazeDensity, _Opacity, _Softness, _NearFade, _Wrap;
            float4 _GangFightSunDirection, _GangFightSunColor;
            UNITY_DECLARE_DEPTH_TEXTURE(_CameraDepthTexture);

            struct appdata { float4 vertex : POSITION; float2 uv : TEXCOORD0; float4 corner : TEXCOORD1; float4 cloud : TEXCOORD2; };
            struct v2f
            {
                float4 pos : SV_POSITION;
                float2 uv : TEXCOORD0;
                float4 screen : TEXCOORD1;
                float3 world : TEXCOORD2;
                float seed : TEXCOORD3;
                float3 right : TEXCOORD4;
                float3 up : TEXCOORD5;
                float3 forward : TEXCOORD6;
                float2 cloud : TEXCOORD7;
            };

            v2f vert (appdata v)
            {
                v2f o;
                float3 center = mul(unity_ObjectToWorld, float4(v.vertex.xyz, 1)).xyz;
                center.x += sin(_Time.y * 0.03 + v.corner.z * 40) * 0.02 * v.corner.w;
                float3 viewCenter = mul(UNITY_MATRIX_V, float4(center, 1)).xyz;
                float angle = v.corner.z * 6.2831;
                float s = sin(angle), c = cos(angle);
                float2 corner = float2(v.corner.x * c - v.corner.y * s, v.corner.x * s + v.corner.y * c);
                float3 viewPos = viewCenter + float3(corner, 0);
                o.pos = mul(UNITY_MATRIX_P, float4(viewPos, 1));
                o.uv = v.uv;
                o.seed = v.corner.z;
                o.screen = ComputeScreenPos(o.pos);
                o.screen.z = -viewPos.z;
                o.world = mul(UNITY_MATRIX_I_V, float4(viewPos, 1)).xyz;
                o.right = UNITY_MATRIX_I_V._m00_m10_m20;
                o.up = UNITY_MATRIX_I_V._m01_m11_m21;
                o.forward = -UNITY_MATRIX_I_V._m02_m12_m22;
                o.cloud = v.cloud.xy;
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
                float2 p = i.uv * 2 - 1;
                float2 q = p * 1.7 + i.seed * 37.0;
                float billow = noise2(q * 1.3 + _Time.y * 0.02) * 0.55 + noise2(q * 3.1 - _Time.y * 0.015) * 0.3 + noise2(q * 7.3) * 0.15;
                float r = length(p);
                // The edge wobbles but never reaches the quad's border (at most 0.93 of the half size).
                float reach = 0.6 + 0.33 * billow;
                float body = saturate(1 - r / reach);
                if (body <= 0.001)
                    discard;
                float3 bulge = float3(p.x, p.y, sqrt(saturate(1 - r * r)) + 0.3);
                float3 normal = normalize(i.right * bulge.x + i.up * bulge.y - i.forward * bulge.z);
                float3 sun = normalize(_GangFightSunDirection.xyz);
                float lit = saturate((dot(normal, sun) + _Wrap) / (1 + _Wrap));
                lit = lit * lit * (3 - 2 * lit);
                // Where in its cloud this bit of vapor sits: bases are shaded, tops catch the sun.
                float height = saturate((i.world.y - i.cloud.x) / max(0.1, i.cloud.y - i.cloud.x));
                float top = smoothstep(0.05, 0.85, height);
                float3 sunTint = 0.5 + _GangFightSunColor.rgb * 0.3;
                float3 color = lerp(_Shade.rgb, _Lit.rgb * sunTint, lit * lerp(0.65, 1, top));
                color = lerp(_Under.rgb, color, smoothstep(0, 0.18, height));
                float3 eye = i.world - _WorldSpaceCameraPos;
                float distance = length(eye);
                float3 view = eye / distance;
                // Thin edges glow when the sun is behind them.
                color += _Lit.rgb * pow(saturate(dot(view, sun)), 6) * (1 - body) * 1.6;
                float2 flatView = normalize(view.xz + 1e-4), flatSun = normalize(sun.xz + 1e-4);
                float3 haze = lerp(_Haze.rgb, _HazeSun.rgb, pow(saturate(dot(flatView, flatSun)), 4));
                color = lerp(color, haze, 1 - exp(-distance * _HazeDensity));

                float alpha = smoothstep(0, 0.5, body) * (0.8 + billow * 0.3) * _Opacity;
                float2 uv = i.screen.xy / i.screen.w;
                float scene = LinearEyeDepth(SAMPLE_DEPTH_TEXTURE(_CameraDepthTexture, uv));
                alpha *= saturate((scene - i.screen.z) / max(0.01, _Softness));
                alpha *= saturate((i.screen.z - _ProjectionParams.y) / max(0.01, _NearFade));
                return fixed4(color, saturate(alpha));
            }
            ENDCG
        }
    }
    Fallback Off
}
