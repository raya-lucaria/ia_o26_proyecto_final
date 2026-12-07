using System;
using System.Collections.Generic;
using System.Linq;
using UnityEngine;
using UnityEngine.InputSystem;
using UnityEngine.InputSystem.LowLevel;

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

        private void Use(string stage, DuelRewardProfile? profile = null)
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
                DuelProfile = profile,
                Roles = new[] { "passive", "passive" },
                Fighters = 2
            };
            arena = new Arena(parent, new Vector3(0, 0, -84), options, 5, events.Add);
            Physics.SyncTransforms();
        }

        internal void Run()
        {
            Use("plataforma");
            CheckPropSpin(arena.PracticeBlock, FighterButtons.LeftGrip);
            CheckPropSpin(arena.PracticeBlock, Overhead);
            CheckPropDirection();
            CheckPropSpin(arena.PracticeBlock, FighterButtons.LeftGrip | FighterButtons.RightGrip, checkRelease: true);
            Use("itam");
            Rigidbody chair = arena.Root.GetComponentsInChildren<Rigidbody>().First(body => body.name == "Silla");
            CheckPropSpin(chair, FighterButtons.LeftGrip);
            CheckPropSpin(chair, Overhead);
            Use("plataforma");
            CheckGamepadTap();
            CheckRepeatedPunch();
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
            CheckAirKick();
            Use("plataforma");
            CheckCarryTurn();
            CheckHeldPropImpact();
            CheckThrownBlock();
            Use("itam");
            CheckPropKnockout();
            CheckLowPropLift();
            Use("trajineras");
            CheckBoat();
            Use("coliseo");
            CheckRopes();
            CheckSlackRopes();
            Debug.Log("GANGFIGHT_BRAWL_OK");
        }

        internal void CheckDuelRelease()
        {
            Use("plataforma", DuelRewardProfile.Completa);
            CheckSplitToss();
            Require(Count("fighter_throw") == 1 && events.Single(line =>
                line.Contains("\"type\":\"fighter_throw\"")).Contains("\"was_ko\":false"),
                "a split release emits one active launch");
            arena.Root.SetActive(false);
            UnityEngine.Object.Destroy(arena.Root);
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

        private void CheckGamepadTap()
        {
            Gamepad pad = InputSystem.AddDevice<Gamepad>();
            try
            {
                var commands = new GamepadCommands(pad);
                InputSystem.QueueStateEvent(pad, new GamepadState { leftTrigger = .4f, rightTrigger = .4f });
                InputSystem.QueueStateEvent(pad, new GamepadState());
                InputSystem.Update();
                commands.Poll();
                FighterCommand pressed = commands.Read();
                FighterCommand released = commands.Read();
                Require(pressed.Has(FighterButtons.LeftGrip) && pressed.Has(FighterButtons.RightGrip) &&
                    !released.Has(FighterButtons.LeftGrip) && !released.Has(FighterButtons.RightGrip),
                    "both trigger taps reach the queue when pressed and released in one input update");
                InputSystem.QueueStateEvent(pad, new GamepadState().WithButton(GamepadButton.East));
                InputSystem.Update();
                commands.Poll();
                Require(commands.Read().Has(FighterButtons.Spin), "the spin button marks the command as a spin");
            }
            finally
            {
                InputSystem.RemoveDevice(pad);
            }
        }

        private void CheckRepeatedPunch()
        {
            PlaceDuel(3.2f);
            Advance(FighterButtons.LeftGrip, 2);
            Require(Count("punch_left") == 0, "pressing the button does not punch");
            Advance(0, 1);
            Require(Count("punch_left") == 1, "releasing a short press punches");
            Advance(FighterButtons.LeftGrip, 2);
            Advance(0, 1);
            Require(Count("punch_left") == 1, "a second quick tap waits for recovery");
            Advance(0, 25);
            Require(Count("punch_left") == 2, "the queued punch starts when the arm recovers");
            Advance(FighterButtons.LeftGrip, HandGesture.HoldTicks);
            Advance(0, 20);
            Require(Count("punch_left") == 2, "releasing at the 160 ms threshold does not punch");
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
            Vector3 shoulder = Player.ArmShoulder(-1);
            Vector3 oldFist = Fighter.UpperBodyPoint(-.428f, .79f, .05f);
            Require(Mathf.Abs(Vector3.Distance(shoulder, Player.ArmFist(-1)) / Vector3.Distance(shoulder, oldFist) - .715f) < .001f,
                "the arms are ten percent longer than the previous 65 percent model");
            Advance(FighterButtons.RaiseArms, 12);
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
            Debug.Log($"GangFight brawl · lifted rival trunk clearance {clearance:F3} m, fist clearance {LowFist(Player) - MaskTop(Player):F2} m, " +
                $"carrier upright {Player.Upright:F3}, grips {Player.GripName(0)}/{Player.GripName(1)}");
            Require(Player.Lifting && clearance > .04f && Player.Upright > .94f,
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
                float highestBoot = 0;
                float lowestUpright = 1;
                int steps = 0;
                while (steps < 44 && alignment < .90f)
                {
                    Advance(Overhead, 1, x, z);
                    peakHeight = Mathf.Max(peakHeight, Player.Position.y);
                    highestBoot = Mathf.Max(highestBoot, LowBoot(Player) - arena.Center.y);
                    lowestUpright = Mathf.Min(lowestUpright, Player.Upright);
                    Vector3 forward = Vector3.ProjectOnPlane(Player.BodyAt(0).rotation * Vector3.forward, Vector3.up).normalized;
                    alignment = Vector3.Dot(forward, target);
                    steps++;
                }
                Debug.Log($"GangFight brawl · carry heading ({x},{z}): alignment {alignment:F2} after {steps * .02f:F2} s, rise {peakHeight - groundHeight:F2} m, boots {highestBoot:F3} m, upright {lowestUpright:F3}, grip {Player.Lifting}, grounded {Player.Grounded}");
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
            // Aim for the chest or head at the end of the arc. A glancing one-limb contact can split
            // the impulse under the damage threshold, so also try the nearby aim heights.
            foreach (float aimHeight in new[] { .76f, 1.04f, 1.23f })
            {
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
                events.Clear();
                Advance(FighterButtons.RaiseArms, 1);
                Require(Count("throw") == 1, "letting go of the block launches it once");

                Vector3 landing = ArcAtHeight(block.position, block.linearVelocity, arena.Center.y + aimHeight);
                Vector3 incoming = Vector3.ProjectOnPlane(block.linearVelocity, Vector3.up).normalized;
                Rival.Reset(new Vector3(landing.x, arena.Center.y, landing.z), -incoming);
                Physics.SyncTransforms();
                float peakDamage = 0;
                for (int i = 0; i < 75; i++)
                {
                    Advance(0, 1);
                    peakDamage = Mathf.Max(peakDamage, Rival.Stagger);
                }

                Debug.Log($"GangFight brawl · thrown block aimed at {aimHeight:F2} m, stagger {peakDamage:F2}, {PropHitDetails()}");
                if (Count("prop_hit") == 0)
                    continue;
                Require(Count("prop_hit") == 1 && peakDamage > 0, "one thrown block impact damages its target once");
                return;
            }
            Require(false, "a block tossed by the controls damages the rival");
        }

        // Where a body thrown from `start` at `velocity` comes down through `height`, ignoring drag.
        private static Vector3 ArcAtHeight(Vector3 start, Vector3 velocity, float height)
        {
            float gravity = -Physics.gravity.y;
            float time = (velocity.y + Mathf.Sqrt(velocity.y * velocity.y + 2 * gravity * (start.y - height))) / gravity;
            return start + Vector3.ProjectOnPlane(velocity, Vector3.up) * time + Vector3.up * (height - start.y);
        }

        private void CheckHeldPropImpact()
        {
            Place(arena.Center + Vector3.back * 2, Vector3.forward);
            Advance(0, 22);
            Rigidbody block = arena.PracticeBlock;
            block.position = Player.Position + Vector3.forward * .66f + Vector3.up * .08f;
            block.rotation = Quaternion.identity;
            block.linearVelocity = block.angularVelocity = Vector3.zero;
            block.useGravity = false;
            Physics.SyncTransforms();
            const FighterButtons hold = FighterButtons.LeftGrip | FighterButtons.RightGrip;
            Advance(hold, 27);
            Require(Player.Lifting && Player.HoldsBody(block), "grab the block before a held hit");
            block.useGravity = true;

            Rival.Reset(new Vector3(block.position.x, arena.Center.y, block.position.z + 2.45f), Vector3.back);
            Physics.SyncTransforms();
            events.Clear();
            float maxSpeed = 0;
            for (int i = 0; i < 75 && Count("prop_hit") == 0; i++)
            {
                Advance(hold, 1, 0, 1);
                maxSpeed = Mathf.Max(maxSpeed, block.linearVelocity.z);
            }

            Debug.Log($"GangFight brawl · held block: {PropHitDetails()}, still holding {Player.HoldsBody(block)}, " +
                $"forward speed {maxSpeed:F2} m/s, block to rival {Rival.Position - block.position}");
            Require(Count("prop_hit") == 1 && Count("throw") == 0 && Player.HoldsBody(block) &&
                Rival.LastToucher(arena.Tick) == 0 && (Rival.Stagger > 0 || Rival.KoTime > 0),
                "a moving block damages the rival while the player is still gripping it");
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

        private void CheckLowPropLift()
        {
            PlaceDuel(3.2f);
            Rigidbody monitor = arena.Root.GetComponentsInChildren<Rigidbody>().First(body => body.name == "Monitor");
            monitor.position = new Vector3(Player.Position.x, arena.Center.y + .20f, Player.Position.z + .58f);
            monitor.rotation = Quaternion.identity;
            monitor.linearVelocity = Vector3.zero;
            monitor.angularVelocity = Vector3.zero;
            Physics.SyncTransforms();
            Advance(FighterButtons.LeftGrip | FighterButtons.RightGrip, 25);
            Require(Player.Lifting && Player.HoldsBody(monitor), "the shorter arms can pick up a monitor from the floor");
            Advance(Overhead, 40);
            float clearance = monitor.worldCenterOfMass.y - MaskTop(Player);
            Debug.Log($"GangFight brawl · lifted monitor clearance {clearance:F2} m, carrier upright {Player.Upright:F3}");
            Require(Player.Lifting && clearance > .03f && Player.Upright > .94f,
                "a heavy monitor clears the head of the upright carrier");
        }

        private void CheckToss()
        {
            float baseline = TossSpeed(1);
            float boosted = TossSpeed(RunOptions.DefaultBrawlThrowMultiplier);
            Require(Mathf.Abs(boosted / baseline - 1.08f) < .035f, "the brawl launch boost is 1.08×");
        }

        private float TossSpeed(float multiplier)
        {
            options.ThrowMultiplier = multiplier;
            LiftRival();
            events.Clear();
            float carrierHeight = Player.Position.y;
            Vector3 before = Rival.Velocity;
            Vector3 forward = Player.Facing;
            Advance(FighterButtons.RaiseArms, 1);
            Vector3 relative = Rival.Velocity - Player.Velocity;
            float horizontal = Vector3.Dot(relative, forward);
            float addedSpeed = Vector3.Dot(Rival.Velocity - before, forward);
            Debug.Log($"GangFight brawl · toss x{multiplier:F2}: horizontal {horizontal:F2} m/s, up {relative.y:F2}, added {addedSpeed:F2} m/s");
            Require(Count("throw") == 1 && horizontal > 3.5f && relative.y > 1.5f,
                "releasing a lifted rival with arms raised tosses them forward");
            Advance(0, 10);
            Require(Player.Grounded && Player.Position.y < carrierHeight + .12f && Mathf.Abs(Player.Velocity.y) < 1f,
                "the carrier stays grounded after the launch");
            return addedSpeed;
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
                // The shorter jump can land before one second. Tap during the flight, then let it land.
                Advance(i < 17 && i % 2 == 0 ? FighterButtons.Jump : 0, Arena.DecisionPeriod);
                peak = Mathf.Max(peak, Player.Position.y);
            }
            Debug.Log($"GangFight brawl · mashing jump: {Count("jump")} jumps, peak {peak - floor:F2} m");
            Require(Count("jump") == 1 && peak - floor is > .72f and < 1.06f,
                "the playable jump has a lower apex and ignores additional presses in the air");
        }

        private void CheckAirKick()
        {
            foreach (float distance in new[] { 1.25f, 1.55f, 1.05f })
                foreach (int delay in new[] { 6, 10, 3 })
                {
                    PlaceDuel(distance);
                    Advance(FighterButtons.Jump, delay, 0, 1);
                    Advance(FighterButtons.Kick, 1, 0, 1);
                    Advance(0, 14, 0, 1);
                    if (!events.Any(line => line.StartsWith("{\"type\":\"kick_hit\",", StringComparison.Ordinal) &&
                        line.Contains("\"airborne\":true")))
                        continue;

                    Debug.Log($"GangFight brawl · flying kick connects from {distance:F2} m ({delay * 20} ms after jumping)");
                    return;
                }
            Require(false, "a flying kick connects after the lower jump");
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

        private void CheckPropSpin(Rigidbody prop, FighterButtons buttons, bool checkRelease = false)
        {
            Place(arena.Center, Vector3.forward);
            Advance(0, 22);
            float height = prop.GetComponent<BoxCollider>().size.y * .5f;
            prop.position = arena.Center + Vector3.forward * .63f + Vector3.up * (height + .02f);
            prop.rotation = Quaternion.identity;
            prop.linearVelocity = prop.angularVelocity = Vector3.zero;
            Physics.SyncTransforms();
            Advance(buttons, 40);
            Require(Player.HoldsBody(prop), "take the object from the floor before the spin");

            Vector3 start = Player.Position;
            float peakDrift = 0, swept = 0, propSweep = 0, radiusSum = 0, lowestUpright = 1;
            int radiusSamples = 0;
            Rigidbody trunk = Player.BodyAt(0);
            float previousYaw = trunk.rotation.eulerAngles.y;
            float previousOrbit = OrbitHeading(prop, trunk);
            var circle = new (int x, int z)[] { (0, 1), (1, 1), (1, 0), (1, -1), (0, -1), (-1, -1), (-1, 0), (-1, 1) };
            for (int i = 0; i < 12; i++)
            {
                var (x, z) = circle[i % circle.Length];
                for (int step = 0; step < 4; step++)
                {
                    if (checkRelease && i == 4 && step == 0)
                    {
                        // A bump during the spin can momentarily lift the fighter and disturb its balance.
                        trunk.AddTorque(Vector3.right * 2.8f, ForceMode.VelocityChange);
                        trunk.AddForce(Vector3.up * 1.25f + Vector3.right * .9f, ForceMode.VelocityChange);
                    }
                    Advance(buttons | FighterButtons.Spin, 1, x, z);
                    peakDrift = Mathf.Max(peakDrift, Vector3.ProjectOnPlane(Player.Position - start, Vector3.up).magnitude);
                    float yaw = trunk.rotation.eulerAngles.y;
                    float orbit = OrbitHeading(prop, trunk);
                    if (i >= 2)
                    {
                        swept += Mathf.DeltaAngle(previousYaw, yaw);
                        propSweep += Mathf.DeltaAngle(previousOrbit, orbit);
                        radiusSum += Vector3.ProjectOnPlane(prop.worldCenterOfMass - trunk.worldCenterOfMass, Vector3.up).magnitude;
                        radiusSamples++;
                        lowestUpright = Mathf.Min(lowestUpright, Player.Upright);
                    }
                    previousYaw = yaw;
                    previousOrbit = orbit;
                }
            }
            float meanRadius = radiusSum / radiusSamples;
            Debug.Log($"GANGFIGHT_PROP_SPIN {prop.name} {buttons}: drift {peakDrift:F2} m, yaw {swept:F0}°, " +
                $"prop orbit {propSweep:F0}°, radius {meanRadius:F2} m, upright {lowestUpright:F3}, held {Player.HoldsBody(prop)}, grounded {Player.Grounded}");
            Require(Player.HoldsBody(prop) && Player.Grounded && peakDrift < .32f && swept > 178 && propSweep > .82f * swept &&
                propSweep < 1.18f * swept && meanRadius is > .48f and < 1.14f && lowestUpright > .85f,
                "the upright carrier turns in place and the prop travels around its torso");
            if (checkRelease)
                CheckPropOrbitRelease(prop, trunk);
        }

        private static float OrbitHeading(Rigidbody prop, Rigidbody trunk)
        {
            Vector3 radius = prop.worldCenterOfMass - trunk.worldCenterOfMass;
            return Mathf.Atan2(radius.x, radius.z) * Mathf.Rad2Deg;
        }

        private void CheckPropOrbitRelease(Rigidbody prop, Rigidbody trunk)
        {
            Vector3 radius = Vector3.ProjectOnPlane(prop.worldCenterOfMass - trunk.worldCenterOfMass, Vector3.up);
            Vector3 tangent = Vector3.Cross(Vector3.up * Mathf.Sign(trunk.angularVelocity.y), radius.normalized);
            float enteringSpeed = Vector3.Dot(prop.linearVelocity - Player.Velocity, tangent);
            events.Clear();
            Advance(0, 1);
            Vector3 velocity = Vector3.ProjectOnPlane(prop.linearVelocity - Player.Velocity, Vector3.up);
            float alignment = Vector3.Dot(velocity.normalized, tangent);
            Debug.Log($"GANGFIGHT_PROP_RELEASE {prop.name}: tangent alignment {alignment:F2}, speed {enteringSpeed:F2} → {velocity.magnitude:F2} m/s");
            Require(!Player.HoldsBody(prop) && Count("throw") == 1 && enteringSpeed > 1 &&
                alignment > .90f && velocity.magnitude > enteringSpeed * .90f && velocity.magnitude < enteringSpeed * 1.27f,
                "releasing the prop sends it along the tangent of the orbit");
            Advance(0, 14);
            Require(Player.Grounded && Player.Upright > .90f, "the carrier stays upright after the orbital throw");
        }

        private void CheckPropDirection()
        {
            Vector3 start = Player.Position;
            Vector3 previousForward = Vector3.ProjectOnPlane(Player.BodyAt(0).rotation * Vector3.forward, Vector3.up).normalized;
            int x = previousForward.x > 0 ? -1 : 1;
            Vector3 direction = Vector3.right * x;
            Advance(Overhead, 42, x);
            Vector3 forward = Vector3.ProjectOnPlane(Player.BodyAt(0).rotation * Vector3.forward, Vector3.up).normalized;
            float travel = Vector3.Dot(Player.Position - start, direction);
            Debug.Log($"GangFight brawl · block with direction input: alignment {Vector3.Dot(forward, direction):F2}, travel {travel:F2} m");
            Require(Player.HoldsBody(arena.PracticeBlock) && Player.Grounded && Vector3.Dot(forward, direction) > .90f && travel > .40f,
                "directional controls still turn and walk with the load");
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
