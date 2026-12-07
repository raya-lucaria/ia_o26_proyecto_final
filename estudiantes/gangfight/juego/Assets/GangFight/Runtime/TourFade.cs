using System.Collections.Generic;
using UnityEngine;
using UnityEngine.Rendering;
using UnityEngine.Rendering.Universal;
using UnityEngine.UI;

namespace GangFight
{
    // How the title's tour of the stages (MatchDirector.Tour.cs) changes stage: a slow, soft dissolve. The camera's last frame
    // is frozen into a picture, unchanged, while the next stage is put together behind it; then the picture fades away over
    // the new stage, going a little out of focus and drifting a little closer as it goes.
    internal sealed class TourFade : MonoBehaviour
    {
        // Seconds the picture takes to fade away.
        private const float FadeOut = 2.4f;
        // How far the fading picture blurs (pixels at 1080 lines) and drifts closer.
        private const float Blur = 6, Drift = .025f;
        private static readonly int BlurId = Shader.PropertyToID("_Blur");

        private Camera view;
        private Canvas canvas;
        private RawImage image;
        private Material material;
        private RenderTexture picture;
        // Seconds since the picture began to fade (-1 before), counted a frame at a time, so a slow frame does not make it jump.
        private float fading = -1;

        // The picture is on screen: frozen, or fading away.
        internal bool Busy => canvas && canvas.enabled;

        public void Setup(Camera camera, Camera captureCamera)
        {
            view = camera;
            var host = new GameObject("Fundido de escenarios");
            host.transform.SetParent(transform, false);
            canvas = host.AddComponent<Canvas>();
            if (captureCamera)
            {
                // Captures draw the interface through the camera; the picture goes just behind it.
                canvas.renderMode = RenderMode.ScreenSpaceCamera;
                canvas.worldCamera = captureCamera;
                canvas.planeDistance = .55f;
            }
            else
                canvas.renderMode = RenderMode.ScreenSpaceOverlay;
            // Under the interface (10): the menu stays on top of the picture and of the stage behind it.
            canvas.sortingOrder = 9;
            var scaler = host.AddComponent<CanvasScaler>();
            scaler.uiScaleMode = CanvasScaler.ScaleMode.ScaleWithScreenSize;
            scaler.referenceResolution = new Vector2(1920, 1080);
            scaler.matchWidthOrHeight = 1;
            var rect = (RectTransform)new GameObject("Cuadro", typeof(RectTransform)).transform;
            rect.SetParent(host.transform, false);
            rect.anchorMin = Vector2.zero;
            rect.anchorMax = Vector2.one;
            rect.offsetMin = rect.offsetMax = Vector2.zero;
            image = rect.gameObject.AddComponent<RawImage>();
            image.raycastTarget = false;
            material = new Material(Resources.Load<Shader>("Shaders/GangFightTourFade"));
            image.material = material;
            canvas.enabled = false;
        }

        // Freezes what the camera shows into the picture and covers the screen with it, identical to the stage, so the stage
        // can be swapped behind it.
        public void Freeze()
        {
            int width = Mathf.Max(16, view.pixelWidth), height = Mathf.Max(16, view.pixelHeight);
            if (!picture || picture.width != width || picture.height != height)
            {
                Release();
                // Mipmaps for the blur: wide blurs sample the smaller levels.
                picture = new RenderTexture(width, height, 24, RenderTextureFormat.ARGB32)
                {
                    name = "Fundido de escenarios",
                    useMipMap = true,
                    autoGenerateMips = false
                };
            }
            // Captures draw the interface with this camera: leave it out of the picture.
            var hidden = new List<Canvas>();
            foreach (Canvas other in FindObjectsByType<Canvas>(FindObjectsSortMode.None))
                if (other.enabled && other.renderMode == RenderMode.ScreenSpaceCamera && other.worldCamera == view)
                {
                    other.enabled = false;
                    hidden.Add(other);
                }
            // A render request into a multisampled texture comes back empty, so the picture is drawn without MSAA and its
            // edges are smoothed with SMAA instead, like the game's own captures.
            UniversalAdditionalCameraData data = view.GetUniversalAdditionalCameraData();
            AntialiasingMode smoothing = data.antialiasing;
            AntialiasingQuality quality = data.antialiasingQuality;
            if (smoothing == AntialiasingMode.None)
            {
                data.antialiasing = AntialiasingMode.SubpixelMorphologicalAntiAliasing;
                data.antialiasingQuality = AntialiasingQuality.High;
            }
            var request = new RenderPipeline.StandardRequest { destination = picture };
            if (RenderPipeline.SupportsRenderRequest(view, request))
                RenderPipeline.SubmitRenderRequest(view, request);
            else
            {
                RenderTexture target = view.targetTexture;
                view.targetTexture = picture;
                view.Render();
                view.targetTexture = target;
            }
            data.antialiasing = smoothing;
            data.antialiasingQuality = quality;
            foreach (Canvas other in hidden)
                other.enabled = true;
            picture.GenerateMips();

            fading = -1;
            image.texture = picture;
            image.color = Color.white;
            image.rectTransform.localScale = Vector3.one;
            material.SetFloat(BlurId, 0);
            canvas.enabled = true;
        }

        // The next stage is ready behind the picture: let the picture fade away.
        public void Reveal()
        {
            if (Busy && fading < 0)
                fading = 0;
        }

        // Takes the picture away at once (a curtain covers the screen, or the tour stopped).
        public void Hide()
        {
            canvas.enabled = false;
            fading = -1;
            image.texture = null;
            Release();
        }

        private void Release()
        {
            if (!picture)
                return;
            picture.Release();
            Destroy(picture);
            picture = null;
        }

        private void OnDestroy() => Release();

        private void LateUpdate()
        {
            // Until the new stage is ready the picture stays exactly as the last frame was.
            if (!Busy || fading < 0)
                return;
            fading += Mathf.Min(Time.unscaledDeltaTime, 1 / 30f);
            float t = Mathf.SmoothStep(0, 1, fading / FadeOut);
            image.color = new Color(1, 1, 1, 1 - t);
            material.SetFloat(BlurId, t * Blur * picture.height / 1080);
            float scale = 1 + Drift * t;
            image.rectTransform.localScale = new Vector3(scale, scale, 1);
            if (fading >= FadeOut)
                Hide();
        }
    }
}
