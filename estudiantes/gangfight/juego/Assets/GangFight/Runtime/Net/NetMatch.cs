using System;
using UnityEngine;

namespace GangFight
{
    // What the joining computer needs to build the same arena as the host: stage, seed, cast and seats.
    internal sealed class NetMatchInfo
    {
        public int Id, Seed, Fighters, RoundsToWin, BodyCount;
        public string Stage = "plataforma";
        public uint BodyHash;
        public float HalfSize, SpawnRadius, FanStrength, ThrowMultiplier;
        public readonly int[] Palettes = new int[4], SeatOfSlot = new int[4];
        public readonly MatchDirector.Seat[] Seats = new MatchDirector.Seat[4];

        public void Write(NetWriter w)
        {
            w.Int(Id);
            w.String(Stage);
            w.Int(Seed);
            w.Byte((byte)Fighters);
            for (int i = 0; i < Fighters; i++)
            {
                w.Byte((byte)Palettes[i]);
                w.Byte((byte)SeatOfSlot[i]);
            }
            foreach (MatchDirector.Seat seat in Seats)
                NetSeats.Write(w, seat);
            w.Byte((byte)RoundsToWin);
            w.Float(HalfSize);
            w.Float(SpawnRadius);
            w.Float(FanStrength);
            w.Float(ThrowMultiplier);
            w.UShort(BodyCount);
            w.UInt(BodyHash);
        }

        public static NetMatchInfo Read(NetReader r)
        {
            var info = new NetMatchInfo { Id = r.Int(), Stage = r.String(), Seed = r.Int(), Fighters = r.Byte() };
            if (info.Fighters is < 2 or > 4 || Array.IndexOf(RunOptions.StageIds, info.Stage) < 0)
                return null;
            for (int i = 0; i < info.Fighters; i++)
            {
                info.Palettes[i] = Mathf.Clamp(r.Byte(), 0, Palette.All.Length - 1);
                info.SeatOfSlot[i] = Mathf.Clamp(r.Byte(), 0, 3);
            }
            for (int i = 0; i < 4; i++)
                info.Seats[i] = NetSeats.Read(r);
            info.RoundsToWin = r.Byte();
            info.HalfSize = r.Finite();
            info.SpawnRadius = r.Finite();
            info.FanStrength = r.Finite();
            info.ThrowMultiplier = r.Finite();
            info.BodyCount = r.UShort();
            info.BodyHash = r.UInt();
            return r.Ok ? info : null;
        }
    }

    internal static class NetSeats
    {
        public static void Write(NetWriter w, MatchDirector.Seat seat)
        {
            w.Byte((byte)seat.Kind);
            w.Byte((byte)seat.Remote);
            w.Byte((byte)seat.Level);
            w.Byte((byte)seat.Look);
            // The costume: the outfit's color in the low half, the dough's tone in the high half. (This byte was once
            // the host's pad index; pads stay bound to the computer they are plugged into.)
            w.Byte((byte)(seat.Color & 15 | (seat.Skin & 15) << 4));
            w.String(seat.Role ?? "");
        }

        public static MatchDirector.Seat Read(NetReader r)
        {
            var seat = new MatchDirector.Seat
            {
                Kind = (MatchDirector.SeatKind)r.Byte(),
                Remote = (MatchDirector.SeatKind)r.Byte(),
                Level = r.Byte(),
                Look = Mathf.Clamp(r.Byte(), 0, Palette.All.Length - 1)
            };
            int costume = r.Byte();
            seat.Color = Mathf.Clamp(costume & 15, 0, Costume.Colors - 1);
            seat.Skin = Mathf.Clamp(costume >> 4, 0, Costume.Skins - 1);
            string role = r.String();
            seat.Role = role.Length > 0 ? role : null;
            if (!Enum.IsDefined(typeof(MatchDirector.SeatKind), seat.Kind))
                seat.Kind = MatchDirector.SeatKind.Empty;
            return seat;
        }
    }

    // What a fighter shows on screen, as the host simulated it.
    internal struct NetFighter
    {
        public bool Eliminated, Grounded, Hanging, Attacking, LeftGrip, RightGrip, Lifting, ReachLeft, ReachRight;
        public float KoTime, HitFlash, Stagger;
        public Vector3 Velocity, FloorVelocity;

