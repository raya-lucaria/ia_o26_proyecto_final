using System;
using System.Collections.Generic;
using UnityEngine;
using UnityEngine.SceneManagement;

namespace GangFight
{
    public sealed class Fighter
    {
        private const float InitialKoDuration = 2;
        internal const float KnockoutThreshold = 2.25f;
        internal const int BodyCount = 6;
        internal const int AttackCount = 4;

        internal enum AttackPhase { Idle, Windup, Active, Recovery }

        internal readonly struct BodyState
        {
            internal readonly Vector3 Position, Velocity, AngularVelocity;
            internal readonly Quaternion Rotation;

            internal BodyState(Rigidbody body)
            {
                Position = body.position;
                Rotation = body.rotation;
                Velocity = body.linearVelocity;
                AngularVelocity = body.angularVelocity;
            }
        }

        internal readonly struct AttackState
        {
            internal readonly AttackPhase Phase;
            internal readonly float Progress;

            internal AttackState(AttackPhase phase, float progress)
            {
                Phase = phase;
                Progress = progress;
            }
        }
        private const float RecoveryDuration = .44f;
        private const float WalkSpeed = 5.2f;
        private const float CarrySpeed = 3.4f;
        private const float BodyMassScale = .4f;
        private const float LegLengthScale = .70f;
        private const float OriginalHipHeight = .97f;
        private const float UpperBodyDrop = OriginalHipHeight * (1 - LegLengthScale);
        private const float StanceHeight = 1.04f - UpperBodyDrop;
        private const float TurnSpeed = 1850f;
        private const float ThrowTurnThreshold = 3f;
        private const float JumpSpeed = 5.65f;
        private const float GripReach = .29f;
        private const float HoistForcePerHand = 90f;
        private const float AirBoost = 2.5f;
        private const float AirSpeedLimit = 6.4f;
        private const float AirKickImpactMultiplier = 1.4f;
        private const float HeadbuttLungeSpeed = 5.2f;
        private const float WorldGripBreakForce = 1700f;
        private const float BrawlImpactCap = 1.45f;
        // Catching a ledge is a little more forgiving than grabbing a body.
        private const float SceneryReach = .29f;
        private const float VaultSpeed = 5.6f;
        private const float TossForward = 7f, TossUp = 3.6f;
        private const float CarryTurnRate = 8.2f;

        private sealed class Limb
        {
            public Rigidbody Body;
            public ConfigurableJoint Joint;
            public Vector3 Rest;
            public Collider Contact;
            public float RaisePitch;
        }

        private sealed class Grip
        {
            public bool Broken;
            public ConfigurableJoint Joint;
            public Rigidbody Body;
            public Fighter Rival;
            // Anchored to the scenery: a static collider or a moving platform.
            public bool World;
            // The scenery collider held; a grip on one that gets switched off (slack ring ropes) lets go.
            public Collider Surface;
            // Brawl body grabs pull the hand on with a capped spring until this tick, then lock (-1: locked).
            public int SettleUntil = -1;
        }

        // A body grab pulls the hand onto the body with less force than breaks the joint, and locks once it
        // arrives. Snapping across the reach in one step broke the joint at once and the hand re-grabbed every tick.
        private static readonly JointDrive GripPull = new() { positionSpring = 4000, positionDamper = 120, maximumForce = 380 };
        private const int GripSettleTicks = 12;
        private const float GripLockDistance = .03f;

        private sealed class Strike
        {
            public readonly string Name;
            private readonly int windup, active, duration;
            public readonly float ImpactScale;
            public readonly HashSet<Fighter> Contacts = new();
            public Collider Surface;
            public Vector3 Direction;
            public bool Airborne;
            private int? start;

            public Strike(string name, int windup, int active, int duration, float impactScale)
            {
                Name = name;
                this.windup = windup;
                this.active = active;
                this.duration = duration;
                ImpactScale = impactScale;
            }

            public bool Running(int tick) => start.HasValue && tick - start.Value < duration;
            public bool WindingUp(int tick) => start.HasValue && tick - start.Value < windup;
            public bool Active(int tick) => start.HasValue && tick - start.Value >= windup &&
                tick - start.Value < windup + active;

            public AttackState ReadState(int tick)
            {
                if (!start.HasValue || tick < start.Value || tick - start.Value >= duration)
                    return new AttackState(AttackPhase.Idle, 0);
                int elapsed = tick - start.Value;
                AttackPhase phase = elapsed < windup ? AttackPhase.Windup
                    : elapsed < windup + active ? AttackPhase.Active : AttackPhase.Recovery;
                return new AttackState(phase, (float)elapsed / duration);
            }

            public void Start(int tick, Collider surface, Vector3 direction, bool airborne)
            {
                start = tick;
                Surface = surface;
                Direction = direction;
                Airborne = airborne;
                Contacts.Clear();
            }

            public void Clear()
            {
                start = null;
                Surface = null;
                Direction = default;
                Airborne = false;
                Contacts.Clear();
            }
        }

        private readonly Limb core, head;
        private readonly Limb[] arms = new Limb[2], legs = new Limb[2];
        private readonly List<Limb> limbs = new(6);
        private readonly List<Collider> colliders = new(11);
        private readonly Grip[] grips = { new(), new() };
        private readonly HandGesture[] hands = new HandGesture[2];
        private readonly Strike[] punches = { new("punch_left", 2, 7, 13, .95f), new("punch_right", 2, 7, 13, .95f) };
        private readonly Strike headbutt = new("headbutt", 4, 9, 24, 1.15f);
        private readonly Strike kick = new("kick", 5, 7, 22, 1.05f);
        private readonly Strike[] strikes;
        private readonly FighterInput input = new();
        private readonly Collider[] nearby = new Collider[48];
        private readonly int[] touchTicks = new int[4];
        private readonly int[] grabBlockedUntil = new int[4];
        private readonly Arena arena;
        private FighterCommand command;
        private FighterButtons pending;
        private float gait, jumpTimer, stagger, recovery, yaw;
        private int kickSide, knockoutsThisRound;
        private bool airBoostSpent;
        private bool wasGrounded, climbing;
        private float fallSpeed, ledgeTop, climbTime, mantleTime;
        private Vector3 mantleDirection;
        private int sceneryGripAfter, hangHand;
        // Ticks spent nearly still in the air: free flight never stays under 1.2 m/s this long, being stuck does.
        private int airStill;
        private const int StuckAirTicks = 15;
        // Whether the last scenery grab has a walkable top at about hand height, and the walls vaulted off without
        // one: those cannot be caught again until the feet touch the ground.
        private bool ledgeFound;
        private readonly Collider[] vaultedFrom = new Collider[2];
        // The first hand off a lifted body ends the lift; the other hand's release still tosses it for a moment.
        private int tossUntil = -1;
        private Fighter tossRival;
        private Rigidbody tossBody;
        private const int TossWindowTicks = 6;
        // A carrier turning with a lifted body leans far over against the swing. Letting go snaps it upright about its center
        // of mass, which drives the planted boots into the floor, and the floor bounced it into a hop, often a stumble.
        // Until this tick a grounded carrier rises no faster than StandUpSpeed (brawl only).
        private int standUpUntil = -1;
        private const int StandUpTicks = 30;
        private const float StandUpSpeed = .9f;
        // Brawl feel: an arm doing nothing hangs loose and swings with the body like a pendulum, the head bobs, the walk
        // waddles side to side, and a long fall throws the arms up. Training keeps its stiffer limbs.
        // Looser than this (damper 4.5 or less) and a carrier that lets go mid-turn rocks over: the 72-run brawlsmoke sweep
        // failed half its runs.
        private const float LooseArmSpring = 45, LooseArmDamper = 6, LooseArmSwing = .9f, LooseArmReach = 55;
        private const float LooseHeadSpring = 40, LooseHeadDamper = 2.5f;
        private const float WaddleTorque = 6, FlailFallSpeed = 7;

