using UnityEngine;

namespace GangFight
{
    // The setup's lobby: the seated fighters stand in a row facing the camera, each over their own card. When a dressing room
    // opens, the camera goes to that fighter, so every change of clothes is seen from the front.
    internal sealed partial class MatchDirector
    {
        private const float LobbyGap = 1.62f, LobbyFov = 38;
        // How far from the stage's middle the row stands, and the turn of the camera in the dressing room it last went to.
        private float lobbyAside, lobbyTurn, lobbyCheck;
        private int lobbyTurned = -1;

        private void LineUp()
        {
            // Loose things roll into the row, and nobody here can walk away from them.
            foreach (Rigidbody prop in Arena.Stage.Props)
                if (prop)
                    prop.gameObject.SetActive(false);
            // The fighters, still where a fight would start, stay out of the search: it looks only at the stage.
            for (int slot = 0; slot < Arena.Count; slot++)
                Arena.Get(slot).PrepareForRoundReset();
            // The row goes where it suits everybody best, as near the middle as it can.
            float best = float.MaxValue;
            for (int x = -3; x <= 3; x++)
                for (int z = -2; z <= 2; z++)
                {
                    var places = new Vector3[Arena.Count];
                    float cost = (Mathf.Abs(x) + Mathf.Abs(z)) * .05f;
                    for (int slot = 0; slot < places.Length; slot++)
                    {
                        // A lone player's sparring partner has no card and stands next to them.
                        int seat = SeatOfSlot[slot] >= 0 ? SeatOfSlot[slot] : SeatOfSlot[0] == 0 ? 1 : SeatOfSlot[0] - 1;
                        float column = seat - 1.5f;
                        places[slot] = Arena.Center + new Vector3(x * .5f + column * LobbyGap, 0, z * .4f - .5f + Mathf.Abs(column) * .18f);
                        cost += Drawbacks(ref places[slot], Arena.Center + LobbyEye(x * .5f));
                    }
                    if (cost >= best)
                        continue;
                    best = cost;
                    lobbyAside = x * .5f;
                    Arena.Places = places;
                }
            for (int slot = 0; slot < Arena.Count; slot++)
                Arena.Get(slot).Reset(Arena.Places[slot], Vector3.back);
            lobbyTurned = -1;
        }

        // Where the camera sees the whole row from: higher up at the ring, so its ropes cross the fighters at the knees.
        private Vector3 LobbyEye(float aside) => new(aside, Arena.Stage.Id == "coliseo" ? 3.05f : 1.3f, -8.3f);

        // A place needs level ground for both feet (off the tables, not over a gap), room to raise the arms and nothing between
        // the camera and the legs. Sets its height and returns how bad it is.
        private float Drawbacks(ref Vector3 place, Vector3 eye)
        {
            float cost = 0, ground = place.y;
            for (int side = -1; side <= 1; side++)
            {
                bool floor = Arena.Root.scene.GetPhysicsScene().Raycast(place + new Vector3(side * .45f, 2.2f, 0), Vector3.down, out RaycastHit hit, 3.4f,
                    1 << Arena.FloorLayer);
                // Boats and bridges are a few centimetres off; tables and steps are not.
                cost += floor ? Mathf.Max(0, Mathf.Abs(hit.point.y - Arena.Center.y) - .15f) * 4 : 3;
                if (floor && side == 0)
                    ground = hit.point.y;
            }
            if (Blocked(place + new Vector3(0, 1.1f, -1.2f), Vector3.forward, 1, .3f))
                cost += .5f;
            place.y = ground;
            Vector3 sight = place + Vector3.up * .3f - eye;
            if (Blocked(eye, sight, sight.magnitude - .6f, .1f))
                cost += .2f;
            return cost;
        }

        // Whether the stage itself, and not a fighter, stands in the way.
        private bool Blocked(Vector3 from, Vector3 toward, float reach, float radius) =>
            Arena.Root.scene.GetPhysicsScene().SphereCast(from, radius, toward, out RaycastHit hit, reach, Physics.DefaultRaycastLayers,
                QueryTriggerInteraction.Ignore) && (!hit.rigidbody || hit.rigidbody.isKinematic);

        // Fighters that fell over or off the stage stand up in their place again.
        private void KeepLobby()
        {
            lobbyCheck -= Time.deltaTime;
            if (lobbyCheck > 0)
                return;
            lobbyCheck = .5f;
            for (int slot = 0; slot < Arena.Count; slot++)
            {
                Fighter fighter = Arena.Get(slot);
                if (fighter.Eliminated || (fighter.BodyAt(0).rotation * Vector3.up).y < .55f)
                    fighter.Reset(Arena.Places[slot], Vector3.back);
            }
        }

        // The whole row, or the fighter in the dressing room beside its open card.
        private Vector3 LobbyShot(out Vector3 target)
        {
            int seat = hud.Dressing, slot = -1;
            for (int i = 0; seat >= 0 && i < Arena.Count; i++)
                if (SeatOfSlot[i] == seat)
                    slot = i;
            if (slot < 0)
            {
                lobbyTurned = -1;
                target = new Vector3(lobbyAside, .55f, 0);
                return LobbyEye(lobbyAside);
            }
            Vector3 chest = Arena.Places[slot] + Vector3.up * 1.2f;
            if (lobbyTurned != seat)
            {
                lobbyTurned = seat;
                lobbyTurn = OpenSide(chest);
            }
            Quaternion turn = Quaternion.Euler(0, lobbyTurn, 0);
            // Cards J1 and J2 open on the left, so their fighter stands right of the middle; J3 and J4 the other way around.
            target = chest - Arena.Center + turn * Vector3.right * (seat < 2 ? -.5f : .5f);
            // From above the ropes at the ring.
            return target + turn * new Vector3(0, Arena.Stage.Id == "coliseo" ? 1.85f : .25f, -4.9f);
        }

        // The least turn toward the middle of the stage that leaves nothing between the camera and the fighter.
        private float OpenSide(Vector3 chest)
        {
            float inward = chest.x > Arena.Center.x ? 1 : -1;
            for (int turn = 0; turn <= 40; turn += 10)
            {
                Vector3 toward = Quaternion.Euler(0, turn * inward, 0) * Vector3.back;
                if (!Blocked(chest + toward * .8f, toward, 4, .3f))
                    return turn * inward;
            }
            return 0;
        }
    }
}
