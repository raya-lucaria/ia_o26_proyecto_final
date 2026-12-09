using System;
using System.Collections.Generic;
using System.Net;
using System.Net.Sockets;
using UnityEngine;
using UnityEngine.InputSystem;

namespace GangFight
{
    // The joining computer: sends its players' controls to the host and shows the host's match. It never
    // simulates the fight itself, so both screens always show the same thing; its players see the result of
    // their controls a round trip plus a small buffer (about 0.1 s) later.
    internal sealed class NetClient : IDisposable
    {
        public enum Status { Connecting, Connected, Failed }

        // Physics steps kept between the newest snapshot and what is shown, to ride out uneven arrival. The
        // buffer grows when snapshots arrive late and shrinks back after a calm stretch.
        private const float MinDelay = 3.5f, MaxDelay = 12;
        private float delay = MinDelay, starvedAt = -10;
        public float Delay => delay;
        private const int Buffered = 64;
        private readonly NetLink link;
        private readonly NetReader reader = new();
        private readonly NetWriter writer = new();
        private readonly uint nonce = (uint)new System.Random().Next(1, int.MaxValue);
        private readonly NetSnapshot[] ring = new NetSnapshot[Buffered];
        private NetSnapshot spare = new();
        private readonly List<NetEvent> pending = new();
        private readonly List<RemoteSender> senders = new();
        private readonly ScriptedPad script;
        private float startedAt, lastHello = -1, lastHeard, lastInput = -1, lastUpdate = -1;
        private uint inputNumber, lastEvent;
        private string sendersKey = "";

        public readonly IPEndPoint Server;
        public Status State { get; private set; } = Status.Connecting;
        public string Problem { get; private set; }

        // What the host is doing while it is in its menus.
        public bool HasLobby { get; private set; }
        public MatchDirector.Phase HostPhase { get; private set; }
        public string HostStage { get; private set; } = "";
        public int HostRounds { get; private set; } = 3;
        public readonly MatchDirector.Seat[] HostSeats = new MatchDirector.Seat[4];

        // The match being shown, once built.
        public NetMatchInfo Match { get; private set; }
        public bool InMatch => Match != null && arena != null;
        private Arena arena;
        private Rigidbody[] bodies;
        private Fighter[] fighters = Array.Empty<Fighter>();
        private int count, newestTick = int.MinValue;
        private float playTick = -1, newestAt, newestScale = 1;
        private NetSnapshot newest;
        // Snapshots and frames shown, for the trace.
        public int SnapshotsReceived { get; private set; }
        public float PlayTick => playTick;
        public NetSnapshot Newest => newest;

        // --gf-trace: log the received fighter positions every 50 steps, to compare with the host's log.
        public bool Trace;
        private int tracedTick = int.MinValue;
        private int[] cores = Array.Empty<int>();

        public NetClient(IPEndPoint server, bool scripted)
        {
            Server = server;
            link = new NetLink(0);
            // The wait for an answer starts with the first frame: building a stage can take seconds before that.
            startedAt = -1;
            if (scripted)
                script = new ScriptedPad();
            for (int i = 0; i < ring.Length; i++)
                ring[i] = new NetSnapshot { Tick = int.MinValue };
        }

        public bool Connected => State == Status.Connected;

        // The seats this computer plays, in the host's numbering.
        public IEnumerable<int> OwnSeats(MatchDirector.Seat[] seats)
        {
            for (int i = 0; i < seats.Length; i++)
                if (seats[i].Kind == MatchDirector.SeatKind.Remote)
                    yield return i;
        }

        public void Update(MatchDirector director)
        {
            float now = Time.unscaledTime;
            if (startedAt < 0)
                startedAt = now;
            // While this computer was frozen (building a stage, say) nothing could be read: do not blame the host.
            if (lastUpdate >= 0 && now - lastUpdate > NetProtocol.Stall)
            {
                float stall = now - lastUpdate;
                startedAt += stall;
                lastHeard += stall;
            }
            lastUpdate = now;
            Receive(director);
            if (State == Status.Failed)
                return;
            if (State == Status.Connecting)
            {
                if (now - lastHello > .5f)
                {
                    lastHello = now;
                    writer.Start(NetProtocol.Hello);
                    writer.UInt(nonce);
                    link.Send(writer, Server);
                }
                if (now - startedAt > 12)
                    Fail(link.Problem ?? $"No hubo respuesta de {Server.Address}. Revisa que las dos computadoras estén en la misma red " +
                        "y que la otra haya creado la partida.");
                return;
            }
            if (now - lastHeard > NetProtocol.Timeout)
            {
                Fail($"Se perdió la conexión con {Server.Address}.");
                return;
            }
            SendInput(now);
            if (InMatch)
                Play(director);
        }