        public GameObject Root { get; }
        public int Slot { get; }
        public bool Eliminated { get; private set; }
        public float KoTime { get; private set; }
        // Brawls keep knocked-out fighters down longer so they can be carried off; training keeps 2 s.
        private float KoBase => arena.Brawl ? 3 : InitialKoDuration;
        internal float KoFraction => KoTime / (KoBase + Mathf.Max(0, knockoutsThisRound - 1));
        public bool Grounded { get; private set; }
        public bool CanJump => Grounded && Ready && jumpTimer <= 0;
        public bool CanKick => Ready && !kick.Running(arena.Tick);
        public bool CanHeadbutt => Ready && !headbutt.Running(arena.Tick);
        internal bool HoldsRival(int slot) =>
            (grips[0].Joint && grips[0].Rival != null && grips[0].Rival.Slot == slot) ||
            (grips[1].Joint && grips[1].Rival != null && grips[1].Rival.Slot == slot);
        public bool LeftGrip => mirror != null ? mirror.Value.LeftGrip : (bool)grips[0].Joint;
        public bool RightGrip => mirror != null ? mirror.Value.RightGrip : (bool)grips[1].Joint;
        public bool Lifting { get; private set; }
        public bool ArmsRaised => Ready && command.Has(FighterButtons.RaiseArms);
        public bool AirBoostAvailable => Ready && !airBoostSpent;
        public float Stagger => Mathf.Clamp01(stagger / KnockoutThreshold);
        public string LatestHit { get; private set; }
        public float HitFlashTime { get; private set; }
        public FighterButtons PreviousButtons => input.Previous;
        public Vector3 Position => core.Body.position;
        public Vector3 Velocity => core.Body.linearVelocity;
        // Velocity of the floor under the fighter (boats, the turning temple disk); zero on still ground.
        internal Vector3 FloorVelocity { get; private set; }
        public Vector3 Facing => Quaternion.Euler(0, yaw, 0) * Vector3.forward;
        public float Upright => Vector3.Dot(core.Body.rotation * Vector3.up, Vector3.up);
        private bool Ready => !Eliminated && KoTime <= 0 && recovery <= 0;
        internal Arena Arena => arena;
        internal Rigidbody BodyAt(int index) => limbs[index].Body;
        internal bool Gripping => LeftGrip || RightGrip;
        // Holding on to the scenery without standing on anything.
        public bool Hanging => mirror != null ? mirror.Value.Hanging :
            arena.Brawl && !Grounded && KoTime <= 0 && (Anchored(grips[0]) || Anchored(grips[1]));
        internal bool Attacking
        {
            get
            {
                if (mirror != null)
                    return mirror.Value.Attacking;
                foreach (Strike strike in strikes)
                    if (strike.Running(arena.Tick))
                        return true;
                return false;
            }
        }
        internal bool Reaching(int side) => mirror != null ? side == 0 ? mirror.Value.ReachLeft : mirror.Value.ReachRight : hands[side].Reaching;
        // Throwing a punch with that hand (only known where the physics runs).
        internal bool Punching(int side) => mirror == null && punches[side].Running(arena.Tick);

        // Network play: on the joining computer this fighter only shows what the host simulated. Its physics
        // never run there, so the state that the visuals and the interface read comes from the host.
        private NetFighter? mirror;

        internal void Mirror(NetFighter state)
        {
            mirror = state;
            if (state.Eliminated != Eliminated)
            {
                Eliminated = state.Eliminated;
                Root.SetActive(!state.Eliminated);
            }
            KoTime = state.KoTime;
            HitFlashTime = state.HitFlash;
            Grounded = state.Grounded;
            Lifting = state.Lifting;
            stagger = state.Stagger * KnockoutThreshold;
            core.Body.linearVelocity = state.Velocity;
        }

        // Leg and boot shapes, so elastic stage ropes can let legs pass instead of snagging them.
        internal IEnumerable<Collider> LegColliders
        {
            get
            {
                foreach (Limb leg in legs)
                    foreach (Collider shape in leg.Body.GetComponentsInChildren<Collider>())
                        yield return shape;
            }
        }
        internal bool HoldsScenery(int side) => Anchored(grips[side]);
        internal bool GripsRival(int side) => grips[side].Joint && grips[side].Rival != null;
        internal Collider HeldSurface(int side) => grips[side].Joint && grips[side].World ? grips[side].Surface : null;
        internal string GripName(int side)
        {
            Grip grip = grips[side];
            if (!grip.Joint)
                return "-";
            if (grip.Rival != null)
                return $"rival{grip.Rival.Slot}";
            return grip.World ? (grip.Body ? "plataforma:" + grip.Body.name : "escenario") : grip.Body ? grip.Body.name : "?";
        }

        private static bool Anchored(Grip grip) => grip.Joint && grip.World;

        public Fighter(Arena arena, int slot)
        {
            this.arena = arena;
            Slot = slot;
            Root = new GameObject($"Luchador {slot + 1}");
            Root.transform.SetParent(arena.Root.transform, false);
            strikes = new[] { punches[0], punches[1], headbutt, kick };
            core = MakeLimb("Tronco", TrunkRest, 5.2f + 3.2f);
            MakeShape(core, "Pelvis", PrimitiveType.Capsule, core.Rest, new(.50f, .82f, .44f));
            MakeShape(core, "Torso", PrimitiveType.Capsule, UpperBodyPoint(0, 1.40f, 0), new(.70f, .96f, .49f));

            head = MakeLimb("Casco", HeadRest, 1.5f, UpperBodyPoint(0, 1.62f, .015f),
                -76, 75);
            head.Contact = MakeShape(head, "Casco", PrimitiveType.Sphere, head.Rest, new(.53f, .52f, .52f));

            for (int side = 0; side < 2; side++)
            {
                float sign = side == 0 ? -1 : 1;
                Vector3 shoulder = ArmShoulder(sign);
                Vector3 fist = ArmFist(sign);
                Limb arm = arms[side] = MakeLimb($"Brazo {side}", ArmRest(sign),
                    1f + .8f + .55f, shoulder, -65, 178);
                MakeShape(arm, "Brazo", PrimitiveType.Capsule, arm.Rest, new(.24f, arena.Brawl ? .87f : .59f, .24f));
                arm.Contact = MakeShape(arm, "Puño", PrimitiveType.Sphere, fist, new(.25f, .25f, .25f));

                Limb leg = legs[side] = MakeLimb($"Pierna {side}", LegRest(sign),
                    1.5f + 1.1f + .85f, HipPoint(sign), -98, 63);
                MakeShape(leg, "Pierna", PrimitiveType.Capsule, leg.Rest, LegPoint(.25f, .78f, .25f));
                leg.Contact = MakeShape(leg, "Bota", PrimitiveType.Cube, BootPoint(sign),
                    LegPoint(.27f, BootHeight, .38f));
            }
            IgnoreSelfCollisions();
        }

        internal Vector3 ArmShoulder(float sign) => ShoulderPoint(sign, arena.Brawl);
        internal Vector3 ArmFist(float sign) => FistPoint(sign, arena.Brawl);

        // Where each body rests and where its joints are, in the standing fighter's space (soles near y = 0); the visible
        // figure is built on the same points (see DoughFigure.Rig).
        internal static Vector3 TrunkRest => UpperBodyPoint(0, 1.04f, 0);
        internal static Vector3 HeadRest => UpperBodyPoint(0, 1.84f, .01f);
        internal static Vector3 ArmRest(float sign) => UpperBodyPoint(sign * .413f, 1.22f, .025f);
        internal static Vector3 LegRest(float sign) => LegPoint(sign * .188f, .55f, -.01f);
        internal static Vector3 ShoulderPoint(float sign, bool brawl) => UpperBodyPoint(sign * .374f, brawl ? 1.70f : 1.56f, .02f);
        internal static Vector3 FistPoint(float sign, bool brawl) => UpperBodyPoint(sign * .428f, brawl ? .79f : .94f, .05f);
        internal static Vector3 HipPoint(float sign) => LegPoint(sign * .185f, OriginalHipHeight, 0);
        internal static Vector3 BootPoint(float sign) => LegPoint(sign * .191f, .155f, .066f);
        private const float BootHeight = .23f;
        internal const float BootHalfHeight = BootHeight * LegLengthScale * .5f;

        internal static Vector3 UpperBodyPoint(float x, float y, float z) => new(x, y - UpperBodyDrop, z);
        internal static Vector3 LegPoint(float x, float y, float z) => new(x, y * LegLengthScale, z);

