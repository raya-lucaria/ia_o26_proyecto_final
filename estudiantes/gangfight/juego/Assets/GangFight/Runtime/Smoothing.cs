using System.Collections.Generic;
using UnityEngine;

namespace GangFight
{
    // Physics runs in fixed 20 ms steps. Visible meshes follow their bodies one step behind and
    // interpolate between the last two simulated poses so motion stays smooth at any frame rate.
    internal static class Smoothing
    {
        private sealed class Entry
        {
            public Rigidbody Body;
            public Transform Visual;
            public Vector3 PreviousPosition, CurrentPosition;
            public Quaternion PreviousRotation, CurrentRotation;
            public bool Visible = true;
        }

        private static readonly List<Entry> entries = new();
        private static float capturedAt;

        // Network mirror: bodies are placed every frame from the host's interpolated snapshots, so visuals
        // follow them exactly instead of blending fixed steps.
        internal static bool Exact;

        public static Transform Follow(Rigidbody body, Transform container, string name)
        {
            var visual = new GameObject(name).transform;
            visual.SetParent(container, false);
            var entry = new Entry { Body = body, Visual = visual };
            Snap(entry);
            entries.Add(entry);
            return visual;
        }

        public static void Snap(Rigidbody body)
        {
            foreach (Entry entry in entries)
                if (entry.Body == body)
                    Snap(entry);
        }

        private static void Snap(Entry entry)
        {
            entry.PreviousPosition = entry.CurrentPosition = entry.Body.position;
            entry.PreviousRotation = entry.CurrentRotation = entry.Body.rotation;
            entry.Visual.SetPositionAndRotation(entry.CurrentPosition, entry.CurrentRotation);
        }

        // Called after every physics step.
        public static void Capture()
        {
            capturedAt = Time.fixedTime;
            for (int i = entries.Count - 1; i >= 0; i--)
            {
                Entry entry = entries[i];
                if (!entry.Body || !entry.Visual)
                {
                    if (entry.Visual)
                        Object.Destroy(entry.Visual.gameObject);
                    entries.RemoveAt(i);
                    continue;
                }
                entry.PreviousPosition = entry.CurrentPosition;
                entry.PreviousRotation = entry.CurrentRotation;
                entry.CurrentPosition = entry.Body.position;
                entry.CurrentRotation = entry.Body.rotation;
                // Teleports (round resets, tests) should not sweep across the arena.
                if ((entry.CurrentPosition - entry.PreviousPosition).sqrMagnitude > 4)
                {
                    entry.PreviousPosition = entry.CurrentPosition;
                    entry.PreviousRotation = entry.CurrentRotation;
                }
            }
        }

        // Called once per rendered frame.
        public static void Apply()
        {
            float step = Time.fixedDeltaTime;
            float alpha = step > 0 ? Mathf.Clamp01((Time.time - capturedAt) / step) : 1;
            Apply(alpha);
        }

        public static void Apply(float alpha)
        {
            for (int i = entries.Count - 1; i >= 0; i--)
            {
                Entry entry = entries[i];
                if (!entry.Body || !entry.Visual)
                {
                    if (entry.Visual)
                        Object.Destroy(entry.Visual.gameObject);
                    entries.RemoveAt(i);
                    continue;
                }
                bool visible = entry.Body.gameObject.activeInHierarchy;
                if (visible != entry.Visible)
                {
                    entry.Visible = visible;
                    entry.Visual.gameObject.SetActive(visible);
                    if (visible)
                        Snap(entry);
                }
                if (!visible)
                    continue;
                if (Exact)
                {
                    Snap(entry);
                    continue;
                }
                entry.Visual.SetPositionAndRotation(
                    Vector3.LerpUnclamped(entry.PreviousPosition, entry.CurrentPosition, alpha),
                    Quaternion.SlerpUnclamped(entry.PreviousRotation, entry.CurrentRotation, alpha));
            }
        }
    }
}
