using System;
using System.Collections.Generic;
using System.Net;
using UnityEngine;
using UnityEngine.InputSystem;
using UnityEngine.UI;

namespace GangFight
{
    // Network screens: host or join, the waiting room of a joining computer, and the bits of the match
    // interface that change when the match runs on the other computer.
    internal sealed partial class GameHud
    {
        private const int NetRows = 5;
        private GameObject networkScreen, clientLayer;
        private Text netTitle, netInfo, netStatus, netLobby, netHint, setupNet, pauseNote, resultsNote, matchNotice;
        private Image netLobbyBack;
        private readonly (Image back, Text label)[] netButtons = new (Image, Text)[NetRows];
        private readonly List<(string label, Action action)> netEntries = new();
        private (Image back, Text label)[] clientButtons;
        private int netRow, clientChoice;
        private bool addressPrefilled;

        private static readonly string[] ClientItems = { "SEGUIR JUGANDO", "MÚSICA: SÍ", "PANTALLA COMPLETA", "SALIR DE LA PARTIDA" };

        private void BuildNetwork()
        {
            networkScreen = Stretch("Red", root).gameObject;
            Transform t = networkScreen.transform;
            netTitle = Label(t, new Vector2(.5f, 1), new Vector2(0, -80), new Vector2(1600, 90), "JUGAR EN RED", 66, TextColor, TextAnchor.MiddleCenter, 4);
            Label(t, new Vector2(.5f, 1), new Vector2(0, -150), new Vector2(1600, 40),
                "Las dos computadoras deben estar en el mismo Wi-Fi o en el hotspot de un celular.", 26, Muted, TextAnchor.MiddleCenter, 1.5f);
            netLobbyBack = Box(t, new Vector2(.5f, 1), new Vector2(0, -470), new Vector2(1120, 480), Panel);
            netLobby = Label(netLobbyBack.transform, new Vector2(.5f, .5f), Vector2.zero, new Vector2(1040, 440), "", 30, TextColor, TextAnchor.MiddleLeft, 1.5f);
            netLobby.lineSpacing = 1.15f;
            for (int i = 0; i < NetRows; i++)
            {
                int row = i;
                netButtons[i] = Button(t, new Vector2(.5f, 1), new Vector2(0, -290 - i * 96), new Vector2(980, 80), "", 32, () =>
                {
                    netRow = row;
                    ActivateNetRow();
                });
                netButtons[i].label.resizeTextForBestFit = true;
                netButtons[i].label.resizeTextMinSize = 18;
                netButtons[i].label.resizeTextMaxSize = 32;
            }
            netInfo = Label(t, new Vector2(.5f, 0), new Vector2(0, 200), new Vector2(1700, 50), "", 30, Gold, TextAnchor.MiddleCenter, 2);
            netStatus = Label(t, new Vector2(.5f, 0), new Vector2(0, 135), new Vector2(1700, 70), "", 26, Pink, TextAnchor.MiddleCenter, 1.5f);
            netHint = Label(t, new Vector2(.5f, 0), new Vector2(0, 50), new Vector2(1700, 40), "", 24, Muted, TextAnchor.MiddleCenter, 1.5f);
        }

        // Pieces added to the other screens: the hosting line in the setup and the joining computer's menus.
        private void BuildNetworkExtras()
        {
            setupNet = Label(setupScreen.transform, new Vector2(.5f, 0), new Vector2(0, 112), new Vector2(1760, 44), "", 26, Gold, TextAnchor.MiddleCenter, 1.5f);
            pauseNote = Label(pauseLayer.transform, new Vector2(.5f, 1), new Vector2(0, -330), new Vector2(1400, 50),
                "La otra computadora pausó la pelea", 32, Gold, TextAnchor.MiddleCenter, 2);
            resultsNote = Label(resultsLayer.transform, new Vector2(.5f, 1), new Vector2(0, -765), new Vector2(1200, 50),
                "La otra computadora elige revancha o menú", 28, Muted, TextAnchor.MiddleCenter, 1.5f);
            // Connection news during a match, such as the other computer leaving.
            matchNotice = Label(matchScreen.transform, new Vector2(.5f, 1), new Vector2(0, -112), new Vector2(1500, 44), "", 28, Gold,
                TextAnchor.MiddleCenter, 2);

            clientLayer = Stretch("Menú en red", matchScreen.transform).gameObject;
            var dim = clientLayer.AddComponent<Image>();
            dim.color = new Color(.03f, .02f, .06f, .55f);
            Label(clientLayer.transform, new Vector2(.5f, 1), new Vector2(0, -230), new Vector2(1200, 110), "EN RED", 90, TextColor, TextAnchor.MiddleCenter, 5);
            Label(clientLayer.transform, new Vector2(.5f, 1), new Vector2(0, -310), new Vector2(1400, 44),
                "La pelea sigue mientras este menú está abierto", 26, Muted, TextAnchor.MiddleCenter, 1.5f);
            clientButtons = new (Image, Text)[ClientItems.Length];
            for (int i = 0; i < ClientItems.Length; i++)
            {
                int index = i;
                clientButtons[i] = Button(clientLayer.transform, new Vector2(.5f, 1), new Vector2(0, -400 - i * 86), new Vector2(520, 72), ClientItems[i], 30, () =>
                {
                    clientChoice = index;
                    ActivateClient();
                });
            }
        }

