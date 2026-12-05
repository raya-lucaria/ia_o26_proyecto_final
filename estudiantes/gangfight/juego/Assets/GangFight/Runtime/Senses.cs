using System;
using UnityEngine;

namespace GangFight
{
    // Lo que siente la red Jaguar en cada decisión (25 por segundo) y cómo su respuesta vuelve a ser un comando.
    //
    // Simetría: una pelea girada 90° o vista en un espejo es la misma pelea. Antes de mirar, el mundo se gira y se
    // refleja para que el rival más cercano quede siempre entre "al frente" y "en diagonal a la derecha". Las ocho
    // versiones de una situación se vuelven una sola, así que la red aprende ocho veces más con la misma experiencia.
    // Al contestar, la dirección y las manos se regresan al mundo real.
    //
    // Solo entra lo que una persona podría ver en pantalla: cuerpos, golpes ya iniciados, agarres, el piso y los
    // objetos. Nunca los botones que el rival está apretando.
    internal sealed class Senses
    {
        internal const int Directions = 9;      // quieto y ocho rumbos
        internal const int Buttons = 7;         // saltar, mano izq., mano der., alzar, cabezazo, patada, girar
        internal const int Outputs = Directions + Buttons;
        private const int Rays = 8, Rings = 4, Terrain = Rays * Rings;
        private static readonly float[] Radii = { .6f, 1.25f, 2.1f, 3.3f };
        private const int Parts = Fighter.BodyCount - 1;        // cabeza, brazo izq., pierna izq., brazo der., pierna der.
        private const int OtherRivals = 2, SeenProps = 2;
        private const float Feet = .75f;
        // Con qué pierna toca la siguiente patada: depende de la ronda, no de la pose.
        internal const int NextKickInput = 116;
        internal const int Count = 19 + 138 + 132 + OtherRivals * 17 + SeenProps * 10;

        // Cómo quedó girado el mundo para un luchador en esta decisión.
        internal readonly struct View
        {
            private readonly bool flipX, flipZ, swap;
            internal readonly bool Mirrored;

            internal View(Vector3 toRival)
            {
                flipX = toRival.x < 0;
                flipZ = toRival.z < 0;
                swap = Mathf.Abs(toRival.x) > Mathf.Abs(toRival.z);
                Mirrored = flipX ^ flipZ ^ swap;
            }

            internal Vector3 In(Vector3 v)
            {
                if (flipX)
                    v.x = -v.x;
                if (flipZ)
                    v.z = -v.z;
                return swap ? new Vector3(v.z, v.y, v.x) : v;
            }

            internal Vector3 Out(Vector3 v)
            {
                if (swap)
                    v = new Vector3(v.z, v.y, v.x);
                if (flipX)
                    v.x = -v.x;
                if (flipZ)
                    v.z = -v.z;
                return v;
            }
        }

        // Lo que se lee del motor una vez por decisión; todos los que miran a este luchador usan la misma copia.
        private sealed class Body
        {
            public Vector3 Position, Velocity, Floor, Facing, Up, Forward, Spin;
            public readonly Vector3[] Part = new Vector3[Parts], PartVelocity = new Vector3[Parts];
            public readonly Fighter.AttackState[] Attacks = new Fighter.AttackState[Fighter.AttackCount];
            public readonly float[] Ground = new float[Terrain];
            public readonly float[] Wall = new float[Rays];
            public readonly int[] Grip = new int[2];
            public readonly bool[] Reach = new bool[2];
            public bool Alive, Carried, Seen;
        }

        private static readonly Vector3[] Compass = MakeCompass();
        private readonly Arena arena;
        private readonly Body[] bodies;
        private readonly int stage;
        private readonly PhysicsScene physics;
        private readonly int[] order = new int[3];
        private readonly RaycastHit[] hits = new RaycastHit[8];
        private int captures;
        private float[] output;
        private int at;
        private View view;

        internal Senses(Arena arena)
        {
            this.arena = arena;
            bodies = new Body[arena.Count];
            for (int i = 0; i < bodies.Length; i++)
                bodies[i] = new Body();
            stage = Array.IndexOf(RunOptions.StageIds, arena.Stage.Id);
            physics = arena.Root.scene.GetPhysicsScene();
        }

