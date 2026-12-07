using UnityEngine;

namespace GangFight
{
    // Frames every fighter still in the round, like a party brawler camera: it pulls back as the fighters
    // spread out, eases toward the action and shakes on heavy hits.
    internal sealed class CameraRig : MonoBehaviour
    {
        private Camera view;
        private Arena arena;
        private Vector3 focus, focusVelocity, position, positionVelocity;
        private float distance, distanceVelocity, shake, orbit, baseFov;
        private bool snapped;

        // --gf-camera x,y,z,tx,ty,tz[,fov] pins the camera at a point looking at a target, both relative to the arena center,
        // to compare a stage against reference photos.
        private static readonly float[] pinned = ParsePinned();

        private static float[] ParsePinned()
        {
            string value = RunOptions.Read(System.Environment.GetCommandLineArgs(), "--gf-camera");
            if (value == null)
                return null;
            string[] parts = value.Split(',');
            var numbers = new float[parts.Length];
            for (int i = 0; i < parts.Length; i++)
                numbers[i] = float.Parse(parts[i], System.Globalization.CultureInfo.InvariantCulture);
            return numbers.Length >= 6 ? numbers : null;
        }

        public bool Orbit { get; set; }
        // 1 at the start of a countdown: the camera swings in from wider and to the side.
        public float Intro { get; set; }
        public float Zoom { get; set; } = 1;
        public Camera View => view;
        // A fixed shot that drifts a little, relative to the arena center (the title's); null hands the camera back to
        // the fight or the orbit.
        public Vector3? ShotPosition { get; set; }
        public Vector3 ShotTarget { get; set; }
        public float ShotFov { get; set; }
        // How far back from the shot's target, as a share of the shot's own distance (1 is the shot as framed).
        public float ShotDolly { get; set; } = 1;

        public void Connect(Camera camera, Arena target)
        {
            view = camera;
            arena = target;
            snapped = false;
            if (baseFov <= 0)
                baseFov = camera.fieldOfView;
        }

        public void Shake(float amount) => shake = Mathf.Min(1.2f, shake + amount);

