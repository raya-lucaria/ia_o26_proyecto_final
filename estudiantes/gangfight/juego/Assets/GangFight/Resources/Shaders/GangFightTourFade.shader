Shader "GangFight/TourFade"
{
    // The frozen picture of the title's tour (TourFade): the camera's last frame, softly out of focus as _Blur grows. Its
    // alpha comes from the image's color.
    Properties
    {
        [PerRendererData] _MainTex ("Cuadro", 2D) = "white" {}
        _Blur ("Desenfoque, en pixeles", Float) = 0
    }

    SubShader
    {
        Tags { "Queue"="Transparent" "IgnoreProjector"="True" "RenderType"="Transparent" "PreviewType"="Plane" }
        Cull Off
        Lighting Off
        ZWrite Off
        ZTest [unity_GUIZTestMode]
        Blend SrcAlpha OneMinusSrcAlpha

        Pass
        {
            CGPROGRAM
            #pragma vertex vert
            #pragma fragment frag
            #pragma target 3.0
            #include "UnityCG.cginc"

            sampler2D _MainTex;
            float4 _MainTex_TexelSize;
            float _Blur;

            struct appdata
            {
                float4 vertex : POSITION;
                float2 uv : TEXCOORD0;
                fixed4 color : COLOR;
            };

            struct v2f
            {
                float4 pos : SV_POSITION;
                float2 uv : TEXCOORD0;
                fixed4 color : COLOR;
            };

            v2f vert (appdata v)
            {
                v2f o;
                o.pos = UnityObjectToClipPos(v.vertex);
                o.uv = v.uv;
                o.color = v.color;
                return o;
            }

            fixed4 frag (v2f i) : SV_Target
            {
                // Sixteen taps spread evenly over a disc (a golden angle apart), read from a smaller mip level as the disc
                // grows. With no blur every tap lands on the pixel itself: the picture is the frame as it was.
                float lod = log2(max(1, _Blur / 3));
                float3 sum = 0;
                for (int k = 0; k < 16; k++)
                {
                    float radius = sqrt((k + .5) / 16) * _Blur, angle = k * 2.39996;
                    float2 offset = float2(cos(angle), sin(angle)) * radius * _MainTex_TexelSize.xy;
                    sum += tex2Dlod(_MainTex, float4(i.uv + offset, 0, lod)).rgb;
                }
                return fixed4(sum / 16, i.color.a);
            }
            ENDCG
        }
    }
}