        public static NetFighter Of(Fighter fighter) => new()
        {
            Eliminated = fighter.Eliminated,
            Grounded = fighter.Grounded,
            Hanging = fighter.Hanging,
            Attacking = fighter.Attacking,
            LeftGrip = fighter.LeftGrip,
            RightGrip = fighter.RightGrip,
            Lifting = fighter.Lifting,
            ReachLeft = fighter.Reaching(0),
            ReachRight = fighter.Reaching(1),
            KoTime = fighter.KoTime,
            HitFlash = fighter.HitFlashTime,
            Stagger = fighter.Stagger,
            Velocity = fighter.Velocity,
            FloorVelocity = fighter.FloorVelocity
        };

        public void Write(NetWriter w)
        {
            int flags = (Eliminated ? 1 : 0) | (Grounded ? 2 : 0) | (Hanging ? 4 : 0) | (Attacking ? 8 : 0) | (LeftGrip ? 16 : 0) |
                (RightGrip ? 32 : 0) | (Lifting ? 64 : 0) | (ReachLeft ? 128 : 0) | (ReachRight ? 256 : 0);
            w.UShort(flags);
            w.Float(KoTime);
            w.Float(HitFlash);
            w.Byte((byte)Mathf.RoundToInt(Mathf.Clamp01(Stagger) * 255));
            w.Vector(Velocity);
            w.Vector(FloorVelocity);
        }

        public static NetFighter Read(NetReader r)
        {
            int flags = r.UShort();
            return new NetFighter
            {
                Eliminated = (flags & 1) != 0,
                Grounded = (flags & 2) != 0,
                Hanging = (flags & 4) != 0,
                Attacking = (flags & 8) != 0,
                LeftGrip = (flags & 16) != 0,
                RightGrip = (flags & 32) != 0,
                Lifting = (flags & 64) != 0,
                ReachLeft = (flags & 128) != 0,
                ReachRight = (flags & 256) != 0,
                KoTime = r.Finite(),
                HitFlash = r.Finite(),
                Stagger = r.Byte() / 255f,
                Velocity = new Vector3(r.Finite(), r.Finite(), r.Finite()),
                FloorVelocity = new Vector3(r.Finite(), r.Finite(), r.Finite())
            };
        }

        // Smooth values blend between two snapshots; on/off states come from the earlier one.
        public static NetFighter Blend(NetFighter a, NetFighter b, float t)
        {
            NetFighter result = a;
            result.KoTime = Mathf.Lerp(a.KoTime, b.KoTime, t);
            result.HitFlash = Mathf.Lerp(a.HitFlash, b.HitFlash, t);
            result.Stagger = Mathf.Lerp(a.Stagger, b.Stagger, t);
            result.Velocity = Vector3.Lerp(a.Velocity, b.Velocity, t);
            result.FloorVelocity = Vector3.Lerp(a.FloorVelocity, b.FloorVelocity, t);
            return result;
        }
    }

    // One physics step of the host's match: the flow the interface shows, the fighters and every body's pose.
    internal sealed class NetSnapshot
    {
        public int Tick;
        public float TimeScale = 1, StageClock, Timer, Fade, Pressure;
        public MatchDirector.Phase Phase;
        public bool Paused, ControlsLocked, Finished;
        public int MatchRound, RoundWinner, Champion, Winner, RoundsToWin, Remaining, FighterCount, BodyCount;
        public readonly int[] Scores = new int[4], Knockouts = new int[4], Ejections = new int[4];
        public readonly NetFighter[] Fighters = new NetFighter[4];
        public Vector3[] Positions = Array.Empty<Vector3>();
        public Quaternion[] Rotations = Array.Empty<Quaternion>();
        public bool[] Active = Array.Empty<bool>();

