using System;
using System.Collections;
using System.Collections.Generic;
using UnityEngine;
using UnityEngine.Rendering;
using UnityEngine.Rendering.Universal;
using Object = UnityEngine.Object;

namespace GangFight
{
    // Interface portraits: each fighter's head and shoulders with every expression, rendered from the same dough figure
    // the arena uses. A small studio far below the world has its own camera and lights, and the stage's lights, fog and
    // ambient are set aside while it shoots, so the portraits look alike whatever stage is loaded. The background is
    // transparent: the interface shows each portrait over its frame color.
    internal static class Portraits
    {
        private const int Size = 320, Layer = 30;
        private static readonly int Expressions = Enum.GetValues(typeof(Expression)).Length;
        private static readonly Dictionary<int, Texture[]> renders = new();
        // Costumes with a color or tone choice are kept for the most recent few; the eight originals always stay.
        private static readonly List<int> recent = new();
        private const int KeepCustom = 12;
        private static Transform studio;
        private static Camera camera;
        private static Light key, rim;
        private static RenderTexture work;

        public static Texture Of(int look, Expression expression) => Of(new Costume(look), expression);

        public static Texture Of(Costume costume, Expression expression)
        {
            if (!Visuals.Enabled)
                return null;
            if (!Ready(costume))
                Render(costume);
            Remember(costume);
            return renders[costume.Key][(int)expression];
        }

        // One fighter per frame, so the menus never hitch.
        public static IEnumerator Prewarm()
        {
            for (int look = 0; look < Palette.All.Length; look++)
            {
                yield return null;
                if (Visuals.Enabled && !Ready(new Costume(look)))
                    Render(new Costume(look));
            }
        }

        private static bool Ready(Costume costume) => renders.TryGetValue(costume.Key, out Texture[] set) && set[0];

        private static void Remember(Costume costume)
        {
            if (costume.Color == 0 && costume.Skin == 0)
                return;
            recent.Remove(costume.Key);
            recent.Add(costume.Key);
            while (recent.Count > KeepCustom)
            {
                int oldest = recent[0];
                recent.RemoveAt(0);
                if (renders.Remove(oldest, out Texture[] set))
                    foreach (Texture texture in set)
                        if (texture is RenderTexture target)
                        {
                            target.Release();
                            Object.Destroy(target);
                        }
            }
        }

        private static void Render(Costume costume)
        {
            Setup();
            var model = new GameObject("Modelo").transform;
            model.SetParent(studio, false);
            Transform Body(string name, Vector3 rest)
            {
                var body = new GameObject(name).transform;
                body.SetParent(model, false);
                body.localPosition = rest;
                return body;
            }
            Transform trunk = Body("Tronco", Fighter.TrunkRest), head = Body("Cabeza", Fighter.HeadRest);
            Transform[] arms = { Body("Brazo", Fighter.ArmRest(-1, true)), Body("Brazo", Fighter.ArmRest(1, true)) };
            Transform[] legs = { Body("Pierna", Fighter.LegRest(-1)), Body("Pierna", Fighter.LegRest(1)) };
            // Arms hang a little out from the body, turned about the shoulders, as when standing at ease.
            for (int side = 0; side < 2; side++)
            {
                float sign = side == 0 ? -1 : 1;
                Vector3 pivot = Fighter.ShoulderPoint(sign, true);
                Quaternion turn = Quaternion.Euler(0, 0, sign * 8);
                arms[side].localRotation = turn;
                arms[side].localPosition = pivot + turn * (Fighter.ArmRest(sign, true) - pivot);
            }
            head.localRotation = Quaternion.Euler(-4, 0, 0);
            var figure = new DoughFigure(costume.Outfit, DoughFigure.Rig.For(true), model, trunk, head, arms, legs, "retrato", costume.Recolor());
            figure.Freeze();
            foreach (Transform part in model.GetComponentsInChildren<Transform>(true))
                part.gameObject.layer = Layer;

            var set = new Texture[Expressions];
            // Set the stage aside: its lights off, no fog, a neutral studio ambient and the studio key as the sun.
            var switched = new List<Light>();
            foreach (Light light in Object.FindObjectsByType<Light>(FindObjectsSortMode.None))
                if (light.enabled && light != key && light != rim)
                {
                    light.enabled = false;
                    switched.Add(light);
                }
            Light sun = RenderSettings.sun;
            bool fog = RenderSettings.fog;
            SphericalHarmonicsL2 ambient = RenderSettings.ambientProbe;
            try
            {
                key.enabled = rim.enabled = true;
                RenderSettings.sun = key;
                RenderSettings.fog = false;
                var probe = new SphericalHarmonicsL2();
                probe.AddAmbientLight(new Color(.36f, .36f, .4f));
                probe.AddDirectionalLight(Vector3.up, new Color(.3f, .32f, .38f), .8f);
                RenderSettings.ambientProbe = probe;
                foreach (Expression expression in Enum.GetValues(typeof(Expression)))
                {
                    figure.SetExpression(expression);
                    var request = new RenderPipeline.StandardRequest { destination = work };
                    if (RenderPipeline.SupportsRenderRequest(camera, request))
                        RenderPipeline.SubmitRenderRequest(camera, request);
                    else
                        camera.Render();
                    var portrait = new RenderTexture(Size, Size, 0, RenderTextureFormat.ARGB32)
                    {
                        name = $"Retrato {Palette.All[costume.Fighter].Name} {costume.Color}.{costume.Skin} {expression}",
                        useMipMap = true,
                        autoGenerateMips = false,
                        filterMode = FilterMode.Trilinear
                    };
                    portrait.Create();
                    work.ResolveAntiAliasedSurface(portrait);
                    portrait.GenerateMips();
                    set[(int)expression] = portrait;
                }
            }
            finally
            {
                key.enabled = rim.enabled = false;
                RenderSettings.sun = sun;
                RenderSettings.fog = fog;
                RenderSettings.ambientProbe = ambient;
                foreach (Light light in switched)
                    if (light)
                        light.enabled = true;
                figure.Destroy();
                // Destroy waits for the end of the frame: hide it now, or the next portrait shot this frame shows it too.
                model.gameObject.SetActive(false);
                Object.Destroy(model.gameObject);
            }
            renders[costume.Key] = set;
        }

