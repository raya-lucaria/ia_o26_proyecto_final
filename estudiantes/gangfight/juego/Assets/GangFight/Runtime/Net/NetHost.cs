using System;
using System.Collections.Generic;
using System.Net;
using UnityEngine;

namespace GangFight
{
    // The hosting computer: runs the real match, answers discovery, takes one other computer's controls for
    // its seats and streams every physics step back to it.
    internal sealed class NetHost : IDisposable
    {
        private sealed class Peer
        {
            public IPEndPoint EndPoint;
            public uint Nonce;
            public float LastHeard;
            public int AckedMatch = -1;
            public uint AckedEvent;
        }

        private const int MaxEventsPerDatagram = 40;
        private readonly NetLink link;
        private readonly NetReader reader = new();
        private readonly NetWriter writer = new();
        private readonly RemoteCommands[] seats = new RemoteCommands[4];
        private readonly List<NetEvent> events = new();
        private readonly byte[] presses = new byte[RemotePad.ButtonCount], releases = new byte[RemotePad.ButtonCount];
        private readonly uint id = (uint)new System.Random().Next();
        private Peer peer;
        private uint nextEvent = 1;
        private int tick, matchId;
        private NetMatchInfo info;
        private Arena arena;
        private Rigidbody[] bodies;
        private float lastSnapshot = -1, lastLobby = -1, lastUpdate = -1;

        public NetHost(int port) => link = new NetLink(port);

        // --gf-trace: log the fighters' positions every 50 steps, to compare with the joining computer's log.
        public bool Trace;

        public int Port => link.Port;
        public bool Connected => peer != null && Time.unscaledTime - peer.LastHeard < NetProtocol.Timeout;
        public string PeerAddress => peer?.EndPoint.Address.ToString();
        public string Problem => link.Problem;
        public int Tick => tick;
        // Counts for tests and the trace.
        public int SnapshotsSent { get; private set; }
        public int InputsReceived { get; private set; }

        public RemoteCommands Seat(int seat) => seats[seat] ??= new RemoteCommands(() => Connected);

        // A new match on screen: remember its bodies and record its events for the other computer.
        public void Watch(Arena next, NetMatchInfo description)
        {
            if (arena != null)
                arena.Happened -= Record;
            arena = next;
            info = description;
            info.Id = ++matchId;
            bodies = next.NetBodies;
            info.BodyCount = bodies.Length;
            info.BodyHash = next.NetBodyHash();
            events.Clear();
            if (peer != null)
                peer.AckedEvent = nextEvent - 1;
            next.Happened += Record;
        }

        private bool Streaming(MatchDirector director) =>
            arena != null && director.Arena == arena && !director.InMenu;

        private void Record(ArenaEvent e)
        {
            if (peer == null)
                return;
            // Events fire inside a physics step; the snapshot that step produces carries tick + 1.
            events.Add(new NetEvent(nextEvent++, tick + 1, e));
            if (events.Count > 256)
                events.RemoveRange(0, events.Count - 256);
        }

        // Called after every physics step of the play session.
        public void AfterStep(MatchDirector director)
        {
            tick++;
            if (Connected && Streaming(director))
            {
                SendSnapshot(director);
                if (Trace && tick % 50 == 0)
                {
                    var line = new System.Text.StringBuilder($"GANGFIGHT_NET_POSE host tick={tick}");
                    for (int slot = 0; slot < arena.Count; slot++)
                    {
                        Vector3 p = arena.Get(slot).Position;
                        line.Append(FormattableString.Invariant($" s{slot}=({p.x:F4},{p.y:F4},{p.z:F4})"));
                    }
                    Debug.Log(line.ToString());
                }
            }
        }

        // Called every frame: read the other computer, and keep it informed while paused or in the menus.
        public void Update(MatchDirector director)
        {
            // While this computer was frozen nothing could be read: that time is not the other computer's silence.
            float frame = Time.unscaledTime;
            if (lastUpdate >= 0 && frame - lastUpdate > NetProtocol.Stall && peer != null)
                peer.LastHeard += frame - lastUpdate;
            lastUpdate = frame;
            Receive();
            if (arena != null && director.Arena != arena)
            {
                arena.Happened -= Record;
                arena = null;
                info = null;
                bodies = null;
            }
            if (!Connected)
                return;
            float now = Time.unscaledTime;
            if (Streaming(director))
            {
                // Paused or frozen by a heavy hit, no physics step runs: repeat the last state as a heartbeat.
                if (now - lastSnapshot > .1f)
                    SendSnapshot(director);
            }
            else if (now - lastLobby > .2f)
                SendLobby(director);
        }