        private void Fail(string reason)
        {
            State = Status.Failed;
            Problem = reason;
            Debug.Log($"GANGFIGHT_NET client: {reason}");
        }

        private void Receive(MatchDirector director)
        {
            while (link.Receive(out ArraySegment<byte> data, out IPEndPoint sender))
            {
                if (!sender.Address.Equals(Server.Address))
                    continue;
                byte type = reader.Begin(data);
                if (type == NetProtocol.Welcome)
                {
                    if (reader.UInt() != nonce || State != Status.Connecting)
                        continue;
                    bool accepted = reader.Bool();
                    string message = reader.String();
                    if (!reader.VersionMatches)
                    {
                        Fail("Las dos computadoras tienen versiones distintas de GangFight. Compila la misma versión en ambas.");
                        continue;
                    }
                    if (!accepted)
                    {
                        Fail(message.Length > 0 ? message : "La otra computadora no aceptó la conexión.");
                        continue;
                    }
                    State = Status.Connected;
                    lastHeard = Time.unscaledTime;
                    Debug.Log($"GANGFIGHT_NET client: conectada a {Server}");
                    continue;
                }
                if (!reader.Ok || State != Status.Connected || reader.UInt() != nonce)
                    continue;
                lastHeard = Time.unscaledTime;
                if (type == NetProtocol.Lobby)
                    ReadLobby(director);
                else if (type == NetProtocol.Snapshot)
                    ReadSnapshot(director);
            }
        }

        private void ReadLobby(MatchDirector director)
        {
            int phase = reader.Byte();
            string stage = reader.String();
            int rounds = reader.Byte();
            var seats = new MatchDirector.Seat[4];
            for (int i = 0; i < 4; i++)
                seats[i] = NetSeats.Read(reader);
            if (!reader.Ok)
                return;
            HasLobby = true;
            HostPhase = Enum.IsDefined(typeof(MatchDirector.Phase), phase) ? (MatchDirector.Phase)phase : MatchDirector.Phase.Setup;
            HostStage = stage;
            HostRounds = rounds;
            Array.Copy(seats, HostSeats, 4);
            UseSeats(HostSeats);
            // The host went back to its menus: stop showing the match.
            if (InMatch)
                Leave(director);
        }

        private void ReadSnapshot(MatchDirector director)
        {
            int id = reader.Int();
            bool described = reader.Bool();
            NetMatchInfo info = described ? NetMatchInfo.Read(reader) : null;
            if (!reader.Ok || described && info == null)
                return;
            if (Match == null || Match.Id != id)
            {
                // A match this computer has not built yet; wait for a datagram that describes it.
                if (info == null || info.Id != id)
                    return;
                Build(director, info);
                if (!InMatch)
                    return;
            }
            NetSnapshot snapshot = Slot(reader);
            if (snapshot == null)
                return;
            SnapshotsReceived++;
            if (snapshot.Tick >= newestTick)
            {
                if (snapshot.Tick > newestTick || newest == null)
                    newestAt = Time.unscaledTime;
                newestTick = snapshot.Tick;
                newestScale = snapshot.TimeScale;
                newest = snapshot;
            }
            int events = reader.Byte();
            for (int i = 0; i < events && reader.Ok; i++)
            {
                NetEvent e = NetEvent.Read(reader);
                if (!reader.Ok || unchecked((int)(e.Sequence - lastEvent)) <= 0)
                    continue;
                lastEvent = e.Sequence;
                pending.Add(e);
            }
            if (pending.Count > 128)
                pending.RemoveRange(0, pending.Count - 128);
        }