        // ---------- Network screen ----------

        private bool OnAddressRow => !director.Hosting && director.Client == null && netRow == 1;

        private void NetworkInput(Vector2Int nav)
        {
            ListNetworkEntries();
            director.TypingAddress = OnAddressRow;
            if (OnAddressRow)
            {
                foreach (char c in Input.inputString)
                {
                    if (c == '\b')
                    {
                        if (director.JoinAddress.Length > 0)
                            director.JoinAddress = director.JoinAddress.Substring(0, director.JoinAddress.Length - 1);
                    }
                    else if ((char.IsDigit(c) || c == '.' || c == ':') && director.JoinAddress.Length < 21)
                        director.JoinAddress += c;
                }
            }
            if (nav.y != 0 && netEntries.Count > 0)
                netRow = (netRow - nav.y + netEntries.Count) % netEntries.Count;
            netRow = Mathf.Clamp(netRow, 0, Mathf.Max(0, netEntries.Count - 1));
            // Backspace edits the address here, so only Esc (or B) goes back.
            bool back = Input.GetKeyDown(KeyCode.Escape);
            foreach (Gamepad pad in Gamepad.all)
                back |= pad.buttonEast.wasPressedThisFrame;
            if (back)
            {
                if (director.Client != null)
                    director.LeaveNetwork();
                else
                    director.ToTitle();
            }
            else if (MenuInput.Confirm())
                ActivateNetRow();
        }

        private void ListNetworkEntries()
        {
            netEntries.Clear();
            NetClient client = director.Client;
            if (director.Hosting)
            {
                netEntries.Add(("PREPARAR LA PELEA", director.OpenSetup));
                netEntries.Add(("DEJAR DE SER ANFITRIONA", director.StopHosting));
            }
            else if (client != null)
                netEntries.Add((client.Connected ? "DESCONECTAR" : "CANCELAR", () => director.LeaveNetwork()));
            else
            {
                netEntries.Add(("CREAR PARTIDA · ESTA COMPUTADORA ES LA ANFITRIONA", () =>
                {
                    if (director.HostNetwork())
                        director.OpenSetup();
                }));
                bool typing = netRow == 1;
                string cursor = typing && Mathf.Repeat(Time.unscaledTime, 1) < .5f ? "|" : " ";
                string typed = director.JoinAddress.Length > 0 || typing ? director.JoinAddress + cursor : "escribe aquí la IP de la otra";
                netEntries.Add(($"UNIRME A LA IP: {typed}", JoinTyped));
                if (director.Discovery != null)
                    foreach (NetDiscovery.Found found in director.Discovery.Hosts)
                    {
                        if (netEntries.Count >= NetRows)
                            break;
                        IPEndPoint where = found.EndPoint;
                        string state = !found.VersionMatches ? " (OTRA VERSIÓN)" : found.Busy ? " (OCUPADA)" : "";
                        netEntries.Add(($"UNIRME A LA PARTIDA EN {where.Address}{state}", () => director.JoinNetwork(where)));
                    }
            }
        }

        private void JoinTyped()
        {
            if (NetLink.TryParse(director.JoinAddress, director.NetPort, out IPEndPoint server))
                director.JoinNetwork(server);
            else
                netRow = 1;
        }

        private void ActivateNetRow()
        {
            ListNetworkEntries();
            if (netRow < 0 || netRow >= netEntries.Count)
                return;
            director.Confirm();
            netEntries[netRow].action();
        }

