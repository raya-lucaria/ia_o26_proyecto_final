using System;
using System.Collections.Generic;
using System.Linq;
using System.Net;
using System.Net.Sockets;
using UnityEngine;

namespace GangFight
{
    // Network play: hosting a match for another computer, or joining one and showing the host's match.
    internal sealed partial class MatchDirector
    {
        private NetHost host;
        private NetClient client;
        private NetDiscovery discovery;
        private int netPort = NetProtocol.Port;
        private bool scriptedPad, startWhenConnected, hostWasConnected;
        private string notice;
        private float noticeUntil, mirrorFade, addressesAt = -10, nextNetTrace;
        private List<string> addresses = new();

        internal bool InMenu => State is Phase.Title or Phase.Setup or Phase.Controls or Phase.Network;
        internal bool Hosting => host != null;
        internal bool HostConnected => host != null && host.Connected;
        internal string HostPeer => host?.PeerAddress;
        internal NetClient Client => client;
        internal NetDiscovery Discovery => discovery;
        // This computer joined a match and is showing it: no local physics, controls go to the host.
        internal bool Mirroring => client != null && client.InMatch;
        // The joining computer's own menu during a match (the host owns the real pause).
        internal bool ClientMenu { get; set; }
        // The interface is taking a typed address, so single-key shortcuts stay quiet.
        internal bool TypingAddress { get; set; }
        internal string JoinAddress = "";
        internal int NetPort => netPort;

        // A short message for the network screens, such as a lost connection.
        internal string Notice => Time.unscaledTime < noticeUntil ? notice : null;

        private void Tell(string message)
        {
            notice = message;
            noticeUntil = Time.unscaledTime + 7;
            Debug.Log($"GANGFIGHT_NET {message}");
        }

        // This computer's addresses, refreshed every few seconds (joining a hotspot changes them).
        internal IReadOnlyList<string> LocalAddresses
        {
            get
            {
                if (Time.unscaledTime - addressesAt > 3)
                {
                    addressesAt = Time.unscaledTime;
                    addresses = NetLink.LocalAddresses().Select(a => a.ToString()).ToList();
                }
                return addresses;
            }
        }

        // --gf-host, --gf-join IP and --gf-port N from the command line. Returns the screen to open.
        private string BeginNetwork(string screen)
        {
            string port = RunOptions.Read(args, "--gf-port");
            if (port != null)
                netPort = Mathf.Clamp(int.Parse(port), 1, 65535);
            scriptedPad = Array.IndexOf(args, "--gf-net-script") >= 0;
            try
            {
                JoinAddress = PlayerPrefs.GetString("gangfight.net.ip", "");
            }
            catch (Exception)
            {
                JoinAddress = "";
            }
            if (Array.IndexOf(args, "--gf-host") >= 0 && HostNetwork())
            {
                // A direct match with seats for the other computer waits in the setup until it connects.
                if (screen == "match" && Seats.Any(seat => seat.Kind == SeatKind.Remote))
                {
                    startWhenConnected = true;
                    return "setup";
                }
                return screen == "title" ? "setup" : screen;
            }
            DropRemoteSeats();
            string join = RunOptions.Read(args, "--gf-join");
            if (join == null)
                return screen;
            if (NetLink.TryParse(join, netPort, out IPEndPoint server))
                JoinNetwork(server);
            else
                Tell($"Dirección inválida: {join}");
            return "network";
        }

        // Without a host, seats meant for another computer become CPUs.
        private void DropRemoteSeats()
        {
            for (int i = 0; i < Seats.Length; i++)
                if (Seats[i].Kind == SeatKind.Remote)
                    Seats[i] = new Seat { Kind = SeatKind.Cpu, Level = 2, Look = Seats[i].Look };
        }

        internal void OpenNetwork()
        {
            State = Phase.Network;
            Confirm();
        }

        internal bool HostNetwork()
        {
            if (host != null)
                return true;
            LeaveNetwork();
            try
            {
                host = new NetHost(netPort);
            }
            catch (SocketException)
            {
                Tell($"No se pudo abrir el puerto {netPort}: ¿hay otra copia de GangFight creando partida en esta computadora?");
                return false;
            }
            hostWasConnected = false;
            // The other computer must keep getting snapshots even if this window loses focus.
            Application.runInBackground = true;
            Debug.Log($"GANGFIGHT_NET host: esperando en el puerto {host.Port} · IP {string.Join(", ", LocalAddresses)}");
            return true;
        }

        internal void StopHosting()
        {
            host?.Dispose();
            host = null;
            startWhenConnected = false;
            DropRemoteSeats();
            Confirm();
        }

        internal void JoinNetwork(IPEndPoint server)
        {
            if (host != null)
                return;
            LeaveNetwork();
            try
            {
                client = new NetClient(server, scriptedPad);
            }
            catch (SocketException)
            {
                Tell("No se pudo abrir la red en esta computadora.");
                return;
            }
            JoinAddress = server.Address.ToString();
            // Keep sending controls and showing the match even if this window loses focus.
            Application.runInBackground = true;
            try
            {
                PlayerPrefs.SetString("gangfight.net.ip", JoinAddress);
            }
            catch (Exception)
            {
                // Remembering the address is only a convenience.
            }
            State = Phase.Network;
            Debug.Log($"GANGFIGHT_NET client: conectando a {server}");
        }