        // Reads a snapshot into the buffer: replaces the same step if it came again, else the oldest one.
        // Snapshots are recycled through a spare, so a steady stream allocates nothing.
        private NetSnapshot Slot(NetReader source)
        {
            NetSnapshot incoming = spare;
            if (!incoming.Read(source) || incoming.BodyCount != bodies.Length || incoming.FighterCount != fighters.Length)
                return null;
            int target = -1;
            for (int i = 0; i < ring.Length; i++)
                if (ring[i].Tick == incoming.Tick)
                    target = i;
            if (target < 0)
            {
                target = 0;
                for (int i = 1; i < ring.Length; i++)
                    if (ring[i].Tick < ring[target].Tick)
                        target = i;
                // Older than everything kept: it would never be shown.
                if (ring[target].Tick != int.MinValue && incoming.Tick < ring[target].Tick)
                    return null;
            }
            spare = ring[target];
            ring[target] = incoming;
            count = Mathf.Min(count + 1, ring.Length);
            return incoming;
        }

        private void Build(MatchDirector director, NetMatchInfo info)
        {
            // Devices first: the director hands them to the arena for rumble.
            UseSeats(info.Seats);
            Arena built = director.BuildMirror(info);
            Rigidbody[] list = built.NetBodies;
            if (list.Length != info.BodyCount || built.NetBodyHash() != info.BodyHash)
            {
                Fail("Las dos computadoras tienen versiones distintas de GangFight (los escenarios no coinciden). Compila la misma versión en ambas.");
                director.LeaveMirror();
                return;
            }
            Match = info;
            arena = built;
            bodies = list;
            fighters = new Fighter[info.Fighters];
            cores = new int[info.Fighters];
            for (int i = 0; i < fighters.Length; i++)
            {
                fighters[i] = built.Get(i);
                cores[i] = Array.IndexOf(list, fighters[i].BodyAt(0));
            }
            for (int i = 0; i < ring.Length; i++)
                ring[i].Tick = int.MinValue;
            count = 0;
            newestTick = int.MinValue;
            newest = null;
            playTick = -1;
            pending.Clear();
            Debug.Log($"GANGFIGHT_NET client: pelea {info.Id} en {info.Stage}, {info.Fighters} luchadores, {bodies.Length} cuerpos");
        }

        // Stops showing the match; the director brings back the menus.
        private void Leave(MatchDirector director)
        {
            Match = null;
            arena = null;
            bodies = null;
            fighters = Array.Empty<Fighter>();
            pending.Clear();
            director.LeaveMirror();
        }

        // Builds one local device per seat the host gave this computer, like the host does for its own seats.
        private void UseSeats(MatchDirector.Seat[] seats)
        {
            string key = "";
            foreach (int seat in OwnSeats(seats))
                key += $"{seat}:{seats[seat].Remote};";
            if (key == sendersKey)
                return;
            sendersKey = key;
            senders.Clear();
            int keyboards = 0, pads = 0, splitKeyboards = 0;
            foreach (int seat in OwnSeats(seats))
                if (seats[seat].Remote == MatchDirector.SeatKind.Keyboard)
                    keyboards++;
            foreach (int seat in OwnSeats(seats))
            {
                CommandQueue source = seats[seat].Remote switch
                {
                    MatchDirector.SeatKind.KeyboardLeft => new KeyboardCommands(KeyboardLayout.Left),
                    MatchDirector.SeatKind.KeyboardRight => new KeyboardCommands(KeyboardLayout.Right),
                    MatchDirector.SeatKind.Gamepad => new GamepadCommands(pads < Gamepad.all.Count ? Gamepad.all[pads++] : null),
                    // Two people on this keyboard split it in halves, as on the host.
                    _ => new KeyboardCommands(keyboards > 1 ? splitKeyboards++ == 0 ? KeyboardLayout.Left : KeyboardLayout.Right : KeyboardLayout.Full)
                };
                senders.Add(new RemoteSender(seat, source));
            }
        }

        // A pad seat whose pad is not connected (it was plugged in late, or dropped out) takes a pad that no other
        // seat on this computer uses. A pad that comes back as the same device needs nothing: its seat still has it.
        private void BindPads()
        {
            foreach (RemoteSender sender in senders)
            {
                if (sender.Source is not GamepadCommands { Connected: false } commands)
                    continue;
                foreach (Gamepad pad in Gamepad.all)
                    if (!PadInUse(pad))
                    {
                        commands.Rebind(pad);
                        break;
                    }
            }
        }

        private bool PadInUse(Gamepad pad)
        {
            foreach (RemoteSender sender in senders)
                if (sender.Source is GamepadCommands commands && commands.Device == pad)
                    return true;
            return false;
        }

