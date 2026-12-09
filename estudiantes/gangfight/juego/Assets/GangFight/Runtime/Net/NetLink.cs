using System;
using System.Collections.Generic;
using System.Net;
using System.Net.NetworkInformation;
using System.Net.Sockets;

namespace GangFight
{
    // A non-blocking UDP socket polled from the main thread, so no other thread ever touches the game.
    internal sealed class NetLink : IDisposable
    {
        private readonly Socket socket;
        private readonly byte[] buffer = new byte[65536];
        private EndPoint from = new IPEndPoint(IPAddress.Any, 0);

        // The last send failure, as something a person can act on, or null.
        public string Problem { get; private set; }
        public int Port => ((IPEndPoint)socket.LocalEndPoint).Port;

        // Port 0 takes any free port, which is what a joining computer needs.
        public NetLink(int port)
        {
            socket = new Socket(AddressFamily.InterNetwork, SocketType.Dgram, ProtocolType.Udp);
            try
            {
                socket.EnableBroadcast = true;
                socket.Blocking = false;
                socket.ReceiveBufferSize = 1 << 18;
                socket.SendBufferSize = 1 << 18;
                socket.Bind(new IPEndPoint(IPAddress.Any, port));
            }
            catch
            {
                socket.Dispose();
                throw;
            }
        }

        // The next waiting datagram, or false when none is left.
        public bool Receive(out ArraySegment<byte> data, out IPEndPoint sender)
        {
            data = default;
            sender = null;
            for (int attempts = 0; attempts < 64; attempts++)
            {
                try
                {
                    if (socket.Available <= 0)
                        return false;
                    int count = socket.ReceiveFrom(buffer, ref from);
                    var source = (IPEndPoint)from;
                    sender = new IPEndPoint(source.Address, source.Port);
                    data = new ArraySegment<byte>(buffer, 0, count);
                    return true;
                }
                catch (SocketException error) when (error.SocketErrorCode == SocketError.WouldBlock)
                {
                    return false;
                }
                catch (SocketException)
                {
                    // An ICMP error from an earlier send (the other side closed): skip it and keep reading.
                }
                catch (ObjectDisposedException)
                {
                    return false;
                }
            }
            return false;
        }

        public bool Send(NetWriter message, IPEndPoint to) => Send(message.Buffer, message.Length, to);

        public bool Send(byte[] data, int length, IPEndPoint to)
        {
            try
            {
                socket.SendTo(data, 0, length, SocketFlags.None, to);
                Problem = null;
                return true;
            }
            catch (SocketException error)
            {
                Problem = Explain(error.SocketErrorCode);
                return false;
            }
            catch (ObjectDisposedException)
            {
                return false;
            }
        }

        private static string Explain(SocketError code) => code switch
        {
            // macOS answers this way when the app has no Local Network permission.
            SocketError.HostUnreachable or SocketError.AccessDenied =>
                "macOS no deja que GangFight use la red local: actívalo en Ajustes del Sistema › Privacidad y seguridad › Red local.",
            SocketError.NetworkUnreachable or SocketError.NetworkDown => "Esta computadora no está conectada a ninguna red.",
            SocketError.WouldBlock or SocketError.NoBufferSpaceAvailable => null,
            _ => $"Error de red: {code}."
        };

        public void Dispose()
        {
            try
            {
                socket.Close();
            }
            catch (SocketException)
            {
            }
        }

        // ---------- Addresses ----------

        // This computer's IPv4 addresses on its networks: private LAN addresses first, self-assigned 169.254 last.
        public static List<IPAddress> LocalAddresses()
        {
            var result = new List<IPAddress>();
            foreach (var (address, _) in Interfaces())
                if (!result.Contains(address))
                    result.Add(address);
            result.Sort((a, b) => Rank(a).CompareTo(Rank(b)));
            return result;
        }

        // Where a discovery broadcast can reach: every network's broadcast address, plus this computer itself.
        public static List<IPAddress> BroadcastAddresses()
        {
            var result = new List<IPAddress> { IPAddress.Broadcast, IPAddress.Loopback };
            foreach (var (address, mask) in Interfaces())
            {
                byte[] bytes = address.GetAddressBytes();
                byte[] maskBytes = mask?.GetAddressBytes();
                // Without a usable mask, assume the usual /24 of home networks and hotspots.
                if (maskBytes == null || maskBytes.Length != 4 || maskBytes[0] == 0)
                    maskBytes = bytes[0] == 169 && bytes[1] == 254 ? new byte[] { 255, 255, 0, 0 } : new byte[] { 255, 255, 255, 0 };
                var broadcast = new byte[4];
                for (int i = 0; i < 4; i++)
                    broadcast[i] = (byte)(bytes[i] | ~maskBytes[i]);
                var target = new IPAddress(broadcast);
                if (!result.Contains(target))
                    result.Add(target);
            }
            return result;
        }

        private static IEnumerable<(IPAddress address, IPAddress mask)> Interfaces()
        {
            var found = new List<(IPAddress, IPAddress)>();
            try
            {
                foreach (NetworkInterface adapter in NetworkInterface.GetAllNetworkInterfaces())
                {
                    if (adapter.NetworkInterfaceType == NetworkInterfaceType.Loopback ||
                        adapter.OperationalStatus is OperationalStatus.Down or OperationalStatus.NotPresent)
                        continue;
                    foreach (UnicastIPAddressInformation info in adapter.GetIPProperties().UnicastAddresses)
                    {
                        if (info.Address.AddressFamily != AddressFamily.InterNetwork || IPAddress.IsLoopback(info.Address))
                            continue;
                        IPAddress mask = null;
                        try
                        {
                            mask = info.IPv4Mask;
                        }
                        catch (Exception)
                        {
                            // Some platforms do not report the mask; BroadcastAddresses assumes one.
                        }
                        found.Add((info.Address, mask));
                    }
                }
            }
            catch (Exception)
            {
                // No interface list on this platform: the screen then shows no address.
            }
            return found;
        }

        private static int Rank(IPAddress address)
        {
            byte[] b = address.GetAddressBytes();
            if (b[0] == 192 && b[1] == 168 || b[0] == 10 || b[0] == 172 && b[1] >= 16 && b[1] < 32)
                return 0;
            return b[0] == 169 && b[1] == 254 ? 2 : 1;
        }

        // Accepts "192.168.1.8" or "192.168.1.8:47777".
        public static bool TryParse(string text, int defaultPort, out IPEndPoint endPoint)
        {
            endPoint = null;
            if (string.IsNullOrWhiteSpace(text))
                return false;
            text = text.Trim();
            int port = defaultPort;
            int colon = text.LastIndexOf(':');
            if (colon > 0 && text.IndexOf(':') == colon)
            {
                if (!int.TryParse(text.Substring(colon + 1), out port) || port <= 0 || port > 65535)
                    return false;
                text = text.Substring(0, colon);
            }
            // Only dotted IPv4 with four parts: "10.1" would otherwise parse as 10.0.0.1.
            if (text.Split('.').Length != 4 || !IPAddress.TryParse(text, out IPAddress address) ||
                address.AddressFamily != AddressFamily.InterNetwork)
                return false;
            endPoint = new IPEndPoint(address, port);
            return true;
        }
    }
}
