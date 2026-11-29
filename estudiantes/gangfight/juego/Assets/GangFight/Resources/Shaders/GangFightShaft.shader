Shader "GangFight/Shaft"
{
    // Additive light beam: soft where it touches the scenery, with drifting dust inside.
    Properties
    {
        _Color ("Color", Color) = (1, 0.95, 0.8, 1)
        _Intensity ("Intensidad", Float) = 0.35
        _Softness ("Suavidad contra la escena", Float) = 0.8
        _Dust ("Polvo", Float) = 0.5
        _NearFade ("Desvanecer cerca de la cámara", Float) = 2
    }
    SubShader
    {
        Tags { "Queue"="Transparent+20" "RenderType"="Transparent" "IgnoreProjector"="True" }
        Blend One One
        ZWrite Off
        Cull Off
        Pass
        {
            CGPROGRAM
            #pragma vertex vert
            #pragma fragment frag
            #include "UnityCG.cginc"

            fixed4 _Color;
            float _Intensity, _Softness, _Dust, _NearFade;
            float4 _GangFightFog;
            UNITY_DECLARE_DEPTH_TEXTURE(_CameraDepthTexture);

            struct appdata { float4 vertex : POSITION; float3 normal : NORMAL; float2 uv : TEXCOORD0; };
            struct v2f
            {
                float4 pos : SV_POSITION;
                float2 uv : TEXCOORD0;
                float3 normal : TEXCOORD1;
                float3 view : TEXCOORD2;
                float4 screen : TEXCOORD3;
                float3 world : TEXCOORD4;
            };

            v2f vert (appdata v)
            {
                v2f o;
                o.pos = UnityObjectToClipPos(v.vertex);
                o.uv = v.uv;
                o.normal = UnityObjectToWorldNormal(v.normal);
                o.view = WorldSpaceViewDir(v.vertex);
                o.world = mul(unity_ObjectToWorld, v.vertex).xyz;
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
                float facing = abs(dot(normalize(i.normal), normalize(i.view)));
                float along = pow(1 - i.uv.y, 1.6) * smoothstep(0, 0.08, i.uv.y);
                float soft = pow(facing, 1.8);
                float2 uv = i.screen.xy / i.screen.w;
                float scene = LinearEyeDepth(SAMPLE_DEPTH_TEXTURE(_CameraDepthTexture, uv));
                float touch = saturate((scene - i.screen.z) / max(0.01, _Softness));
                float near = saturate((i.screen.z - _ProjectionParams.y) / max(0.01, _NearFade));
                float streaks = noise2(float2(i.uv.x * 24, i.uv.y * 2 - _Time.y * 0.05)) * 0.6 + 0.4;
                float dust = lerp(1, noise2(i.world.xz * 2.5 + i.world.y * 1.3 + _Time.y * 0.2) * 1.4, _Dust);
                float distance = length(_WorldSpaceCameraPos - i.world);
                float fog = saturate(exp2(-pow(_GangFightFog.x * distance, 2)));
                return fixed4(_Color.rgb * _Intensity * along * soft * touch * near * streaks * dust * fog, 1);
            }
            ENDCG
        }
    }
    Fallback Off
}