        private void Receive()
        {
            while (link.Receive(out ArraySegment<byte> data, out IPEndPoint sender))
            {
                byte type = reader.Begin(data);
                switch (type)
                {
                    case NetProtocol.Discover:
                        Offer(sender);
                        break;
                    case NetProtocol.Hello:
                        Greet(sender);
                        break;
                    case NetProtocol.Input when reader.Ok:
                        TakeInput(sender);
                        break;
                    case NetProtocol.Bye when reader.Ok:
                        if (peer != null && reader.UInt() == peer.Nonce && sender.Equals(peer.EndPoint))
                            peer = null;
                        break;
                }
            }
        }

        private void Offer(IPEndPoint to)
        {
            writer.Start(NetProtocol.Offer);
            writer.UInt(id);
            writer.Bool(Connected);
            link.Send(writer, to);
        }

        private void Greet(IPEndPoint sender)
        {
            uint nonce = reader.UInt();
            if (!reader.Ok)
                return;
            string refusal = null;
            if (!reader.VersionMatches)
                refusal = "Las dos computadoras tienen versiones distintas de GangFight. Compila la misma versión en ambas.";
            else if (Connected && !sender.Equals(peer.EndPoint) && nonce != peer.Nonce)
                refusal = "Esa partida ya tiene otra computadora conectada.";
            if (refusal == null && (peer == null || peer.Nonce != nonce))
            {
                // A new connection (or the same computer joining again): start its controls from scratch.
                peer = new Peer { EndPoint = sender, Nonce = nonce, AckedEvent = nextEvent - 1 };
                foreach (RemoteCommands seat in seats)
                    seat?.Restart();
                events.Clear();
                Debug.Log($"GANGFIGHT_NET host: se conectó {sender}");
            }
            if (refusal == null)
            {
                peer.EndPoint = sender;
                peer.LastHeard = Time.unscaledTime;
            }
            writer.Start(NetProtocol.Welcome);
            writer.UInt(nonce);
            writer.Bool(refusal == null);
            writer.String(refusal ?? "");
            link.Send(writer, sender);
        }

        private void TakeInput(IPEndPoint sender)
        {
            uint nonce = reader.UInt();
            if (peer == null || nonce != peer.Nonce)
                return;
            uint number = reader.UInt();
            int ackedMatch = reader.Int();
            uint ackedEvent = reader.UInt();
            int count = reader.Byte();
            if (!reader.Ok || count > 4)
                return;
            peer.EndPoint = sender;
            peer.LastHeard = Time.unscaledTime;
            peer.AckedMatch = ackedMatch;
            if (unchecked((int)(ackedEvent - peer.AckedEvent)) > 0)
                peer.AckedEvent = ackedEvent;
            for (int i = 0; i < count; i++)
            {
                int seat = reader.Byte();
                int x = reader.SByte(), z = reader.SByte();
                byte held = reader.Byte();
                int flags = reader.Byte();
                for (int b = 0; b < presses.Length; b++)
                    presses[b] = reader.Byte();
                for (int b = 0; b < releases.Length; b++)
                    releases[b] = reader.Byte();
                if (!reader.Ok || seat > 3)
                    return;
                Seat(seat).Receive(number, x, z, held, (flags & 1) != 0, (flags & 2) != 0, presses, releases);
            }
            InputsReceived++;
            uint acked = peer.AckedEvent;
            events.RemoveAll(e => unchecked((int)(e.Sequence - acked)) <= 0);
        }

        private void SendSnapshot(MatchDirector director)
        {
            lastSnapshot = Time.unscaledTime;
            writer.Start(NetProtocol.Snapshot);
            writer.UInt(peer.Nonce);
            writer.Int(info.Id);
            // The description rides along until the other computer confirms it built this match.
            bool describe = peer.AckedMatch != info.Id;
            writer.Bool(describe);
            if (describe)
                info.Write(writer);
            NetSnapshot.Write(writer, tick, director, arena, bodies);
            int count = Mathf.Min(events.Count, MaxEventsPerDatagram);
            writer.Byte((byte)count);
            for (int i = 0; i < count; i++)
                events[i].Write(writer);
            if (link.Send(writer, peer.EndPoint))
                SnapshotsSent++;
        }

        private void SendLobby(MatchDirector director)
        {
            lastLobby = Time.unscaledTime;
            writer.Start(NetProtocol.Lobby);
            writer.UInt(peer.Nonce);
            writer.Byte((byte)director.State);
            writer.String(director.StageId);
            writer.Byte((byte)director.RoundsToWin);
            foreach (MatchDirector.Seat seat in director.Seats)
                NetSeats.Write(writer, seat);
            link.Send(writer, peer.EndPoint);
        }

        public void Dispose()
        {
            if (arena != null)
                arena.Happened -= Record;
            link.Dispose();
        }
    }
}