        private void LateUpdate()
        {
            if (arena == null || !view)
                return;
            if (pinned != null)
            {
                view.transform.position = arena.Center + new Vector3(pinned[0], pinned[1], pinned[2]);
                view.transform.LookAt(arena.Center + new Vector3(pinned[3], pinned[4], pinned[5]));
                if (pinned.Length > 6)
                    view.fieldOfView = pinned[6];
                return;
            }
            float step = Mathf.Max(.0001f, Time.unscaledDeltaTime);
            float fov = ShotPosition != null && ShotFov > 0 ? ShotFov : baseFov;
            if (Mathf.Abs(view.fieldOfView - fov) > .01f)
                view.fieldOfView = snapped ? Mathf.Lerp(view.fieldOfView, fov, 1 - Mathf.Exp(-step * 3)) : fov;
            if (ShotPosition is Vector3 shot)
            {
                // A slow handheld drift keeps the still shot alive.
                float time = Time.unscaledTime;
                Vector3 goal = arena.Center + ShotTarget + (shot - ShotTarget) * ShotDolly +
                    new Vector3(Mathf.Sin(time * .21f), Mathf.Sin(time * .17f + 1) * .5f, 0) * .3f;
                Vector3 look = arena.Center + ShotTarget;
                if (!snapped)
                {
                    focus = look;
                    position = goal;
                    snapped = true;
                }
                focus = Vector3.SmoothDamp(focus, look, ref focusVelocity, .5f, 40, step);
                position = Vector3.SmoothDamp(position, goal, ref positionVelocity, .5f, 80, step);
                distance = (position - focus).magnitude;
                view.transform.position = position;
                view.transform.rotation = Quaternion.LookRotation(focus - position, Vector3.up);
                return;
            }
            Vector3 min = Vector3.positiveInfinity, max = Vector3.negativeInfinity;
            Vector3 sum = Vector3.zero;
            int alive = 0;
            for (int i = 0; i < arena.Count; i++)
            {
                Fighter fighter = arena.Get(i);
                if (fighter.Eliminated)
                    continue;
                Vector3 p = fighter.Position;
                // Ignore a fighter falling far below so the camera does not dive after them.
                p.y = Mathf.Max(p.y, arena.Center.y + arena.Stage.KillHeight * .5f);
                min = Vector3.Min(min, p);
                max = Vector3.Max(max, p);
                sum += p;
                alive++;
            }
            Vector3 targetFocus;
            float spread;
            if (alive == 0)
            {
                targetFocus = arena.Center + Vector3.up;
                spread = arena.Stage.HalfSize;
            }
            else
            {
                targetFocus = Vector3.Lerp(sum / alive, (min + max) / 2, .5f) + Vector3.up * .7f;
                spread = Mathf.Max((max - min).magnitude * .5f, 1.6f);
            }
            // When the round is decided, ease in on the winner.
            bool celebrating = arena.Finished && arena.Winner >= 0 && !arena.Get(arena.Winner).Eliminated && !Orbit &&
                arena.Get(arena.Winner).Position.y > arena.Center.y - .3f;
            if (celebrating)
            {
                targetFocus = arena.Get(arena.Winner).Position + Vector3.up * .8f;
                spread = 1.2f;
            }
            // Keep the stage in the shot: never chase a fighter far off the edge or below the floor.
            Vector3 offset = targetFocus - arena.Center;
            float reach = arena.Stage.HalfSize * 1.15f + 1;
            offset.x = Mathf.Clamp(offset.x, -reach, reach);
            offset.z = Mathf.Clamp(offset.z, -reach, reach);
            offset.y = Mathf.Clamp(offset.y, .4f, 3.5f);
            targetFocus = arena.Center + offset;
            float scale = arena.Stage.CameraDistanceScale * Zoom;
            float targetDistance = celebrating ? 6.5f * scale : Mathf.Clamp(spread * 2.1f + 6.2f, 8f, 21f) * scale;
            if (Orbit)
            {
                targetFocus = arena.Center + Vector3.up * 1.2f;
                targetDistance = (arena.Stage.HalfSize * 1.75f + 9) * scale;
                orbit += Time.unscaledDeltaTime * 4f;
            }

            Vector3 direction = arena.Stage.CameraDirection;
            float swing = Intro * Intro * (3 - 2 * Intro);
            if (swing > 0)
            {
                direction = Quaternion.Euler(0, swing * 38, 0) * direction;
                targetDistance *= 1 + swing * .55f;
            }
            if (Orbit)
                direction = Quaternion.Euler(0, Mathf.Sin(orbit * Mathf.Deg2Rad * 6) * arena.Stage.OrbitSwing, 0) * direction;
            if (!snapped)
            {
                focus = targetFocus;
                distance = targetDistance;
                snapped = true;
            }
            float dt = Mathf.Max(.0001f, Time.unscaledDeltaTime);
            focus = Vector3.SmoothDamp(focus, targetFocus, ref focusVelocity, .32f, 40, dt);
            distance = Mathf.SmoothDamp(distance, targetDistance, ref distanceVelocity, .55f, 40, dt);
            Vector3 targetPosition = focus + direction * distance;
            position = Vector3.SmoothDamp(position == default ? targetPosition : position, targetPosition, ref positionVelocity, .12f, 80, dt);

            shake = Mathf.Max(0, shake - dt * 2.6f);
            float t = Time.unscaledTime * 31;
            Vector3 jitter = new Vector3(Mathf.PerlinNoise(t, 1.3f) - .5f, Mathf.PerlinNoise(2.7f, t) - .5f, 0) * (shake * shake * .5f);
            view.transform.position = position;
            view.transform.rotation = Quaternion.LookRotation(focus - position, Vector3.up);
            view.transform.position += view.transform.rotation * jitter;
        }
    }
}
