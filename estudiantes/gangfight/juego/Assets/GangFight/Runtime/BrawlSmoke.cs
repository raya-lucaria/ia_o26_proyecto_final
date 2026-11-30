using System;
using System.Collections.Generic;
using UnityEngine;

namespace GangFight
{
    // Headless checks for the brawler physics used in play sessions: ledge hangs, climbing, vaulting,
    // standing on moving boats and overhead throws. Run with --gf-mode brawlsmoke.
    internal sealed class BrawlSmoke
    {
        private readonly Transform parent;
        private readonly List<string> events = new();
        private Arena arena;
        private RunOptions options;
        private Fighter Player => arena.Get(0);
        private Fighter Rival => arena.Get(1);

        internal BrawlSmoke(Transform parent) => this.parent = parent;

        private void Use(string stage)
        {
            if (arena != null)
                UnityEngine.Object.Destroy(arena.Root);
            options = new RunOptions
            {
                Smoke = true,
                Brawl = true,
                Stage = stage,
                Roles = new[] { "passive", "passive" },
                Fighters = 2
            };
            arena = new Arena(parent, new Vector3(0, 0, -84), options, 5, events.Add);
            Physics.SyncTransforms();
        }

        internal void Run()
        {
            Use("plataforma");
            CheckHang();
            CheckClimb();
            CheckVault();
            CheckToss();
            Use("trajineras");
            CheckBoat();
            Use("coliseo");
            CheckRopes();
            Debug.Log("GANGFIGHT_BRAWL_OK");
        }

        // Puts the player outside the east edge, facing the platform with both hands up and holding.
        private bool HangFromEdge()
        {
            foreach (float outward in new[] { .3f, .38f, .26f, .45f })
                foreach (float trunk in new[] { -.75f, -.85f, -.65f, -.95f })
                {
                    // Reset takes the ground point under the fighter; the trunk rides 0.75 m above it.
                    Place(arena.Center + new Vector3(arena.HalfSize + outward, trunk - .749f, 0), Vector3.left);
                    for (int i = 0; i < 40 && !Player.Hanging; i++)
                        Advance(FighterButtons.LeftGrip | FighterButtons.RightGrip | FighterButtons.RaiseArms, 1);
                    Advance(FighterButtons.LeftGrip | FighterButtons.RightGrip, 6);
                    Vector3 fist = Player.BodyAt(2).position - arena.Center;
                    Debug.Log($"GangFight brawl · try {outward:F2}/{trunk:F2}: trunk {Player.Position - arena.Center} fist {fist} " +
                        $"grips {Player.LeftGrip}/{Player.RightGrip} reach {Player.Reaching(0)} grounded {Player.Grounded} " +
                        $"grabs {Count("grab_left") + Count("grab_right")} releases {Count("release_left") + Count("release_right")} out {Player.Eliminated}");
                    if (Player.Hanging)
                    {
                        Debug.Log($"GangFight brawl · hanging from the edge (offset {outward:F2}, trunk {trunk:F2})");
                        return true;
                    }
                }
            return false;
        }

        private void CheckHang()
        {
            Require(HangFromEdge(), "a fighter grabs the platform edge");
            for (int second = 0; second < 6; second++)
            {
                Advance(FighterButtons.LeftGrip | FighterButtons.RightGrip, 25);
                Debug.Log($"GangFight brawl · hang t={(second + 1) * .5f:F1}s trunk {Player.Position - arena.Center} grips {Player.LeftGrip}/{Player.RightGrip} " +
                    $"hanging {Player.Hanging} out {Player.Eliminated} releases {Count("release_left") + Count("release_right")}");
            }
            Require(Player.Hanging && !Player.Eliminated,
                "holding the ledge keeps the fighter in the round");
            Debug.Log($"GangFight brawl · still hanging after 3 s at {Player.Position.y - arena.Center.y:F2} m");
            Advance(0, 60);
            Require(!Player.Hanging, "letting go drops the fighter");
        }

        private void CheckClimb()
        {
            Require(HangFromEdge(), "hang before climbing");
            bool climbed = false;
            for (int i = 0; i < 200 && !climbed; i++)
            {
                Advance(FighterButtons.LeftGrip | FighterButtons.RightGrip | FighterButtons.RaiseArms, 1);
                climbed = Player.Grounded && Player.Position.y > arena.Center.y + .4f &&
                    Player.Position.x < arena.Center.x + arena.HalfSize;
            }
            Debug.Log($"GangFight brawl · climb ends at {Player.Position - arena.Center}, grounded {Player.Grounded}");
            Require(climbed, "holding I climbs back onto the platform");
            Advance(0, 10);
            Require(!Player.Hanging && !Player.LeftGrip && !Player.RightGrip, "the hands let go of the ledge after climbing");
        }