        private Limb MakeLimb(string name, Vector3 rest, float mass, Vector3? pivot = null,
            float lowPitch = 0, float highPitch = 0)
        {
            var part = new GameObject(name);
            part.transform.SetParent(Root.transform, false);
            part.transform.localPosition = rest;
            var body = part.AddComponent<Rigidbody>();
            body.mass = mass * BodyMassScale;
            body.linearDamping = .25f;
            body.angularDamping = 1.5f;
            body.maxAngularVelocity = 24;
            body.solverIterations = 14;
            body.solverVelocityIterations = 5;
            body.collisionDetectionMode = CollisionDetectionMode.ContinuousSpeculative;
            part.AddComponent<FighterContact>().Owner = this;
            var limb = new Limb { Body = body, Rest = rest };
            limbs.Add(limb);

            if (!pivot.HasValue)
                return limb;

            var joint = part.AddComponent<ConfigurableJoint>();
            joint.connectedBody = core.Body;
            joint.autoConfigureConnectedAnchor = false;
            joint.anchor = pivot.Value - rest;
            joint.connectedAnchor = pivot.Value - core.Rest;
            joint.xMotion = joint.yMotion = joint.zMotion = ConfigurableJointMotion.Locked;
            joint.angularXMotion = joint.angularYMotion = joint.angularZMotion = ConfigurableJointMotion.Limited;
            joint.lowAngularXLimit = new SoftJointLimit { limit = lowPitch };
            joint.highAngularXLimit = new SoftJointLimit { limit = highPitch };
            joint.angularYLimit = new SoftJointLimit { limit = 35 };
            joint.angularZLimit = new SoftJointLimit { limit = 40 };
            joint.rotationDriveMode = RotationDriveMode.Slerp;
            joint.projectionMode = JointProjectionMode.PositionAndRotation;
            joint.projectionDistance = .12f;
            joint.projectionAngle = 28;
            limb.Joint = joint;
            return limb;
        }

        // Physical shapes only; FighterLook builds the visible body.
        private Collider MakeShape(Limb limb, string name, PrimitiveType shape, Vector3 rest, Vector3 size)
        {
            var part = new GameObject(name);
            part.transform.SetParent(limb.Body.transform, false);
            part.transform.localPosition = rest - limb.Rest;

            Collider collider;
            if (shape == PrimitiveType.Cube)
            {
                var box = part.AddComponent<BoxCollider>();
                box.size = size;
                collider = box;
            }
            else if (shape == PrimitiveType.Sphere)
            {
                var sphere = part.AddComponent<SphereCollider>();
                sphere.radius = size.x * .5f;
                collider = sphere;
            }
            else
            {
                var capsule = part.AddComponent<CapsuleCollider>();
                capsule.radius = Mathf.Min(size.x, size.z) * .5f;
                capsule.height = size.y;
                collider = capsule;
            }
            colliders.Add(collider);
            return collider;
        }

        internal void PrepareForRoundReset()
        {
            ResetCombat();
            Root.SetActive(false);
        }

        public void Reset(Vector3 position, Vector3 facing)
        {
            if (Root.activeSelf)
                PrepareForRoundReset();
            Eliminated = false;
            KoTime = HitFlashTime = 0;
            knockoutsThisRound = 0;
            LatestHit = null;
            Grounded = false;
            input.Reset();
            gait = jumpTimer = stagger = recovery = 0;
            Array.Fill(touchTicks, int.MinValue);
            Array.Clear(grabBlockedUntil, 0, grabBlockedUntil.Length);
            kickSide = 0;
            sceneryGripAfter = airStill = 0;
            ledgeFound = false;
            vaultedFrom[0] = vaultedFrom[1] = null;
            airBoostSpent = false;
            wasGrounded = climbing = false;
            fallSpeed = climbTime = mantleTime = 0;
            yaw = Mathf.Atan2(facing.x, facing.z) * Mathf.Rad2Deg;
            Quaternion rotation = Quaternion.Euler(0, yaw, 0);
            foreach (Limb limb in limbs)
            {
                limb.Body.transform.SetPositionAndRotation(position + rotation * limb.Rest, rotation);
                Pose(limb, Vector3.zero, 90);
            }
            Root.SetActive(true);
            IgnoreSelfCollisions();
            foreach (Limb limb in limbs)
            {
                limb.Body.position = position + rotation * limb.Rest;
                limb.Body.rotation = rotation;
                limb.Body.linearVelocity = Vector3.zero;
                limb.Body.angularVelocity = Vector3.zero;
                limb.Body.WakeUp();
                if (Visuals.Enabled)
                    Smoothing.Snap(limb.Body);
            }
        }

        private void ResetCombat()
        {
            Release(0);
            Release(1);
            Lifting = false;
            tossUntil = -1;
            tossRival = null;
            tossBody = null;
            standUpUntil = -1;
            command = default;
            pending = 0;
            Array.Clear(hands, 0, hands.Length);
            foreach (Strike strike in strikes)
                strike.Clear();
            foreach (Limb arm in arms)
                arm.RaisePitch = 0;
        }

        private void IgnoreSelfCollisions()
        {
            for (int i = 0; i < colliders.Count; i++)
                for (int j = i + 1; j < colliders.Count; j++)
                    Physics.IgnoreCollision(colliders[i], colliders[j]);
        }

        public float HandProgress(int side) => hands[side].Progress(arena.Tick);
        public bool CanPunch(int side) => Ready && !punches[side].Running(arena.Tick) && !grips[side].Joint;

        // Stable observation order: trunk, head, left arm, left leg, right arm, right leg.
        internal BodyState ReadBody(int index) => new(limbs[index].Body);

        // Stable observation order: left punch, right punch, headbutt, kick.
        internal AttackState ReadAttack(int index) => strikes[index].ReadState(arena.Tick);

        public void SetCommand(FighterCommand next)
        {
            if (Eliminated)
                return;
            FighterButtons pressed = input.Sample(next);
            if (KoTime > 0)
                return;
            command = next;
            if (Ready)
                pending |= pressed;
        }

