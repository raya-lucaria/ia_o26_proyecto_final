using Unity.InferenceEngine;
using Unity.MLAgents;
using Unity.MLAgents.Actuators;
using Unity.MLAgents.Policies;
using Unity.MLAgents.Sensors;
using UnityEngine;

namespace GangFight
{
    public sealed class FighterAgent : Agent
    {
        public const string Behavior = "GangFightFighterV4";
        public const string ObjectBehavior = "GangFightFighterV5";
        public const string ClockBehavior = "GangFightFighterV6";
        public const int ClockObservationCount = ObjectObservationCount + 1;
        internal const int OverviewObservationCount = 86;
        internal const int BodyObservationCount = 15;
        internal const int AttackObservationCount = 5;
        internal const int FighterDetailCount = Fighter.BodyCount * BodyObservationCount +
            Fighter.AttackCount * AttackObservationCount;
        public const int ObservationCount = OverviewObservationCount + 4 * FighterDetailCount;
        internal const int ObservedObjectCount = 3;
        internal const int ObjectFeatures = 13;
        public const int ObjectObservationCount = ObservationCount + ObservedObjectCount * ObjectFeatures;
        internal const string ModelFolder = "Policies/V4";
        internal const string ObjectModelFolder = "Policies/V5";
        internal const string ClockModelFolder = "Policies/V6";
        internal const string OzyRole = "model:OZY_NN";
        private const string LegacyOzyRole = "model:Champion";
        internal const string LstmRole = "model:Lstm128";
        internal const string DenseRole = "model:NN18860266";
        internal const string RecurrentRole = "model:LSTM10000050";
        internal const string ExperimentV4Role = "model:NN_V4_10M";
        internal const string ExperimentV5Role = "model5:NN_V5_10M";
        internal const string CompleteRewardRole = "model6:RecompensaCompleta";
        internal const string CompleteReward30MRole = "model6:RecompensaCompleta30M";
        internal const string TreashureHunterRole = "model6:TreashureHunter";
        internal const string LegacyTreashureHunterRole = "model6:RecompensaCompleta120MPlus";
        internal static readonly string[] SessionModelRoles = { TreashureHunterRole };
        private Arena arena;
        private Fighter fighter;
        private ModelAsset activeModel;
        private float[] observations;
        private string behavior;
        internal bool ObservesObjects => behavior == ObjectBehavior || ObservesClock;
        internal bool ObservesClock => behavior == ClockBehavior;

        internal static bool IsModelRole(string role) => ModelRoles.IsModelRole(role);

        internal static bool IsObjectModel(string role) => ModelRoles.IsObjectModel(role);

        internal static ModelAsset LoadModel(string role)
        {
            if (role == LegacyTreashureHunterRole)
                role = TreashureHunterRole;
            if (ModelRoles.IsClockModel(role))
                return Resources.Load<ModelAsset>($"{ClockModelFolder}/{role.Substring(7)}");
            if (IsObjectModel(role))
                return Resources.Load<ModelAsset>($"{ObjectModelFolder}/{role.Substring(7)}");
            return Resources.Load<ModelAsset>($"{ModelFolder}/{(role == LegacyOzyRole ? OzyRole : role).Substring(6)}");
        }

        public static FighterAgent Create(Arena arena, Fighter fighter, int team, ModelAsset model = null,
            bool observesObjects = false, bool observesClock = false)
        {
            var host = new GameObject($"Política {fighter.Slot + 1}");
            host.SetActive(false);
            host.transform.SetParent(arena.Root.transform, false);
            var settings = host.AddComponent<BehaviorParameters>();
            settings.BehaviorName = observesClock ? ClockBehavior : observesObjects ? ObjectBehavior : Behavior;
            settings.TeamId = team;
            settings.BrainParameters.VectorObservationSize = observesClock ? ClockObservationCount
                : observesObjects ? ObjectObservationCount : ObservationCount;
            settings.BrainParameters.ActionSpec = ActionSpec.MakeDiscrete(FighterCommand.Branches);
            if (model)
            {
                settings.Model = model;
                settings.BehaviorType = BehaviorType.InferenceOnly;
                settings.InferenceDevice = InferenceDevice.Burst;
            }

            var agent = host.AddComponent<FighterAgent>();
            agent.arena = arena;
            agent.fighter = fighter;
            agent.activeModel = model;
            agent.behavior = settings.BehaviorName;
            agent.observations = new float[settings.BrainParameters.VectorObservationSize];
            agent.MaxStep = 0;
            host.SetActive(true);
            return agent;
        }