        // Al empezar una ronda: la siguiente lectura mira todo el piso de nuevo.
        internal void Reset()
        {
            foreach (Body body in bodies)
                body.Seen = false;
        }

        internal void Capture()
        {
            captures++;
            for (int slot = 0; slot < bodies.Length; slot++)
            {
                Fighter fighter = arena.Get(slot);
                Body body = bodies[slot];
                body.Alive = !fighter.Eliminated;
                if (!body.Alive)
                    continue;
                Fighter.BodyState trunk = fighter.ReadBody(0);
                body.Position = trunk.Position;
                body.Velocity = trunk.Velocity;
                body.Spin = trunk.AngularVelocity;
                body.Up = trunk.Rotation * Vector3.up;
                body.Forward = trunk.Rotation * Vector3.forward;
                body.Facing = fighter.Facing;
                body.Floor = fighter.FloorVelocity;
                for (int i = 0; i < Parts; i++)
                {
                    Rigidbody part = fighter.BodyAt(i + 1);
                    body.Part[i] = part.position;
                    body.PartVelocity[i] = part.linearVelocity;
                }
                for (int i = 0; i < Fighter.AttackCount; i++)
                    body.Attacks[i] = fighter.ReadAttack(i);
                for (int side = 0; side < 2; side++)
                {
                    body.Grip[side] = fighter.GripKind(side);
                    body.Reach[side] = fighter.Reaching(side);
                }
                body.Carried = arena.IsCarried(fighter);
                // El piso cambia despacio: cada luchador lo vuelve a mirar una decisión sí y otra no.
                if (!body.Seen || ((captures + slot) & 1) == 0)
                    LookAtGround(body);
            }
        }

        private void LookAtGround(Body body)
        {
            body.Seen = true;
            float feet = body.Position.y - Feet;
            float lost = arena.Center.y + arena.Stage.KillHeight + .3f;
            for (int ring = 0; ring < Rings; ring++)
                for (int ray = 0; ray < Rays; ray++)
                {
                    Vector3 from = body.Position + Compass[ray] * Radii[ring];
                    from.y += 1.5f;
                    bool floor = physics.Raycast(from, Vector3.down, out RaycastHit hit, 4, 1 << Arena.FloorLayer, QueryTriggerInteraction.Ignore);
                    body.Ground[ring * Rays + ray] = !floor || hit.point.y < lost ? -1 : Mathf.Clamp((hit.point.y - feet) / 1.5f, -1, 1);
                }
            // Muros, pilares y cuerdas a la altura del tronco: lo que se mueve (luchadores y objetos) no cuenta.
            for (int ray = 0; ray < Rays; ray++)
            {
                float nearest = WallReach;
                int count = physics.SphereCast(body.Position, .16f, Compass[ray], hits, WallReach, Physics.DefaultRaycastLayers,
                    QueryTriggerInteraction.Ignore);
                for (int i = 0; i < count; i++)
                {
                    Rigidbody owner = hits[i].rigidbody;
                    if ((!owner || owner.isKinematic) && hits[i].distance > 0)
                        nearest = Mathf.Min(nearest, hits[i].distance);
                }
                body.Wall[ray] = 1 - nearest / WallReach;
            }
        }

        private const float WallReach = 2.4f;

        // Qué tan cerca está de perder, de 0 a casi 1: aturdido o noqueado, junto al vacío y cargado por otro.
        // Solo lo usa el entrenamiento para repartir la recompensa.
        internal float Danger(int slot)
        {
            Body body = bodies[slot];
            float empty = 0;
            for (int ring = 0; ring < Rings; ring++)
                for (int ray = 0; ray < Rays; ray++)
                    if (body.Ground[ring * Rays + ray] <= -1)
                        empty += Nearness[ring];
            Fighter fighter = arena.Get(slot);
            return .35f * (fighter.KoTime > 0 ? 1 : fighter.Stagger) + .35f * empty / Rays + .15f * (body.Carried ? 1 : 0);
        }

        private static readonly float[] Nearness = { .4f, .3f, .2f, .1f };

        // Distancia en el plano al rival más cercano; 0 si ya no queda ninguno.
        internal float NearestRival(int slot) => SortRivals(slot) == 0 ? 0 : Mathf.Sqrt(Planar(order[0], slot));