        private void RefreshNetwork()
        {
            if (!addressPrefilled)
            {
                // Start the address with this network's prefix: the other computer is usually on the same one.
                addressPrefilled = true;
                if (director.JoinAddress.Length == 0 && director.LocalAddresses.Count > 0)
                {
                    string mine = director.LocalAddresses[0];
                    director.JoinAddress = mine.Substring(0, mine.LastIndexOf('.') + 1);
                }
            }
            ListNetworkEntries();
            NetClient client = director.Client;
            bool lobby = client != null && client.Connected;
            netLobbyBack.gameObject.SetActive(lobby);
            for (int i = 0; i < NetRows; i++)
            {
                bool shown = i < netEntries.Count;
                if (netButtons[i].back.gameObject.activeSelf != shown)
                    netButtons[i].back.gameObject.SetActive(shown);
                if (!shown)
                    continue;
                netButtons[i].label.text = netEntries[i].label;
                netButtons[i].back.color = Highlight(i == netRow);
                // The waiting room leaves room for the seat list; its only button sits below it.
                netButtons[i].back.rectTransform.anchoredPosition = new Vector2(0, lobby ? -770 : -290 - i * 96);
            }

            string mineText = director.LocalAddresses.Count > 0 ? string.Join("  ·  ", director.LocalAddresses) : "sin red";
            string problem = director.Notice ?? director.Discovery?.Problem;
            if (director.Hosting)
            {
                netTitle.text = "ERES LA ANFITRIONA";
                netInfo.text = director.HostConnected
                    ? $"Conectada la otra computadora ({director.HostPeer}) · Tu IP: {mineText}"
                    : $"Tu IP: {mineText} · En la otra computadora entra a EN RED y escribe esta IP";
            }
            else if (client == null)
            {
                netTitle.text = "JUGAR EN RED";
                netInfo.text = $"Tu IP: {mineText}";
            }
            else if (!client.Connected)
            {
                netTitle.text = "CONECTANDO…";
                netInfo.text = $"Buscando la partida en {client.Server.Address}";
            }
            else
            {
                netTitle.text = $"CONECTADA A {client.Server.Address}";
                netInfo.text = client.HasLobby && client.HostPhase is MatchDirector.Phase.Setup
                    ? "La otra computadora está preparando la pelea…"
                    : "Esperando a que la otra computadora empiece la pelea…";
                netLobby.text = LobbyText(client);
            }
            netStatus.text = problem ?? "";
            netHint.text = client != null ? "Enter o Esc: desconectar"
                : director.Hosting ? "Flechas: elegir · Enter: aceptar · Esc: volver"
                : "Flechas: elegir · Enter: aceptar · Escribe la IP con los números del teclado · Esc: volver";
        }

        private string LobbyText(NetClient client)
        {
            if (!client.HasLobby)
                return "Recibiendo la preparación…";
            var lines = new List<string>
            {
                $"<color=#FFC93C>ESCENARIO</color>  {Stage.TitleOf(client.HostStage).ToUpperInvariant()}   ·   {client.HostRounds} RONDAS PARA GANAR",
                ""
            };
            bool mine = false;
            for (int i = 0; i < client.HostSeats.Length; i++)
            {
                MatchDirector.Seat seat = client.HostSeats[i];
                string name = Palette.All[Mathf.Clamp(seat.Look, 0, Palette.All.Length - 1)].Name.ToUpperInvariant();
                if (seat.Kind == MatchDirector.SeatKind.Remote)
                {
                    mine = true;
                    lines.Add($"<color=#FF5A8A>J{i + 1} · TÚ</color>  {name} · {DeviceName(seat.Remote)}: {Keys(client, i, seat.Remote)}");
                }
                else if (seat.Kind == MatchDirector.SeatKind.Empty)
                    lines.Add($"<color=#8A84A0>J{i + 1} · VACÍO</color>");
                else
                    lines.Add($"J{i + 1} · {KindText(seat)}  {name}");
            }
            if (!mine)
                lines.Add("\nLa otra computadora todavía no te dio un lugar: en su preparación, cambia un lugar a EN RED.");
            return string.Join("\n", lines);
        }

        private static string DeviceName(MatchDirector.SeatKind device) => device switch
        {
            MatchDirector.SeatKind.KeyboardLeft => "mitad izquierda del teclado",
            MatchDirector.SeatKind.KeyboardRight => "mitad derecha del teclado",
            MatchDirector.SeatKind.Gamepad => "mando",
            _ => "teclado"
        };

        private static string Keys(NetClient client, int seat, MatchDirector.SeatKind device)
        {
            if (device == MatchDirector.SeatKind.Gamepad)
                return "gatillos · A X Y B · RB o LB";
            return client.KeyboardOf(seat) switch
            {
                KeyboardLayout.Left => "WASD · Q E R F C X · Espacio",
                KeyboardLayout.Right => "Flechas · J L I K , . · Shift",
                _ => "WASD · J L I K , E · Espacio"
            };
        }