        internal void UseModel(ModelAsset model)
        {
            if (activeModel == model)
                return;
            SetModel(behavior, model, InferenceDevice.Burst);
            activeModel = model;
        }

        public override void CollectObservations(VectorSensor sensor)
        {
            WriteObservations(arena, fighter, observations);
            sensor.AddObservation(observations);
        }

        internal static int WriteObservations(Arena arena, Fighter fighter, float[] values)
        {
            var sensor = new ObservationBuffer(values);
            Vector(ref sensor, fighter.Position - arena.Center, arena.HalfSize);
            Vector(ref sensor, fighter.Velocity, 8);
            Heading(ref sensor, fighter.Facing);
            sensor.AddObservation(fighter.Upright);
            sensor.AddObservation(fighter.Grounded);
            sensor.AddObservation(fighter.KoTime > 0);
            sensor.AddObservation(fighter.KoFraction);
            sensor.AddObservation(fighter.LeftGrip);
            sensor.AddObservation(fighter.RightGrip);
            sensor.AddObservation(fighter.Lifting);
            sensor.AddObservation(fighter.ArmsRaised);
            sensor.AddObservation(fighter.CanJump);
            sensor.AddObservation(fighter.CanKick);
            sensor.AddObservation((fighter.PreviousButtons & FighterButtons.Jump) != 0);
            sensor.AddObservation((fighter.PreviousButtons & FighterButtons.Kick) != 0);
            sensor.AddObservation(fighter.HandProgress(0));
            sensor.AddObservation(fighter.HandProgress(1));
            sensor.AddObservation(fighter.CanPunch(0));
            sensor.AddObservation(fighter.CanPunch(1));
            sensor.AddObservation(fighter.CanHeadbutt);
            sensor.AddObservation(fighter.Stagger);
            sensor.AddObservation(fighter.AirBoostAvailable);
            sensor.AddObservation((fighter.PreviousButtons & FighterButtons.Headbutt) != 0);

            for (int i = 0; i < 3; i++)
            {
                Fighter rival = arena.ObservationOpponent(fighter.Slot, i);
                if (rival == null || rival.Eliminated)
                {
                    for (int j = 0; j < 16; j++)
                        sensor.AddObservation(0f);
                    continue;
                }
                sensor.AddObservation(1f);
                Vector(ref sensor, rival.Position - fighter.Position, arena.HalfSize * 2);
                Vector(ref sensor, rival.Velocity - fighter.Velocity, 16);
                Heading(ref sensor, rival.Facing);
                sensor.AddObservation(rival.KoTime > 0);
                sensor.AddObservation(rival.LeftGrip);
                sensor.AddObservation(rival.RightGrip);
                sensor.AddObservation(rival.Grounded);
                sensor.AddObservation(fighter.Holds(rival, 0));
                sensor.AddObservation(fighter.Holds(rival, 1));
                sensor.AddObservation(rival.Stagger);
            }

            Vector3 position = fighter.Position - arena.Center;
            float size = arena.HalfSize;
            sensor.AddObservation(Clamp((size - position.x) / size));
            sensor.AddObservation(Clamp((size + position.x) / size));
            sensor.AddObservation(Clamp((size - position.z) / size));
            sensor.AddObservation(Clamp((size + position.z) / size));

            sensor.AddObservation(arena.FanStrength > 0);
            if (arena.FanStrength > 0)
            {
                Vector3 relative = arena.FanCenter - fighter.Position;
                sensor.AddObservation(Clamp(relative.x / size));
                sensor.AddObservation(Clamp(relative.z / size));
                Heading(ref sensor, arena.FanDirection);
                sensor.AddObservation(Mathf.Clamp01(arena.FanStrength / 18));
            }
            else
                for (int i = 0; i < 5; i++)
                    sensor.AddObservation(0f);

            // Preserve the overview's layout, then append self and rivals in the same order.
            Quaternion worldToView = Quaternion.Inverse(Quaternion.LookRotation(fighter.Facing, Vector3.up));
            WriteDetails(ref sensor, fighter, worldToView);
            for (int i = 0; i < 3; i++)
            {
                Fighter rival = arena.ObservationOpponent(fighter.Slot, i);
                WriteDetails(ref sensor, rival != null && !rival.Eliminated ? rival : null, worldToView);
            }
            if (values.Length >= ObjectObservationCount)
                WriteObjects(ref sensor, arena, fighter, worldToView);
            if (values.Length == ClockObservationCount)
                sensor.AddObservation(arena.RoundFractionRemaining);
            return sensor.Count;
        }

