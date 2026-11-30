Shader "GangFight/Caustics"
{
    // A projector box: rebuilds the scenery's position from depth and adds rippling light where it lies
    // below the water line (and a fainter reflected shimmer just above it). Drawn before the opaque copy
    // so the water's refraction shows it too.
    Properties
    {
        _Color ("Color", Color) = (0.8, 1, 0.95, 1)
        _Intensity ("Intensidad", Float) = 1
        _Pattern ("Patrón", 2D) = "black" {}
        _Scale ("Escala", Float) = 0.35
        _WaterLevel ("Nivel del agua", Float) = 0
        _Depth ("Profundidad de alcance", Float) = 6
        _Above ("Reflejo arriba del agua", Float) = 0.35
    }
    SubShader
    {
        Tags { "Queue"="Geometry+400" "RenderType"="Opaque" "IgnoreProjector"="True" }
        Blend One One
        ZWrite Off
        ZTest Always
        Cull Front
        Pass
        {
            CGPROGRAM
            #pragma vertex vert
            #pragma fragment frag
            #include "UnityCG.cginc"

            fixed4 _Color;
            float _Intensity, _Scale, _WaterLevel, _Depth, _Above;
            sampler2D _Pattern;
            UNITY_DECLARE_DEPTH_TEXTURE(_CameraDepthTexture);

            struct appdata { float4 vertex : POSITION; };
            struct v2f { float4 pos : SV_POSITION; float3 world : TEXCOORD0; float4 screen : TEXCOORD1; };

            v2f vert (appdata v)
            {
                v2f o;
                o.world = mul(unity_ObjectToWorld, v.vertex).xyz;
                o.pos = UnityWorldToClipPos(o.world);
                o.screen = ComputeScreenPos(o.pos);
                COMPUTE_EYEDEPTH(o.screen.z);
                return o;
            }

            fixed4 frag (v2f i) : SV_Target
            {
                float2 uv = i.screen.xy / i.screen.w;
                float scene = LinearEyeDepth(SAMPLE_DEPTH_TEXTURE(_CameraDepthTexture, uv));
                float3 ray = i.world - _WorldSpaceCameraPos;
                float3 p = _WorldSpaceCameraPos + ray * (scene / max(0.0001, i.screen.z));
                float3 local = mul(unity_WorldToObject, float4(p, 1)).xyz;
                if (any(abs(local) > 0.5))
                    discard;
                float below = _WaterLevel - p.y;
                float under = saturate(below * 4) * saturate(1 - below / _Depth);
                float over = saturate(1 + below / 1.6) * saturate(-below * 3) * _Above;
                float t = _Time.y;
                float2 q = p.xz * _Scale;
                float a = tex2D(_Pattern, q + float2(t * 0.031, t * 0.017)).r;
                float b = tex2D(_Pattern, q * 1.37 - float2(t * 0.023, -t * 0.029)).r;
                float light = min(a, b) * 2.2 + a * b;
                return fixed4(_Color.rgb * light * _Intensity * (under + over), 1);
            }
            ENDCG
        }
    }
    Fallback Off
}
