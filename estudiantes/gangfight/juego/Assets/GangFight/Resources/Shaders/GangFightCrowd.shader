Shader "GangFight/Crowd"
{
    // The whole audience as one merged mesh. Colors come from a palette; uv1 carries per-person
    // animation: x phase, y speed, z jump height, w how much this vertex follows the arms.
    Properties
    {
        _BaseMap ("Paleta", 2D) = "white" {}
        _Excitement ("Emoción", Float) = 1
        _Wash ("Luz de gradas", Color) = (0.12, 0.1, 0.18, 1)
        _Spot ("Barrido de reflector", Color) = (0.6, 0.5, 0.9, 1)
    }
    SubShader
    {
        Tags { "RenderType"="Opaque" "Queue"="Geometry" }
        CGINCLUDE
        #include "UnityCG.cginc"
        sampler2D _BaseMap;
        float _Excitement;
        fixed4 _Wash, _Spot;
        float4 _MainLightPosition;
        half4 _MainLightColor;
        float4 _GangFightFog;
        fixed4 _GangFightFogColor;

        struct appdata { float4 vertex : POSITION; float3 normal : NORMAL; float2 uv : TEXCOORD0; float4 extra : TEXCOORD1; };

        float3 animate(float3 p, float4 extra)
        {
            float t = _Time.y * extra.y + extra.x;
            float hop = pow(abs(sin(t)), 3) * extra.z * _Excitement;
            p.y += hop + extra.w * (0.12 + 0.12 * sin(t * 2.0)) * _Excitement;
            p.x += sin(t * 0.37) * 0.025;
            return p;
        }
        ENDCG

        Pass
        {
            Tags { "LightMode"="UniversalForward" }
            CGPROGRAM
            #pragma vertex vert
            #pragma fragment frag
            struct v2f { float4 pos : SV_POSITION; float2 uv : TEXCOORD0; float3 normal : TEXCOORD1; float3 world : TEXCOORD2; float seed : TEXCOORD3; };

            v2f vert (appdata v)
            {
                v2f o;
                float3 p = animate(v.vertex.xyz, v.extra);
                o.world = mul(unity_ObjectToWorld, float4(p, 1)).xyz;
                o.pos = UnityWorldToClipPos(o.world);
                o.uv = v.uv;
                o.normal = UnityObjectToWorldNormal(v.normal);
                o.seed = v.extra.x;
                return o;
            }

            fixed4 frag (v2f i) : SV_Target
            {
                float3 n = normalize(i.normal);
                float3 albedo = tex2D(_BaseMap, i.uv).rgb;
                float ndl = saturate(dot(n, normalize(_MainLightPosition.xyz)));
                float3 ambient = max(0, ShadeSH9(float4(n, 1)));
                // Slow sweeping stage lights across the stands.
                float sweep = pow(saturate(sin(i.world.x * 0.18 + i.world.z * 0.11 - _Time.y * 0.6) * 0.5 + 0.5), 12);
                float rim = pow(1 - saturate(abs(n.y)), 2) * 0.3;
                // The ring is the brightest place: the stands fall into shadow with distance and height.
                float reach = saturate(1.25 - length(i.world.xz) / 26) * saturate(1.1 - i.world.y / 14);
                float3 light = (ambient * 0.55 + _MainLightColor.rgb * ndl * 0.22) * reach + _Wash.rgb * (1 + rim) + _Spot.rgb * sweep;
                float3 color = albedo * light * (0.8 + 0.4 * frac(i.seed * 7.13));
                float distance = length(_WorldSpaceCameraPos - i.world);
                float fog = saturate(exp2(-pow(_GangFightFog.x * distance, 2)));
                return fixed4(lerp(_GangFightFogColor.rgb, color, fog), 1);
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
            v2f vert (appdata v) { v2f o; o.pos = UnityObjectToClipPos(float4(animate(v.vertex.xyz, v.extra), 1)); return o; }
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
            struct v2f { float4 pos : SV_POSITION; float3 normal : TEXCOORD0; };
            v2f vert (appdata v)
            {
                v2f o;
                o.pos = UnityObjectToClipPos(float4(animate(v.vertex.xyz, v.extra), 1));
                o.normal = UnityObjectToWorldNormal(v.normal);
                return o;
            }
            float4 frag (v2f i) : SV_Target { return float4(normalize(i.normal), 0); }
            ENDCG
        }
    }
    Fallback Off
}