        // The local device for a seat, so the director can rumble this computer's gamepads.
        public CommandQueue SourceFor(int seat)
        {
            foreach (RemoteSender sender in senders)
                if (sender.Seat == seat)
                    return sender.Source;
            return null;
        }

        public KeyboardLayout? KeyboardOf(int seat) =>
            SourceFor(seat) is KeyboardCommands keyboard ? keyboard.Layout : null;

        private void SendInput(float now)
        {
            BindPads();
            // Sample every frame so no tap is missed; send at most 120 times a second (10 in the menus).
            foreach (RemoteSender sender in senders)
            {
                if (script != null)
                    sender.Count(script.Next(Time.unscaledDeltaTime));
                else
                    sender.Sample();
            }
            if (now - lastInput < (InMatch ? 1 / 120f : .1f))
                return;
            lastInput = now;
            writer.Start(NetProtocol.Input);
            writer.UInt(nonce);
            writer.UInt(++inputNumber);
            writer.Int(Match?.Id ?? -1);
            writer.UInt(lastEvent);
            writer.Byte((byte)senders.Count);
            foreach (RemoteSender sender in senders)
                sender.Write(writer);
            link.Send(writer, Server);
        }

        // ---------- Showing the host's match ----------

        private void Play(MatchDirector director)
        {
            if (newest == null)
                return;
            float now = Time.unscaledTime, dt = Time.unscaledDeltaTime;
            // Where the host probably is now, from the newest snapshot and the time since it arrived.
            float hostNow = newestTick + Mathf.Min((now - newestAt) * NetProtocol.TickRate * newestScale, 2);
            float target = hostNow - delay;
            if (playTick < 0 || Mathf.Abs(target - playTick) > 25)
                playTick = target;
            else
            {
                playTick += dt * NetProtocol.TickRate * newestScale;
                // Drift toward the target over about half a second, so speed changes stay invisible.
                playTick += (target - playTick) * Mathf.Clamp01(dt * 2);
            }
            // Caught up with the newest snapshot at normal speed: the network is jittery, so buffer more.
            if (playTick > newestTick && newestScale > .5f && now - starvedAt > .5f)
            {
                delay = Mathf.Min(MaxDelay, delay + 1);
                starvedAt = now;
            }
            else if (delay > MinDelay && now - starvedAt > 8)
            {
                delay = Mathf.Max(MinDelay, delay - .5f);
                starvedAt = now - 6;
            }
            playTick = Mathf.Min(playTick, newestTick);

            NetSnapshot a = null, b = null;
            foreach (NetSnapshot s in ring)
            {
                if (s.Tick == int.MinValue)
                    continue;
                if (s.Tick <= playTick && (a == null || s.Tick > a.Tick))
                    a = s;
                if (s.Tick > playTick && (b == null || s.Tick < b.Tick))
                    b = s;
            }
            if (a == null)
            {
                // Everything kept is newer than the playhead (it fell behind): jump to the oldest snapshot.
                a = b;
                b = null;
                playTick = a.Tick;
            }
            float t = b == null ? 0 : Mathf.Clamp01((playTick - a.Tick) / (b.Tick - a.Tick));
            if (Trace && a.Tick % 50 == 0 && a.Tick != tracedTick)
            {
                tracedTick = a.Tick;
                var line = new System.Text.StringBuilder($"GANGFIGHT_NET_POSE client tick={a.Tick}");
                for (int slot = 0; slot < fighters.Length; slot++)
                {
                    Vector3 p = cores[slot] >= 0 ? a.Positions[cores[slot]] : Vector3.zero;
                    line.Append(FormattableString.Invariant($" s{slot}=({p.x:F4},{p.y:F4},{p.z:F4})"));
                }
                Debug.Log(line.ToString());
            }
            Show(a, b, t, dt);
            director.ApplyMirror(a, b, t, newest);
            Fire();
        }

