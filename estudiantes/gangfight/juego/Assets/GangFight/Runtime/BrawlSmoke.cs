using System;
using System.Collections.Generic;
using System.Linq;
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
            {
                // Destroy waits for the end of the frame and every check runs inside one frame: deactivating
                // takes the old stage and its fighters out of the physics scene before the next checks start.
                arena.Root.SetActive(false);
                UnityEngine.Object.Destroy(arena.Root);
            }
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
            CheckOneHandClimb();
            CheckPunch("punch_left", FighterButtons.LeftGrip);
            CheckPunch("punch_right", FighterButtons.RightGrip);
            CheckRaisedArms();
            CheckToss();
            CheckClinch();
            CheckSpinThrow();
            CheckSplitToss();
            CheckNoAirJump();
            CheckThrownBlock();
            Use("itam");
            CheckPropKnockout();
            Use("plataforma");
            CheckCarryTurn();
            Use("trajineras");
            CheckBoat();
            Use("coliseo");
            CheckRopes();
            CheckSlackRopes();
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

        // Hanging by one hand, the way the CPU recovers (arms up, a vault every half second), still gets back up.
        private void CheckOneHandClimb()
        {
            Require(HangFromEdge(), "hang before the one-hand climb");
            Advance(FighterButtons.LeftGrip, 6);
            Require(Player.Hanging && Player.LeftGrip && !Player.RightGrip, "hanging by the left hand only");
            bool climbed = false;
            int ticks = 0;
            for (; ticks < 300 && !climbed; ticks += Arena.DecisionPeriod)
            {
                bool vault = ticks / Arena.DecisionPeriod % 14 == 0;
                Advance(FighterButtons.LeftGrip | (vault ? FighterButtons.Jump : FighterButtons.RaiseArms), Arena.DecisionPeriod);
                climbed = Player.Grounded && Player.Position.y > arena.Center.y + .4f && !Player.Eliminated;
            }
            Debug.Log($"GangFight brawl · one-hand climb: back up {climbed} after {ticks} ticks, trunk {Player.Position - arena.Center}, " +
                $"out {Player.Eliminated}");
            Require(climbed, "a fighter hanging by one hand climbs back up");
        }

        private void PlaceDuel(float distance)
        {
            Place(arena.Center + Vector3.back * (distance / 2), Vector3.forward);
            Rival.Reset(arena.Center + Vector3.forward * (distance / 2), Vector3.back);
            Physics.SyncTransforms();
            Advance(0, 22);
            events.Clear();
        }

        private void CheckPunch(string attack, FighterButtons button)
        {
            PlaceDuel(.86f);
            Advance(button, 2);
            // Stagger wears off at about 0.47 per second, so a light hit is gone before the window ends: keep the peak.
            float peak = Rival.Stagger;
            for (int i = 0; i < 28; i++)
            {
                Advance(0, 1);
                peak = Mathf.Max(peak, Rival.Stagger);
            }
            Require(Count(attack) == 1 && Count(attack + "_hit") == 1 && peak > 0,
                $"a short tap of {button} connects and damages the rival once");
            Debug.Log($"GangFight brawl · {attack}: peak stagger {peak:F2}");
        }

        private static float MaskTop(Fighter fighter)
        {
            Transform head = fighter.BodyAt(1).transform;
            Vector3 vertical = head.InverseTransformDirection(Vector3.up);
            return head.TransformPoint(FighterKit.HeadCenter).y + Vector3.Scale(vertical, FighterKit.HeadRadii).magnitude;
        }

        private static float LowFist(Fighter fighter) => fighter.Root.GetComponentsInChildren<SphereCollider>()
            .Where(shape => shape.name == "Puño").Min(shape => shape.bounds.center.y);

        // The sole of the lower boot: above the floor only while both feet are off it.
        private static float LowBoot(Fighter fighter) => fighter.Root.GetComponentsInChildren<BoxCollider>()
            .Where(shape => shape.name == "Bota").Min(shape => shape.bounds.min.y);

        private void CheckRaisedArms()
        {
            PlaceDuel(3.2f);
            float rest = LowFist(Player);
            Advance(FighterButtons.RaiseArms, 36);
            float clearance = LowFist(Player) - MaskTop(Player);
            Debug.Log($"GangFight brawl · fist centers are {clearance:F2} m above the mask");
            Require(clearance > .11f && Player.Upright > .9f, "both raised fist centers clear the visible mask");
            Advance(0, 24);
            Require(LowFist(Player) < rest + .14f, "releasing I lowers the arms after a round reset");
        }

        private const FighterButtons Overhead = FighterButtons.LeftGrip | FighterButtons.RightGrip | FighterButtons.RaiseArms;

        private void LiftRival()
        {
            PlaceDuel(.86f);
            Advance(Overhead, 55);
            float clearance = Rival.Position.y - MaskTop(Player);
            Debug.Log($"GangFight brawl · lifted rival trunk clearance {clearance:F2} m, fist clearance {LowFist(Player) - MaskTop(Player):F2} m");
            Require(Player.Lifting && clearance > .04f && Player.Upright > .88f,
                "the carrier holds the rival's torso above the mask");
        }

        private void CheckCarryTurn()
        {
            LiftRival();
            float groundHeight = Player.Position.y;
            foreach (var (x, z) in new[] { (1, 0), (-1, 0), (0, -1), (0, 1) })
            {
                Vector3 target = new(x, 0, z);
                float peakHeight = groundHeight;
                float alignment = 0;
                int steps = 0;
                while (steps < 44 && alignment < .90f)
                {
                    Advance(Overhead, 1, x, z);
                    peakHeight = Mathf.Max(peakHeight, Player.Position.y);
                    Vector3 forward = Vector3.ProjectOnPlane(Player.BodyAt(0).rotation * Vector3.forward, Vector3.up).normalized;
                    alignment = Vector3.Dot(forward, target);
                    steps++;
                }
                Debug.Log($"GangFight brawl · carry heading ({x},{z}): alignment {alignment:F2} after {steps * .02f:F2} s, rise {peakHeight - groundHeight:F2} m, grip {Player.Lifting}, grounded {Player.Grounded}");
                Require(Player.Lifting && alignment > .87f && peakHeight - groundHeight < .18f && Player.Grounded,
                    "the carrier follows each requested heading with the load and stays grounded");
            }

            Advance(Overhead, 6, 1);
            events.Clear();
            Advance(FighterButtons.RaiseArms, 2, 1);
            Vector3 separation = Rival.Velocity - Player.Velocity;
            // Swinging the rival, the carrier leans far over and snaps back upright once it lets go. Watch the whole
            // recovery: a single sample ten ticks in came just before that snap bounced it off the floor, and passed or
            // failed with the solver order.
            float highestTrunk = Player.Position.y, highestBoots = 0;
            for (int i = 0; i < 40; i++)
            {
                Advance(0, 1, 1);
                highestTrunk = Mathf.Max(highestTrunk, Player.Position.y);
                highestBoots = Mathf.Max(highestBoots, LowBoot(Player) - arena.Center.y);
            }
            Debug.Log($"GangFight brawl · release mid-turn: relative velocity {separation}, carrier rise {highestTrunk - groundHeight:F2} m, " +
                $"boots up to {highestBoots:F3} m, upright {Player.Upright:F2}");
            Require(Count("throw") == 1 && separation.x > 4f && separation.y > 1.5f && highestBoots < .05f &&
                highestTrunk < groundHeight + .14f && Player.Grounded && Player.Upright > .9f,
                "releasing during a direction change sends the rival along the requested heading and leaves the carrier grounded");
        }

        private void CheckThrownBlock()
        {
            // Throw from 3 m behind the centre: the toss comes down about 6 m away, still on the platform.
            Place(arena.Center + Vector3.back * 3, Vector3.forward);
            Advance(0, 22);
            Rigidbody block = arena.PracticeBlock;
            block.position = Player.Position + Vector3.forward * .76f + Vector3.up * .18f;
            block.rotation = Quaternion.identity;
            block.linearVelocity = Vector3.zero;
            block.useGravity = false;
            Physics.SyncTransforms();
            Advance(Overhead, 45);
            Require(Player.Lifting, "both hands can pick up the practice block");
            block.useGravity = true;
            float trunkHeight = Rival.Position.y;
            events.Clear();
            Advance(FighterButtons.RaiseArms, 1);
            Require(Count("throw") == 1, "letting go of the block launches it once");
            // The rival stands where the block's arc comes down to trunk height, facing the throw. The block clips the
            // head and then strikes the chest over a few steps, like a real toss, and any of those contacts can score.
            // Don't teleport the rival against the block instead: every limb touches it in the same step, and how the
            // solver splits that blow among them (it shifts with unrelated bodies in the scene) decides whether any
            // single limb reaches the prop-hit threshold.
            Vector3 landing = ArcAtHeight(block.position, block.linearVelocity, trunkHeight);
            Vector3 incoming = Vector3.ProjectOnPlane(block.linearVelocity, Vector3.up).normalized;
            float distance = Vector3.ProjectOnPlane(landing - Player.Position, Vector3.up).magnitude;
            Rival.Reset(new Vector3(landing.x, arena.Center.y, landing.z), -incoming);
            Physics.SyncTransforms();
            float peakDamage = 0;
            for (int i = 0; i < 75; i++)
            {
                Advance(0, 1);
                peakDamage = Mathf.Max(peakDamage, Rival.Stagger);
            }
            Debug.Log($"GangFight brawl · practice block comes down {distance:F2} m away, stagger {peakDamage:F2}, {PropHitDetails()}");
            Require(Count("prop_hit") == 1 && peakDamage > 0, "a block tossed by the controls damages the rival once");
        }

        // Where a body thrown from `start` at `velocity` comes down through `height`, ignoring drag.
        private static Vector3 ArcAtHeight(Vector3 start, Vector3 velocity, float height)
        {
            float gravity = -Physics.gravity.y;
            float time = (velocity.y + Mathf.Sqrt(velocity.y * velocity.y + 2 * gravity * (start.y - height))) / gravity;
            return start + Vector3.ProjectOnPlane(velocity, Vector3.up) * time + Vector3.up * (height - start.y);
        }

        private void CheckPropKnockout()
        {
            PlaceDuel(4.4f);
            Rigidbody monitor = arena.Root.GetComponentsInChildren<Rigidbody>().First(body => body.name == "Monitor");
            void SendMonitor()
            {
                monitor.position = Rival.Position - Vector3.forward * 1.65f + Vector3.up * .24f;
                monitor.rotation = Quaternion.identity;
                monitor.angularVelocity = Vector3.zero;
                monitor.linearVelocity = Vector3.forward * 9f;
                Physics.SyncTransforms();
            }
            SendMonitor();
            Advance(0, 17);
            Require(Count("prop_hit") == 0 && Rival.Stagger == 0 && Rival.KoTime == 0,
                "unthrown scenery does not damage a fighter");
            PlaceDuel(4.4f);
            SendMonitor();
            arena.ArmPropThrow(monitor, Player, Vector3.zero);
            for (int i = 0; i < 17 && Rival.KoTime == 0; i++)
                Advance(0, 1);
            Debug.Log($"GangFight brawl · monitor KO {Rival.KoTime:F2} s, {PropHitDetails()}");
            Require(Count("prop_hit") == 1 && Count("ko") == 1 && Rival.KoTime == 3 && Rival.LastToucher(arena.Tick) == 0,
                "a hard hit with a heavy prop can KO and gives credit to its thrower");
        }

        private void CheckToss()
        {
            float baseline = TossSpeed(1);
            float boosted = TossSpeed(RunOptions.DefaultBrawlThrowMultiplier);
            Require(Mathf.Abs(boosted / baseline - 1.1f) < .035f, "the brawl launch boost is 1.1×");
        }

        private float TossSpeed(float multiplier)
        {
            options.ThrowMultiplier = multiplier;
            LiftRival();
            events.Clear();
            float carrierHeight = Player.Position.y;
            Advance(FighterButtons.RaiseArms, 2);
            Vector3 relative = Rival.Velocity - Player.Velocity;
            float horizontal = Vector3.ProjectOnPlane(relative, Vector3.up).magnitude;
            Debug.Log($"GangFight brawl · toss x{multiplier:F2}: horizontal {horizontal:F2} m/s, up {relative.y:F2}");
            Require(Count("throw") == 1 && horizontal > 3.5f && relative.y > 1.5f,
                "releasing a lifted rival with arms raised tosses them forward");
            Advance(0, 10);
            Require(Player.Grounded && Player.Position.y < carrierHeight + .12f && Mathf.Abs(Player.Velocity.y) < 1f,
                "the carrier stays grounded after the launch");
            return horizontal;
        }

        // Two fighters holding each other must not propel themselves. Turning while you hold someone swings them
        // around you; when both hold each other and turn opposite ways, those swings used to push the pair along
        // faster every step until it shot off the stage.
        private void CheckClinch()
        {
            var cases = new (string name, int px, int pz, int rx, int rz, bool jump)[]
            {
                ("walk apart", 0, -1, 0, 1, false),
                ("same way", 1, 0, 1, 0, false),
                ("crossed", 1, 1, -1, 1, false),
                ("airborne apart", 0, -1, 0, 1, true),
                ("airborne crossed", 1, 1, -1, 1, true)
            };
            float worst = 0;
            foreach (var test in cases)
            {
                Place(arena.Center + Vector3.back * .43f, Vector3.forward);
                Rival.Reset(arena.Center + Vector3.forward * .43f, Vector3.back);
                Physics.SyncTransforms();
                Advance(0, 22);
                // Player holds with the left hand, rival with the right: a clinch, not a lift.
                for (int i = 0; i < 30 && !(Player.Holds(Rival, 0) && Rival.Holds(Player, 1)); i++)
                    Both(new FighterCommand(0, 0, FighterButtons.LeftGrip), new FighterCommand(0, 0, FighterButtons.RightGrip), 1);
                Require(Player.Holds(Rival, 0) && Rival.Holds(Player, 1), "two fighters grab each other");
                Vector3 start = (Player.Position + Rival.Position) * .5f;
                float fastest = 0;
                for (int i = 0; i < 120; i++)
                {
                    FighterButtons extra = test.jump && i < 2 ? FighterButtons.Jump : 0;
                    Both(new FighterCommand(test.px, test.pz, FighterButtons.LeftGrip | extra),
                        new FighterCommand(test.rx, test.rz, FighterButtons.RightGrip | extra), 1);
                    Vector3 pair = Vector3.ProjectOnPlane((Player.Velocity + Rival.Velocity) * .5f, Vector3.up);
                    fastest = Mathf.Max(fastest, pair.magnitude);
                    if (Player.Eliminated || Rival.Eliminated)
                        break;
                }
                Vector3 moved = (Player.Position + Rival.Position) * .5f - start;
                Debug.Log($"GangFight brawl · clinch {test.name}: fastest pair speed {fastest:F2} m/s, moved {Vector3.ProjectOnPlane(moved, Vector3.up).magnitude:F2} m, " +
                    $"holds {Player.Holds(Rival, 0)}/{Rival.Holds(Player, 1)}, out {Player.Eliminated}/{Rival.Eliminated}");
                worst = Mathf.Max(worst, fastest);
            }
            Require(worst < 6.5f, "a clinch cannot launch the pair across the stage");
        }

        // Spinning with a rival in one hand still swings them around and flings them when the hand lets go.
        private void CheckSpinThrow()
        {
            Place(arena.Center + Vector3.back * .43f, Vector3.forward);
            Rival.Reset(arena.Center + Vector3.forward * .43f, Vector3.back);
            Physics.SyncTransforms();
            Advance(0, 22);
            for (int i = 0; i < 30 && !Player.Holds(Rival, 0); i++)
                Advance(FighterButtons.LeftGrip, 1);
            Require(Player.Holds(Rival, 0), "grab a rival with one hand before spinning");
            // The spin button sweeps the eight directions clockwise, two decisions each.
            var circle = new (int x, int z)[] { (0, 1), (1, 1), (1, 0), (1, -1), (0, -1), (-1, -1), (-1, 0), (-1, 1) };
            // Let go once the spin is fast, the way a player does: spinning too long tears the grip on its own.
            float turn = 0;
            int decisions = 0;
            while (decisions < 40 && Player.Holds(Rival, 0) && (decisions < 8 || turn < 4))
            {
                var (x, z) = circle[decisions / 2 % circle.Length];
                Advance(FighterButtons.LeftGrip, Arena.DecisionPeriod, x, z);
                turn = Mathf.Abs(Player.BodyAt(0).angularVelocity.y);
                decisions++;
            }
            Debug.Log($"GangFight brawl · spun {decisions} decisions, turn {turn:F1} rad/s, holding {Player.Holds(Rival, 0)}");
            Require(Player.Holds(Rival, 0), "the rival stays in hand while the spin builds up");
            events.Clear();
            Advance(0, 3);
            float speed = Vector3.ProjectOnPlane(Rival.Velocity - Player.Velocity, Vector3.up).magnitude;
            Debug.Log($"GangFight brawl · spin throw: turn {turn:F1} rad/s, rival leaves at {speed:F2} m/s, throws {Count("throw")}");
            // The steadier carrying guide spins a one-hand load at about 5 rad/s, so the fling is gentler than a lift's toss.
            Require(Count("throw") == 1 && speed > 1.2f, "letting go during a spin throws the rival");
        }

        private void Both(FighterCommand player, FighterCommand rival, int steps)
        {
            for (int i = 0; i < steps; i++)
            {
                if (i == 0 || arena.Tick % Arena.DecisionPeriod == 0)
                {
                    arena.Command(0, player);
                    arena.Command(1, rival);
                }
                arena.Apply(.02f);
                Physics.Simulate(.02f);
                arena.Resolve(.02f);
            }
        }

        // People open the two hands a decision apart: the second hand still throws the rival held overhead.
        private void CheckSplitToss()
        {
            Place(arena.Center + Vector3.back * .43f, Vector3.forward);
            Rival.Reset(arena.Center + Vector3.forward * .43f, Vector3.back);
            Physics.SyncTransforms();
            Advance(0, 22);
            Advance(FighterButtons.LeftGrip | FighterButtons.RightGrip | FighterButtons.RaiseArms, 44);
            Require(Player.Lifting, "rival lifted overhead before the split release");
            events.Clear();
            Advance(FighterButtons.RightGrip | FighterButtons.RaiseArms, Arena.DecisionPeriod);
            Advance(FighterButtons.RaiseArms, 2);
            Vector3 relative = Rival.Velocity - Player.Velocity;
            Debug.Log($"GangFight brawl · split toss speed {relative.magnitude:F2} m/s, up {relative.y:F2}, throws {Count("throw")}");
            Require(Count("throw") == 1 && Vector3.ProjectOnPlane(relative, Vector3.up).magnitude > 3.5f && relative.y > 1.5f,
                "letting go one hand at a time still tosses the lifted rival");
        }

        // Pressing Jump again at the top of a jump does nothing: only a fighter stuck in the air may scramble.
        private void CheckNoAirJump()
        {
            Place(arena.Center, Vector3.forward);
            Advance(0, 22);
            float floor = Player.Position.y;
            events.Clear();
            float peak = floor;
            for (int i = 0; i < 25; i++)
            {
                Advance(i % 2 == 0 ? FighterButtons.Jump : 0, Arena.DecisionPeriod);
                peak = Mathf.Max(peak, Player.Position.y);
            }
            Debug.Log($"GangFight brawl · mashing jump: {Count("jump")} jumps, peak {peak - floor:F2} m");
            Require(Count("jump") == 1 && peak - floor < 2.2f, "mashing jump in the air gives no extra jumps");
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

        // In sudden death the ropes go slack: whoever holds one lets go instead of hanging from thin air.
        private void CheckSlackRopes()
        {
            Place(arena.Center + new Vector3(3.1f, 0, 0), Vector3.right);
            Advance(0, 20);
            var both = FighterButtons.LeftGrip | FighterButtons.RightGrip;
            for (int i = 0; i < 60 && Player.HeldSurface(0) == null && Player.HeldSurface(1) == null; i++)
                Advance(both, 1, 1);
            Require(Player.HeldSurface(0) != null || Player.HeldSurface(1) != null, "a fighter grabs the ring ropes");
            arena.Pressure = 1;
            Advance(both, 6, 1);
            bool holdsSlackRope = false;
            for (int side = 0; side < 2; side++)
                holdsSlackRope |= Player.HeldSurface(side) is { } held && !held.enabled;
            arena.Pressure = 0;
            Advance(0, 2);
            Debug.Log($"GangFight brawl · slack ropes: still held {holdsSlackRope}");
            Require(!holdsSlackRope, "slack ropes cannot be held");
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

        private string PropHitDetails() => string.Join(", ", events.Where(line => line.StartsWith("{\"type\":\"prop_hit\",", StringComparison.Ordinal)));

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