        private static void WriteObjects(ref ObservationBuffer sensor, Arena arena, Fighter fighter,
            Quaternion worldToView)
        {
            float previousDistance = -1f;
            int previousIndex = -1;
            Vector3 position = fighter.Position;
            Vector3 velocity = fighter.Velocity;
            for (int slot = 0; slot < ObservedObjectCount; slot++)
            {
                float distance = float.PositiveInfinity;
                int nearest = -1;
                for (int index = 0; index < arena.ObjectCount; index++)
                {
                    Rigidbody body = arena.ObjectAt(index);
                    if (!body || !body.gameObject.activeInHierarchy || body.isKinematic)
                        continue;
                    float squared = (body.worldCenterOfMass - position).sqrMagnitude;
                    if (squared < previousDistance || squared == previousDistance && index <= previousIndex ||
                        squared >= distance)
                        continue;
                    nearest = index;
                    distance = squared;
                }

                if (nearest < 0)
                {
                    for (int i = slot; i < ObservedObjectCount; i++)
                        for (int feature = 0; feature < ObjectFeatures; feature++)
                            sensor.AddObservation(0f);
                    break;
                }

                Rigidbody prop = arena.ObjectAt(nearest);
                Arena.PropKind kind = arena.ObjectKindAt(nearest);
                bool own = fighter.HoldsBody(prop);
                bool rival = arena.HeldByAnother(prop, fighter);
                sensor.AddObservation(1f);
                Vector(ref sensor, worldToView * (prop.worldCenterOfMass - position), arena.HalfSize * 2);
                Vector(ref sensor, worldToView * (prop.linearVelocity - velocity), 16);
                sensor.AddObservation(kind == Arena.PropKind.Box);
                sensor.AddObservation(kind == Arena.PropKind.Jug);
                sensor.AddObservation(kind == Arena.PropKind.Other);
                sensor.AddObservation(!own && !rival);
                sensor.AddObservation(own);
                sensor.AddObservation(rival);
                previousIndex = nearest;
                previousDistance = distance;
            }
        }

        private static void WriteDetails(ref ObservationBuffer sensor, Fighter subject, Quaternion worldToView)
        {
            if (subject == null)
            {
                for (int i = 0; i < FighterDetailCount; i++)
                    sensor.AddObservation(0f);
                return;
            }

            for (int i = 0; i < Fighter.BodyCount; i++)
            {
                Fighter.BodyState body = subject.ReadBody(i);
                Vector(ref sensor, worldToView * (body.Position - subject.Position), 2);
                Quaternion orientation = worldToView * body.Rotation;
                // Two unit axes represent orientation without Euler wrap or quaternion sign flips.
                sensor.AddObservation(orientation * Vector3.forward);
                sensor.AddObservation(orientation * Vector3.up);
                Vector(ref sensor, worldToView * body.Velocity, 16);
                Vector(ref sensor, worldToView * body.AngularVelocity, 24);
            }

            for (int i = 0; i < Fighter.AttackCount; i++)
            {
                Fighter.AttackState attack = subject.ReadAttack(i);
                for (int phase = 0; phase < 4; phase++)
                    sensor.AddObservation((int)attack.Phase == phase);
                sensor.AddObservation(attack.Progress);
            }
        }

        private static float Clamp(float value) => Mathf.Clamp(value, -1, 1);

        private static void Vector(ref ObservationBuffer sensor, Vector3 v, float scale) =>
            sensor.AddObservation(new Vector3(Clamp(v.x / scale), Clamp(v.y / scale), Clamp(v.z / scale)));

        private static void Heading(ref ObservationBuffer sensor, Vector3 direction)
        {
            sensor.AddObservation(direction.x);
            sensor.AddObservation(direction.z);
        }

        private struct ObservationBuffer
        {
            private readonly float[] values;
            public int Count { get; private set; }

            public ObservationBuffer(float[] values)
            {
                this.values = values;
                Count = 0;
            }

            public void AddObservation(float value) => values[Count++] = value;
            public void AddObservation(bool value) => AddObservation(value ? 1f : 0f);
            public void AddObservation(Vector3 v)
            {
                AddObservation(v.x);
                AddObservation(v.y);
                AddObservation(v.z);
            }
        }

        public override void OnActionReceived(ActionBuffers actions)
        {
            arena.Command(fighter.Slot, Decode(actions.DiscreteActions));
        }

        internal static FighterCommand Decode(ActionSegment<int> actions)
        {
            FighterButtons buttons = 0;
            for (int i = 2; i < actions.Length; i++)
                if (actions[i] != 0)
                    buttons |= (FighterButtons)(1 << (i - 2));
            return new FighterCommand(FighterCommand.DecodeAxis(actions[0]), FighterCommand.DecodeAxis(actions[1]), buttons);
        }
    }
}