        private void CheckVault()
        {
            Require(HangFromEdge(), "hang before vaulting");
            Advance(FighterButtons.LeftGrip | FighterButtons.RightGrip | FighterButtons.Jump, 2);
            bool landed = false;
            for (int i = 0; i < 120 && !landed; i++)
            {
                Advance(0, 1, -1);
                landed = Player.Grounded && Player.Position.y > arena.Center.y + .4f;
            }
            Debug.Log($"GangFight brawl · vault lands at {Player.Position - arena.Center}");
            Require(landed, "Space vaults from the ledge back onto the platform");
        }

        private void CheckToss()
        {
            float baseline = TossSpeed(1);
            float boosted = TossSpeed(RunOptions.DefaultThrowMultiplier);
            options.ThrowMultiplier = RunOptions.DefaultThrowMultiplier;
            Require(boosted > baseline * 1.1f, "the throw multiplier boosts a lifted rival's release");
        }

        private float TossSpeed(float multiplier)
        {
            options.ThrowMultiplier = multiplier;
            Place(arena.Center + Vector3.back * .43f, Vector3.forward);
            Rival.Reset(arena.Center + Vector3.forward * .43f, Vector3.back);
            Physics.SyncTransforms();
            Advance(0, 22);
            var overhead = FighterButtons.LeftGrip | FighterButtons.RightGrip | FighterButtons.RaiseArms;
            Advance(overhead, 44);
            Require(Player.Lifting, "rival lifted overhead before the toss");
            events.Clear();
            Advance(FighterButtons.RaiseArms, 2);
            Vector3 relative = Rival.Velocity - Player.Velocity;
            float horizontal = Vector3.ProjectOnPlane(relative, Vector3.up).magnitude;
            Debug.Log($"GangFight brawl · toss x{multiplier:F2}: horizontal {horizontal:F2} m/s, up {relative.y:F2}");
            Require(Count("throw") == 1 && horizontal > 3.5f && relative.y > 1.5f,
                "releasing a lifted rival with arms raised tosses them forward");
            return horizontal;
        }

        private void CheckBoat()
        {
            CanalStage canal = (CanalStage)arena.Stage;
            Advance(0, 30);
            Vector3 start = Player.Position;
            float lowest = float.PositiveInfinity;
            for (int i = 0; i < 400; i++)
            {
                Advance(0, 1);
                lowest = Mathf.Min(lowest, Player.Position.y);
            }
            Debug.Log($"GangFight brawl · boat rider moved {(Player.Position - start).magnitude:F2} m, lowest {lowest - arena.Center.y:F2} m");
            Require(!Player.Eliminated && Player.Grounded && lowest > canal.WaterLevel + .8f, "a fighter rides a rocking trajinera");
            // Walk across the deck, from the centre line toward a gunwale.
            Vector3 before = Player.Position;
            Advance(0, 22, 0, 1);
            Debug.Log($"GangFight brawl · walked {(Player.Position - before).z:F2} m across the deck");
            Require(!Player.Eliminated && (Player.Position - before).z > .45f, "fighters can walk on a moving boat");
        }

        private void CheckRopes()
        {
            Place(arena.Center + new Vector3(2.4f, 0, 0), Vector3.right);
            Advance(0, 20);
            Advance(0, 70, 1);
            Debug.Log($"GangFight brawl · rope test position {Player.Position - arena.Center}");
            Require(!Player.Eliminated && Player.Position.x - arena.Center.x < 3.75f, "the ropes keep a walking fighter in the ring");
        }

        private void Place(Vector3 position, Vector3 facing)
        {
            arena.Reset();
            Rival.Reset(arena.Center + new Vector3(-2.2f, 0, -2.2f), Vector3.forward);
            Player.Reset(position, facing);
            Physics.SyncTransforms();
            events.Clear();
        }

        private void Advance(FighterButtons buttons, int steps, int x = 0, int z = 0)
        {
            for (int i = 0; i < steps; i++)
            {
                if (i == 0 || arena.Tick % Arena.DecisionPeriod == 0)
                    arena.Command(0, new FighterCommand(x, z, buttons));
                arena.Apply(.02f);
                Physics.Simulate(.02f);
                arena.Resolve(.02f);
            }
        }

        private int Count(string type)
        {
            string prefix = $"{{\"type\":\"{type}\",";
            int count = 0;
            foreach (string line in events)
                if (line.StartsWith(prefix, StringComparison.Ordinal))
                    count++;
            return count;
        }

        private static void Require(bool condition, string name)
        {
            if (!condition)
                throw new InvalidOperationException($"GangFight brawl smoke failed: {name}");
        }
    }
}