        public void Step(float dt)
        {
            if (Eliminated)
                return;

            jumpTimer = Mathf.Max(0, jumpTimer - dt);
            HitFlashTime = Mathf.Max(0, HitFlashTime - dt);
            stagger = Mathf.Max(0, stagger - dt * 1.05f);
            if (KoTime > 0)
            {
                KoTime = Mathf.Max(0, KoTime - dt);
                if (KoTime == 0)
                {
                    recovery = RecoveryDuration;
                    arena.Record("recovered", Slot);
                }
                foreach (Limb limb in limbs)
                    Pose(limb, Vector3.zero, 0);
                return;
            }

            recovery = Mathf.Max(0, recovery - dt);
            float motor = Mathf.Lerp(1, .15f, recovery / RecoveryDuration);
            bool support = arena.Root.scene.GetPhysicsScene().Raycast(Position + Vector3.up * .24f, Vector3.down,
                out RaycastHit hit, 1.52f, 1 << Arena.FloorLayer, QueryTriggerInteraction.Ignore);
            // Moving floors (boats, lifts) are the reference frame for walking and standing.
            Vector3 floorVelocity = Vector3.zero;
            if (support && hit.rigidbody && hit.rigidbody.TryGetComponent(out MovingPlatform platform))
                floorVelocity = platform.PointVelocity(hit.point);
            Vector3 relative = Velocity - floorVelocity;
            FloorVelocity = floorVelocity;
            float clearance = support ? hit.distance - .24f : 0;
            Grounded = support && clearance <= StanceHeight + .07f && relative.y < 2.1f && jumpTimer < .13f;
            if (Grounded)
                airBoostSpent = false;
            if (Grounded && !wasGrounded && fallSpeed > 3.2f)
                arena.Notify("land", Slot, -1, Position);
            fallSpeed = Grounded ? 0 : Mathf.Max(fallSpeed, -relative.y);
            wasGrounded = Grounded;
            if (CanJump && (pending & FighterButtons.Jump) != 0)
            {
                jumpTimer = .34f;
                Grounded = false;
                ChangeVelocity(Vector3.up * JumpSpeed);
                arena.Record("jump", Slot);
            }

            Vector3 move = Vector3.ClampMagnitude(new(command.X, 0, command.Z), 1);
            bool attackLocksHeading = headbutt.WindingUp(arena.Tick) || headbutt.Active(arena.Tick) ||
                kick.Airborne && (kick.WindingUp(arena.Tick) || kick.Active(arena.Tick));
            if (move.sqrMagnitude > 0 && (!attackLocksHeading || arena.Brawl && HoldingLoad))
            {
                float target = Mathf.Atan2(move.x, move.z) * Mathf.Rad2Deg;
                yaw = Mathf.MoveTowardsAngle(yaw, target, TurnSpeed * dt);
            }

            for (int side = 0; side < 2; side++)
            {
                FighterButtons button = side == 0 ? FighterButtons.LeftGrip : FighterButtons.RightGrip;
                bool reached = hands[side].Reaching;
                if (hands[side].Sample((pending & button) != 0, command.Has(button), arena.Tick) && CanPunch(side))
                    StartStrike(punches[side], arms[side].Contact, move);
                if (hands[side].Reaching && !reached && !Grounded)
                    AimAirAction(move);
                if (!hands[side].Reaching)
                    Release(side, deliberate: true);
            }
            if (CanHeadbutt && (pending & FighterButtons.Headbutt) != 0)
                StartStrike(headbutt, head.Contact, move);
            if (CanKick && (pending & FighterButtons.Kick) != 0)
            {
                kickSide = 1 - kickSide;
                StartStrike(kick, legs[kickSide].Contact, move);
            }
            if (arena.Brawl)
            {
                Hang(pending, relative);
                if (mantleTime > 0)
                {
                    mantleTime -= Time.fixedDeltaTime;
                    if (Position.y > ledgeTop + StanceHeight * .55f)
                    {
                        float forward = Vector3.Dot(Vector3.ProjectOnPlane(relative, Vector3.up), mantleDirection);
                        core.Body.AddForce(mantleDirection * Mathf.Clamp((3.2f - forward) * 14, 0, 40), ForceMode.Acceleration);
                    }
                    if (Grounded && Position.y > ledgeTop + .3f)
                        mantleTime = 0;
                }
            }
            pending = 0;

            Vector3 planarVelocity = Vector3.ProjectOnPlane(relative, Vector3.up);
            bool lunging = Grounded && !headbutt.Airborne && headbutt.Active(arena.Tick);
            Vector3 wanted = lunging ? headbutt.Direction * HeadbuttLungeSpeed
                : move * ((LeftGrip || RightGrip) ? CarrySpeed : WalkSpeed);
            if (headbutt.Active(arena.Tick) && !headbutt.Active(arena.Tick - 1))
            {
                if (lunging)
                {
                    float forwardSpeed = Vector3.Dot(planarVelocity, headbutt.Direction);
                    ChangeVelocity(headbutt.Direction * Mathf.Max(0, HeadbuttLungeSpeed - forwardSpeed));
                }
                core.Body.AddTorque(Vector3.Cross(Vector3.up, headbutt.Direction) * 5f, ForceMode.VelocityChange);
            }
            bool redirecting = !lunging && move.sqrMagnitude > 0 && planarVelocity.sqrMagnitude > .16f &&
                Vector3.Dot(move, planarVelocity.normalized) < .88f;
            Vector3 drive = Vector3.ClampMagnitude((wanted - planarVelocity) * (redirecting ? 28 : 11),
                redirecting ? 60 : 20);
            if (Grounded || move.sqrMagnitude > 0)
                core.Body.AddForce(drive * (Grounded ? 1 : .18f) * motor, ForceMode.Acceleration);
            // Standing back up after a lift (see standUpUntil). Jumps and vaults clear Grounded, so they keep their speed.
            if (arena.Tick < standUpUntil && Grounded && relative.y > StandUpSpeed)
                ChangeVelocity(Vector3.down * (relative.y - StandUpSpeed));
            if (support && jumpTimer <= .10f)
            {
                float spring = Mathf.Clamp(105 * (StanceHeight - clearance) - 16 * relative.y + 15, 0, 95);
                core.Body.AddForce(Vector3.up * spring * motor, ForceMode.Acceleration);
            }
            if (support && clearance < StanceHeight - .14f && recovery > 0)
                core.Body.AddForce(Vector3.up * 24f, ForceMode.Acceleration);

            PoseAttacks(move, motor, dt);
        }

        // Ledge play: hold I to pull up onto what you grip, or press Space to vault over it.
        private void Hang(FighterButtons pressed, Vector3 relative)
        {
            airStill = !Grounded && relative.magnitude < 1.2f ? airStill + 1 : 0;
            if (Grounded)
                vaultedFrom[0] = vaultedFrom[1] = null;
            bool anchored = Anchored(grips[0]) || Anchored(grips[1]);
            if (climbing && (Grounded || !anchored))
            {
                if (Grounded)
                    for (int side = 0; side < 2; side++)
                        if (Anchored(grips[side]))
                            Release(side);
                climbing = false;
            }
            if (!Hanging)
            {
                climbTime = 0;
                // Stuck against an edge without gripping the scenery (perched on the arms, tangled with a
                // rival): Space scrambles up onto the nearest ledge. The top of an ordinary jump is slow for a
                // moment too, so it must last longer than that or every jump became a double jump.
                if ((pressed & FighterButtons.Jump) != 0 && !Grounded && jumpTimer <= 0 && airStill >= StuckAirTicks)
                {
                    Release(0);
                    Release(1);
                    if (FindLedge(out float perchTop, out Vector3 perchDirection))
                        Mantle(perchTop, perchDirection, relative, .95f);
                    else
                    {
                        // Wedged with nothing above (leaning on ropes, tangled limbs): hop free.
                        ChangeVelocity(Vector3.up * 3.2f - Facing * 1.2f);
                        jumpTimer = .34f;
                        sceneryGripAfter = arena.Tick + 20;
                        arena.Record("jump", Slot);
                    }
                }
                return;
            }

            Vector3 hold = AnchorPoint();
            Vector3 toward = Vector3.ProjectOnPlane(hold - Position, Vector3.up);
            toward = toward.sqrMagnitude > .0025f ? toward.normalized : Facing;
            float top = Mathf.Max(ledgeTop, hold.y);
            if ((pressed & FighterButtons.Jump) != 0 && jumpTimer <= 0)
            {
                Mantle(top, toward, relative, 1.15f);
                return;
            }
            if (!command.Has(FighterButtons.RaiseArms))
            {
                climbTime = 0;
                return;
            }
            climbing = true;
            climbTime += Time.fixedDeltaTime;
            // Pull the trunk up to the hands, then heave over the edge.
            float up = Mathf.Clamp((hold.y + .1f - Position.y) * 40 - relative.y * 6, 0, 38);
            core.Body.AddForce(Vector3.up * up + toward * 6, ForceMode.Acceleration);
            if (Position.y > hold.y - .12f || climbTime > 1.1f)
                Mantle(top, toward, relative, .95f);
        }

        private bool FindLedge(out float top, out Vector3 direction)
        {
            top = float.NegativeInfinity;
            direction = Facing;
            float best = float.PositiveInfinity;
            for (int i = 0; i < 8; i++)
            {
                float angle = i * Mathf.PI / 4;
                var around = new Vector3(Mathf.Sin(angle), 0, Mathf.Cos(angle));
                for (float reach = .45f; reach <= 1.05f; reach += .3f)
                {
                    if (!arena.Root.scene.GetPhysicsScene().Raycast(Position + Vector3.up * 1.8f + around * reach, Vector3.down, out RaycastHit hit, 2.6f,
                        1 << Arena.FloorLayer, QueryTriggerInteraction.Ignore))
                        continue;
                    float rise = hit.point.y - Position.y;
                    // A walkable surface between knee and head height is a ledge to scramble onto.
                    if (rise < -.45f || rise > 1.3f || reach >= best)
                        continue;
                    best = reach;
                    top = hit.point.y;
                    direction = around;
                    break;
                }
            }
            return best < float.PositiveInfinity;
        }

        // Let go of the scenery with just enough speed to land on top of the ledge.
        private void Mantle(float top, Vector3 toward, Vector3 relative, float clearance)
        {
            for (int side = 0; side < 2; side++)
                if (Anchored(grips[side]))
                {
                    // Off a wall with no walkable top (a tower, a sign) the vault must not end in catching that wall
                    // again higher up: hand over hand, fighters climbed out of reach and the round could not end.
                    vaultedFrom[side] = ledgeFound ? null : grips[side].Surface;
                    Release(side);
                }
            float rise = Mathf.Max(.3f, top + StanceHeight + clearance - Position.y);
            float speed = Mathf.Clamp(Mathf.Sqrt(2 * 9.81f * rise), 2.5f, 8.5f);
            ChangeVelocity(Vector3.up * (speed - relative.y) + toward * .6f);
            // The rest of the push over the edge comes once the body clears it (see Step).
            mantleTime = .9f;
            mantleDirection = toward;
            // Hands still held down must not catch the same wall on the way up.
            sceneryGripAfter = arena.Tick + 28;
            ledgeTop = top;
            jumpTimer = .34f;
            climbing = false;
            climbTime = 0;
            arena.Record("jump", Slot);
        }