        private static void Setup()
        {
            if (studio)
                return;
            studio = new GameObject("Estudio de retratos").transform;
            studio.position = new Vector3(0, -4000, 0);
            Object.DontDestroyOnLoad(studio.gameObject);

            var eye = new GameObject("Cámara");
            eye.transform.SetParent(studio, false);
            camera = eye.AddComponent<Camera>();
            camera.enabled = false;
            camera.cullingMask = 1 << Layer;
            camera.clearFlags = CameraClearFlags.SolidColor;
            camera.backgroundColor = new Color(0, 0, 0, 0);
            camera.fieldOfView = 21;
            camera.nearClipPlane = .5f;
            camera.farClipPlane = 12;
            // Low dynamic range keeps the alpha channel through the render; post effects would fill it in.
            camera.allowHDR = false;
            camera.allowMSAA = true;
            UniversalAdditionalCameraData data = camera.GetUniversalAdditionalCameraData();
            data.renderPostProcessing = false;
            data.antialiasing = AntialiasingMode.None;
            data.renderShadows = true;
            data.requiresColorTexture = false;
            data.requiresDepthTexture = false;
            if (GraphicsSettings.currentRenderPipeline is UniversalRenderPipelineAsset pipeline && pipeline.rendererDataList.Length > 1)
                data.SetRenderer(1);
            // Three-quarter view of the head, a little from above.
            var target = new Vector3(0, Fighter.HeadRest.y + FighterKit.HeadCenter.y + .01f, 0);
            Vector3 toward = Quaternion.Euler(-9, 22, 0) * Vector3.forward;
            eye.transform.localPosition = target + toward * 3.05f;
            eye.transform.LookAt(studio.TransformPoint(target));

            key = Lamp("Luz principal", new Color(1, .95f, .88f), 1.35f, new Vector3(-.3f, -.62f, -.72f), LightShadows.Soft);
            rim = Lamp("Contraluz", new Color(.72f, .82f, 1), 1.1f, new Vector3(.38f, -.42f, .82f), LightShadows.None);
            work = new RenderTexture(Size, Size, 24, RenderTextureFormat.ARGB32) { antiAliasing = 4, name = "Retrato en curso" };
        }

        private static Light Lamp(string name, Color color, float intensity, Vector3 direction, LightShadows shadows)
        {
            var host = new GameObject(name);
            host.transform.SetParent(studio, false);
            host.transform.rotation = Quaternion.LookRotation(direction);
            var light = host.AddComponent<Light>();
            light.type = LightType.Directional;
            light.color = color;
            light.intensity = intensity;
            light.shadows = shadows;
            light.shadowStrength = .55f;
            light.cullingMask = 1 << Layer;
            light.enabled = false;
            return light;
        }
    }
}