        // Con qué rapidez se acerca al rival más cercano por su propio pie, en m/s. Llamar después de NearestRival.
        internal float Advance(int slot)
        {
            Vector3 way = bodies[order[0]].Position - bodies[slot].Position, speed = bodies[slot].Velocity - bodies[slot].Floor;
            way.y = 0;
            return Vector3.Dot(speed, way.normalized);
        }

        // Escribe los números que entran a la red para este luchador y devuelve cómo quedó girado su mundo.
        internal View Write(int slot, float[] target, int offset)
        {
            output = target;
            at = offset;
            Body self = bodies[slot];
            Fighter me = arena.Get(slot);
            int rivals = SortRivals(slot);
            Body rival = rivals > 0 ? bodies[order[0]] : null;
            view = new View(rival != null ? rival.Position - self.Position : self.Facing);

            // Contexto: escenario, tiempo, muerte súbita y ventilador (19).
            for (int i = 0; i < 9; i++)
                Put(i == stage);
            Put(arena.HalfSize / 8);
            Put(rivals / 3f);
            Put(Mathf.Min(1, arena.RoundTicks / 3750f));
            Put(arena.Pressure);
            bool fan = arena.FanStrength > 0;
            Vector3 toFan = fan ? view.In(arena.FanCenter - self.Position) / arena.HalfSize : default;
            Vector3 wind = fan ? view.In(arena.FanDirection) : default;
            Put(fan);
            Put(toFan.x);
            Put(toFan.z);
            Put(wind.x);
            Put(wind.z);
            Put(arena.FanStrength / 18);

            // Yo (138).
            Vector(self.Position - arena.Center, 1 / arena.HalfSize, 1 / 3f);
            Vector(self.Velocity, 1 / 8f);
            Flat(self.Floor, .25f);
            Flat(self.Facing, 1);
            Pose(self);
            Limbs(self, self.Position, self.Velocity);
            Put(me.Grounded);
            Put(me.Hanging);
            Put(me.KoTime > 0);
            Put(me.KoTime / 4);
            Put(me.Stagger);
            Put(me.RecoveryFraction);
            Put(me.Lifting);
            Put(me.ArmsRaised);
            Put(me.CanJump);
            Put(me.CanKick);
            Put(me.CanHeadbutt);
            Put(me.CanPunch(Side(0)));
            Put(me.CanPunch(Side(1)));
            Put(me.AirBoostAvailable);
            Put(me.HandProgress(Side(0)));
            Put(me.HandProgress(Side(1)));
            for (int side = 0; side < 2; side++)
                for (int kind = 1; kind <= 3; kind++)
                    Put(self.Grip[Side(side)] == kind);
            Put(self.Carried);
            Vector3 last = view.In(new Vector3(me.LastCommand.X, 0, me.LastCommand.Z));
            Put(last.x);
            Put(last.z);
            FighterButtons held = Swap(me.PreviousButtons);
            for (int i = 0; i < Buttons; i++)
                Put(((int)held & (1 << i)) != 0);
            Attacks(self);
            Put(me.NextKick == Side(0));
            Ground(self);

            // El rival más cercano (132).
            if (rival == null)
                Skip(132);
            else
            {
                Fighter other = arena.Get(order[0]);
                Vector3 to = rival.Position - self.Position;
                Vector3 flat = new(to.x, 0, to.z);
                float distance = flat.magnitude;
                Vector3 way = distance > .001f ? flat / distance : self.Facing;
                Put(1);
                Vector(to, .25f);
                Put(distance / 6);
                Put(1 / (1 + distance));
                Put(Vector3.Dot(self.Facing, way));
                Put(-Vector3.Dot(rival.Facing, way));
                Vector(rival.Velocity - self.Velocity, 1 / 8f);
                Flat(rival.Facing, 1);
                Vector(rival.Position - arena.Center, 1 / arena.HalfSize, 1 / 3f);
                Pose(rival);
                Limbs(rival, self.Position, self.Velocity);
                Put(other.Grounded);
                Put(other.Hanging);
                Put(other.KoTime > 0);
                Put(other.KoTime / 4);
                Put(other.Stagger);
                Put(other.RecoveryFraction);
                Put(other.Lifting);
                Put(other.ArmsRaised);
                Put(rival.Carried);
                Put(other.CanJump);
                Put(other.AirBoostAvailable);
                for (int side = 0; side < 2; side++)
                {
                    Put(rival.Reach[Side(side)]);
                    Put(other.Holds(me, Side(side)));
                    Put(me.Holds(other, Side(side)));
                    Put(rival.Grip[Side(side)] == 2);
                    Put(rival.Grip[Side(side)] == 3);
                }
                Attacks(rival);
                Ground(rival);
            }

            // Los otros rivales, en resumen (17 cada uno).
            for (int i = 1; i <= OtherRivals; i++)
            {
                if (i >= rivals)
                {
                    Skip(17);
                    continue;
                }
                Body body = bodies[order[i]];
                Fighter other = arena.Get(order[i]);
                Put(1);
                Vector(body.Position - self.Position, .25f);
                Vector(body.Velocity - self.Velocity, 1 / 8f);
                Flat(body.Facing, 1);
                Put(other.KoTime > 0);
                Put(other.Stagger);
                Put(other.Grounded);
                Put(other.Hanging);
                Put(other.Attacking);
                Put(other.Holds(me, 0) || other.Holds(me, 1));
                Put(me.Holds(other, 0) || me.Holds(other, 1));
                Put(body.Carried);
            }

            // Los objetos más cercanos que se pueden agarrar (10 cada uno).
            int first = -1;
            for (int i = 0; i < SeenProps; i++)
            {
                int index = NearestProp(self.Position, first);
                if (index < 0)
                {
                    Skip(10);
                    continue;
                }
                first = index;
                Rigidbody prop = arena.ObjectAt(index);
                Put(1);
                Vector(prop.worldCenterOfMass - self.Position, .25f);
                Vector(prop.linearVelocity - self.Velocity, 1 / 8f);
                Put(prop.mass / 8);
                Put(me.HoldsBody(prop));
                Put(arena.HeldByAnother(prop, me));
            }
            if (at != offset + Count)
                throw new InvalidOperationException($"Senses escribió {at - offset} números y anuncia {Count}.");
            return view;
        }

