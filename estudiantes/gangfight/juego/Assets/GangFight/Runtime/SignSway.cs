using UnityEngine;

namespace GangFight
{
    // Something that hangs: it swings around its own hinge, on its own beat and in gusts.
    internal sealed class SignSway : MonoBehaviour
    {
        private Quaternion rest;
        private Vector3 degrees;
        private float speed, phase;

        // `swing` is how far it turns around each local axis, in degrees.
        public void Begin(Vector3 swing, float beat, float offset)
        {
            degrees = swing;
            speed = beat;
            phase = offset;
            rest = transform.localRotation;
        }

        private void Update()
        {
            float t = Time.time * speed + phase;
            // Two unrelated beats, so nothing in a row moves in step.
            float wave = Mathf.Sin(t) * .7f + Mathf.Sin(t * 1.73f + 2) * .3f;
            float drift = Mathf.Sin(t * .61f + 4) * .6f + Mathf.Sin(t * 1.31f) * .4f;
            transform.localRotation = rest * Quaternion.Euler(degrees.x * wave, degrees.y * drift, degrees.z * drift);
        }
    }
}
