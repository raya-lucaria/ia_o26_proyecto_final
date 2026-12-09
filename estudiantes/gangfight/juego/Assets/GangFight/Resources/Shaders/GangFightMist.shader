Shader "GangFight/Mist"
{
    // A slow drifting fog layer on a horizontal plane, faded softly where it meets the scenery.
    Properties
    {
        _Color ("Color", Color) = (0.8, 0.85, 0.95, 1)
        _Density ("Densidad", Float) = 0.5
        _Scale ("Escala", Float) = 0.12
        _Speed ("Velocidad", Float) = 0.05
        _Softness ("Suavidad", Float) = 1.2
        _NearFade ("Desvanecer cerca de la cámara", Float) = 3
        _EdgeFade ("Borde (metros)", Float) = 20
        _Size ("Tamaño del plano", Vector) = (60, 60, 0, 0)
    }
    SubShader
    {
        Tags { "Queue"="Transparent+5" "RenderType"="Transparent" "IgnoreProjector"="True" }
        Blend SrcAlpha OneMinusSrcAlpha
        ZWrite Off
        Cull Off
        Pass
        {
            CGPROGRAM
            #pragma vertex vert
            #pragma fragment frag
            #include "UnityCG.cginc"

            fixed4 _Color;
            float _Density, _Scale, _Speed, _Softness, _NearFade, _EdgeFade;
            float4 _Size;
            float4 _GangFightSunColor, _GangFightFog;
            fixed4 _GangFightFogColor;
            UNITY_DECLARE_DEPTH_TEXTURE(_CameraDepthTexture);

            struct appdata { float4 vertex : POSITION; };
            struct v2f { float4 pos : SV_POSITION; float3 world : TEXCOORD0; float4 screen : TEXCOORD1; float2 local : TEXCOORD2; };

            v2f vert (appdata v)
            {
                v2f o;
                o.world = mul(unity_ObjectToWorld, v.vertex).xyz;
                o.local = v.vertex.xz;
                o.pos = UnityWorldToClipPos(o.world);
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
                float t = _Time.y * _Speed;
                float2 p = i.world.xz * _Scale;
                float n = noise2(p + float2(t, t * 0.6)) * 0.5 + noise2(p * 2.3 - float2(t * 1.3, 0)) * 0.3 + noise2(p * 5.1 + t) * 0.2;
                float density = smoothstep(0.25, 0.85, n) * _Density;

                float2 uv = i.screen.xy / i.screen.w;
                float scene = LinearEyeDepth(SAMPLE_DEPTH_TEXTURE(_CameraDepthTexture, uv));
                density *= saturate((scene - i.screen.z) / max(0.01, _Softness));
                density *= saturate((i.screen.z - _ProjectionParams.y) / max(0.01, _NearFade));
                float2 edge = _Size.xy * 0.5 - abs(i.local);
                density *= saturate(min(edge.x, edge.y) / max(0.01, _EdgeFade));

                float3 color = _Color.rgb * (0.85 + _GangFightSunColor.rgb * 0.15);
                float distance = length(_WorldSpaceCameraPos - i.world);
                float fog = saturate(exp2(-pow(_GangFightFog.x * distance, 2)));
                color = lerp(_GangFightFogColor.rgb, color, fog);
                return fixed4(color, saturate(density));
            }
            ENDCG
        }
    }
    Fallback Off
}
