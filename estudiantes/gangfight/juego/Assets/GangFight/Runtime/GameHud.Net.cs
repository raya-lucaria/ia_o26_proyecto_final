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
        private Text netTitle, netInfo, netStatus, netLobby, setupNet, pauseNote, resultsNote, matchNotice;
        private Piece netLobbyBack, netInfoPlate, netStatusPlate, setupNetPlate, matchNoticePlate;
        private HintBar netHints;
        private readonly Piece[] netButtons = new Piece[NetRows];
        private readonly List<(string label, Action action)> netEntries = new();
        private Piece[] clientButtons;
        private RectTransform clientSign;
        private float clientOpenedAt;
        private bool clientWasOpen;
        private int netRow, clientChoice;
        private bool addressPrefilled;

        private static readonly string[] ClientItems = { "SEGUIR JUGANDO", "MÚSICA: SÍ", "PANTALLA COMPLETA", "SALIR DE LA PARTIDA" };

        private void BuildNetwork()
        {
            networkScreen = Stretch("Red", root).gameObject;
            Transform t = networkScreen.transform;
            netTitle = Heading(t, new Vector2(.5f, 1), new Vector2(0, -96), new Vector2(1700, 140), "JUGAR EN RED", 100, Paper, 14);
            netTitle.rectTransform.localRotation = Quaternion.Euler(0, 0, -1.5f);
            Piece note = Sheet(t, new Vector2(.5f, 1), new Vector2(0, -196), new Vector2(1060, 46), Ink, plain, 0, 6, 0, "Nota");
            note.Drop.effectColor = Hot;
            Label(note.Rect, new Vector2(.5f, .5f), new Vector2(0, 1), new Vector2(1040, 46),
                "Las dos computadoras deben estar en el mismo Wi-Fi o en el hotspot de un celular.", 24, Paper);
            // The waiting room of a joining computer: what the host is preparing, on a taped sheet.
            netLobbyBack = Sheet(t, new Vector2(.5f, 1), new Vector2(0, -486), new Vector2(1120, 470), Paper, plain, 3, 12, -.5f, "Sala");
            Tape(netLobbyBack.Rect, new Vector2(0, 1), new Vector2(50, 0), -22);
            Tape(netLobbyBack.Rect, new Vector2(1, 1), new Vector2(-50, 0), 22);
            netLobby = Label(netLobbyBack.Rect, new Vector2(.5f, .5f), Vector2.zero, new Vector2(1040, 430), "", 30, Ink, TextAnchor.MiddleLeft);
            netLobby.lineSpacing = 1.15f;
            for (int i = 0; i < NetRows; i++)
            {
                int row = i;
                netButtons[i] = Ticket(t, new Vector2(.5f, 1), new Vector2(0, -306 - i * 96), new Vector2(1000, 80), "", 36, () =>
                {
                    netRow = row;
                    ActivateNetRow();
                }, i % 2 == 0 ? -.6f : .6f);
            }
            netInfoPlate = Sheet(t, new Vector2(.5f, 0), new Vector2(0, 208), new Vector2(900, 58), Ink, plain, 0, 7, 0, "Tu IP");
            netInfoPlate.Drop.effectColor = Hot;
            netInfo = Label(netInfoPlate.Rect, new Vector2(.5f, .5f), new Vector2(0, 1), new Vector2(1700, 58), "", 30, Sun);
            netInfo.horizontalOverflow = HorizontalWrapMode.Overflow;
            netStatusPlate = Sheet(t, new Vector2(.5f, 0), new Vector2(0, 132), new Vector2(900, 56), Hot, plain, 3, 6, 0, "Aviso");
            netStatus = Label(netStatusPlate.Rect, new Vector2(.5f, .5f), new Vector2(0, 1), new Vector2(1700, 56), "", 26, Paper);
            netStatus.horizontalOverflow = HorizontalWrapMode.Overflow;
            netHints = Hints(t, new Vector2(.5f, 0), new Vector2(0, 50), 24, Paper, plate: true);
            Enter(netTitle.rectTransform, networkScreen, new Vector2(0, 320), 0);
            Enter(note.Rect, networkScreen, new Vector2(-1400, 0), .1f);
        }

        // Pieces added to the other screens: the hosting line in the setup and the joining computer's menus.
        private void BuildNetworkExtras()
        {
            setupNetPlate = Sheet(setupScreen.transform, new Vector2(.5f, 1), new Vector2(270, -60), new Vector2(1320, 44), Ink, plain, 0, 6, 0, "En red");
            setupNetPlate.Drop.effectColor = Hot;
            setupNet = Label(setupNetPlate.Rect, new Vector2(.5f, .5f), new Vector2(0, 1), new Vector2(1300, 44), "", 24, Sun);
            setupNet.horizontalOverflow = HorizontalWrapMode.Overflow;
            pauseNote = Label(pauseLayer.transform, new Vector2(.5f, 1), new Vector2(0, -340), new Vector2(1400, 56),
                "La otra computadora pausó la pelea", 40, Sun, TextAnchor.MiddleCenter, 2.5f, display);
            resultsNote = Label(resultsLayer.transform, new Vector2(.5f, 1), new Vector2(0, -862), new Vector2(1200, 50),
                "La otra computadora elige revancha o menú", 28, Paper, TextAnchor.MiddleCenter, 2);
            // Connection news during a match, such as the other computer leaving.
            matchNoticePlate = Sheet(matchScreen.transform, new Vector2(.5f, 1), new Vector2(0, -128), new Vector2(900, 48), Ink, plain, 0, 6, 0, "Noticia");
            matchNoticePlate.Drop.effectColor = Hot;
            matchNotice = Label(matchNoticePlate.Rect, new Vector2(.5f, .5f), new Vector2(0, 1), new Vector2(1600, 48), "", 26, Sun);
            matchNotice.horizontalOverflow = HorizontalWrapMode.Overflow;

            clientLayer = Stretch("Menú en red", matchScreen.transform).gameObject;
            clientLayer.AddComponent<Image>().color = new Color(Scrim.r, Scrim.g, Scrim.b, .56f);
            clientSign = Node("Letrero", clientLayer.transform, new Vector2(.5f, 1), Vector2.zero, new Vector2(10, 10));
            Box(clientSign, new Vector2(.5f, .5f), new Vector2(-200, -60), new Vector2(5, 120), Ink, plain, "Cuerda");
            Box(clientSign, new Vector2(.5f, .5f), new Vector2(200, -60), new Vector2(5, 120), Ink, plain, "Cuerda");
            Piece board = Sheet(clientSign, new Vector2(.5f, .5f), new Vector2(0, -176), new Vector2(540, 150), Paper, plain, 4, 11, 0, "Tablero");
            Heading(board.Rect, new Vector2(.5f, .5f), new Vector2(-4, 8), new Vector2(520, 150), "EN RED", 120, Ink, 9, block: Cobalt);
            Label(clientLayer.transform, new Vector2(.5f, 1), new Vector2(0, -306), new Vector2(1400, 44),
                "La pelea sigue mientras este menú está abierto", 26, Paper, TextAnchor.MiddleCenter, 1.5f);
            RectTransform options = Node("Opciones", clientLayer.transform, new Vector2(.5f, 1), Vector2.zero, new Vector2(10, 10));
            clientButtons = new Piece[ClientItems.Length];
            for (int i = 0; i < ClientItems.Length; i++)
            {
                int index = i;
                clientButtons[i] = Ticket(options, new Vector2(.5f, .5f), new Vector2(0, -396 - i * 84), new Vector2(520, 70), ClientItems[i], 36, () =>
                {
                    clientChoice = index;
                    ActivateClient();
                }, i % 2 == 0 ? -.8f : .8f);
            }
            Enter(clientSign, clientLayer, new Vector2(0, 340), 0);
            Enter(options, clientLayer, new Vector2(0, -700), .06f);
        }

        // An ink plate hugs its text: it is shown only with something to say and grows with the words.
        private static void Fit(Piece plate, Text label, string text, float padding = 60)
        {
            bool shown = !string.IsNullOrEmpty(text);
            if (plate.Rect.gameObject.activeSelf != shown)
                plate.Rect.gameObject.SetActive(shown);
            if (!shown || label.text == text)
                return;
            label.text = text;
            plate.Rect.sizeDelta = new Vector2(Mathf.Ceil(label.preferredWidth) + padding, plate.Rect.sizeDelta.y);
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
            Punch(netButtons[netRow]);
            netEntries[netRow].action();
        }

        private void RefreshNetwork(Scheme scheme)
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
            if (netLobbyBack.Rect.gameObject.activeSelf != lobby)
                netLobbyBack.Rect.gameObject.SetActive(lobby);
            for (int i = 0; i < NetRows; i++)
            {
                bool shown = i < netEntries.Count;
                if (netButtons[i].Rect.gameObject.activeSelf != shown)
                    netButtons[i].Rect.gameObject.SetActive(shown);
                if (!shown)
                    continue;
                Write(netButtons[i].Label, netEntries[i].label);
                // The waiting room leaves room for the seat list; its only button sits below it.
                netButtons[i].Home = new Vector2(0, lobby ? -790 : -306 - i * 96);
                Style(netButtons[i], i == netRow);
            }

            string mineText = director.LocalAddresses.Count > 0 ? string.Join("  ·  ", director.LocalAddresses) : "sin red";
            string problem = director.Notice ?? director.Discovery?.Problem;
            string info;
            if (director.Hosting)
            {
                Write(netTitle, "ERES LA ANFITRIONA");
                info = director.HostConnected
                    ? $"Conectada la otra computadora ({director.HostPeer}) · Tu IP: {mineText}"
                    : $"Tu IP: {mineText} · En la otra computadora entra a EN RED y escribe esta IP";
            }
            else if (client == null)
            {
                Write(netTitle, "JUGAR EN RED");
                info = $"Tu IP: {mineText}";
            }
            else if (!client.Connected)
            {
                Write(netTitle, "CONECTANDO…");
                info = $"Buscando la partida en {client.Server.Address}";
            }
            else
            {
                Write(netTitle, $"CONECTADA A {client.Server.Address}");
                info = client.HasLobby && client.HostPhase is MatchDirector.Phase.Setup
                    ? "La otra computadora está preparando la pelea…"
                    : "Esperando a que la otra computadora empiece la pelea…";
                Write(netLobby, LobbyText(client));
            }
            Fit(netInfoPlate, netInfo, info);
            Fit(netStatusPlate, netStatus, problem);
            string spec = client != null ? KeyOrPad(scheme, "[Enter] o [Esc] desconectar", "{South} o {East} desconectar")
                : director.Hosting ? KeyOrPad(scheme, "[Flechas] elegir      [Enter] aceptar      [Esc] volver", "{Dpad} elegir      {South} aceptar      {East} volver")
                : KeyOrPad(scheme, "[Flechas] elegir      [Enter] aceptar      escribe la IP con los números      [Esc] volver",
                    "{Dpad} elegir      {South} aceptar      {East} volver");
            SetHints(netHints, spec, scheme.Family);
        }

        private string LobbyText(NetClient client)
        {
            if (!client.HasLobby)
                return "Recibiendo la preparación…";
            var lines = new List<string>
            {
                $"<color=#2D5BE3>ESCENARIO</color>  {Stage.TitleOf(client.HostStage).ToUpperInvariant()}   ·   {client.HostRounds} RONDAS PARA GANAR",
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
                    lines.Add($"<color=#D6145F>J{i + 1} · TÚ</color>  {name} · {DeviceName(seat.Remote)}: {Keys(client, i, seat.Remote)}");
                }
                else if (seat.Kind == MatchDirector.SeatKind.Empty)
                    lines.Add($"<color=#8C8296>J{i + 1} · VACÍO</color>");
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
            if (!hosting)
            {
                Fit(setupNetPlate, setupNet, null);
                return;
            }
            string mine = director.LocalAddresses.Count > 0 ? director.LocalAddresses[0] : "sin red";
            int seat = Array.FindIndex(director.Seats, s => s.Kind == MatchDirector.SeatKind.Remote);
            Fit(setupNetPlate, setupNet, !director.HostConnected ? $"EN RED · esperando a la otra computadora · tu IP: {mine}"
                : seat >= 0 ? $"EN RED · conectada la otra computadora ({director.HostPeer}) · juega como J{seat + 1}"
                : $"EN RED · conectada la otra computadora ({director.HostPeer}) · cambia un lugar a EN RED para ella");
            Tint(setupNet, director.HostConnected ? Sun : Muted);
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
            Punch(clientButtons[clientChoice]);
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
            Fit(matchNoticePlate, matchNotice, director.Hosting || mirroring ? director.Notice : null);
            bool menu = mirroring && director.ClientMenu;
            if (menu && !clientWasOpen)
                clientOpenedAt = Time.unscaledTime;
            clientWasOpen = menu;
            Show(clientLayer, menu);
            if (menu)
            {
                // The sign swings after it drops, like the pause's.
                float since = Time.unscaledTime - clientOpenedAt;
                clientSign.localRotation = Quaternion.Euler(0, 0, 7 * Mathf.Exp(-2.6f * since) * Mathf.Sin(9 * since) + Mathf.Sin(Time.unscaledTime * 1.3f) * .6f);
                Write(clientButtons[1].Label, director.MusicOn ? "MÚSICA: SÍ" : "MÚSICA: NO");
                Write(clientButtons[2].Label, UnityEngine.Screen.fullScreen ? "VENTANA" : "PANTALLA COMPLETA");
                for (int i = 0; i < clientButtons.Length; i++)
                    Style(clientButtons[i], i == clientChoice);
            }
            // The host's pause shows here without its buttons: only the host can choose.
            pauseNote.enabled = mirroring;
            foreach (Piece button in pauseButtons)
                if (button.Rect.gameObject.activeSelf == mirroring)
                    button.Rect.gameObject.SetActive(!mirroring);
            resultsNote.enabled = mirroring;
            foreach (Piece button in resultButtons)
                if (button.Rect.gameObject.activeSelf == mirroring)
                    button.Rect.gameObject.SetActive(!mirroring);
        }
    }
}
