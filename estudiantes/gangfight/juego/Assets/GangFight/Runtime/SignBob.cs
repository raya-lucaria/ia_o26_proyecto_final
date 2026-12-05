using UnityEngine;

namespace GangFight
{
    // A letter of a sign that floats: it bobs and rocks on its own beat around where it was placed.
    internal sealed class SignBob : MonoBehaviour
    {
        private Vector3 home;
        private Quaternion rest;
        private float amount, rock, phase;

        // `rocking` scales how far it tips: a letter tips a few degrees, a boat much less.
        public void Begin(float meters, int index, float rocking = 1)
        {
            amount = meters;
            rock = rocking;
            phase = index * 1.9f;
            home = transform.localPosition;
            rest = transform.localRotation;
        }

        private void Update()
        {
            float t = Time.time * 1.25f + phase;
            transform.localPosition = home + new Vector3(0, Mathf.Sin(t) * amount, 0);
            transform.localRotation = rest * Quaternion.Euler(Mathf.Sin(t * .7f + 1) * 2.5f * rock, 0, Mathf.Sin(t * .9f) * 3.5f * rock);
        }
    }
}
