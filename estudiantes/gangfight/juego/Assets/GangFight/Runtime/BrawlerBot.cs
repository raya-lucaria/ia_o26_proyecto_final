using System;
using UnityEngine;

namespace GangFight
{
    // Stage-aware CPU brawler for play sessions. It reads the terrain with raycasts instead of assuming the
    // square training arena, so it works on every stage.
    internal sealed class BrawlerBot
    {
        private enum Plan { Approach, Grab, Carry, Toss, Hang, Recover, Escape }

        private static readonly Vector3[] Directions = MakeDirections(16);
        private readonly Arena arena;
        private readonly Fighter self;
        private readonly int level;
        private readonly System.Random random;
        private Fighter target;
        private Plan plan;
        private int decision, planStarted, retargetAt, nextAttack, comboStep, stuckSince;
        private Vector3 edgeDirection, lastPosition;
        private float edgeDistance = 99;
        private int edgeCheckedAt = -99;
        private bool punchHeld;
        private int punchSide, stuckAir, stuckGround, detour, ledgeReach, gapDive;
        private Vector3 detourDirection;
        // Hands that let go of a rival during the current hang and stay open until it ends.
        private FighterButtons hangFree;
        // The last decision with the feet on the ground, to give up a hang that never gets back up.
        private int groundedAt;
        private const int HangPatience = 300;

        internal string PlanName => plan.ToString();

        public static int LevelOf(string role) => role switch
        {
            "brawler:1" => 1,
            "brawler:3" => 3,
            _ => 2
        };

        public BrawlerBot(Arena arena, Fighter self, int level, int seed)
        {
            this.arena = arena;
            this.self = self;
            this.level = Mathf.Clamp(level, 1, 3);
            random = new System.Random(seed);
        }

        public void Reset()
        {
            target = null;
            plan = Plan.Approach;
            decision = planStarted = retargetAt = groundedAt = 0;
            nextAttack = 6 + random.Next(10);
            comboStep = 0;
            edgeCheckedAt = -99;
            punchHeld = false;
        }

        private float Chance => level switch { 1 => .45f, 3 => 1f, _ => .75f };
        private int Reaction => level switch { 1 => 9, 3 => 2, _ => 5 };

        private void Switch(Plan next)
        {
            if (plan == next)
                return;
            plan = next;
            planStarted = decision;
        }

        private int InPlan => decision - planStarted;