        // Inercia de los dedos: por omisión la red sigue con el rumbo, el agarre y los brazos que ya traía, y solo decide
        // cuándo cambiar. A 25 decisiones por segundo, sin esto casi nunca descubre maniobras que hay que sostener, como
        // agarrar, alzar y cargar. Se suma a la salida antes de sortear; training/dojo/red.py hace la misma cuenta.
        internal const int LastMove = 91, HeldButtons = 93;
        private static readonly float[] ButtonInertia = { 0, 2, 2, 2.5f, 0, 0, 1.5f };
        private const float MoveInertia = 2.5f;

        internal static void AddInertia(float[] input, int inputAt, float[] output, int outputAt)
        {
            int x = Axis(input[inputAt + LastMove]), z = Axis(input[inputAt + LastMove + 1]);
            output[outputAt + (x == 0 && z == 0 ? 0 : RayOf(new Vector3(x, 0, z)) + 1)] += MoveInertia;
            for (int i = 0; i < Buttons; i++)
                output[outputAt + Directions + i] += input[inputAt + HeldButtons + i] > .5f ? ButtonInertia[i] : -ButtonInertia[i];
        }

        // De la respuesta de la red al comando que recibe el luchador, de vuelta en el mundo real.
        internal static FighterCommand Decode(int direction, int buttons, View view)
        {
            Vector3 move = direction > 0 ? view.Out(Compass[direction - 1]) : default;
            var pressed = (FighterButtons)buttons;
            if (view.Mirrored)
                pressed = SwapHands(pressed);
            return new FighterCommand(Axis(move.x), Axis(move.z), pressed);
        }

        private static int Axis(float value) => value > .1f ? 1 : value < -.1f ? -1 : 0;

        private int Side(int side) => view.Mirrored ? 1 - side : side;
        private FighterButtons Swap(FighterButtons buttons) => view.Mirrored ? SwapHands(buttons) : buttons;

        private static FighterButtons SwapHands(FighterButtons buttons)
        {
            const FighterButtons both = FighterButtons.LeftGrip | FighterButtons.RightGrip;
            bool left = (buttons & FighterButtons.LeftGrip) != 0, right = (buttons & FighterButtons.RightGrip) != 0;
            buttons &= ~both;
            if (left)
                buttons |= FighterButtons.RightGrip;
            if (right)
                buttons |= FighterButtons.LeftGrip;
            return buttons;
        }