        private Vector3 AnchorPoint()
        {
            Vector3 sum = Vector3.zero;
            int count = 0;
            for (int side = 0; side < 2; side++)
                if (Anchored(grips[side]))
                {
                    sum += arms[side].Contact.bounds.center;
                    count++;
                }
            return count > 0 ? sum / count : Position;
        }

        private void StartStrike(Strike strike, Collider surface, Vector3 move)
        {
            Vector3 direction = Grounded ? Facing : AimAirAction(move);
            strike.Start(arena.Tick, surface, direction, !Grounded);
            arena.Record(strike.Name, Slot);
        }

        private Vector3 AimAirAction(Vector3 move)
        {
            Vector3 direction = move.sqrMagnitude > 0 ? move.normalized : Facing;
            yaw = Mathf.Atan2(direction.x, direction.z) * Mathf.Rad2Deg;
            if (!airBoostSpent)
            {
                Vector3 planar = Vector3.ProjectOnPlane(Velocity, Vector3.up);
                Vector3 boosted = Vector3.ClampMagnitude(planar + direction * AirBoost,
                    Mathf.Max(AirSpeedLimit, planar.magnitude));
                ChangeVelocity(boosted - planar);
                airBoostSpent = true;
                arena.Record("air_boost", Slot);
            }
            return direction;
        }

        private void ChangeVelocity(Vector3 delta)
        {
            foreach (Limb limb in limbs)
                limb.Body.AddForce(delta, ForceMode.VelocityChange);
        }

        private void TipBackForAirKick()
        {
            Vector3 center = Vector3.zero;
            float mass = 0;
            foreach (Limb limb in limbs)
            {
                center += limb.Body.worldCenterOfMass * limb.Body.mass;
                mass += limb.Body.mass;
            }
            center /= mass;

            // Rotate the whole rig about its center of mass without adding another air boost.
            Vector3 rotation = Vector3.Cross(kick.Direction, Vector3.up) * 4.8f;
            RotateAround(center, rotation);
        }

        private void RotateAround(Vector3 center, Vector3 rotation)
        {
            foreach (Limb limb in limbs)
                RotateBodyAround(limb.Body, center, rotation);
        }

        private static void RotateBodyAround(Rigidbody body, Vector3 center, Vector3 rotation)
        {
            body.AddTorque(rotation, ForceMode.VelocityChange);
            body.AddForce(Vector3.Cross(rotation, body.worldCenterOfMass - center), ForceMode.VelocityChange);
        }

        private void PoseAttacks(Vector3 move, float motor, float dt)
        {
            int tick = arena.Tick;
            bool headWindup = headbutt.WindingUp(tick);
            bool headActive = headbutt.Active(tick);
            bool airKickWindup = kick.Airborne && kick.WindingUp(tick);
            bool airKick = kick.Airborne && kick.Active(tick);
            if (airKickWindup || airKick)
            {
                if (!arena.Brawl || !HoldingLoad)
                    yaw = Mathf.Atan2(kick.Direction.x, kick.Direction.z) * Mathf.Rad2Deg;
                if (airKick && !kick.Active(tick - 1))
                    TipBackForAirKick();
            }
            float torsoPitch = airKick ? -42 : airKickWindup ? -26 :
                headActive ? 76 : headWindup ? -18 : headbutt.Running(tick) ? -21 : 0;
            Balance(torsoPitch, motor, dt);
            bool nodding = headActive || headWindup;
            if (arena.Brawl && !nodding)
                Pose(head, Vector3.zero, LooseHeadSpring * motor, LooseHeadDamper);
            else
                Pose(head, new(headActive ? 84 : headWindup ? -37 : 0, 0, 0), (nodding ? 110 : 55) * motor);

            gait += dt * move.magnitude * 11;
            if (arena.Brawl && Grounded && move.sqrMagnitude > .01f)
                core.Body.AddTorque(Facing * (Mathf.Sin(gait) * WaddleTorque * move.magnitude * motor), ForceMode.Acceleration);
            for (int side = 0; side < 2; side++)
            {
                float swing = Mathf.Sin(gait + side * Mathf.PI) * 25 * move.magnitude;
                bool punching = punches[side].Active(tick);
                bool punchWindup = punches[side].WindingUp(tick);
                bool reaching = hands[side].Reaching && !punches[side].Running(tick);
                bool raise = RaisingHand(side, tick);
                Limb arm = arms[side];
                arm.RaisePitch = raise ? Mathf.MoveTowards(arm.RaisePitch, -174, 1100 * dt) : reaching ? -80 : 0;
                float inward = side == 0 ? 1 : -1;
                bool hanging = Anchored(grips[side]) && Hanging;
                bool idle = arena.Brawl && !punching && !punchWindup && !hanging && !raise && !reaching;
                bool flail = idle && !Grounded && fallSpeed > FlailFallSpeed;
                // Loose only while the arm hangs near its side: one still up from a raise or a punch gets the firm spring
                // back down first.
                bool loose = flail || idle &&
                    Vector3.Angle(arm.Body.rotation * Vector3.down, core.Body.rotation * Vector3.down) < LooseArmReach;
                float pitch = punching ? -104 : punchWindup ? 10 : hanging ? (climbing && Position.y > AnchorPoint().y - .1f ? 20 : -168) :
                    raise ? arm.RaisePitch : reaching ? -80 : flail ? -150 : -swing * (idle ? LooseArmSwing : .62f);
                Vector3 angles = new(pitch, punching ? 30 * inward : 0, (raise ? -6 : 9) * inward);
                if (loose)
                    Pose(arm, angles, LooseArmSpring * motor, LooseArmDamper);
                else
                    Pose(arm, angles, (punching ? 175 : hanging ? 130 : raise ? 145 : 80) * motor);
                if (punching)
                    arms[side].Body.AddForceAtPosition(punches[side].Direction * 55,
                        arms[side].Contact.bounds.center, ForceMode.Force);

                bool kicking = side == kickSide && kick.Active(tick);
                bool kickWindup = side == kickSide && kick.WindingUp(tick);
                float leg = kicking ? (airKick ? -46 : -78) : kickWindup ? 26 : swing;
                Pose(legs[side], new(leg, 0, 0), (kicking || kickWindup ? 175 : 104) * motor);
                if (kicking)
                    legs[side].Body.AddForce(kick.Direction * (airKick ? 42 : 15), ForceMode.Acceleration);
                UpdateGrip(side, reaching);
            }

            bool lift = LeftGrip && RightGrip && !grips[0].World && !grips[1].World &&
                (grips[0].Rival != null ? grips[0].Rival == grips[1].Rival : grips[0].Body == grips[1].Body);
            if (lift && !Lifting)
            {
                Fighter rival = grips[0].Rival;
                if (rival != null)
                    foreach (Grip grip in grips)
                    {
                        // The two-handed hold carries the trunk while preserving each contact point.
                        ConfigurableJoint joint = grip.Joint;
                        Vector3 anchor = joint.connectedBody.transform.TransformPoint(joint.connectedAnchor);
                        joint.connectedBody = rival.core.Body;
                        joint.connectedAnchor = joint.connectedBody.transform.InverseTransformPoint(anchor);
                    }
                arena.Record("lift_with_grip", Slot, rival?.Slot ?? -1);
            }
            if (arena.Brawl && Lifting && !lift)
                standUpUntil = arena.Tick + StandUpTicks;
            Lifting = lift;
            for (int side = 0; side < arms.Length; side++)
                if (lift || (grips[side].Joint && !grips[side].World && RaisingHand(side, tick)))
                {
                    Limb arm = arms[side];
                    Vector3 palm = arm.Contact.bounds.center;
                    float shoulderHeight = arm.Body.transform.TransformPoint(arm.Joint.anchor).y;
                    float raiseHeight = arena.Brawl ? .93f : .60f;
                    float heightError = shoulderHeight + (RaisingHand(side, tick) ? raiseHeight : .17f) - palm.y;
                    float power = Mathf.Clamp(heightError * 240 - arm.Body.GetPointVelocity(palm).y * 22,
                        0, HoistForcePerHand);
                    Vector3 force = Vector3.up * power;
                    arm.Body.AddForceAtPosition(force, palm);
                    core.Body.AddForce(-force);
                }
        }

