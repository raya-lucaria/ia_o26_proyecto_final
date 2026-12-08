using System;
using System.Collections.Generic;
using System.Globalization;
using UnityEngine;

namespace GangFight
{
    // The title tours every stage: each one stays a while behind the menu with the game's name written into it, and the next
    // one takes its place with a slow, soft dissolve (TourFade). As the game opens, every other stage is built once out of
    // sight (PrewarmTour) and its textures bake on a worker during the first stays, so a change only puts together pieces
    // already made: it happens behind a still picture of the last stage within a frame or two, and the dissolve starts right
    // away. --gf-tour <seconds> sets how long each stage stays, 0 turns the tour off; a stage asked for with --gf-stage stays
    // put unless --gf-tour asks for the tour too.
    internal sealed partial class MatchDirector
    {
        private enum TourStep { Showing, Waiting, Fading }

        // Where stages are built ahead of time, out of the way of the one on screen.
        private static readonly Vector3 PrewarmPlace = new(0, -4000, 0);
        private TourFade fade;
        private TourStep tourStep;
        // tourSince: when the stage behind the title was built (its shot starts closing in); tourShownAt: when it came into
        // view, where its stay starts. Both in real time: a stage takes a long frame to build, and the stay starts after it.
        private float tourStay, tourSince, tourShownAt, tourStepAt, tourHeld;
        // The textures the stage about to be revealed still waits for.
        private List<Texture2D> tourNeeds = new();

        internal bool Touring => tourStay > 0;
        // How far the title's shot has closed in on the name since the stage was built.
        private float TourDolly => Mathf.Clamp01((Time.realtimeSinceStartup - tourSince) / (tourStay + 3));

        private void BeginTour(Camera captureCamera)
        {
            string stay = RunOptions.Read(args, "--gf-tour");
            bool fixedStage = Array.IndexOf(args, "--gf-stage") >= 0 || RunOptions.Read(args, "--gf-bench") != null;
            tourStay = stay != null ? Mathf.Max(0, float.Parse(stay, CultureInfo.InvariantCulture)) : fixedStage ? 0 : 12;
            fade = gameObject.AddComponent<TourFade>();
            fade.Setup(view, captureCamera);
            tourSince = tourShownAt = Time.realtimeSinceStartup;
        }

        // Builds every other stage once, out of sight, as the game opens: their meshes, materials and title signs stay
        // cached, and their textures bake on a worker afterwards, in the order the tour shows the stages. A change of stage
        // then takes a frame or two instead of a second or more.
        private void PrewarmTour()
        {
            if (!Touring || !Visuals.Enabled || Arena == null)
                return;
            float started = Time.realtimeSinceStartup;
            int[] cast = { Arena.PaletteOf(0), Arena.PaletteOf(1) };
            // The textures wait until all the stages are built, so the building goes faster.
            Surfaces.Hold();
            Surfaces.Deferred = true;
            try
            {
                for (int step = 1; step < Stage.Ids.Length; step++)
                {
                    RunOptions options = Options(new[] { "brawler:2", "brawler:2" }, false);
                    options.Stage = Stage.Ids[(StageIndex + step) % Stage.Ids.Length];
                    var arena = new Arena(game.transform, PrewarmPlace, options, 0, null, null, null, cast);
                    TitleSigns.Build(arena, out _);
                    DestroyImmediate(arena.Root);
                }
            }
            finally
            {
                Surfaces.Deferred = false;
                Surfaces.Release();
            }
            // What those stages built only for themselves goes with them.
            unloadQueued = true;
            if (!unloading)
                StartCoroutine(UnloadOldArenas());
            // The first stage's stay starts now, when it shows up.
            tourSince = tourShownAt = Time.realtimeSinceStartup;
            Debug.Log($"GANGFIGHT_PREWARM {(Time.realtimeSinceStartup - started) * 1000:F0}ms");
        }

        private void UpdateTour()
        {
            if (!Touring || fade == null)
                return;
            float now = Time.realtimeSinceStartup;
            // A curtain over the whole screen (the lobby or a match on its way) takes the stage away, and the picture with it.
            bool covered = Fade >= .99f, curtain = pendingAction != null || Fade > 0;
            if (tourStep != TourStep.Showing && covered)
            {
                fade.Hide();
                tourStep = TourStep.Showing;
                tourShownAt = now;
                return;
            }
            switch (tourStep)
            {
                case TourStep.Showing:
                    if (State != Phase.Title || curtain || Mirroring || Arena == null)
                    {
                        // Other screens keep their stage; back on the title it stays a while before the next change.
                        tourShownAt = Mathf.Max(tourShownAt, now - tourStay * .4f);
                        return;
                    }
                    if (now - tourShownAt < tourStay)
                        return;
                    // The last frame stays on screen while the next stage is put together behind it, in this same frame.
                    fade.Freeze();
                    StageIndex = (StageIndex + 1) % Stage.Ids.Length;
                    Surfaces.Deferred = true;
                    Surfaces.TrackNeeds();
                    try
                    {
                        ShowAttract();
                    }
                    finally
                    {
                        Surfaces.Deferred = false;
                        tourNeeds = Surfaces.Needs(true);
                    }
                    tourHeld = Time.realtimeSinceStartup - now;
                    tourStep = TourStep.Waiting;
                    tourStepAt = Time.realtimeSinceStartup;
                    break;
                case TourStep.Waiting:
                    // Normally ready at once: its textures baked while the last stage was on screen.
                    if (!Surfaces.Ready(tourNeeds))
                        return;
                    Debug.Log($"GANGFIGHT_TOUR stage={StageId} held={tourHeld * 1000:F0}ms " +
                        $"waited={(Time.realtimeSinceStartup - tourStepAt) * 1000:F0}ms t={Time.realtimeSinceStartup:F2}s" +
                        (Surfaces.Profile ? " " + MemoryReport() : ""));
                    fade.Reveal();
                    tourStep = TourStep.Fading;
                    tourShownAt = Time.realtimeSinceStartup;
                    break;
                case TourStep.Fading:
                    if (!fade.Busy)
                        tourStep = TourStep.Showing;
                    break;
            }
        }

        // With --gf-profile: what the game holds in memory, roughly.
        private static string MemoryReport()
        {
            const float Mb = 1 << 20;
            double textures = 0, targets = 0, meshes = 0;
            foreach (Texture2D texture in Resources.FindObjectsOfTypeAll<Texture2D>())
                textures += (double)texture.width * texture.height * 4 * (texture.mipmapCount > 1 ? 1.333 : 1);
            foreach (RenderTexture texture in Resources.FindObjectsOfTypeAll<RenderTexture>())
                targets += (double)texture.width * texture.height * (texture.dimension == UnityEngine.Rendering.TextureDimension.Cube ? 6 : 1) * 8;
            foreach (Mesh mesh in Resources.FindObjectsOfTypeAll<Mesh>())
                meshes += mesh.vertexCount * 56.0 + mesh.GetIndexCount(0) * 4.0 * Math.Max(1, mesh.subMeshCount);
            return $"mono={UnityEngine.Profiling.Profiler.GetMonoHeapSizeLong() / Mb:F0}MB " +
                $"total={UnityEngine.Profiling.Profiler.GetTotalReservedMemoryLong() / Mb:F0}MB textures={textures / Mb:F0}MB " +
                $"targets={targets / Mb:F0}MB meshes={meshes / Mb:F0}MB materials={Resources.FindObjectsOfTypeAll<Material>().Length}";
        }
    }
}