        public FighterCommand Think()
        {
            decision++;
            if (self.Eliminated || self.KoTime > 0)
                return default;
            Vector3 position = self.Position;
            bool grounded = self.Grounded;
            if (grounded)
                groundedAt = decision;
            // 12 s hanging and falling back without touching the ground (under the bridge rope, against a wall): let go
            // instead of holding the round until sudden death.
            bool giveUp = decision - groundedAt > HangPatience;

            // Hanging from a ledge: hold on, then vault or climb back.
            if (self.Hanging)
            {
                if (plan != Plan.Hang)
                    hangFree = 0;
                Switch(Plan.Hang);
                // A rival held while hanging is dead weight: the climb never got up, and two CPUs holding each other
                // hung from the same ledge until sudden death. Let go of rivals and keep that hand open.
                if (self.GripsRival(0))
                    hangFree |= FighterButtons.LeftGrip;
                if (self.GripsRival(1))
                    hangFree |= FighterButtons.RightGrip;
                FighterButtons hold = (FighterButtons.LeftGrip | FighterButtons.RightGrip) & ~hangFree;
                if (giveUp)
                    return default;
                if (InPlan > Reaction + 4)
                {
                    if (level >= 2 && InPlan % 14 == 0)
                        return new FighterCommand(0, 0, hold | FighterButtons.Jump);
                    return new FighterCommand(0, 0, hold | FighterButtons.RaiseArms);
                }
                return new FighterCommand(0, 0, hold);
            }

            // Off the ground and not moving: perched on an edge or tangled with a rival. Let go and scramble up.
            stuckAir = !grounded && self.Velocity.magnitude < .6f ? stuckAir + 1 : 0;
            if (stuckAir > 12)
            {
                if (stuckAir % 10 == 3)
                    return new FighterCommand(0, 0, FighterButtons.Jump);
                if (stuckAir % 10 < 3)
                    return default;
            }

            // Falling off the stage: reach for anything and steer back toward solid ground.
            if (!grounded && !Ground(position + Vector3.down * .2f, 3.5f, out _))
            {
                Switch(Plan.Recover);
                Vector3 home = HomeDirection(position);
                // Dangling from a rival who hangs from the scenery helps nobody: the one above cannot climb with the
                // weight and two CPUs hung like that under the bridge until sudden death. After 3 s, let go.
                if (giveUp || InPlan > 75 && DanglingFromHanger())
                    return Move(home, 0);
                return Move(home, FighterButtons.LeftGrip | FighterButtons.RightGrip);
            }
            if (plan is Plan.Hang or Plan.Recover)
                Switch(Plan.Approach);

            // Someone grabbed me: struggle with quick strikes and pull toward safety.
            Fighter holder = Holder();
            if (holder != null && !self.Gripping)
            {
                Switch(Plan.Escape);
                FighterButtons struggle = (decision % 3) switch
                {
                    0 => FighterButtons.Kick,
                    1 => FighterButtons.LeftGrip,
                    _ => 0
                };
                if (decision % 7 == 0)
                    struggle |= FighterButtons.Headbutt;
                return Move(HomeDirection(position), struggle);
            }
            if (plan == Plan.Escape)
                Switch(Plan.Approach);

            // Keep the rival being carried: switching targets mid-carry dropped them in the middle of the stage.
            bool holdingTarget = plan is Plan.Carry or Plan.Toss && target != null &&
                (self.Holds(target, 0) || self.Holds(target, 1));
            if (!holdingTarget && (decision >= retargetAt || target == null || target.Eliminated))
                ChooseTarget();
            if (target == null)
                return Move(Wander(position), 0);

            Vector3 toTarget = target.Position - position;
            toTarget.y = 0;
            float distance = toTarget.magnitude;
            Vector3 toward = distance > .01f ? toTarget / distance : self.Facing;

            bool carrying = self.Holds(target, 0) && self.Holds(target, 1);
            if (carrying && plan != Plan.Toss)
                Switch(Plan.Carry);
            switch (plan)
            {
                case Plan.Carry:
                case Plan.Toss:
                {
                    FighterCommand? command = CarryOrToss(position, carrying);
                    if (command.HasValue)
                        return command.Value;
                    break;
                }
                case Plan.Grab:
                {
                    if (InPlan > 22 + (3 - level) * 6 || distance > 2.6f)
                    {
                        Switch(Plan.Approach);
                        nextAttack = decision + 8 + random.Next(8);
                        break;
                    }
                    return Move(toward, FighterButtons.LeftGrip | FighterButtons.RightGrip, careful: true);
                }
            }

            // Approach and fight.
            FighterButtons buttons = 0;
            if (distance < 1.7f && decision >= nextAttack && Roll(Chance))
            {
                bool easyPrey = target.KoTime > 0 || target.Stagger > .55f;
                double pick = random.NextDouble();
                if (easyPrey || pick < .28f)
                {
                    Switch(Plan.Grab);
                    return Move(toward, FighterButtons.LeftGrip | FighterButtons.RightGrip, careful: true);
                }
                if (pick < .62f)
                {
                    // Tap a punch: press this decision, release on the next.
                    punchSide = 1 - punchSide;
                    buttons |= punchSide == 0 ? FighterButtons.LeftGrip : FighterButtons.RightGrip;
                    punchHeld = true;
                    comboStep++;
                    nextAttack = decision + (comboStep % 3 == 0 ? 9 + random.Next(6) : 3);
                }
                else if (pick < .84f || distance > 1.15f)
                {
                    buttons |= FighterButtons.Kick;
                    nextAttack = decision + 10 + random.Next(6);
                }
                else
                {
                    buttons |= FighterButtons.Headbutt;
                    nextAttack = decision + 14 + random.Next(6);
                }
            }
            else if (punchHeld)
                punchHeld = false;

            // Flying kick from mid range now and then.
            if (level >= 2 && distance > 1.9f && distance < 3.1f && grounded && decision >= nextAttack && Roll(.06f))
            {
                buttons |= FighterButtons.Jump | FighterButtons.Kick;
                nextAttack = decision + 18;
            }
            Vector3 move = distance > .85f ? toward : Vector3.zero;
            return Move(move, buttons, careful: true);
        }

        /// <summary>
        /// Solo la parte de cargar y lanzar, para el bot genético fusionado (Genome.CpuToss): si carga a un rival con las
        /// dos manos, lo lleva al borde y lo lanza como la CPU. Devuelve null cuando no carga a nadie.
        /// </summary>
        internal FighterCommand? CarryAndToss()
        {
            decision++;
            Fighter held = null;
            if (!self.Eliminated && self.KoTime <= 0)
                for (int i = 0; i < arena.Count && held == null; i++)
                {
                    Fighter other = arena.Get(i);
                    if (other != self && !other.Eliminated && self.Holds(other, 0) && self.Holds(other, 1))
                        held = other;
                }
            if (held == null)
            {
                Switch(Plan.Approach);
                return null;
            }
            target = held;
            if (plan is not (Plan.Carry or Plan.Toss))
                Switch(Plan.Carry);
            return CarryOrToss(self.Position, true);
        }