        private bool RaisingHand(int side, int tick) =>
            ArmsRaised && !punches[side].Running(tick) && (!hands[side].Reaching || grips[side].Joint);

        private bool HoldingLoad => DynamicGrip(grips[0]) || DynamicGrip(grips[1]);

        private static bool DynamicGrip(Grip grip) => grip.Joint && !grip.World;

        private void Balance(float pitch, float strength, float dt)
        {
            if (arena.Brawl)
            {
                // Dazed fighters lose part of their balance and sway like they had one too many; everyone
                // keeps a little wobble so bodies never look rigid.
                float daze = Mathf.Max(Stagger, .14f);
                strength *= Mathf.Lerp(1, .4f, daze);
                float t = arena.Tick * .02f + Slot * 1.7f;
                core.Body.AddTorque(new Vector3(Mathf.Sin(t * 2.3f), 0, Mathf.Cos(t * 1.7f)) * (daze * 16f),
                    ForceMode.Acceleration);
            }
            Quaternion target = Quaternion.Euler(pitch, yaw, 0);
            Vector3 error = AngularError(target, core.Body.rotation);
            Vector3 angularVelocity = core.Body.angularVelocity;
            bool canSteer = Grounded || !arena.IsCarried(this);
            bool carrying = Gripping;
            if (canSteer && arena.Brawl && HoldingLoad)
            {
                SteerWithLoad(error, angularVelocity, strength, dt);
                return;
            }
            bool fastGroundTurn = Grounded && pitch == 0 && (Mathf.Abs(error.y) > .14f || Mathf.Abs(angularVelocity.y) > 1.5f);
            if (canSteer && (carrying || fastGroundTurn))
            {
                SteerTurn(error, angularVelocity, dt, strength, carrying);
                return;
            }
            Vector3 tilt = Vector3.ProjectOnPlane(error * 45 - angularVelocity * 8, Vector3.up);
            float turn = canSteer ? Mathf.Clamp(error.y * 212 - angularVelocity.y * 20, -230, 230) : 0;
            core.Body.AddTorque((Vector3.ClampMagnitude(tilt, 55) + Vector3.up * turn) * strength,
                ForceMode.Acceleration);
        }

        private void SteerWithLoad(Vector3 headingError, Vector3 currentRate, float strength, float dt)
        {
            Vector3 forward = core.Body.rotation * Vector3.forward;
            float actualYaw = Mathf.Atan2(forward.x, forward.z) * Mathf.Rad2Deg;
            float error = Mathf.DeltaAngle(actualYaw, yaw) * Mathf.Deg2Rad;
            float wantedRate = Mathf.Clamp(error * 10f, -CarryTurnRate, CarryTurnRate);
            float yawChange = Mathf.Clamp(wantedRate - currentRate.y, -78f * dt, 78f * dt);
            Vector3 pivot = core.Body.worldCenterOfMass;
            // Keep the whole carrier turning about the vertical axis without kicking limbs upward.
            RotateAround(pivot, Vector3.up * (yawChange * strength));
            Vector3 tilt = Vector3.ProjectOnPlane(headingError * 60 - currentRate * 11, Vector3.up);
            core.Body.AddTorque(Vector3.ClampMagnitude(tilt, 75) * strength, ForceMode.Acceleration);
            GuideHeldLoads(pivot, Mathf.Clamp(wantedRate, -6.2f, 6.2f), strength);
        }

        private void SteerTurn(Vector3 headingError, Vector3 currentRate, float dt, float strength, bool carrying)
        {
            float rateLimit = carrying ? 8.8f : 15;
            float yawAcceleration = carrying ? 60 : 128;
            float wantedRate = Mathf.Clamp(headingError.y * (carrying ? 12.5f : 17), -rateLimit, rateLimit);
            float yawChange = Mathf.Clamp(wantedRate - currentRate.y, -yawAcceleration * dt, yawAcceleration * dt);
            Vector3 correction = Vector3.ProjectOnPlane(headingError * (carrying ? 12 : 16) - currentRate, Vector3.up);
            Vector3 tiltChange = Vector3.ClampMagnitude(correction, (carrying ? 70 : 100) * dt) * strength;

            Vector3 pivot = core.Body.worldCenterOfMass;
            RotateAround(pivot, Vector3.up * (yawChange * strength) + tiltChange);
            if (carrying)
                GuideHeldLoads(pivot, Mathf.Clamp(wantedRate, -6.2f, 6.2f), strength);
        }

        private void GuideHeldLoads(Vector3 pivot, float wantedRate, float strength)
        {
            for (int side = 0; side < grips.Length; side++)
            {
                Grip grip = grips[side];
                bool twoHands = SharesTarget(grip, grips[1 - side]);
                if (!DynamicGrip(grip) || (side == 1 && twoHands))
                    continue;
                // Only what you carry alone: two fighters guiding each other, or the same body, pushed it with nothing
                // pushing back and a clinch could shoot the pair off the stage.
                if (arena.Brawl && !SwingsAlone(grip))
                    continue;
                Rigidbody load = grip.Joint.connectedBody;
                if (!load || load.isKinematic)
                    continue;

                // Assist the grip with a limited force based on the load's actual motion.
                Vector3 radius = Vector3.ProjectOnPlane(load.worldCenterOfMass - pivot, Vector3.up);
                Vector3 tangent = Vector3.Cross(Vector3.up, radius.normalized);
                float speed = Vector3.Dot(load.linearVelocity - Velocity, tangent);
                float force = Mathf.Clamp((wantedRate * radius.magnitude - speed) * 85, -145, 145);
                load.AddForce(tangent * (force * strength), ForceMode.Force);
                if (twoHands)
                {
                    float torque = Mathf.Clamp((wantedRate - load.angularVelocity.y) * 7, -26, 26);
                    load.AddTorque(Vector3.up * (torque * strength), ForceMode.Force);
                }
            }
        }

        // A turn swings only what you carry alone. The swing is a push with nothing pushing back, so two fighters
        // swinging each other, or the same body, sped it up every step until a clinch shot off the stage.
        private bool SwingsAlone(Grip grip)
        {
            for (int i = 0; i < arena.Count; i++)
            {
                Fighter other = arena.Get(i);
                if (other == this || other == grip.Rival || other.Eliminated)
                    continue;
                if (grip.Rival != null ? other.HoldsFighter(grip.Rival) : other.HoldsBody(grip.Body))
                    return false;
            }
            // A rival who holds you back and can still turn would swing you in return.
            return grip.Rival == null || !grip.Rival.HoldsFighter(this) || !grip.Rival.CanSteer;
        }

        private bool HoldsFighter(Fighter other) => Holds(other, 0) || Holds(other, 1);

        // Same rule Balance uses: a lifted fighter with no floor under it cannot turn.
        private bool CanSteer => Grounded || !arena.IsCarried(this);

        private static Vector3 AngularError(Quaternion target, Quaternion current)
        {
            Quaternion correction = target * Quaternion.Inverse(current);
            correction.ToAngleAxis(out float angle, out Vector3 axis);
            return axis * (Mathf.DeltaAngle(0, angle) * Mathf.Deg2Rad);
        }

        private static void Pose(Limb limb, Vector3 angles, float spring, float damper = 10)
        {
            if (!limb.Joint)
                return;
            limb.Joint.targetRotation = Quaternion.Inverse(Quaternion.Euler(angles));
            limb.Joint.slerpDrive = new JointDrive
            {
                positionSpring = spring,
                positionDamper = spring > 0 ? damper : 1.4f,
                maximumForce = spring > 0 ? spring * 2.6f : 4
            };
        }