        // Disconnects a joining computer and brings back the network screen.
        internal void LeaveNetwork(string reason = null)
        {
            if (client != null)
            {
                bool mirroring = Mirroring;
                client.Dispose();
                client = null;
                if (mirroring)
                    LeaveMirror();
            }
            ClientMenu = false;
            if (reason != null)
                Tell(reason);
        }

        private void UpdateNetwork()
        {
            if (host != null)
            {
                host.Update(this);
                bool connected = host.Connected;
                if (connected != hostWasConnected)
                {
                    hostWasConnected = connected;
                    Tell(connected ? $"Se conectó la otra computadora ({host.PeerAddress})." : "Se desconectó la otra computadora.");
                    sound.Play(sound.Click, .7f, connected ? 1.4f : .7f, 0);
                    if (connected)
                        SeatOtherComputer();
                }
                if (startWhenConnected && connected && State == Phase.Setup && pendingAction == null)
                {
                    startWhenConnected = false;
                    Transition(StartMatch);
                }
            }
            if (client != null)
            {
                client.Update(this);
                if (client.State == NetClient.Status.Failed)
                    LeaveNetwork(client.Problem);
                else if (client.Connected && !Mirroring && client.HasLobby)
                    FollowLobby();
            }
            // Look for hosts only while the network screen is open and this computer is neither hosting nor joined.
            bool searching = State == Phase.Network && host == null && client == null;
            if (searching && discovery == null)
                discovery = new NetDiscovery(netPort);
            else if (!searching && discovery != null)
            {
                discovery.Dispose();
                discovery = null;
            }
            discovery?.Update();
            TraceNetwork();
        }

        // --gf-trace: one line a second about the connection, for tests and for diagnosing a bad network.
        private void TraceNetwork()
        {
            if (Time.unscaledTime < nextNetTrace || Array.IndexOf(args, "--gf-trace") < 0 || host == null && client == null)
                return;
            nextNetTrace = Time.unscaledTime + 1;
            if (host != null)
            {
                host.Trace = true;
                string remote = string.Join(",", Enumerable.Range(0, 4).Where(i => Seats[i].Kind == SeatKind.Remote)
                    .Select(i => $"J{i + 1}:{host.Seat(i).Received}"));
                Debug.Log($"GANGFIGHT_NET host t={Time.unscaledTime:F1} connected={host.Connected} peer={host.PeerAddress} tick={host.Tick} " +
                    $"phase={State} sent={host.SnapshotsSent} inputs={host.InputsReceived} remote=[{remote}]");
            }
            if (client != null)
            {
                client.Trace = true;
                NetSnapshot newest = client.Newest;
                Debug.Log($"GANGFIGHT_NET client t={Time.unscaledTime:F1} state={client.State} match={client.Match?.Id} " +
                    $"snapshots={client.SnapshotsReceived} newest={newest?.Tick} play={client.PlayTick:F1} " +
                    $"lag={(newest != null ? newest.Tick - client.PlayTick : 0):F1} buffer={client.Delay:F1} phase={State} timer={Timer:F1} scale={Time.timeScale:F2}");
            }
        }

        // When the other computer connects and no seat is meant for it yet, give it the first CPU or empty seat.
        private void SeatOtherComputer()
        {
            if (!InMenu || Seats.Any(seat => seat.Kind == SeatKind.Remote))
                return;
            int seat = Array.FindIndex(Seats, s => s.Kind is SeatKind.Cpu or SeatKind.Empty);
            if (seat >= 0)
                Seats[seat] = new Seat { Kind = SeatKind.Remote, Remote = SeatKind.Keyboard, Level = 2, Look = Seats[seat].Look };
        }

        // The joining computer shows the host's stage behind its waiting screen.
        private void FollowLobby()
        {
            int index = Array.IndexOf(Stage.Ids, client.HostStage);
            if (index < 0 || index == StageIndex || pendingAction != null || State != Phase.Network)
                return;
            StageIndex = index;
            Transition(() =>
            {
                if (InMenu && !Mirroring)
                    ShowAttract();
            }, true);
        }

        internal void AfterPhysicsStep() => host?.AfterStep(this);

        private NetMatchInfo Describe(RunOptions options, List<int> cast)
        {
            var info = new NetMatchInfo
            {
                Stage = options.Stage,
                Seed = options.Seed,
                Fighters = options.Fighters,
                RoundsToWin = RoundsToWin,
                HalfSize = options.HalfSize,
                SpawnRadius = options.SpawnRadius,
                FanStrength = options.FanStrength,
                ThrowMultiplier = options.ThrowMultiplier
            };
            for (int i = 0; i < info.Fighters; i++)
            {
                info.Palettes[i] = cast[i];
                info.SeatOfSlot[i] = SeatOfSlot[i];
            }
            Array.Copy(Seats, info.Seats, Seats.Length);
            return info;
        }

