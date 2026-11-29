Shader "GangFight/Puff"
{
    // Camera-facing soft puffs lit by the sun: clouds, fog banks, smoke columns and ash plumes.
    // Each quad stores its center as the vertex position and its corner and size in uv1.
    Properties
    {
        _Lit ("Lado iluminado", Color) = (1, 0.95, 0.9, 1)
        _Shade ("Lado en sombra", Color) = (0.55, 0.5, 0.65, 1)
        _Glow ("Brillo propio", Color) = (0, 0, 0, 1)
        _GlowBelow ("Brillo desde abajo", Float) = 0
        _Opacity ("Opacidad", Float) = 0.9
        _Softness ("Suavidad contra la escena", Float) = 2
        _NearFade ("Desvanecer cerca de la cámara", Float) = 4
        _Drift ("Deriva", Float) = 0.02
        _Wrap ("Luz envolvente", Float) = 0.5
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
            #include "UnityCG.cginc"

            fixed4 _Lit, _Shade, _Glow;
            float _Opacity, _Softness, _NearFade, _Drift, _Wrap, _GlowBelow;
            float4 _GangFightSunDirection, _GangFightSunColor, _GangFightFog;
            fixed4 _GangFightFogColor;
            UNITY_DECLARE_DEPTH_TEXTURE(_CameraDepthTexture);

            struct appdata { float4 vertex : POSITION; float2 uv : TEXCOORD0; float4 corner : TEXCOORD1; };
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
                float height : TEXCOORD7;
            };

            v2f vert (appdata v)
            {
                v2f o;
                float3 center = mul(unity_ObjectToWorld, float4(v.vertex.xyz, 1)).xyz;
                center.x += sin(_Time.y * 0.05 + v.corner.z * 40) * _Drift * v.corner.w;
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
                o.height = v.corner.w;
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
                float2 q = p * 1.6 + i.seed * 37.0;
                float billow = noise2(q * 1.3 + _Time.y * 0.03) * 0.55 + noise2(q * 3.1 - _Time.y * 0.02) * 0.3 + noise2(q * 7.0) * 0.15;
                float r2 = dot(p, p) * (1.05 + (billow - 0.5) * 0.9);
                float body = saturate(1 - r2);
                if (body <= 0.001)
                    discard;
                // A sphere-like normal so each puff shades like a lump of vapor.
                float3 nView = float3(p.x, p.y, sqrt(saturate(1 - dot(p, p))) + 0.35);
                float3 normal = normalize(i.right * nView.x + i.up * nView.y - i.forward * nView.z);
                float3 sun = normalize(_GangFightSunDirection.xyz);
                float lit = saturate((dot(normal, sun) + _Wrap) / (1 + _Wrap));
                float back = pow(saturate(dot(-i.forward, sun) * -1), 4) * (1 - body) * 1.5;
                float3 color = lerp(_Shade.rgb, _Lit.rgb * (0.6 + _GangFightSunColor.rgb * 0.5), lit) + _Lit.rgb * back;
                color += _Glow.rgb * (1 + _GlowBelow * saturate(-normal.y));
                float alpha = smoothstep(0, 0.6, body) * (0.75 + billow * 0.5) * _Opacity;

                float2 uv = i.screen.xy / i.screen.w;
                float scene = LinearEyeDepth(SAMPLE_DEPTH_TEXTURE(_CameraDepthTexture, uv));
                alpha *= saturate((scene - i.screen.z) / max(0.01, _Softness));
                alpha *= saturate((i.screen.z - _ProjectionParams.y) / max(0.01, _NearFade));

                float distance = length(_WorldSpaceCameraPos - i.world);
                float fog = saturate(exp2(-pow(_GangFightFog.x * distance, 2)));
                color = lerp(_GangFightFogColor.rgb, color, fog);
                return fixed4(color, saturate(alpha));
            }
            ENDCG
        }
    }
    Fallback Off
}
