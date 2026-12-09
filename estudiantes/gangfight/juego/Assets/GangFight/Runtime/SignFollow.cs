using UnityEngine;

namespace GangFight
{
    // Holds its transform on another one, such as letters tied to a bridge that swings.
    internal sealed class SignFollow : MonoBehaviour
    {
        private Transform target;

        public void Begin(Transform carrier)
        {
            target = carrier;
            Follow();
        }

        private void LateUpdate() => Follow();

        private void Follow()
        {
            if (target)
                transform.SetPositionAndRotation(target.position, target.rotation);
        }
    }
}
