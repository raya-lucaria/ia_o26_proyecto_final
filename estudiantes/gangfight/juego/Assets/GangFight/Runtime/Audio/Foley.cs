using UnityEngine;

namespace GangFight
{
    // The small sounds nobody sends an event for: steps, bodies dropping to the floor, objects knocking about and ring
    // ropes. It only reads where bodies are and how fast they move, once per physics step.
    internal sealed class Foley
    {
        private const float Stride = 1.5f;
        private readonly ArenaSounds sounds;
        private readonly Sfx sfx;
        private readonly float[] walked = new float[4], bodyAt = new float[4], ropeAt = new float[4];
        private readonly Vector3[] velocity = new Vector3[4];
        private Arena arena;
        private Vector3[] objectVelocity = System.Array.Empty<Vector3>();
        private float[] objectAt = System.Array.Empty<float>();
        private float lastStep;

        public Foley(Sfx sfx, ArenaSounds sounds)
        {
            this.sfx = sfx;
            this.sounds = sounds;
        }

        public void Connect(Arena next)
        {
            arena = next;
            objectVelocity = new Vector3[arena.ObjectCount];
            objectAt = new float[arena.ObjectCount];
            System.Array.Clear(velocity, 0, velocity.Length);
        }

        public void Step(float dt)
        {
            if (arena == null || !arena.Root)
                return;
            for (int slot = 0; slot < arena.Count && slot < velocity.Length; slot++)
            {
                Fighter fighter = arena.Get(slot);
                if (fighter.Eliminated)
                    continue;
                Vector3 now = fighter.Velocity, before = velocity[slot];
                velocity[slot] = now;
                Walk(slot, fighter, now, dt);
                // Going down with the whole body: a knocked-out or thrown fighter meets the floor.
                float stop = now.y - before.y;
                if (before.y < -2 && stop > 1.6f && (fighter.KoTime > 0 || fighter.Upright < .55f) && Time.time > bodyAt[slot])
                {
                    bodyAt[slot] = Time.time + .25f;
                    sounds.Play($"suelo/{sounds.FloorAt(fighter.Position)}-cuerpo", Weight.Hit, fighter.Position, Mathf.Clamp(stop * .16f, .4f, .85f));
                    sfx.Duck(.2f, .15f);
                }
                if (arena.Stage is RingStage)
                    Ropes(slot, fighter, now - before);
            }
            for (int i = 0; i < objectVelocity.Length; i++)
                Knock(i);
        }

        private void Walk(int slot, Fighter fighter, Vector3 now, float dt)
        {
            Vector3 relative = now - fighter.FloorVelocity;
            relative.y = 0;
            float speed = relative.magnitude;
            if (!fighter.Grounded || fighter.KoTime > 0 || speed < .8f)
            {
                walked[slot] = Stride * .6f;
                return;
            }
            walked[slot] += speed * dt;
            if (walked[slot] < Stride)
                return;
            walked[slot] -= Stride;
            // With everyone running, some steps hide behind others.
            if (Time.time - lastStep < .055f)
                return;
            lastStep = Time.time;
            sounds.Play($"suelo/{sounds.FloorAt(fighter.Position)}-paso", Weight.Detail, fighter.Position, .3f + Mathf.Min(.2f, speed * .035f), 1, .08f);
        }

        private void Ropes(int slot, Fighter fighter, Vector3 change)
        {
            Vector3 at = fighter.Position - arena.Center;
            change.y = 0;
            if (Mathf.Max(Mathf.Abs(at.x), Mathf.Abs(at.z)) < arena.HalfSize - .75f || change.magnitude < .7f || Vector3.Dot(change, at) > 0 || Time.time < ropeAt[slot])
                return;
            ropeAt[slot] = Time.time + .4f;
            sounds.Play("suelo/cuerdas", Weight.Motion, fighter.Position, Mathf.Clamp(change.magnitude * .3f, .3f, .75f), 1, .08f);
        }

        // A jolt no hand gave it: the object hit something.
        private void Knock(int i)
        {
            Rigidbody body = arena.ObjectAt(i);
            if (!body || !body.gameObject.activeInHierarchy || body.isKinematic)
            {
                if (i < objectVelocity.Length)
                    objectVelocity[i] = Vector3.zero;
                return;
            }
            Vector3 now = body.linearVelocity;
            float jolt = (now - objectVelocity[i]).magnitude;
            objectVelocity[i] = now;
            if (jolt < 1.3f || Time.time < objectAt[i] || arena.HeldByAnother(body, null))
                return;
            objectAt[i] = Time.time + .12f;
            sounds.Play($"cosas/{ArenaSounds.MaterialOf(body.name)}-{(jolt > 3.6f ? "fuerte" : "suave")}", Weight.Motion, body.position, Mathf.Clamp(jolt * .13f, .22f, .7f), 1, .07f);
        }
    }
}
