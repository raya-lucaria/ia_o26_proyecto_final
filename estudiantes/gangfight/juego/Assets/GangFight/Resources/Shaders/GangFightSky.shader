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
        _Stars ("Estrellas", Float) = 0
        _Clouds ("Nubes", Float) = 0.5
        _CloudColor ("Color de nubes", Color) = (1, 0.8, 0.75, 1)
        _HorizonPower ("Suavidad del horizonte", Float) = 0.45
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

            fixed4 _Top, _Horizon, _Bottom, _SunColor, _CloudColor;
            float4 _SunDirection;
            float _SunSize, _Stars, _Clouds, _HorizonPower;

            struct appdata { float4 vertex : POSITION; };
            struct v2f { float4 pos : SV_POSITION; float3 dir : TEXCOORD0; };

            v2f vert (appdata v)
            {
                v2f o;
                o.pos = UnityObjectToClipPos(v.vertex);
                o.dir = v.vertex.xyz;
                return o;
            }

            float hash(float3 p)
            {
                p = frac(p * 0.3183099 + 0.1);
                p *= 17.0;
                return frac(p.x * p.y * p.z * (p.x + p.y + p.z));
            }

            float noise(float3 x)
            {
                float3 i = floor(x);
                float3 f = frac(x);
                f = f * f * (3.0 - 2.0 * f);
                return lerp(lerp(lerp(hash(i + float3(0,0,0)), hash(i + float3(1,0,0)), f.x),
                                 lerp(hash(i + float3(0,1,0)), hash(i + float3(1,1,0)), f.x), f.y),
                            lerp(lerp(hash(i + float3(0,0,1)), hash(i + float3(1,0,1)), f.x),
                                 lerp(hash(i + float3(0,1,1)), hash(i + float3(1,1,1)), f.x), f.y), f.z);
            }

            float fbm(float3 p)
            {
                float v = 0, a = 0.5;
                for (int i = 0; i < 5; i++) { v += a * noise(p); p *= 2.03; a *= 0.5; }
                return v;
            }

            fixed4 frag (v2f i) : SV_Target
            {
                float3 dir = normalize(i.dir);
                float h = dir.y;
                float3 sky = lerp(_Horizon.rgb, _Top.rgb, pow(saturate(h), _HorizonPower));
                sky = lerp(sky, _Bottom.rgb, saturate(-h * 2.5));

                float3 sun = normalize(_SunDirection.xyz);
                float d = dot(dir, sun);
                float disk = smoothstep(1 - _SunSize, 1 - _SunSize * 0.6, d);
                float glow = pow(saturate(d), 6) * 0.45 + pow(saturate(d), 64) * 0.6;
                sky += _SunColor.rgb * (glow * saturate(h + 0.25) + disk * 3.0);

                if (_Clouds > 0.001)
                {
                    float2 plane = dir.xz / (abs(h) + 0.22);
                    float c = fbm(float3(plane * 1.3, _Time.y * 0.01));
                    float band = saturate(1 - abs(h - 0.12) * 4.0);
                    float cloud = smoothstep(0.52 - _Clouds * 0.2, 0.78, c) * band * _Clouds;
                    float lit = saturate(dot(dir, sun) * 0.5 + 0.6);
                    sky = lerp(sky, _CloudColor.rgb * (0.65 + lit * 0.5), cloud * 0.85);
                }

                if (_Stars > 0.001 && h > 0)
                {
                    float3 cell = floor(dir * 220);
                    float star = step(0.9965, hash(cell));
                    float twinkle = 0.55 + 0.45 * sin(_Time.y * (2 + hash(cell + 7) * 4) + hash(cell + 3) * 6.28);
                    sky += star * twinkle * _Stars * saturate(h * 3) * float3(1, 0.96, 0.9);
                }
                return fixed4(sky, 1);
            }
            ENDCG
        }
    }
    Fallback Off
}