        private void UpdateGrip(int side, bool reaching)
        {
            Grip grip = grips[side];
            if (!grip.Joint && (grip.Body || grip.World))
                Release(side);
            // Scenery that disappears (ring ropes going slack in sudden death) cannot hold anyone up.
            if (grip.Joint && grip.World && (!grip.Surface || !grip.Surface.enabled || !grip.Surface.gameObject.activeInHierarchy))
                Release(side);
            if (!reaching)
                return;
            if (grip.Joint)
            {
                if (grip.SettleUntil >= 0)
                    Settle(grip, arms[side]);
                grip.Rival?.Touch(this);
                return;
            }

            Limb arm = arms[side];
            Vector3 palm = arm.Contact.transform.position;
            float reach = arena.Brawl ? SceneryReach : GripReach;
            int count = arena.Root.scene.GetPhysicsScene().OverlapSphere(palm, reach, nearby,
                Physics.DefaultRaycastLayers, QueryTriggerInteraction.Ignore);
            float distance = reach * reach;
            int targetOrder = int.MaxValue;
            Rigidbody target = null;
            Fighter rival = null;
            Vector3 anchor = default;
            bool world = false;
            Collider surface = null;
            for (int i = 0; i < count; i++)
            {
                Collider candidate = nearby[i];
                Rigidbody body = candidate.attachedRigidbody;
                Fighter owner = body ? OwnerOf(body) : null;
                bool scenery = !body || body.isKinematic && owner == null && !arena.IsProp(body);
                if (scenery && (candidate == vaultedFrom[0] || candidate == vaultedFrom[1]))
                    continue;
                if (scenery)
                {
                    // Static or moving scenery is only grippable with the full brawler physics.
                    if (!arena.Brawl || candidate.isTrigger || colliders.Contains(candidate) || arena.Tick < sceneryGripAfter)
                        continue;
                }
                else if (owner == null ? !arena.IsProp(body) : owner == this || owner.Eliminated || owner.arena != arena ||
                    arena.Tick < grabBlockedUntil[owner.Slot])
                    continue;
                Vector3 point = candidate.ClosestPoint(palm);
                // Bodies win over the scenery behind them and keep the original reach.
                float squared = (point - palm).sqrMagnitude + (scenery ? .004f : 0);
                if (!scenery && squared > GripReach * GripReach)
                    continue;
                int order = GripTargetOrder(owner, body);
                if (squared > distance || (squared == distance && (target || world) && order >= targetOrder))
                    continue;
                target = body;
                targetOrder = order;
                rival = owner;
                anchor = point;
                distance = squared;
                world = scenery;
                surface = candidate;
            }
            if (!target && !world)
                return;

            var joint = arm.Body.gameObject.AddComponent<ConfigurableJoint>();
            joint.connectedBody = target;
            joint.autoConfigureConnectedAnchor = false;
            joint.anchor = arm.Body.transform.InverseTransformPoint(palm);
            // Scenery grips hold the hand where it is: snapping it across the reach would spike the joint.
            if (world)
                anchor = palm;
            joint.connectedAnchor = target ? target.transform.InverseTransformPoint(anchor) : anchor;
            joint.xMotion = joint.yMotion = joint.zMotion = ConfigurableJointMotion.Locked;
            joint.angularXMotion = joint.angularYMotion = joint.angularZMotion = ConfigurableJointMotion.Free;
            joint.breakForce = world ? WorldGripBreakForce : 520;
            joint.breakTorque = world ? WorldGripBreakForce * .6f : 310;
            joint.enableCollision = false;
            if (arena.Brawl && !world)
            {
                joint.xMotion = joint.yMotion = joint.zMotion = ConfigurableJointMotion.Free;
                joint.xDrive = joint.yDrive = joint.zDrive = GripPull;
                grip.SettleUntil = arena.Tick + GripSettleTicks;
            }
            grip.Joint = joint;
            grip.Broken = false;
            grip.Body = target;
            grip.Rival = rival;
            grip.World = world;
            grip.Surface = world ? surface : null;
            if (world)
            {
                // Find the walkable top of what we grabbed, to know how high a climb must go.
                Vector3 inward = Vector3.ProjectOnPlane(anchor - Position, Vector3.up);
                inward = inward.sqrMagnitude > .0025f ? inward.normalized : Facing;
                bool ledge = arena.Root.scene.GetPhysicsScene().Raycast(anchor + Vector3.up * 2.5f + inward * .3f, Vector3.down, out RaycastHit top, 3.2f,
                    1 << Arena.FloorLayer, QueryTriggerInteraction.Ignore);
                ledgeTop = ledge ? top.point.y : anchor.y;
                ledgeFound = ledge;
            }
            if (rival == null && !world)
            {
                arena.CancelPropThrow(target);
                Grip otherHand = grips[1 - side];
                arena.RecordPropGrab(target, Slot, side, otherHand.Joint && otherHand.Body == target);
            }
            rival?.Touch(this);
            arena.Record(side == 0 ? "grab_left" : "grab_right", Slot, rival?.Slot ?? -1);
        }

        // Locks a settling grab where the hand is once it reaches the body (or time runs out), so the switch
        // from the spring to the rigid hold adds no impulse.
        private void Settle(Grip grip, Limb arm)
        {
            ConfigurableJoint joint = grip.Joint;
            Transform held = joint.connectedBody ? joint.connectedBody.transform : null;
            Vector3 hand = arm.Body.transform.TransformPoint(joint.anchor);
            if (held && arena.Tick < grip.SettleUntil &&
                (hand - held.TransformPoint(joint.connectedAnchor)).sqrMagnitude > GripLockDistance * GripLockDistance)
                return;
            if (held)
                joint.connectedAnchor = held.InverseTransformPoint(hand);
            joint.xMotion = joint.yMotion = joint.zMotion = ConfigurableJointMotion.Locked;
            joint.xDrive = joint.yDrive = joint.zDrive = default;
            grip.SettleUntil = -1;
        }

        // Unity instance IDs depend on allocation history. Equal-distance grip targets
        // use semantic fighter/limb order, including in reconstructed physics scenes.
        private static int GripTargetOrder(Fighter owner, Rigidbody body)
        {
            if (owner == null) return int.MaxValue;
            for (int i = 0; i < owner.limbs.Count; i++)
                if (owner.limbs[i].Body == body) return owner.Slot * BodyCount + i;
            throw new InvalidOperationException("Unknown grip target body.");
        }

        private static Fighter OwnerOf(Rigidbody body) =>
            body && body.TryGetComponent(out FighterContact contact) ? contact.Owner : null;

        public bool Holds(Fighter other, int side) => grips[side].Joint && grips[side].Rival == other;

        public void ReleaseFrom(Fighter other)
        {
            for (int side = 0; side < 2; side++)
                if (grips[side].Rival == other)
                    Release(side);
        }

        private void DetachForThrow(Fighter thrower)
        {
            ReleaseFrom(thrower);
            // A held button may still be reaching when the thrower steps first in this physics tick.
            grabBlockedUntil[thrower.Slot] = arena.Tick + 10;
        }

        internal bool HoldsBody(Rigidbody body) =>
            (grips[0].Joint && grips[0].Body == body) || (grips[1].Joint && grips[1].Body == body);

        internal void ReleaseBody(Rigidbody body)
        {
            for (int side = 0; side < 2; side++)
                if (grips[side].Body == body && !grips[side].World)
                    Release(side);
        }

        internal void MarkBrokenGrip(Rigidbody part)
        {
            if (!arena.ImmediateGripCleanup) return;
            for (int side = 0; side < 2; side++)
                if (arms[side].Body == part && (grips[side].Body || grips[side].World))
                { grips[side].Broken = true; arena.Record("grip_joint_broken", Slot, grips[side].Rival?.Slot ?? -1); }
        }
        internal void FlushBrokenGrips()
        {
            for (int side = 0; side < 2; side++)
                if (grips[side].Broken || (!grips[side].Joint && (grips[side].Body || grips[side].World))) Release(side);
        }

        private void Release(int side, bool deliberate = false)
        {
            Grip grip = grips[side];
            if (grip.Joint && grip.Broken)
            {
                if (arena.ImmediateGripCleanup) UnityEngine.Object.DestroyImmediate(grip.Joint);
            }
            else if (grip.Joint)
            {
                // Free the constraint now. Unity destroys the component at the end of the frame, so a settling
                // grab's spring must go too: without a body it would pull the hand toward a point in world space.
                grip.Joint.xMotion = grip.Joint.yMotion = grip.Joint.zMotion = ConfigurableJointMotion.Free;
                grip.Joint.xDrive = grip.Joint.yDrive = grip.Joint.zDrive = default;
                grip.Joint.enableCollision = true;
                grip.Joint.connectedBody = null;
                if (Application.isPlaying && !arena.ImmediateGripCleanup) UnityEngine.Object.Destroy(grip.Joint);
                else UnityEngine.Object.DestroyImmediate(grip.Joint);
                if (deliberate && grip.Body && !grip.World)
                    AddThrowImpulse(grip, grips[1 - side]);
            }
            if (grip.Body || grip.World)
                arena.Record(side == 0 ? "release_left" : "release_right", Slot, grip.Rival?.Slot ?? -1);
            grip.Joint = null; grip.Broken = false;
            grip.Body = null;
            grip.Rival = null;
            grip.World = false;
            grip.Surface = null;
            grip.SettleUntil = -1;
        }

