Shader "GangFight/LavaField"
{
    // The volcano's lava sea. A field map baked over the whole area says where the lava runs in open
    // incandescent channels, where it pools hot around the ruins and where it has cooled into a black blocky
    // crust, plus which way it flows. Two baked crust layers (big plates and small rafts) drift along that flow;
    // the gaps between plates open with the heat, so the seams are thin and dull on cold crust and wide and
    // bright in the channels. Everything is in world space, so nothing visibly repeats.
    Properties
    {
        _Crust ("Corteza: alto, borde, placa, fisura", 2D) = "black" {}
        _CrustNormal ("Pendiente de la corteza", 2D) = "gray" {}
        _Field ("Flujo, calor y escoria", 2D) = "black" {}
        _FieldRect ("Rectángulo del mapa (x, z, ancho, fondo)", Vector) = (-80, -60, 160, 160)
        _PlateSize ("Metros por placa grande", Float) = 9
        _RaftSize ("Metros por balsa", Float) = 3.4
        _FlowSpeed ("Velocidad (m/s)", Float) = 0.3
        _Period ("Ciclo de flujo (s)", Float) = 7
        _Glow ("Brillo", Float) = 2.4
        _Pulse ("Pulso del retumbo", Float) = 1
        _Rock ("Corteza fría", Color) = (0.22, 0.2, 0.195, 1)
        _Rust ("Corteza oxidada", Color) = (0.36, 0.19, 0.12, 1)
        _Ash ("Ceniza", Color) = (0.47, 0.46, 0.45, 1)
    }
    SubShader
    {
        Tags { "RenderType"="Opaque" "Queue"="Geometry" }
        CGINCLUDE
        #include "UnityCG.cginc"
        sampler2D _Crust, _CrustNormal, _Field;
        float4 _FieldRect;
        float _PlateSize, _RaftSize, _FlowSpeed, _Period, _Glow, _Pulse;
        fixed4 _Rock, _Rust, _Ash;
        float4 _MainLightPosition;
        half4 _MainLightColor;
        float4 _GangFightFog;
        fixed4 _GangFightFogColor;

        struct appdata { float4 vertex : POSITION; float3 normal : NORMAL; };
        ENDCG

        Pass
        {
            Tags { "LightMode"="UniversalForward" }
            CGPROGRAM
            #pragma vertex vert
            #pragma fragment frag
            #pragma target 3.5
            struct v2f { float4 pos : SV_POSITION; float3 world : TEXCOORD0; float3 normal : TEXCOORD1; };

            v2f vert (appdata v)
            {
                v2f o;
                o.world = mul(unity_ObjectToWorld, v.vertex).xyz;
                o.pos = UnityWorldToClipPos(o.world);
                o.normal = UnityObjectToWorldNormal(v.normal);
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

            float2 rotate(float2 p, float a)
            {
                float s = sin(a), c = cos(a);
                return float2(p.x * c - p.y * s, p.x * s + p.y * c);
            }

            // Incandescence ramp: dull red, orange, and a yellow core that only the hottest streaks reach.
            float3 ramp(float t)
            {
                float3 c = lerp(float3(0.26, 0.016, 0.004), float3(1.0, 0.19, 0.012), smoothstep(0.08, 0.5, t));
                c = lerp(c, float3(1.0, 0.45, 0.06), smoothstep(0.5, 0.82, t));
                return lerp(c, float3(1.0, 0.7, 0.28), smoothstep(0.86, 1.0, t));
            }

            fixed4 frag (v2f i) : SV_Target
            {
                float t = _Time.y;
                float2 xz = i.world.xz;
                // Heat shimmer: the air over the lava wobbles every lookup a little.
                float2 shimmer = (float2(noise2(xz * 1.3 + t * 1.7), noise2(xz * 1.3 - t * 1.4 + 7.3)) - 0.5) * 0.06;
                float4 field = tex2D(_Field, (xz - _FieldRect.xy) / _FieldRect.zw);
                float2 flow = (field.rg * 2 - 1);
                float heat = field.b;
                float rubble = field.a;

                // Two flow phases half a cycle apart, cross-faded so the crust drifts without stretching.
                float p0 = frac(t / _Period), p1 = frac(t / _Period + 0.5);
                float fade = abs(1 - 2 * p0);
                float2 move0 = flow * (p0 * _Period * _FlowSpeed), move1 = flow * (p1 * _Period * _FlowSpeed);
                float2 big = rotate(xz + shimmer, 0.37) / _PlateSize;
                float2 small = rotate(xz + shimmer, -0.9) / _RaftSize;
                float2 bigMove0 = rotate(move0, 0.37) / _PlateSize, bigMove1 = rotate(move1, 0.37) / _PlateSize;
                float2 smallMove0 = rotate(move0, -0.9) / _RaftSize, smallMove1 = rotate(move1, -0.9) / _RaftSize;
                float4 plates = lerp(tex2D(_Crust, big - bigMove0), tex2D(_Crust, big - bigMove1), fade);
                float4 rafts = lerp(tex2D(_Crust, small - smallMove0 + 0.61), tex2D(_Crust, small - smallMove1 + 0.61), fade);
                float2 slopePlates = lerp(tex2D(_CrustNormal, big - bigMove0).rg, tex2D(_CrustNormal, big - bigMove1).rg, fade) * 2 - 1;
                float2 slopeRafts = lerp(tex2D(_CrustNormal, small - smallMove0 + 0.61).rg, tex2D(_CrustNormal, small - smallMove1 + 0.61).rg, fade) * 2 - 1;
                slopePlates = rotate(slopePlates, -0.37);
                slopeRafts = rotate(slopeRafts, 0.9);

                // Hot lava breaks the crust into small rafts; cool lava keeps big plates. Large-scale noise varies both
                // so no two stretches of crust look alike.
                float region = noise2(xz * 0.045 + 13.7) * 0.65 + noise2(xz * 0.13 + 3.3) * 0.35;
                float broken = smoothstep(0.4, 0.78, heat + (region - 0.5) * 0.35);
                float4 crust = lerp(plates, rafts, broken);
                float2 slope = lerp(slopePlates, slopeRafts, broken);

                // Gaps between plates widen with heat (and vary from place to place); only streaks of the channel cores
                // run fully molten between the rafts.
                float speed = length(flow);
                float2 along = speed > 0.01 ? flow / speed : float2(0, 1);
                float2 q = float2(dot(xz, float2(along.y, -along.x)), dot(xz, along));
                float skin = noise2(q * float2(0.9, 0.28) + float2(0, t * _FlowSpeed * 0.55)) * 0.6 + noise2(q * float2(2.4, 0.8) + float2(3.1, t * _FlowSpeed * 1.4)) * 0.4;
                float width = lerp(0.03, 0.4, pow(saturate(heat), 1.5)) * (1 - rubble * 0.5) * (0.6 + 0.8 * region);
                // In the running lava the gaps open in long bands along the flow.
                float streak = noise2(q * float2(0.5, 0.11) + float2(0, t * _FlowSpeed * 0.3));
                width *= lerp(1, 0.45 + streak * 1.1, broken);
                float edge = crust.g;
                float molten = smoothstep(1 - width, 1 - width * 0.35, edge);
                molten = max(molten, smoothstep(0.9, 1.0, heat) * smoothstep(0.35, 0.75, skin));
                // Crust right at the seams glows dull red, and fine fissures open on warm plates.
                float rim = smoothstep(1 - width * 1.8, 1 - width, edge) * (1 - molten) * saturate(heat * 1.3);
                float fissure = crust.a * smoothstep(0.3, 0.8, heat) * (1 - molten);

                float boil = noise2(xz * 0.35 + t * 0.07);
                float temp = molten * (0.38 + 0.55 * heat) * (0.55 + 0.55 * skin) * (0.82 + 0.3 * boil) + rim * 0.22 + fissure * 0.32;
                temp = saturate(temp);
                float3 glow = ramp(temp) * pow(temp, 1.6) * _Glow * _Pulse;
                // Cold crust keeps a faint warmth from the melt underneath.
                glow += float3(0.2, 0.022, 0.004) * heat * (1 - molten) * 0.16 * _Pulse;

                // Crust shading: dark basalt, rusty oxidised patches, ash settled on the cold blocky zones.
                float plate = crust.b;
                float3 albedo = lerp(_Rock.rgb, _Rust.rgb, smoothstep(0.6, 0.95, plate) * 0.75) * (0.6 + crust.r * 0.8) * (0.85 + region * 0.3);
                float ashy = smoothstep(0.35, 0.9, rubble) * smoothstep(0.35, 0.75, crust.r) * (1 - heat);
                albedo = lerp(albedo, _Ash.rgb, ashy * 0.8);
                float bump = 1.1 + rubble * 0.9;
                float3 n = normalize(float3(slope.x * bump, 1, slope.y * bump) + (normalize(i.normal) - float3(0, 1, 0)));
                float3 light = normalize(_MainLightPosition.xyz);
                float3 view = normalize(_WorldSpaceCameraPos - i.world);
                float ndl = saturate(dot(n, light));
                float3 ambient = max(0, ShadeSH9(float4(n, 1)));
                float gloss = 0.25 + plate * 0.3;
                float spec = pow(saturate(dot(n, normalize(light + view))), 24) * gloss * 0.4;
                float3 lit = albedo * (_MainLightColor.rgb * ndl + ambient) + _MainLightColor.rgb * spec;
                float3 color = lit * (1 - molten);

                float distance = length(_WorldSpaceCameraPos - i.world);
                float fog = saturate(exp2(-pow(_GangFightFog.x * distance, 2)));
                // The glow punches through the smoke a little more than the dark crust does.
                float glowFog = saturate(exp2(-pow(_GangFightFog.x * distance * 0.8, 2)));
                color = lerp(_GangFightFogColor.rgb, color, fog) + glow * glowFog;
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
            struct v2f { float4 pos : SV_POSITION; float3 normal : TEXCOORD0; };
            v2f vert (appdata v)
            {
                v2f o;
                o.pos = UnityObjectToClipPos(v.vertex);
                o.normal = UnityObjectToWorldNormal(v.normal);
                return o;
            }
            float4 frag (v2f i) : SV_Target { return float4(normalize(i.normal), 0); }
            ENDCG
        }
    }
    Fallback Off
}