        private int SortRivals(int slot)
        {
            int count = 0;
            for (int i = 0; i < bodies.Length; i++)
            {
                if (i == slot || !bodies[i].Alive)
                    continue;
                float distance = Planar(i, slot);
                int place = count++;
                while (place > 0 && Planar(order[place - 1], slot) > distance)
                {
                    order[place] = order[place - 1];
                    place--;
                }
                order[place] = i;
            }
            return count;
        }

        private float Planar(int a, int b)
        {
            Vector3 gap = bodies[a].Position - bodies[b].Position;
            return gap.x * gap.x + gap.z * gap.z;
        }

        private int NearestProp(Vector3 position, int except)
        {
            int nearest = -1;
            float best = 36;
            for (int i = 0; i < arena.ObjectCount; i++)
            {
                Rigidbody body = arena.ObjectAt(i);
                if (i == except || !body || !body.gameObject.activeInHierarchy || body.isKinematic)
                    continue;
                float squared = (body.worldCenterOfMass - position).sqrMagnitude;
                if (squared >= best)
                    continue;
                best = squared;
                nearest = i;
            }
            return nearest;
        }

        private void Put(float value) => output[at++] = value;
        private void Put(bool value) => output[at++] = value ? 1 : 0;

        private void Skip(int count)
        {
            Array.Clear(output, at, count);
            at += count;
        }

        private void Vector(Vector3 v, float scale) => Vector(v, scale, scale);

        private void Vector(Vector3 v, float scale, float vertical)
        {
            v = view.In(v);
            output[at++] = v.x * scale;
            output[at++] = v.y * vertical;
            output[at++] = v.z * scale;
        }

        private void Flat(Vector3 v, float scale)
        {
            v = view.In(v);
            output[at++] = v.x * scale;
            output[at++] = v.z * scale;
        }

        private void Pose(Body body)
        {
            Vector(body.Up, 1);
            Vector(body.Forward, 1);
            // La velocidad de giro es un vector axial: en el espejo cambia de signo.
            Vector(view.Mirrored ? -body.Spin : body.Spin, 1 / 12f);
        }

        private void Limbs(Body body, Vector3 origin, Vector3 velocity)
        {
            for (int i = 0; i < Parts; i++)
            {
                // En el espejo, el brazo y la pierna izquierdos son los derechos.
                int part = view.Mirrored && i > 0 ? (i + 1) % 4 + 1 : i;
                Vector(body.Part[part] - origin, .5f);
                Vector(body.PartVelocity[part] - velocity, 1 / 8f);
            }
        }

        private void Attacks(Body body)
        {
            for (int i = 0; i < Fighter.AttackCount; i++)
            {
                Fighter.AttackState attack = body.Attacks[i < 2 ? Side(i) : i];
                Put(attack.Phase == Fighter.AttackPhase.Windup);
                Put(attack.Phase == Fighter.AttackPhase.Active);
                Put(attack.Phase == Fighter.AttackPhase.Recovery);
                Put(attack.Progress);
            }
        }

        private void Ground(Body body)
        {
            for (int ray = 0; ray < Rays; ray++)
            {
                // El rumbo de esta casilla en el mundo girado corresponde a otro rayo en el mundo real.
                Vector3 way = view.Out(Compass[ray]);
                int source = RayOf(way);
                for (int ring = 0; ring < Rings; ring++)
                    output[at + ring * Rays + ray] = body.Ground[ring * Rays + source];
                output[at + Terrain + ray] = body.Wall[source];
            }
            at += Terrain + Rays;
        }

        private static int RayOf(Vector3 way)
        {
            int x = Axis(way.x), z = Axis(way.z);
            return x == 0 ? z > 0 ? 0 : 4 : x > 0 ? z > 0 ? 1 : z == 0 ? 2 : 3 : z < 0 ? 5 : z == 0 ? 6 : 7;
        }

        private static Vector3[] MakeCompass()
        {
            var result = new Vector3[Rays];
            for (int i = 0; i < Rays; i++)
                result[i] = new Vector3(Mathf.Sin(i * Mathf.PI / 4), 0, Mathf.Cos(i * Mathf.PI / 4));
            return result;
        }
    }
}