        private void AddThrowImpulse(Grip released, Grip otherHand)
        {
            if (SharesTarget(released, otherHand))
            {
                // People rarely open both hands in the same 40 ms decision. The first hand ends the lift, so remember
                // it: the other hand's release a moment later still tosses what was overhead.
                if (arena.Brawl && Lifting)
                {
                    tossUntil = arena.Tick + TossWindowTicks;
                    tossRival = released.Rival;
                    tossBody = released.Body;
                }
                return;
            }
            if (arena.Brawl && released.Rival == null && arena.HeldByAnother(released.Body, this))
                return;

            Fighter rival = released.Rival;
            float multiplier = arena.ThrowMultiplier;
            Vector3 impulse = Vector3.zero;
            bool lifted = Lifting || arena.Tick <= tossUntil && (rival != null ? rival == tossRival : released.Body == tossBody);
            if (arena.Brawl && lifted)
            {
                tossUntil = -1;
                // Release a lifted body to toss it forward; higher and further with arms raised.
                float power = command.Has(FighterButtons.RaiseArms) ? 1 : .6f;
                impulse = (Facing * TossForward + Vector3.up * TossUp) * (power * multiplier);
            }
            float turn = core.Body.angularVelocity.y;
            if (multiplier > 1 && Mathf.Abs(turn) >= ThrowTurnThreshold)
            {
                Vector3 targetPosition = rival != null ? rival.Position : released.Body.worldCenterOfMass;
                Vector3 targetVelocity = rival != null ? rival.Velocity : released.Body.linearVelocity;
                Vector3 tangent = Vector3.Cross(Vector3.up * Mathf.Sign(turn), targetPosition - Position).normalized;
                float tangentialSpeed = Mathf.Max(0, Vector3.Dot(targetVelocity - Velocity, tangent));
                impulse += tangent * (tangentialSpeed * (multiplier - 1));
            }
            if (rival == null)
                arena.ArmPropThrow(released.Body, this, impulse);
            if (impulse.sqrMagnitude <= 0)
                return;

            if (rival != null)
            {
                if (arena.Brawl)
                    rival.DetachForThrow(this);
                rival.ChangeVelocity(impulse);
            }
            else
                released.Body.AddForce(impulse, ForceMode.VelocityChange);
            arena.Record("throw", Slot, rival?.Slot ?? -1);
        }

        private static bool SharesTarget(Grip grip, Grip other) => other.Joint &&
            (grip.Rival != null ? grip.Rival == other.Rival : grip.Body == other.Body);

        internal void OnCollision(Collision collision)
        {
            Fighter other = OwnerOf(collision.rigidbody);
            if (other == null)
            {
                arena.CheckPropImpact(this, collision);
                return;
            }
            if (Eliminated || other == this || other.arena != arena || other.Eliminated)
                return;
            if (collision.relativeVelocity.sqrMagnitude > .48f)
                other.Touch(this);

            float impulse = collision.impulse.magnitude;
            if (impulse <= .35f || collision.relativeVelocity.sqrMagnitude < .64f)
                return;
            foreach (Strike strike in strikes)
            {
                if (!strike.Active(arena.Tick) || strike.Contacts.Contains(other))
                    continue;
                for (int i = 0; i < collision.contactCount; i++)
                {
                    if (collision.GetContact(i).thisCollider != strike.Surface)
                        continue;
                    strike.Contacts.Add(other);
                    float scale = strike.ImpactScale * (strike == kick && strike.Airborne ? AirKickImpactMultiplier : 1);
                    float impact = Mathf.Min(3.4f, (impulse - .35f) * scale);
                    if (arena.Brawl)
                        impact = Mathf.Min(BrawlImpactCap, impact * .7f);
                    arena.QueueImpact(this, other, strike.Name, strike.Direction, strike.Airborne, impulse, impact);
                    break;
                }
            }
        }

        internal void ApplyHit(Fighter attacker, string type, Vector3 direction, bool airborne,
            float impulse, float impact, Rigidbody prop = null)
        {
            if (Eliminated)
                return;
            float before = Stagger;
            LatestHit = type;
            HitFlashTime = .5f;
            Touch(attacker);
            core.Body.AddForce(direction * Mathf.Min(.9f, impact * .40f), ForceMode.VelocityChange);
            if (arena.Brawl)
            {
                // Hits snap the head back and rock the trunk so impacts read physically.
                core.Body.AddTorque(Vector3.Cross(Vector3.up, direction) * Mathf.Min(5.5f, impact * 2.2f), ForceMode.VelocityChange);
                head.Body.AddForce(direction * Mathf.Min(2.4f, impact * 1.1f) + Vector3.up * .35f, ForceMode.VelocityChange);
            }
            if (arena.Brawl && Hanging)
            {
                // A hit on someone hanging knocks one hand loose; two hits and they drop.
                int side = Anchored(grips[hangHand]) ? hangHand : 1 - hangHand;
                hangHand = 1 - hangHand;
                if (Anchored(grips[side]))
                {
                    Release(side);
                    // The loose hand stays open until its button is pressed again: still held, it caught the
                    // ledge again 18 ticks later, so hits spaced further apart never dropped anyone.
                    hands[side] = default;
                    sceneryGripAfter = arena.Tick + 18;
                    arena.Notify("grip_lost", Slot, attacker.Slot, arms[side].Contact.bounds.center);
                }
            }
            bool knockedOut = ReceiveImpact(impact);
            arena.RecordImpact(type + "_hit", attacker.Slot, Slot, airborne, impulse, before,
                knockedOut ? 1f : Stagger, knockedOut, prop);
            if (knockedOut)
                arena.Record("ko", Slot, attacker.Slot);
        }

        private void Touch(Fighter other) => touchTicks[other.Slot] = arena.Tick;

        // Most recent rival to touch this fighter in the last three seconds, for the scoreboard.
        internal int LastToucher(int tick)
        {
            int best = -1;
            long latest = long.MinValue;
            for (int slot = 0; slot < touchTicks.Length; slot++)
                if (slot != Slot && tick - (long)touchTicks[slot] <= 150 && touchTicks[slot] > latest)
                {
                    best = slot;
                    latest = touchTicks[slot];
                }
            return best;
        }

        public int EjectionCredit(int tick)
        {
            int source = -1;
            for (int slot = 0; slot < touchTicks.Length; slot++)
            {
                if (tick - (long)touchTicks[slot] > 100)
                    continue;
                if (source >= 0)
                    return -2;
                source = slot;
            }
            return source;
        }

        public void ApplyFan(Vector3 center, Vector3 direction, float strength)
        {
            Vector3 relative = Position - center;
            if (Mathf.Abs(Vector3.Dot(relative, direction)) > 1.4f || Mathf.Abs(Vector3.Dot(relative, Vector3.Cross(Vector3.up, direction))) > .93f ||
                relative.y > 2.1f || relative.y < -.1f)
                return;
            core.Body.AddForce(direction * strength, ForceMode.Acceleration);
        }

        internal void SetTestPosition(Vector3 position)
        {
            Vector3 delta = position - Position;
            foreach (Limb limb in limbs)
            {
                limb.Body.position += delta;
                limb.Body.linearVelocity = Vector3.zero;
                limb.Body.angularVelocity = Vector3.zero;
                if (Visuals.Enabled)
                    Smoothing.Snap(limb.Body);
            }
        }

        internal bool ReceiveImpact(float impact)
        {
            if (Eliminated || KoTime > 0)
                return false;
            stagger = Mathf.Min(KnockoutThreshold, stagger + impact);
            if (stagger < KnockoutThreshold)
                return false;
            KoTime = KoBase + knockoutsThisRound++;
            Grounded = false;
            ResetCombat();
            stagger = 0;
            arena.CancelPlayerInput(Slot);
            return true;
        }

        public void Eliminate()
        {
            ResetCombat();
            Eliminated = true;
            Root.SetActive(false);
        }
    }
}