        private void Show(NetSnapshot a, NetSnapshot b, float t, float dt)
        {
            for (int i = 0; i < bodies.Length; i++)
            {
                Rigidbody body = bodies[i];
                if (!body)
                    continue;
                Vector3 position = a.Positions[i];
                Quaternion rotation = a.Rotations[i];
                bool active = a.Active[i];
                if (b != null)
                {
                    Vector3 next = b.Positions[i];
                    // Round resets and relaunched props teleport: switch at the midpoint instead of sweeping across.
                    if ((next - position).sqrMagnitude > 2.25f || a.Active[i] != b.Active[i])
                    {
                        if (t >= .5f)
                        {
                            position = next;
                            rotation = b.Rotations[i];
                            active = b.Active[i];
                        }
                    }
                    else
                    {
                        position = Vector3.LerpUnclamped(position, next, t);
                        rotation = Quaternion.SlerpUnclamped(rotation, b.Rotations[i], t);
                    }
                }
                if (body.gameObject.activeSelf != active)
                    body.gameObject.SetActive(active);
                body.transform.SetPositionAndRotation(position, rotation);
                body.position = position;
                body.rotation = rotation;
            }
            for (int slot = 0; slot < fighters.Length; slot++)
            {
                NetFighter state = b == null ? a.Fighters[slot] : NetFighter.Blend(a.Fighters[slot], b.Fighters[slot], t);
                fighters[slot].Mirror(state);
            }
            float clock = b == null ? a.StageClock : Mathf.Lerp(a.StageClock, b.StageClock, t);
            arena.Stage.FollowHost(clock, dt * newestScale);
            arena.Pressure = a.Pressure;
            arena.ControlsLocked = a.ControlsLocked;
            arena.MirrorRules(a.Finished, a.Winner, a.Remaining);
        }

        // Hits, falls and grabs sound and spark when the playhead reaches them, in the order they happened.
        private void Fire()
        {
            int fired = 0;
            foreach (NetEvent e in pending)
            {
                if (e.Tick > playTick)
                    break;
                fired++;
                // Events far behind the playhead (after a stall) would only make a burst of noise.
                if (e.Tick >= playTick - NetProtocol.TickRate)
                    arena.Replay(e.Event);
            }
            if (fired > 0)
                pending.RemoveRange(0, fired);
        }

        public void Dispose()
        {
            if (State == Status.Connected)
            {
                writer.Start(NetProtocol.Bye);
                writer.UInt(nonce);
                link.Send(writer, Server);
            }
            link.Dispose();
        }
    }

    // Finds hosts on this computer's networks by broadcasting a question every second.
    internal sealed class NetDiscovery : IDisposable
    {
        internal sealed class Found
        {
            public IPEndPoint EndPoint;
            public uint Id;
            public bool Busy, VersionMatches;
            public float SeenAt;
        }

        private readonly NetLink link;
        private readonly NetReader reader = new();
        private readonly NetWriter writer = new();
        private readonly int port;
        private List<IPAddress> targets;
        private float nextProbe, targetsAt = -10;
        public readonly List<Found> Hosts = new();

        public NetDiscovery(int port)
        {
            this.port = port;
            try
            {
                link = new NetLink(0);
            }
            catch (SocketException)
            {
                link = null;
            }
        }

        public string Problem => link == null ? "No se pudo abrir la red en esta computadora." : link.Problem;

        public void Update()
        {
            if (link == null)
                return;
            float now = Time.unscaledTime;
            if (now >= nextProbe)
            {
                nextProbe = now + 1;
                if (now - targetsAt > 5)
                {
                    targets = NetLink.BroadcastAddresses();
                    targetsAt = now;
                }
                writer.Start(NetProtocol.Discover);
                foreach (IPAddress target in targets)
                    link.Send(writer, new IPEndPoint(target, port));
            }
            while (link.Receive(out ArraySegment<byte> data, out IPEndPoint sender))
            {
                if (reader.Begin(data) != NetProtocol.Offer)
                    continue;
                uint id = reader.UInt();
                bool busy = reader.Bool();
                if (!reader.Ok)
                    continue;
                Found found = Hosts.Find(h => h.Id == id);
                if (found == null)
                    Hosts.Add(found = new Found { Id = id, EndPoint = sender });
                // The same host answers through several networks; prefer its address on a real network over loopback.
                else if (IPAddress.IsLoopback(found.EndPoint.Address) && !IPAddress.IsLoopback(sender.Address))
                    found.EndPoint = sender;
                found.Busy = busy;
                found.VersionMatches = reader.VersionMatches;
                found.SeenAt = now;
            }
            Hosts.RemoveAll(h => now - h.SeenAt > 3.5f);
        }

        public void Dispose() => link?.Dispose();
    }
}
