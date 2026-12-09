using UnityEngine;

namespace GangFight
{
    public sealed class FighterContact : MonoBehaviour
    {
        internal Fighter Owner { get; set; }
        private void OnJointBreak(float force) => Owner?.MarkBrokenGrip(GetComponent<Rigidbody>());
        private void OnCollisionEnter(Collision collision) => Owner?.OnCollision(collision);
        private void OnCollisionStay(Collision collision) => Owner?.OnCollision(collision);
    }
}
