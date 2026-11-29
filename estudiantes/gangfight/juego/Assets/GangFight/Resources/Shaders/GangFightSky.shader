Shader "GangFight/Sky"
{
    Properties
    {
        _Top ("Cénit", Color) = (0.18, 0.32, 0.62, 1)
        _Horizon ("Horizonte", Color) = (0.95, 0.62, 0.45, 1)
        _Bottom ("Abajo", Color) = (0.12, 0.10, 0.18, 1)
        _SunDirection ("Dirección del sol", Vector) = (0.3, 0.2, 0.9, 0)
        _SunColor ("Sol", Color) = (1, 0.85, 0.6, 1)
        _SunSize ("Tamaño del sol", Float) = 0.035
        _HorizonGlow ("Resplandor del horizonte", Float) = 1
        _Stars ("Estrellas", Float) = 0
        _MilkyWay ("Vía láctea", Float) = 0
        _Clouds ("Nubes", Float) = 0.5
        _CloudColor ("Color de nubes", Color) = (1, 0.8, 0.75, 1)
        _CloudShade ("Sombra de nubes", Color) = (0.45, 0.4, 0.5, 1)
        _CloudScale ("Escala de nubes", Float) = 1
        _HorizonPower ("Suavidad del horizonte", Float) = 0.45
        _MoonDirection ("Dirección de la luna", Vector) = (0, 1, 0, 0)
        _MoonColor ("Luna", Color) = (0.9, 0.93, 1, 1)
        _MoonSize ("Tamaño de la luna", Float) = 0
    }
    SubShader
    {
        Tags { "Queue"="Background" "RenderType"="Background" "PreviewType"="Skybox" }
        Cull Off ZWrite Off
        Pass
        {
            CGPROGRAM
            #pragma vertex vert
            #pragma fragment frag
            #include "UnityCG.cginc"

            fixed4 _Top, _Horizon, _Bottom, _SunColor, _CloudColor, _CloudShade, _MoonColor;
            float4 _SunDirection, _MoonDirection;
            float _SunSize, _Stars, _MilkyWay, _Clouds, _HorizonPower, _HorizonGlow, _CloudScale, _MoonSize;

            struct appdata { float4 vertex : POSITION; };
            struct v2f { float4 pos : SV_POSITION; float3 dir : TEXCOORD0; };

            v2f vert (appdata v)
            {
                v2f o;
                o.pos = UnityObjectToClipPos(v.vertex);
                o.dir = v.vertex.xyz;
                return o;
            }

            float hash3(float3 p)
            {
                p = frac(p * 0.3183099 + 0.1);
                p *= 17.0;
                return frac(p.x * p.y * p.z * (p.x + p.y + p.z));
            }

            float hash2(float2 p)
            {
                p = frac(p * float2(123.34, 456.21));
                p += dot(p, p + 45.32);
                return frac(p.x * p.y);
            }

            float noise2(float2 p)
            {
                float2 i = floor(p), f = frac(p);
                f = f * f * (3 - 2 * f);
                return lerp(lerp(hash2(i), hash2(i + float2(1, 0)), f.x), lerp(hash2(i + float2(0, 1)), hash2(i + float2(1, 1)), f.x), f.y);
            }

            float fbm2(float2 p, int octaves)
            {
                float v = 0, a = 0.5;
                for (int i = 0; i < octaves; i++)
                {
                    v += a * noise2(p);
                    p = p * 2.03 + float2(17.1, 9.3);
                    a *= 0.5;
                }
                return v;
            }

            // Cloud density on a layer projected onto a dome above the camera.
            float cloudDensity(float2 plane, float cover, float t)
            {
                float2 warp = float2(fbm2(plane * 0.7 + t * 0.6, 3), fbm2(plane * 0.7 - t * 0.4 + 5.2, 3));
                float c = fbm2(plane * 1.25 + warp * 1.4 + float2(t, 0), 5);
                return smoothstep(0.62 - cover * 0.32, 0.92 - cover * 0.2, c);
            }

            fixed4 frag (v2f i) : SV_Target
            {
                float3 dir = normalize(i.dir);
                float h = dir.y;
                float3 sun = normalize(_SunDirection.xyz);
                float sunDot = dot(dir, sun);

                // Base gradient with a warmer, brighter horizon toward the sun.
                float3 sky = lerp(_Horizon.rgb, _Top.rgb, pow(saturate(h), _HorizonPower));
                float2 flatDir = normalize(dir.xz + 1e-4), flatSun = normalize(sun.xz + 1e-4);
                float toward = saturate(dot(flatDir, flatSun) * 0.5 + 0.5);
                float band = exp(-abs(h) * 7.0);
                sky += _SunColor.rgb * band * pow(toward, 3) * 0.35 * _HorizonGlow * saturate(1.2 - sun.y);
                sky = lerp(sky, _Bottom.rgb, saturate(-h * 2.5));

                // Sun disk and two-lobe glow.
                float disk = smoothstep(1 - _SunSize, 1 - _SunSize * 0.55, sunDot);
                float glow = pow(saturate(sunDot), 8) * 0.35 + pow(saturate(sunDot), 90) * 0.75;
                sky += _SunColor.rgb * (glow * saturate(h + 0.3) * _HorizonGlow + disk * 4.0);

                // Night: stars, a soft milky way band and the moon.
                float night = saturate(h * 3);
                if (_Stars > 0.001 && h > -0.05)
                {
                    float3 cell = floor(dir * 260);
                    float rnd = hash3(cell);
                    float star = step(0.9962, rnd) * (0.4 + 0.6 * hash3(cell + 11));
                    float twinkle = 0.6 + 0.4 * sin(_Time.y * (1.5 + hash3(cell + 7) * 4) + hash3(cell + 3) * 6.28);
                    float3 tint = lerp(float3(0.75, 0.85, 1), float3(1, 0.85, 0.7), hash3(cell + 5));
                    sky += star * twinkle * _Stars * night * tint * 1.3;
                }
                if (_MilkyWay > 0.001)
                {
                    float3 axis = normalize(float3(0.35, 0.25, 0.9));
                    float along = dot(dir, axis);
                    float gal = exp(-along * along * 18) * night;
                    float2 gp = float2(atan2(dir.x, dir.z) * 3, dir.y * 6);
                    float dust = fbm2(gp * 2.2, 5);
                    float lanes = smoothstep(0.35, 0.75, fbm2(gp * 4.5 + 3.1, 4));
                    sky += gal * _MilkyWay * float3(0.55, 0.6, 0.85) * (dust * 0.9) * (1 - lanes * 0.7) * 0.45;
                    float3 cell = floor(dir * 520);
                    sky += step(0.985, hash3(cell)) * gal * _MilkyWay * 0.4;
                }
                if (_MoonSize > 0.0001)
                {
                    float3 moon = normalize(_MoonDirection.xyz);
                    float md = dot(dir, moon);
                    float moonDisk = smoothstep(1 - _MoonSize, 1 - _MoonSize * 0.9, md);
                    // Maria: darker patches on the disk.
                    float3 side = normalize(cross(moon, float3(0, 1, 0)));
                    float3 up = cross(side, moon);
                    float2 local = float2(dot(dir, side), dot(dir, up)) / sqrt(_MoonSize * 2);
                    float maria = smoothstep(0.45, 0.7, fbm2(local * 3 + 2.7, 4));
                    sky = lerp(sky, _MoonColor.rgb * (1.8 - maria * 0.55), moonDisk);
                    sky += _MoonColor.rgb * (pow(saturate(md), 600) * 0.6 + pow(saturate(md), 40) * 0.08);
                }

                // Two cloud layers lit by the sun: bright toward it, darker and thicker away from it.
                if (_Clouds > 0.001 && h > -0.02)
                {
                    float t = _Time.y * 0.004;
                    float2 plane = dir.xz / (h + 0.12) * _CloudScale;
                    float lower = cloudDensity(plane * 0.55, _Clouds, t);
                    float upper = cloudDensity(plane * 0.25 + 9.7, _Clouds * 0.7, t * 0.5) * 0.6;
                    float density = saturate(lower + upper * (1 - lower));
                    // Self shadowing: density a little toward the sun.
                    float2 toSun = flatSun * 0.08;
                    float shadow = cloudDensity(plane * 0.55 + toSun, _Clouds, t);
                    float light = saturate(1 - shadow * 0.8 + 0.25);
                    float silver = pow(saturate(sunDot), 6) * (1 - density) * 2;
                    float3 lit = lerp(_CloudShade.rgb, _CloudColor.rgb, light);
                    lit += _SunColor.rgb * silver * 0.6;
                    float fade = smoothstep(-0.02, 0.12, h);
                    sky = lerp(sky, lit, density * fade * 0.92);
                }
                return fixed4(max(sky, 0), 1);
            }
            ENDCG
        }
    }
    Fallback Off
}