        public static void Write(NetWriter w, int tick, MatchDirector director, Arena arena, Rigidbody[] bodies)
        {
            w.Int(tick);
            w.Float(Time.timeScale);
            w.Float(arena.Stage.Clock);
            w.Byte((byte)director.State);
            w.Float(director.Timer);
            w.Byte((byte)Mathf.RoundToInt(Mathf.Clamp01(director.Fade) * 255));
            w.Float(arena.Pressure);
            w.Byte((byte)((director.Paused ? 1 : 0) | (arena.ControlsLocked ? 2 : 0) | (arena.Finished ? 4 : 0)));
            w.Byte((byte)Mathf.Clamp(director.MatchRound, 0, 255));
            w.SByte(director.RoundWinner);
            w.SByte(director.Champion);
            w.SByte(arena.Winner);
            w.Byte((byte)director.RoundsToWin);
            w.Byte((byte)arena.AliveMask);
            w.Byte((byte)arena.Count);
            for (int slot = 0; slot < arena.Count; slot++)
            {
                w.Byte(Count(director.Scores, slot));
                w.Byte(Count(director.Knockouts, slot));
                w.Byte(Count(director.Ejections, slot));
                NetFighter.Of(arena.Get(slot)).Write(w);
            }
            w.UShort(bodies.Length);
            for (int i = 0; i < bodies.Length; i += 8)
            {
                int bits = 0;
                for (int j = 0; j < 8 && i + j < bodies.Length; j++)
                    if (bodies[i + j] && bodies[i + j].gameObject.activeSelf)
                        bits |= 1 << j;
                w.Byte((byte)bits);
            }
            foreach (Rigidbody body in bodies)
            {
                w.Vector(body ? body.position : Vector3.zero);
                w.Rotation(body ? body.rotation : Quaternion.identity);
            }
        }

        private static byte Count(int[] values, int slot) => (byte)Mathf.Clamp(slot < values.Length ? values[slot] : 0, 0, 255);

        public bool Read(NetReader r)
        {
            Tick = r.Int();
            TimeScale = Mathf.Clamp(r.Finite(), 0, 100);
            StageClock = r.Finite();
            int phase = r.Byte();
            Phase = Enum.IsDefined(typeof(MatchDirector.Phase), phase) ? (MatchDirector.Phase)phase : MatchDirector.Phase.Fight;
            Timer = r.Finite();
            Fade = r.Byte() / 255f;
            Pressure = r.Finite();
            int flags = r.Byte();
            Paused = (flags & 1) != 0;
            ControlsLocked = (flags & 2) != 0;
            Finished = (flags & 4) != 0;
            MatchRound = r.Byte();
            RoundWinner = r.SByte();
            Champion = r.SByte();
            Winner = r.SByte();
            RoundsToWin = r.Byte();
            Remaining = r.Byte();
            FighterCount = r.Byte();
            if (FighterCount > 4)
                return false;
            for (int slot = 0; slot < FighterCount; slot++)
            {
                Scores[slot] = r.Byte();
                Knockouts[slot] = r.Byte();
                Ejections[slot] = r.Byte();
                Fighters[slot] = NetFighter.Read(r);
            }
            BodyCount = r.UShort();
            if (BodyCount > 2048)
                return false;
            if (Positions.Length < BodyCount)
            {
                Positions = new Vector3[BodyCount];
                Rotations = new Quaternion[BodyCount];
                Active = new bool[BodyCount];
            }
            for (int i = 0; i < BodyCount; i += 8)
            {
                int bits = r.Byte();
                for (int j = 0; j < 8 && i + j < BodyCount; j++)
                    Active[i + j] = (bits & (1 << j)) != 0;
            }
            for (int i = 0; i < BodyCount; i++)
            {
                Positions[i] = new Vector3(r.Finite(), r.Finite(), r.Finite());
                Rotations[i] = r.Rotation();
            }
            return r.Ok;
        }
    }

    // A presentation event (hit, fall, grab...) the host saw at a given physics step.
    internal readonly struct NetEvent
    {
        public readonly uint Sequence;
        public readonly int Tick;
        public readonly ArenaEvent Event;

        public NetEvent(uint sequence, int tick, ArenaEvent value)
        {
            Sequence = sequence;
            Tick = tick;
            Event = value;
        }

        public void Write(NetWriter w)
        {
            w.UInt(Sequence);
            w.Int(Tick);
            w.String(Event.Type);
            w.SByte(Event.Slot);
            w.SByte(Event.Other);
            w.Vector(Event.Position);
            w.Float(Event.Impulse);
            w.Bool(Event.Knockout);
        }

        public static NetEvent Read(NetReader r)
        {
            uint sequence = r.UInt();
            int tick = r.Int();
            string type = r.String();
            int slot = r.SByte(), other = r.SByte();
            Vector3 position = new(r.Finite(), r.Finite(), r.Finite());
            float impulse = r.Finite();
            bool knockout = r.Bool();
            return new NetEvent(sequence, tick, new ArenaEvent(type, slot, other, position, impulse, knockout));
        }
    }
}
