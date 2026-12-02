using System;
using System.IO;
using System.Linq;
using UnityEngine;
using UnityEngine.Rendering;

namespace GangFight
{
    // Uses the evaluated arena directly. Rendering has no effect on the match clock or on the agents.
    internal sealed class EvaluationFrames : IDisposable
    {
        private const int StepPerFrame = 2;
        private readonly string directory;
        private readonly Camera view;
        private readonly RenderTexture target;
        private readonly Texture2D image;
        private int frame;

        public EvaluationFrames(Transform parent, Arena arena, RunOptions options)
        {
            if (!Visuals.Enabled)
                throw new InvalidOperationException("Para capturar cuadros, ejecuta GangFight sin -nographics.");
            directory = Path.GetFullPath(options.FrameDirectory);
            Directory.CreateDirectory(directory);
            if (Directory.EnumerateFileSystemEntries(directory).Any())
                throw new InvalidOperationException($"El directorio de captura debe estar vacío: {directory}");

            view = Atmosphere.CreateCamera(parent);
            Vector3 aim = arena.Center + Vector3.up * .65f;
            Vector3 position = aim + arena.Stage.CameraDirection.normalized * arena.HalfSize * 3.3f;
            view.transform.SetPositionAndRotation(position, Quaternion.LookRotation(aim - position, Vector3.up));
            Atmosphere.Apply(arena.Stage.Ambience, arena.Root.transform);
            view.enabled = false;
            target = new RenderTexture(options.FrameWidth, options.FrameHeight, 24, RenderTextureFormat.ARGB32);
            view.targetTexture = target;
            image = new Texture2D(target.width, target.height, TextureFormat.RGB24, false);
            Capture(arena);
        }

        public void Capture(Arena arena)
        {
            if (arena.ElapsedTicks % StepPerFrame != 0 && !arena.Finished)
                return;
            Smoothing.Apply(1f);
            arena.UpdateVisuals(Time.fixedDeltaTime * StepPerFrame);
            var request = new RenderPipeline.StandardRequest { destination = target };
            if (RenderPipeline.SupportsRenderRequest(view, request))
                RenderPipeline.SubmitRenderRequest(view, request);
            else
                view.Render();

            RenderTexture previous = RenderTexture.active;
            try
            {
                RenderTexture.active = target;
                image.ReadPixels(new Rect(0, 0, target.width, target.height), 0, 0);
                image.Apply();
                byte[] png = image.EncodeToPNG();
                File.WriteAllBytes(Path.Combine(directory, $"frame-{frame++:D6}.png"), png);
            }
            finally
            {
                RenderTexture.active = previous;
            }
        }

        public void Report(int elapsedTicks) =>
            Debug.Log($"GANGFIGHT_EVAL_CAPTURE frames={frame} fps=25 elapsed_ticks={elapsedTicks}");

        public void Dispose()
        {
            if (view)
            {
                view.targetTexture = null;
                UnityEngine.Object.Destroy(view.gameObject);
            }
            target.Release();
            UnityEngine.Object.Destroy(target);
            UnityEngine.Object.Destroy(image);
        }
    }
}