        // ---------- Joining computer: showing the host's match ----------

        // Builds the same arena the host built. Nobody steers its fighters here: snapshots place every body.
        internal Arena BuildMirror(NetMatchInfo info)
        {
            StageIndex = Math.Max(0, Array.IndexOf(Stage.Ids, info.Stage));
            Array.Copy(info.Seats, Seats, Seats.Length);
            for (int i = 0; i < SeatOfSlot.Length; i++)
                SeatOfSlot[i] = i < info.Fighters ? info.SeatOfSlot[i] : i;
            RoundsToWin = info.RoundsToWin;
            RunOptions options = Options(Enumerable.Repeat("passive", info.Fighters).ToArray(), true);
            options.Stage = info.Stage;
            options.Seed = info.Seed;
            options.HalfSize = info.HalfSize;
            options.SpawnRadius = info.SpawnRadius;
            options.FanStrength = info.FanStrength;
            options.ThrowMultiplier = info.ThrowMultiplier;
            // This computer's own devices stay here only to rumble; their controls travel to the host.
            humans = new ICommandSource[info.Fighters];
            for (int slot = 0; slot < info.Fighters; slot++)
                humans[slot] = client?.SourceFor(info.SeatOfSlot[slot]);
            int[] cast = info.Palettes.Take(info.Fighters).ToArray();
            UseArena(new Arena(game.transform, Vector3.zero, options, 0, null, null, null, cast, CostumesFor(cast)));
            rig.Orbit = false;
            Scores = new int[info.Fighters];
            Knockouts = new int[info.Fighters];
            Ejections = new int[info.Fighters];
            Champion = -1;
            RoundWinner = -2;
            MatchRound = 0;
            Paused = ClientMenu = slowMotion = false;
            hitstopUntil = 0;
            State = Phase.Countdown;
            Timer = 0;
            Arena.ControlsLocked = true;
            Smoothing.Exact = true;
            return Arena;
        }

        // The host went back to its menus (or the connection ended): show the waiting screen again.
        internal void LeaveMirror()
        {
            Smoothing.Exact = false;
            Paused = ClientMenu = slowMotion = false;
            hitstopUntil = 0;
            Time.timeScale = baseScale;
            humans = null;
            ShowAttract();
            State = Phase.Network;
        }

        // Copies the host's match flow at the playhead and plays the sounds its transitions make on the host.
        internal void ApplyMirror(NetSnapshot a, NetSnapshot b, float t, NetSnapshot newest)
        {
            Phase previous = State;
            float before = Timer;
            if (a.Phase is Phase.Countdown or Phase.Fight or Phase.RoundOver or Phase.Results)
                State = a.Phase;
            Timer = b != null && b.Phase == a.Phase ? Mathf.Lerp(a.Timer, b.Timer, t) : a.Timer;
            // Pause shows at once; everything else waits for the playhead.
            Paused = newest.Paused;
            MatchRound = a.MatchRound;
            RoundWinner = a.RoundWinner;
            Champion = a.Champion;
            RoundsToWin = a.RoundsToWin;
            for (int slot = 0; slot < Scores.Length && slot < a.FighterCount; slot++)
            {
                Scores[slot] = a.Scores[slot];
                Knockouts[slot] = a.Knockouts[slot];
                Ejections[slot] = a.Ejections[slot];
            }
            mirrorFade = a.Fade;
            Time.timeScale = Paused ? 0 : a.TimeScale;

            if (State == Phase.Countdown && previous == Phase.Countdown)
            {
                int was = Mathf.FloorToInt(before / .8f), now = Mathf.FloorToInt(Timer / .8f);
                if (now != was && now <= 2)
                    sound.Play(sound.Beep, .6f, 1, 0);
            }
            else if (State == Phase.Fight && previous == Phase.Countdown)
                sound.Play(sound.Go, .7f, 1, 0);
            if (State == Phase.Fight && previous == Phase.Fight && before < SuddenDeathAt && Timer >= SuddenDeathAt)
                sound.Play(sound.Go, .6f, .7f, 0);
            if (State == Phase.RoundOver && previous == Phase.Fight)
            {
                if (RoundWinner >= 0 && RoundWinner < Arena.Count)
                    effects.Confetti(Arena.Get(RoundWinner).Position);
                sound.Play(sound.Bell, .6f, 1, 0);
                sound.Play(sound.Cheer, .45f, 1, .05f);
            }
            if (State == Phase.Results && previous == Phase.RoundOver)
            {
                if (Champion >= 0 && Champion < Arena.Count)
                    effects.Confetti(Arena.Get(Champion).Position);
                sound.Play(sound.Cheer, .7f, 1.05f, 0);
            }
        }

        private void UpdateMirror()
        {
            Fade = Mathf.Max(mirrorFade, transitionFade);
            rig.Intro = State == Phase.Countdown ? 1 - Mathf.Clamp01(Timer / 2.1f) : 0;
        }

        private void OnDestroy()
        {
            client?.Dispose();
            client = null;
            host?.Dispose();
            host = null;
            discovery?.Dispose();
            discovery = null;
            Smoothing.Exact = false;
        }
    }
}