        // The seat kind as the setup cards name it.
        internal static string KindText(MatchDirector.Seat seat) => seat.Kind switch
        {
            MatchDirector.SeatKind.Empty => "VACÍO",
            MatchDirector.SeatKind.Cpu when seat.Role != null => FighterAgent.IsModelRole(seat.Role) ? MatchDirector.ModelName(seat.Role).ToUpperInvariant()
                : MatchDirector.MiniZeroName(seat.Role) is { } zero ? zero.ToUpperInvariant()
                : MatchDirector.GeneticName(seat.Role) is { } genetic ? genetic.ToUpperInvariant() : "BOT " + seat.Role.ToUpperInvariant(),
            MatchDirector.SeatKind.Cpu => seat.Level switch { 1 => "CPU FÁCIL", 3 => "CPU DIFÍCIL", _ => "CPU NORMAL" },
            MatchDirector.SeatKind.Keyboard => "TECLADO",
            MatchDirector.SeatKind.KeyboardLeft => "TECLADO IZQ.",
            MatchDirector.SeatKind.KeyboardRight => "TECLADO DER.",
            MatchDirector.SeatKind.Remote => seat.Remote switch
            {
                MatchDirector.SeatKind.KeyboardLeft => "EN RED · TECLADO IZQ.",
                MatchDirector.SeatKind.KeyboardRight => "EN RED · TECLADO DER.",
                MatchDirector.SeatKind.Gamepad => "EN RED · MANDO",
                _ => "EN RED · TECLADO"
            },
            // A pad seat names its pad (DUALSENSE, XBOX) once one has joined it.
            _ => seat.Device != null ? Pads.NameOf(seat.Device).ToUpperInvariant() : "MANDO"
        };

        private static string RemoteHint(MatchDirector.Seat seat) => seat.Remote switch
        {
            MatchDirector.SeatKind.KeyboardLeft => "Mitad izq. · otra compu",
            MatchDirector.SeatKind.KeyboardRight => "Mitad der. · otra compu",
            MatchDirector.SeatKind.Gamepad => "Mando · otra compu",
            _ => "Teclado · otra compu"
        };

        private void RefreshSetupNetwork()
        {
            bool hosting = director.Hosting;
            setupNet.enabled = hosting;
            if (!hosting)
                return;
            string mine = director.LocalAddresses.Count > 0 ? director.LocalAddresses[0] : "sin red";
            int seat = Array.FindIndex(director.Seats, s => s.Kind == MatchDirector.SeatKind.Remote);
            setupNet.text = !director.HostConnected ? $"EN RED · esperando a la otra computadora · tu IP: {mine}"
                : seat >= 0 ? $"EN RED · conectada la otra computadora ({director.HostPeer}) · juega como J{seat + 1}"
                : $"EN RED · conectada la otra computadora ({director.HostPeer}) · cambia un lugar a EN RED para ella";
            setupNet.color = director.HostConnected ? Gold : Muted;
        }

        // ---------- Joining computer during a match ----------

        private void ClientMenuInput(Vector2Int nav)
        {
            if (!director.ClientMenu)
            {
                clientChoice = 0;
                return;
            }
            if (nav.y != 0)
                clientChoice = (clientChoice - nav.y + ClientItems.Length) % ClientItems.Length;
            // B/Circle closes the menu. Start/Options and Esc toggle it in the director, so they do not also pick the
            // highlighted item.
            if (MenuInput.Back(escape: false))
                director.ClientMenu = false;
            else if (MenuInput.Confirm(start: false))
                ActivateClient();
        }

        private void ActivateClient()
        {
            switch (clientChoice)
            {
                case 0:
                    director.ClientMenu = false;
                    break;
                case 1:
                    director.ToggleMusic();
                    break;
                case 2:
                    director.ToggleFullscreen();
                    break;
                default:
                    director.ClientMenu = false;
                    director.LeaveNetwork("Saliste de la partida en red.");
                    break;
            }
        }

        private void RefreshMatchNetwork()
        {
            bool mirroring = director.Mirroring;
            string news = director.Hosting || mirroring ? director.Notice : null;
            matchNotice.enabled = news != null;
            if (news != null)
                matchNotice.text = news;
            Show(clientLayer, mirroring && director.ClientMenu);
            if (mirroring && director.ClientMenu)
            {
                clientButtons[1].label.text = director.MusicOn ? "MÚSICA: SÍ" : "MÚSICA: NO";
                clientButtons[2].label.text = UnityEngine.Screen.fullScreen ? "VENTANA" : "PANTALLA COMPLETA";
                for (int i = 0; i < clientButtons.Length; i++)
                    clientButtons[i].back.color = Highlight(i == clientChoice);
            }
            // The host's pause shows here without its buttons: only the host can choose.
            pauseNote.enabled = mirroring;
            foreach (var (back, _) in pauseButtons)
                if (back.gameObject.activeSelf == mirroring)
                    back.gameObject.SetActive(!mirroring);
            resultsNote.enabled = mirroring;
            foreach (var (back, _) in resultButtons)
                if (back.gameObject.activeSelf == mirroring)
                    back.gameObject.SetActive(!mirroring);
        }
    }
}