        // Carry: walk the held rival to the nearest drop with the arms up. Toss: raise, aim and let go. Null when the
        // rival slipped away and the plan went back to approaching.
        private FighterCommand? CarryOrToss(Vector3 position, bool carrying)
        {
            if (plan == Plan.Carry)
            {
                if (!carrying)
                {
                    Switch(Plan.Approach);
                    return null;
                }
                UpdateEdge(position, true);
                bool moving = (position - lastPosition).sqrMagnitude > .0009f;
                if (moving)
                    stuckSince = decision;
                lastPosition = position;
                bool atEdge = edgeDistance < 1.7f || decision - stuckSince > 14 || InPlan > 110;
                if (!(atEdge && InPlan > 6))
                    return Move(edgeDirection, FighterButtons.LeftGrip | FighterButtons.RightGrip |
                        (InPlan > 4 ? FighterButtons.RaiseArms : 0));
                // Straight into the toss: breaking out ran the fight code instead, which grabbed the carried rival
                // again and restarted the carry, so the toss never happened.
                Switch(Plan.Toss);
            }
            if (!carrying)
            {
                Switch(Plan.Approach);
                return null;
            }
            if (InPlan == 0)
                UpdateEdge(position, true);
            // Raise the rival overhead, turn to face the drop, then let go of both hands. Stop short of the drop: walking
            // on through the windup took the thrower over the edge with the rival.
            Vector3 step = Safe(position, edgeDirection) ? edgeDirection : Vector3.zero;
            bool aimed = Vector3.Dot(self.Facing, edgeDirection) > .9f;
            if (InPlan < 8 || !aimed && InPlan < 30)
                return Move(step, FighterButtons.LeftGrip | FighterButtons.RightGrip | FighterButtons.RaiseArms);
            Switch(Plan.Approach);
            nextAttack = decision + 10;
            return Move(step, FighterButtons.RaiseArms);
        }

        private bool Roll(float chance) => random.NextDouble() < chance;

        private bool DanglingFromHanger()
        {
            for (int i = 0; i < arena.Count; i++)
            {
                Fighter other = arena.Get(i);
                if (other != self && !other.Eliminated && other.Hanging && (self.Holds(other, 0) || self.Holds(other, 1)))
                    return true;
            }
            return false;
        }

        private Fighter Holder()
        {
            for (int i = 0; i < arena.Count; i++)
            {
                Fighter other = arena.Get(i);
                if (other != self && !other.Eliminated && (other.Holds(self, 0) || other.Holds(self, 1)))
                    return other;
            }
            return null;
        }

        private void ChooseTarget()
        {
            retargetAt = decision + 20 + random.Next(20);
            float best = float.PositiveInfinity;
            Fighter choice = null;
            for (int i = 0; i < arena.Count; i++)
            {
                Fighter other = arena.Get(i);
                if (other == self || other.Eliminated)
                    continue;
                float score = (other.Position - self.Position).magnitude;
                if (other.KoTime > 0)
                    score -= 3;
                if (other.Hanging)
                    score -= 1.5f;
                // A bit of loyalty to the current target avoids dithering.
                if (other == target)
                    score -= .8f;
                score += (float)random.NextDouble() * .6f;
                if (score < best)
                {
                    best = score;
                    choice = other;
                }
            }
            target = choice;
        }

        // Turns a wish into an 8-way command, refusing steps over a drop unless jumping a gap.
        private FighterCommand Move(Vector3 direction, FighterButtons buttons, bool careful = false)
        {
            direction.y = 0;
            // Wanting to move but going nowhere (snagged, wedged against something): hop and take a detour.
            bool wants = direction.sqrMagnitude > .01f;
            // Measured against the floor: on a drifting boat the world velocity never drops to zero.
            float planarSpeed = Vector3.ProjectOnPlane(self.Velocity - self.FloorVelocity, Vector3.up).magnitude;
            stuckGround = wants && self.Grounded && planarSpeed < .3f && !self.Gripping ? stuckGround + 1 : 0;
            if (stuckGround > 40)
            {
                stuckGround = 0;
                detour = 12;
                detourDirection = Quaternion.Euler(0, random.Next(2) == 0 ? 100 : -100, 0) * direction.normalized;
                // Jump with the hands out: if a ledge blocked the way, they catch it and the Hang plan climbs up.
                buttons |= FighterButtons.Jump;
                ledgeReach = 12;
            }
            if (ledgeReach > 0)
            {
                ledgeReach--;
                buttons |= FighterButtons.LeftGrip | FighterButtons.RightGrip;
            }
            // A jump is straight up: right after a gap jump, reach out in the air so the dive carries the fighter
            // across (standing at a boat's rail, the hop alone lands back on the same deck).
            if (gapDive > 0)
            {
                gapDive--;
                if (!self.Grounded && gapDive < 5)
                    buttons |= FighterButtons.LeftGrip | FighterButtons.RightGrip;
            }
            if (detour > 0)
            {
                detour--;
                direction = detourDirection;
            }
            if (direction.sqrMagnitude > .0001f)
                direction.Normalize();
            if (careful && direction.sqrMagnitude > 0 && self.Grounded)
            {
                Vector3 position = self.Position;
                if (!Safe(position, direction))
                {
                    // Try a gap jump to solid ground just beyond (easy CPUs dare it less often), otherwise slide along
                    // the edge.
                    if ((level >= 2 || Roll(.15f)) && GapLanding(position, direction))
                    {
                        buttons |= FighterButtons.Jump;
                        gapDive = 6;
                    }
                    else
                    {
                        Vector3 best = Vector3.zero;
                        float bestDot = -2;
                        foreach (Vector3 candidate in Directions)
                        {
                            float dot = Vector3.Dot(candidate, direction);
                            if (dot > bestDot && dot > -.2f && Safe(position, candidate))
                            {
                                best = candidate;
                                bestDot = dot;
                            }
                        }
                        // On top of something with a drop all around (a stairwell roof, a crate): step down anyway when
                        // the ground below is part of the stage, instead of waiting there for sudden death.
                        if (best == Vector3.zero && Ground(position + direction * .9f, 4, out float below) &&
                            below > arena.Center.y + arena.Stage.KillHeight + 1)
                            best = direction;
                        direction = best;
                    }
                }
            }
            int x = direction.x > .38f ? 1 : direction.x < -.38f ? -1 : 0;
            int z = direction.z > .38f ? 1 : direction.z < -.38f ? -1 : 0;
            return new FighterCommand(x, z, buttons);
        }

        // Solid ground at a jumpable distance and height across a gap (between boats, onto a ledge).
        private bool GapLanding(Vector3 position, Vector3 direction)
        {
            float feet = position.y - .75f;
            foreach (float distance in GapDistances)
                if (Ground(position + direction * distance, 2.2f, out float far) && far > arena.Center.y + arena.Stage.KillHeight + 1 &&
                    Mathf.Abs(far - feet) < 1.2f)
                    return true;
            return false;
        }

        private static readonly float[] GapDistances = { 1.7f, 2.1f, 2.5f, 2.9f };

        private bool Safe(Vector3 position, Vector3 direction)
        {
            for (float step = .7f; step <= 1.5f; step += .4f)
                if (!Ground(position + direction * step, 2.2f, out float height) ||
                    height < position.y - .75f - 1.1f || height < arena.Center.y + arena.Stage.KillHeight + .5f)
                    return false;
            return true;
        }

        private static bool Ground(Vector3 point, float depth, out float height)
        {
            if (Physics.Raycast(point + Vector3.up * 1.2f, Vector3.down, out RaycastHit hit, depth + 1.2f,
                1 << Arena.FloorLayer, QueryTriggerInteraction.Ignore))
            {
                height = hit.point.y;
                return true;
            }
            height = float.NegativeInfinity;
            return false;
        }

        // Nearest drop around the fighter, used to carry a rival to the edge.
        private void UpdateEdge(Vector3 position, bool force)
        {
            if (!force && decision - edgeCheckedAt < 4)
                return;
            edgeCheckedAt = decision;
            edgeDistance = 99;
            foreach (Vector3 direction in Directions)
            {
                for (float step = .6f; step < 9; step += .45f)
                {
                    Vector3 probe = position + direction * step;
                    if (Ground(probe, 2.5f, out float height) && height > arena.Center.y + arena.Stage.KillHeight + .5f &&
                        height > position.y - .75f - 1.4f)
                        continue;
                    if (step < edgeDistance)
                    {
                        edgeDistance = step;
                        edgeDirection = direction;
                    }
                    break;
                }
            }
            if (edgeDistance >= 99)
                edgeDirection = (position - arena.Center).normalized;
        }

        private Vector3 HomeDirection(Vector3 position)
        {
            Vector3 toCenter = arena.Center - position;
            toCenter.y = 0;
            return toCenter.sqrMagnitude > .01f ? toCenter.normalized : Vector3.forward;
        }

        private Vector3 Wander(Vector3 position)
        {
            float angle = decision * .03f + self.Slot;
            return new Vector3(Mathf.Sin(angle), 0, Mathf.Cos(angle)) + HomeDirection(position) * .5f;
        }

        private static Vector3[] MakeDirections(int count)
        {
            var result = new Vector3[count];
            for (int i = 0; i < count; i++)
            {
                float angle = i * Mathf.PI * 2 / count;
                result[i] = new Vector3(Mathf.Sin(angle), 0, Mathf.Cos(angle));
            }
            return result;
        }
    }
}
