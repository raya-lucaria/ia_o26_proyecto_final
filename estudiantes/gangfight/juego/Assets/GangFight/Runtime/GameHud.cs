using System;
using UnityEngine;
using UnityEngine.EventSystems;
using UnityEngine.InputSystem;
using UnityEngine.InputSystem.UI;
using UnityEngine.UI;

namespace GangFight
{
    // Game interface built with uGUI: title, fight setup, controls, player cards, name tags, banners, pause and
    // results, drawn as a printed fight poster (see GameHud.Style.cs). Keyboard and gamepad navigation run in Update;
    // buttons also take the mouse.
    internal sealed partial class GameHud : MonoBehaviour
    {
        private static readonly Rect FaceArea = new(.385f, .29f, .23f, .48f);
        private static readonly string[] TitleItems = { "JUGAR", "EN RED", "CONTROLES", "SALIR" };
        private static readonly string[] PauseItems = { "CONTINUAR", "REINICIAR RONDA", "MÚSICA: SÍ", "PANTALLA COMPLETA", "MENÚ DE PELEA", "SALIR DEL JUEGO" };
        private static readonly string[] ResultItems = { "REVANCHA", "MENÚ DE PELEA" };
        private static readonly string[] ScoreRows = { "RONDAS", "KO DADOS", "SACADOS" };

        // A seat of the lobby: a compact card under the stage that lifts when picked, flips when the seat fills or
        // empties, and grows into a dressing room (luchador, outfit color, dough tone) when its player presses A.
        private sealed class SeatCard
        {
            public Piece Sheet;
            public Image Band, Stripes, Outfit, Dough;
            public Text Kind, Number, Name;
            public GameObject Front, Dress;
            public Image[] DressMarks;
            public Text[] DressValues;
            public Image DressOutfit, DressDough;
            public readonly Spring Pop = new(1), Grow = new(0);
            public float FlipAt = -10;
            public bool WasEmpty;
            public int Look = -1;
        }

        // A fighter's card along the bottom of the match: portrait, stun ring, wins and state.
        private sealed class PlayerCard
        {
            public RectTransform Rect;
            public Vector2 Home;
            public Image Back, Band, Meter, Track, Disc;
            public RawImage Face;
            public Text Name, Controller;
            public Piece Badge;
            public GameObject Out;
            public Image[] Pips;
            public readonly Spring Pop = new(1);
            public float LastFlash;
        }

        private sealed class NameTag
        {
            public RectTransform Rect;
            public Image Back, Arrow;
            public Text Label;
        }

        // A column of the champion screen's box score.
        private sealed class ScoreChip
        {
            public Piece Sheet;
            public Image Band;
            public Text Name;
            public readonly Text[] Values = new Text[3];
        }

        private MatchDirector director;
        private Font font;
        private Sprite pill;
        private Canvas canvas;
        private RectTransform root;
        private GameObject titleScreen, setupScreen, controlsScreen, matchScreen, pauseLayer, resultsLayer;
        private Piece[] titleButtons, pauseButtons, resultButtons;
        private Piece stagePiece, roundsPiece, startButton;
        private Text stageName, stageBlurb, stageNumber, roundsValue;
        private Image[] stageArrows, roundStars;
        private Image startStripes, seatPointer;
        private readonly Spring stagePop = new(1);
        private int shownStage = -1;
        private SeatCard[] seats;
        private NameTag[] lobbyTags;
        private readonly HintBar[] dressHints = new HintBar[4];
        private readonly string[] lobbyTexts = new string[4];
        private readonly int[] lobbyTagKeys = { -1, -1, -1, -1 };
        // The seat whose dressing room is open (-1 for none) and its picked row.
        private int dressing = -1, dressRow;
        private Text stageLabel, roundLabel, banner;
        private const int TipCount = 5;
        private RectTransform bannerRoot, bannerMedal;
        private Piece bannerBand;
        private Image bannerBurst, bannerDisc;
        private RawImage bannerFace;
        private int bannerWinner = -9, bannerSize;
        private string bannerWinText = "";
        private PlayerCard[] cards;
        private NameTag[] tags;
        private RectTransform pauseSign;
        private float pauseOpenedAt;
        private bool wasPaused;
        private Image resultsRays, championDisc;
        private RawImage championFace;
        private Text championTitle, championName, championWho;
        private Image[] championStars;
        private ScoreChip[] chips;
        private int titleChoice, setupRow, pauseChoice, resultChoice;
        private int builtCards = -1;
        // Texts that only change with the arena or the round are rebuilt only then, to keep frames allocation-free.
        private Arena textArena;
        private int textRound = -1;
        private string[] names = new string[4], controllers = new string[4], tagTexts = new string[4], padless = new string[4];
        private readonly int[] koTenths = new int[4];
        // The pad each card was labeled with, so a pad that takes over a seat relabels it.
        private readonly Gamepad[] cardPads = new Gamepad[4];

        public void Connect(MatchDirector owner, Camera captureCamera)
        {
            director = owner;
            seated = director.PadSeated;
            Build(captureCamera);
            // --gf-dress N opens seat N's dressing room (1 to 4), to look at it.
            string dress = RunOptions.Read(Environment.GetCommandLineArgs(), "--gf-dress");
            if (dress != null && int.TryParse(dress, out int seat) && seat is >= 1 and <= 4)
            {
                setupRow = seat;
                dressing = seat - 1;
            }
        }

        // ---------- Input ----------
        private void Update()
        {
            if (director == null)
                return;
            Vector2Int nav = MenuInput.Direction();
            switch (director.State)
            {
                case MatchDirector.Phase.Title:
                {
                    // Up and down walk the menu; left and right do too.
                    int step = nav.y != 0 ? -nav.y : nav.x;
                    if (step != 0)
                        titleChoice = (titleChoice + step + TitleItems.Length) % TitleItems.Length;
                    if (MenuInput.Confirm())
                        // The pad that picks "JUGAR" plays as J1.
                        ActivateTitle(MenuInput.Pressing());
                    break;
                }
                case MatchDirector.Phase.Setup:
                {
                    // A on a pad that has no seat yet joins instead of acting on the menu.
                    Gamepad joining = MenuInput.Joining(seated);
                    if (joining != null)
                    {
                        director.JoinPad(joining);
                        break;
                    }
                    if (dressing >= 0)
                    {
                        DressInput(nav);
                        break;
                    }
                    if (nav.y != 0)
                        setupRow = Mathf.Clamp(setupRow - nav.y, 0, 6);
                    if (nav.x != 0)
                    {
                        if (setupRow == 0) director.ChangeStage(nav.x);
                        else if (setupRow <= 4) director.ChangeSeat(setupRow - 1, nav.x);
                        else if (setupRow == 5) director.ChangeRounds(nav.x);
                    }
                    if (MenuInput.Back())
                        director.ToTitle();
                    else if (MenuInput.Confirm())
                    {
                        if (setupRow == 6)
                            BeginFight();
                        else if (setupRow >= 1 && setupRow <= 4 && director.Seats[setupRow - 1].Kind != MatchDirector.SeatKind.Empty)
                        {
                            // A on a seat opens its dressing room.
                            dressing = setupRow - 1;
                            dressRow = 0;
                            director.Confirm();
                        }
                        else
                            setupRow = 6;
                    }
                    break;
                }
                case MatchDirector.Phase.Controls:
                    if (MenuInput.Back() || MenuInput.Confirm())
                        director.ToTitle();
                    break;
                case MatchDirector.Phase.Network:
                    NetworkInput(nav);
                    break;
                case MatchDirector.Phase.Results:
                    // On a joining computer the host decides between a rematch and the menu.
                    if (director.Mirroring)
                    {
                        ClientMenuInput(nav);
                        break;
                    }
                    if (nav.x != 0 || nav.y != 0)
                        resultChoice = (resultChoice + 1) % ResultItems.Length;
                    if (director.Timer > 1.2f && MenuInput.Confirm())
                        ActivateResult();
                    break;
                default:
                {
                    if (director.Mirroring)
                    {
                        ClientMenuInput(nav);
                        break;
                    }
                    if (!director.Paused)
                        break;
                    // After a pad dropped out, A on a free pad takes over its fighter (and does nothing else).
                    if (director.AnyPadMissing && director.ClaimPad(MenuInput.Joining(seated)))
                        break;
                    if (nav.y != 0)
                        pauseChoice = (pauseChoice - nav.y + PauseItems.Length) % PauseItems.Length;
                    // B/Circle leaves the pause like CONTINUAR. Esc and Start toggle it in the director.
                    if (MenuInput.Back(escape: false))
                    {
                        pauseChoice = 0;
                        director.TogglePause();
                    }
                    else if (MenuInput.Confirm(start: false))
                        ActivatePause();
                    break;
                }
            }
        }

        // In a dressing room: up and down pick the row, left and right change it, A or B closes it.
        private void DressInput(Vector2Int nav)
        {
            if (director.Seats[dressing].Kind == MatchDirector.SeatKind.Empty)
            {
                dressing = -1;
                return;
            }
            if (nav.y != 0)
                dressRow = Mathf.Clamp(dressRow - nav.y, 0, 2);
            if (nav.x != 0)
                Dress(dressing, dressRow, nav.x);
            if (MenuInput.Back() || MenuInput.Confirm())
            {
                dressing = -1;
                director.Confirm();
            }
        }

        private void BeginFight()
        {
            if (director.SetupProblem != null)
                return;
            Punch(startButton);
            director.Confirm();
            director.Transition(director.StartMatch);
        }

        private void ActivateTitle(Gamepad pad = null)
        {
            Punch(titleButtons[titleChoice]);
            if (titleChoice == 0) director.OpenSetupWith(pad);
            else if (titleChoice == 1) director.OpenNetwork();
            else if (titleChoice == 2) director.OpenControls();
            else director.Quit();
        }

        private void ActivatePause()
        {
            int choice = pauseChoice;
            Punch(pauseButtons[choice]);
            pauseChoice = 0;
            switch (choice)
            {
                case 0: director.TogglePause(); break;
                case 1: director.RestartRound(); break;
                case 2:
                    director.ToggleMusic();
                    pauseChoice = 2;
                    break;
                case 3:
                    director.ToggleFullscreen();
                    pauseChoice = 3;
                    break;
                case 4: director.Transition(director.ToMenu); break;
                default: director.Quit(); break;
            }
        }

        private void ActivateResult()
        {
            Punch(resultButtons[resultChoice]);
            director.Confirm();
            if (resultChoice == 0)
                director.Transition(director.StartMatch);
            else
                director.Transition(director.ToMenu);
        }

        // ---------- Construction ----------
        private void Build(Camera captureCamera)
        {
            LoadFonts();
            pill = RoundedSprite(32, 10);
            BuildGlyphSprites();
            BuildStyleSprites();

            var host = new GameObject("Interfaz");
            host.transform.SetParent(transform, false);
            canvas = host.AddComponent<Canvas>();
            if (captureCamera)
            {
                // Captures render the interface through the camera so it lands in the render texture.
                canvas.renderMode = RenderMode.ScreenSpaceCamera;
                canvas.worldCamera = captureCamera;
                canvas.planeDistance = .5f;
            }
            else
                canvas.renderMode = RenderMode.ScreenSpaceOverlay;
            canvas.sortingOrder = 10;
            var scaler = host.AddComponent<CanvasScaler>();
            scaler.uiScaleMode = CanvasScaler.ScaleMode.ScaleWithScreenSize;
            scaler.referenceResolution = new Vector2(1920, 1080);
            scaler.matchWidthOrHeight = 1;
            host.AddComponent<GraphicRaycaster>();
            root = (RectTransform)host.transform;
            if (!FindFirstObjectByType<EventSystem>())
            {
                var events = new GameObject("Eventos");
                events.transform.SetParent(transform, false);
                events.AddComponent<EventSystem>();
                events.AddComponent<InputSystemUIInputModule>();
            }

            BuildTitle();
            BuildSetup();
            BuildControls();
            BuildMatch();
            BuildNetwork();
            BuildNetworkExtras();
            BuildCurtain();
            // Screens start closed, so the first one slides in when it opens.
            foreach (GameObject screen in new[] { titleScreen, setupScreen, controlsScreen, networkScreen, matchScreen })
                screen.SetActive(false);
        }

        // Positions are in reference pixels from the anchor; y grows upward, so top anchors use negative y.
        private static RectTransform Node(string name, Transform parent, Vector2 anchor, Vector2 position, Vector2 size)
        {
            var node = new GameObject(name, typeof(RectTransform));
            var rect = (RectTransform)node.transform;
            rect.SetParent(parent, false);
            rect.anchorMin = rect.anchorMax = anchor;
            rect.pivot = new Vector2(.5f, .5f);
            rect.anchoredPosition = position;
            rect.sizeDelta = size;
            return rect;
        }

        private static RectTransform Stretch(string name, Transform parent)
        {
            var node = new GameObject(name, typeof(RectTransform));
            var rect = (RectTransform)node.transform;
            rect.SetParent(parent, false);
            rect.anchorMin = Vector2.zero;
            rect.anchorMax = Vector2.one;
            rect.offsetMin = rect.offsetMax = Vector2.zero;
            return rect;
        }

        private Image Box(Transform parent, Vector2 anchor, Vector2 position, Vector2 size, Color color, Sprite sprite = null, string name = "Panel")
        {
            var image = Node(name, parent, anchor, position, size).gameObject.AddComponent<Image>();
            image.sprite = sprite ? sprite : plain;
            image.type = Image.Type.Sliced;
            image.color = color;
            image.raycastTarget = false;
            return image;
        }

        // Text in the text face, or in `face`. An outline gives it a hard ink edge and shadow for reading over the stage.
        private Text Label(Transform parent, Vector2 anchor, Vector2 position, Vector2 size, string text, int fontSize, Color color,
            TextAnchor alignment = TextAnchor.MiddleCenter, float outline = 0, Font face = null)
        {
            var label = Node("Texto", parent, anchor, position, size).gameObject.AddComponent<Text>();
            label.font = face ? face : font;
            label.fontSize = fontSize;
            label.text = text;
            label.color = color;
            label.alignment = alignment;
            label.horizontalOverflow = HorizontalWrapMode.Wrap;
            label.verticalOverflow = VerticalWrapMode.Overflow;
            label.raycastTarget = false;
            if (outline > 0)
                Inked(label, outline, new Vector2(outline * .7f, -outline * 1.3f));
            return label;
        }

        // A square portrait window: an ink border, a colored ground with faint rays, and the face.
        private RawImage Face(Transform parent, Vector2 anchor, Vector2 position, float size, out Image border, out Image ground)
        {
            border = Box(parent, anchor, position, new Vector2(size + 12, size + 12), Ink, plain, "Marco");
            ground = Box(border.transform, new Vector2(.5f, .5f), Vector2.zero, new Vector2(size, size), Paper, plain, "Fondo");
            Icon(ground.transform, new Vector2(.5f, .5f), Vector2.zero, size, rays, new Color(1, 1, 1, .26f), "Rayos");
            var face = Node("Retrato", ground.transform, new Vector2(.5f, .5f), Vector2.zero, new Vector2(size, size)).gameObject.AddComponent<RawImage>();
            face.raycastTarget = false;
            return face;
        }

        // Every portrait the interface shows is read here, so a new way of drawing fighters changes only this method.
        private static Texture PortraitOf(int look, Expression expression, out Rect uv)
        {
            uv = FaceArea;
            return FighterLook.Masks(look)[(int)expression];
        }

        private static void ShowPortrait(RawImage image, int look, Expression expression)
        {
            Texture texture = PortraitOf(look, expression, out Rect uv);
            if (image.texture != texture)
                image.texture = texture;
            if (image.uvRect != uv)
                image.uvRect = uv;
        }

        // A row of stars for rounds won.
        private Image[] Stars(Transform parent, Vector2 anchor, Vector2 first, float size, float spacing)
        {
            var stars = new Image[9];
            for (int i = 0; i < stars.Length; i++)
            {
                stars[i] = Icon(parent, anchor, first + new Vector2(i * spacing, 0), size, star, Sun, "Estrella");
                var edge = stars[i].gameObject.AddComponent<Outline>();
                edge.effectColor = Ink;
                edge.effectDistance = new Vector2(1.4f, -1.4f);
            }
            return stars;
        }

        // Won rounds are yellow stars; the ones still to win are hollow.
        private static void FillStars(Image[] stars, int shown, int won)
        {
            for (int i = 0; i < stars.Length; i++)
            {
                bool visible = i < shown;
                if (stars[i].enabled != visible)
                    stars[i].enabled = visible;
                if (visible)
                    Tint(stars[i], i < won ? Sun : PaperDim);
            }
        }

        // The title draws only its menu: the game's name is written into the stage behind it (TitleSigns).
        private void BuildTitle()
        {
            titleScreen = Stretch("Título", root).gameObject;
            Transform t = titleScreen.transform;
            // A column of tickets on the left keeps the middle of the screen for the name and the fight.
            RectTransform column = Node("Menú", t, new Vector2(0, 0), new Vector2(250, 330), new Vector2(400, 460));
            titleButtons = new Piece[TitleItems.Length];
            for (int i = 0; i < TitleItems.Length; i++)
            {
                int index = i;
                titleButtons[i] = Ticket(column, new Vector2(.5f, .5f), new Vector2(i % 2 == 0 ? -6 : 6, 156 - i * 104), new Vector2(350, 86), TitleItems[i], 44, () =>
                {
                    titleChoice = index;
                    ActivateTitle();
                }, i % 2 == 0 ? -1.5f : 1.5f);
            }
            titleHints = Hints(t, new Vector2(.5f, 0), new Vector2(0, 52), 24, Paper, plate: true);
            Enter(column, titleScreen, new Vector2(-600, 0), .1f);
        }

        private const float SeatHeight = 196, DressHeight = 316, SeatBottom = -883;

        private void BuildSetup()
        {
            setupScreen = Stretch("Preparación", root).gameObject;
            Transform t = setupScreen.transform;
            const float column = 1320;

            // Names over the luchadores standing on the stage; the cards below cover the tags' feet, never the reverse.
            lobbyTags = new NameTag[4];
            for (int i = 0; i < 4; i++)
                lobbyTags[i] = Tag(t, 30, 40);

            // The stage: a poster strip with its number, name and blurb, and arrows to change it.
            stagePiece = Sheet(t, new Vector2(.5f, 1), new Vector2(0, -166), new Vector2(column, 130), Paper, name: "Escenario");
            Transform s = stagePiece.Rect;
            Piece number = Sheet(s, new Vector2(0, .5f), new Vector2(76, 0), new Vector2(104, 104), Ink, plain, 0, 0, -3, "Número");
            stageNumber = Label(number.Rect, new Vector2(.5f, .5f), new Vector2(-9, 5), new Vector2(86, 96), "1", 78, Sun,
                TextAnchor.MiddleCenter, 0, display);
            Label(number.Rect, new Vector2(1, 0), new Vector2(-20, 20), new Vector2(46, 28), "/" + Stage.Ids.Length, 23, Paper,
                TextAnchor.MiddleCenter, 0, display);
            Label(s, new Vector2(0, 1), new Vector2(152 + 430, -22), new Vector2(860, 26), "ESCENARIO", 20, InkSoft, TextAnchor.MiddleLeft);
            stageName = Label(s, new Vector2(0, 1), Vector2.zero, new Vector2(860, 56), "", 52, Ink, TextAnchor.MiddleLeft, 0, display);
            stageName.rectTransform.pivot = new Vector2(0, .5f);
            stageName.rectTransform.anchoredPosition = new Vector2(152, -58);
            stageBlurb = Label(s, new Vector2(0, 1), new Vector2(152 + 450, -104), new Vector2(900, 44), "", 19, InkSoft, TextAnchor.UpperLeft);
            stageBlurb.lineSpacing = .92f;
            stageArrows = new[]
            {
                RoundButton(s, new Vector2(1, .5f), new Vector2(-140, 0), 62, chevron, 180, () => director.ChangeStage(-1)),
                RoundButton(s, new Vector2(1, .5f), new Vector2(-62, 0), 62, chevron, 0, () => director.ChangeStage(1))
            };
            Piece tab = Sheet(t, new Vector2(.5f, 1), new Vector2(-column / 2 + 190, -78), new Vector2(340, 54), Hot, plain, 3, 6, -3, "Pestaña");
            Label(tab.Rect, new Vector2(.5f, .5f), new Vector2(0, 2), new Vector2(330, 54), "PREPARA LA PELEA", 32, Paper, TextAnchor.MiddleCenter, 0, display);

            seats = new SeatCard[4];
            seatHints = new HintBar[4];
            for (int i = 0; i < 4; i++)
                seats[i] = BuildSeat(t, i);
            seatPointer = Icon(t, new Vector2(.5f, 1), Vector2.zero, 44, chevron, Hot, "Puntero");
            seatPointer.rectTransform.localRotation = Quaternion.Euler(0, 0, -90);
            Inked(seatPointer, 2.5f, new Vector2(3, -4));

            roundsPiece = Sheet(t, new Vector2(.5f, 1), new Vector2(-column / 2 + 310, -950), new Vector2(620, 84), Paper, name: "Rondas");
            Transform r = roundsPiece.Rect;
            Text roundsTitle = Label(r, new Vector2(0, .5f), new Vector2(24 + 75, 0), new Vector2(150, 76), "RONDAS\nPARA GANAR", 25, Ink,
                TextAnchor.MiddleLeft, 0, display);
            roundsTitle.lineSpacing = .85f;
            roundsValue = Label(r, new Vector2(0, .5f), new Vector2(222, 2), new Vector2(80, 80), "3", 64, Ink, TextAnchor.MiddleCenter, 0, display);
            roundStars = Stars(r, new Vector2(0, .5f), new Vector2(282, 0), 22, 23.5f);
            RoundButton(r, new Vector2(1, .5f), new Vector2(-100, 0), 48, minus, 0, () => director.ChangeRounds(-1), "Menos");
            RoundButton(r, new Vector2(1, .5f), new Vector2(-44, 0), 48, plus, 0, () => director.ChangeRounds(1), "Más");
            startButton = Ticket(t, new Vector2(.5f, 1), new Vector2(column / 2 - 330, -950), new Vector2(660, 92), "¡A PELEAR!", 52, BeginFight);
            startStripes = Stripes(startButton.Rect, new Color(Ink.r, Ink.g, Ink.b, .09f));
            startStripes.transform.SetSiblingIndex(1);
            setupHints = Hints(t, new Vector2(.5f, 0), new Vector2(0, 40), 22, Paper, plate: true);
            Enter(tab.Rect, setupScreen, new Vector2(-700, 0), 0);
            Enter(stagePiece.Rect, setupScreen, new Vector2(0, 300), .04f);
            Enter(roundsPiece.Rect, setupScreen, new Vector2(0, -320), .3f);
            Enter(startButton.Rect, setupScreen, new Vector2(0, -320), .36f);
        }

        private SeatCard BuildSeat(Transform t, int seat)
        {
            var card = new SeatCard();
            card.Sheet = Sheet(t, new Vector2(.5f, 1), new Vector2((seat - 1.5f) * 340, SeatBottom + SeatHeight / 2), new Vector2(300, SeatHeight),
                Paper, plain, 3, 9, seat % 2 == 0 ? -.8f : .8f, "Lugar");
            Transform c = card.Sheet.Rect;
            card.Stripes = Stripes(c, new Color(Ink.r, Ink.g, Ink.b, .07f));
            card.Band = Box(c, new Vector2(.5f, 1), new Vector2(0, -36), new Vector2(276, 54), Paper, plain, "Banda");
            card.Number = Label(c, new Vector2(0, 1), new Vector2(24 + 50, -37), new Vector2(100, 54), $"J{seat + 1}", 42, Ink, TextAnchor.MiddleLeft, 0, display);
            card.Name = Label(c, new Vector2(1, 1), new Vector2(-24 - 95, -37), new Vector2(190, 54), "", 30, Ink, TextAnchor.MiddleRight, 0, display);
            card.Name.resizeTextForBestFit = true;
            card.Name.resizeTextMinSize = 16;
            card.Name.resizeTextMaxSize = 30;

            // The front: who plays the seat, with arrows to change it, the prompt, and the costume's colors.
            card.Front = Node("Frente", c, new Vector2(.5f, 1), Vector2.zero, new Vector2(300, 10)).gameObject;
            Transform f = card.Front.transform;
            card.Kind = Label(f, new Vector2(.5f, .5f), new Vector2(0, -96), new Vector2(180, 44), "", 30, Ink, TextAnchor.MiddleCenter, 0, display);
            // Long kinds such as EN RED · TECLADO IZQ. shrink to fit on one line.
            card.Kind.verticalOverflow = VerticalWrapMode.Truncate;
            card.Kind.resizeTextForBestFit = true;
            card.Kind.resizeTextMinSize = 14;
            card.Kind.resizeTextMaxSize = 30;
            RoundButton(f, new Vector2(.5f, .5f), new Vector2(-118, -96), 42, chevron, 180, () => director.ChangeSeat(seat, -1));
            RoundButton(f, new Vector2(.5f, .5f), new Vector2(118, -96), 42, chevron, 0, () => director.ChangeSeat(seat, 1));
            seatHints[seat] = Hints(f, new Vector2(.5f, .5f), new Vector2(0, -138), 19, InkSoft);
            card.Outfit = Icon(f, new Vector2(.5f, .5f), new Vector2(-14, -172), 22, bigDisc, Paper, "Color");
            card.Dough = Icon(f, new Vector2(.5f, .5f), new Vector2(14, -172), 22, bigDisc, Paper, "Masa");
            Inked(card.Outfit, 1.5f, Vector2.zero);
            Inked(card.Dough, 1.5f, Vector2.zero);

            // The back: the dressing room.
            card.Dress = Node("Vestidor", c, new Vector2(.5f, 1), Vector2.zero, new Vector2(300, 10)).gameObject;
            Transform d = card.Dress.transform;
            string[] rows = { "LUCHADOR", "COLOR", "MASA" };
            card.DressMarks = new Image[rows.Length];
            card.DressValues = new Text[rows.Length];
            for (int row = 0; row < rows.Length; row++)
            {
                int line = row;
                float y = -96 - row * 66;
                card.DressMarks[row] = Box(d, new Vector2(.5f, .5f), new Vector2(0, y), new Vector2(284, 58), Hot, plain, "Fila");
                Label(d, new Vector2(.5f, .5f), new Vector2(0, y + 17), new Vector2(260, 22), rows[row], 17, InkSoft);
                card.DressValues[row] = Label(d, new Vector2(.5f, .5f), new Vector2(row == 0 ? 0 : 14, y - 8), new Vector2(row == 0 ? 170 : 140, 36), "", 28, Ink,
                    TextAnchor.MiddleCenter, 0, display);
                card.DressValues[row].resizeTextForBestFit = true;
                card.DressValues[row].resizeTextMinSize = 14;
                card.DressValues[row].resizeTextMaxSize = 28;
                RoundButton(d, new Vector2(.5f, .5f), new Vector2(-116, y - 4), 38, chevron, 180, () => Dress(seat, line, -1));
                RoundButton(d, new Vector2(.5f, .5f), new Vector2(116, y - 4), 38, chevron, 0, () => Dress(seat, line, 1));
            }
            card.DressOutfit = Icon(d, new Vector2(.5f, .5f), new Vector2(-76, -170), 26, bigDisc, Paper, "Muestra");
            card.DressDough = Icon(d, new Vector2(.5f, .5f), new Vector2(-76, -236), 26, bigDisc, Paper, "Muestra");
            Inked(card.DressOutfit, 1.5f, Vector2.zero);
            Inked(card.DressDough, 1.5f, Vector2.zero);
            dressHints[seat] = Hints(d, new Vector2(.5f, .5f), new Vector2(0, -292), 19, InkSoft);
            card.Dress.SetActive(false);
            Enter(card.Sheet.Rect, setupScreen, new Vector2(0, -520), .08f + seat * .06f);
            return card;
        }

        // A pennant over a fighter's head, `width` wide; the text is set when it is shown.
        private NameTag Tag(Transform parent, int fontSize, float height)
        {
            var tag = new NameTag();
            tag.Rect = Node("Etiqueta", parent, new Vector2(.5f, .5f), Vector2.zero, new Vector2(84, height));
            tag.Arrow = Icon(tag.Rect, new Vector2(.5f, 0), new Vector2(0, -8), height * .66f, chevron, Color.white, "Punta");
            tag.Arrow.rectTransform.localRotation = Quaternion.Euler(0, 0, -90);
            Inked(tag.Arrow, 2, Vector2.zero);
            tag.Back = Stretch("Fondo", tag.Rect).gameObject.AddComponent<Image>();
            tag.Back.sprite = plain;
            tag.Back.type = Image.Type.Sliced;
            tag.Back.raycastTarget = false;
            Inked(tag.Back, 2.5f, new Vector2(3, -4));
            tag.Label = Label(tag.Rect, new Vector2(.5f, .5f), new Vector2(0, 1), new Vector2(84, height), "", fontSize, Ink, TextAnchor.MiddleCenter, 0, display);
            tag.Label.horizontalOverflow = HorizontalWrapMode.Overflow;
            return tag;
        }

        // A change in a seat's dressing room: the luchador, the outfit's color or the dough's tone.
        private void Dress(int seat, int row, int delta)
        {
            if (director.Seats[seat].Kind == MatchDirector.SeatKind.Empty)
                return;
            if (row == 0) director.ChangeLook(seat, delta);
            else if (row == 1) director.ChangeColor(seat, delta);
            else director.ChangeSkin(seat, delta);
        }

        // Swatches of the costume a seat picked. Until the fighters' Costume (with its own swatches) lands in this
        // branch, these approximate it: 0 is the luchador's own color.
        private static Color OutfitSwatch(int look, int color)
        {
            Color.RGBToHSV(Palette.All[look].Suit, out float hue, out float saturation, out float value);
            return color == 0 ? Palette.All[look].Suit : Color.HSVToRGB(Mathf.Repeat(hue + color / 6f, 1), Mathf.Max(.55f, saturation), Mathf.Max(.75f, value));
        }

        private static Color DoughSwatch(int look, int skin) =>
            skin == 0 ? Palette.All[look].Skin : Color.Lerp(Visuals.Hex("FBE3CB"), Visuals.Hex("5A3624"), (skin - 1) / 4f);

        private void BuildControls()
        {
            controlsScreen = Stretch("Controles", root).gameObject;
            Transform t = controlsScreen.transform;
            Piece sheet = Sheet(t, new Vector2(.5f, 1), new Vector2(0, -540), new Vector2(1780, 860), Paper, plain, 3, 12, -.4f, "Hoja");
            Transform s = sheet.Rect;
            Tape(s, new Vector2(1, 1), new Vector2(-70, 2), 22);
            Tape(s, new Vector2(0, 0), new Vector2(60, 4), 26);
            string[] actions = { "Moverse", "Saltar", "Mano izquierda", "Mano derecha", "Alzar brazos · trepar", "Cabezazo", "Patada", "Girar (mantener)" };
            string[][] keyboards =
            {
                new[] { "TECLADO", "W A S D", "Espacio", "J", "L", "I", "K", ", (coma)", "E" },
                new[] { "TECLADO IZQ.", "W A S D", "Espacio", "Q", "E", "R", "F", "C", "X" },
                new[] { "TECLADO DER.", "Flechas", "Shift der.", "J", "L", "I", "K", ", (coma)", ". (punto)" }
            };
            // Both pads by position: the same thumb does the same thing on Xbox and PlayStation.
            string[] pad = { "{LeftStick} {Dpad}", "{South}", "{LeftTrigger}", "{RightTrigger}", "{North}", "{RightShoulder} {LeftShoulder}", "{West}", "{East}" };
            (string title, PadFamily family)[] pads = { ("XBOX", PadFamily.Xbox), ("PLAYSTATION", PadFamily.PlayStation) };
            for (int row = 0; row < actions.Length; row++)
            {
                float y = -150 - row * 58;
                Label(s, new Vector2(0, 1), new Vector2(60 + 200, y), new Vector2(400, 52), actions[row], 31, Ink, TextAnchor.MiddleLeft, 0, display);
                if (row < actions.Length - 1)
                    Box(s, new Vector2(.5f, 1), new Vector2(0, y - 29), new Vector2(1700, 2), new Color(Ink.r, Ink.g, Ink.b, .13f), plain, "Línea");
            }
            controlsHeaders = new Text[keyboards.Length + pads.Length];
            controlsTabs = new Image[controlsHeaders.Length];
            for (int c = 0; c < controlsHeaders.Length; c++)
            {
                float x = 575 + c * 250;
                bool isPad = c >= keyboards.Length;
                string header = isPad ? pads[c - keyboards.Length].title : keyboards[c][0];
                controlsTabs[c] = Box(s, new Vector2(0, 1), new Vector2(x, -80), new Vector2(232, 48), Ink, plain, "Columna");
                controlsHeaders[c] = Label(controlsTabs[c].transform, new Vector2(.5f, .5f), new Vector2(0, 1), new Vector2(232, 48), header, 26, Paper,
                    TextAnchor.MiddleCenter, 0, display);
                for (int row = 0; row < actions.Length; row++)
                {
                    RectTransform cell = Node("Celda", s, new Vector2(0, 1), new Vector2(x, -150 - row * 58), new Vector2(232, 50));
                    RectTransform piece;
                    if (!isPad)
                        piece = KeyCap(cell, keyboards[c][row + 1], 25, 46);
                    else
                    {
                        HintBar bar = Hints(cell, new Vector2(.5f, .5f), Vector2.zero, 26, Ink);
                        SetHints(bar, pad[row], pads[c - keyboards.Length].family);
                        piece = bar.Rect;
                    }
                    piece.anchorMin = piece.anchorMax = piece.pivot = new Vector2(.5f, .5f);
                    piece.anchoredPosition = Vector2.zero;
                }
            }
            padsLine = Label(s, new Vector2(0, 1), new Vector2(60 + 800, -622), new Vector2(1600, 36), "", 25, Cobalt, TextAnchor.MiddleLeft);
            string[] tips =
            {
                "Toca una mano para golpear. Mantenla para agarrar a un rival, un objeto o el escenario.",
                "Agarra con las dos manos para levantar. Con los brazos arriba o girando, suelta para lanzar lejos.",
                "Si te avientan, mantén las manos para colgarte del borde: alza los brazos para trepar o salta para impulsarte.",
                "Los golpes acumulan aturdimiento. Al llenarse quedas KO unos segundos y te pueden sacar."
            };
            for (int i = 0; i < tips.Length; i++)
            {
                float y = -688 - i * 48;
                Image mark = Icon(s, new Vector2(0, 1), new Vector2(82, y), 42, burst, Sun, "Viñeta");
                Inked(mark, 1.5f, Vector2.zero);
                Label(mark.transform, new Vector2(.5f, .5f), new Vector2(0, 1), new Vector2(42, 42), Number(i + 1), 24, Ink, TextAnchor.MiddleCenter, 0, display);
                Label(s, new Vector2(0, 1), new Vector2(122 + 800, y), new Vector2(1600, 44), tips[i], 25, Ink, TextAnchor.MiddleLeft);
            }
            Piece tab = Sheet(t, new Vector2(.5f, 1), new Vector2(-890 + 200, -112), new Vector2(330, 72), Hot, plain, 3, 7, -3, "Título");
            Label(tab.Rect, new Vector2(.5f, .5f), new Vector2(0, 2), new Vector2(320, 72), "CONTROLES", 54, Paper, TextAnchor.MiddleCenter, 0, display);
            controlsHints = Hints(t, new Vector2(.5f, 0), new Vector2(0, 40), 24, Paper, plate: true);
            Enter(sheet.Rect, controlsScreen, new Vector2(0, -1000), 0);
            Enter(tab.Rect, controlsScreen, new Vector2(-700, 0), .14f);
        }

        private void BuildMatch()
        {
            matchScreen = Stretch("Partida", root).gameObject;
            Transform t = matchScreen.transform;
            Piece round = Sheet(t, new Vector2(0, 1), new Vector2(36 + 160, -70), new Vector2(320, 96), Ink, plain, 0, 7, -2, "Ronda");
            round.Drop.effectColor = Hot;
            stageLabel = Label(round.Rect, new Vector2(0, 1), new Vector2(22 + 140, -24), new Vector2(280, 26), "", 19, Sun, TextAnchor.MiddleLeft);
            stageLabel.resizeTextForBestFit = true;
            stageLabel.resizeTextMinSize = 12;
            stageLabel.resizeTextMaxSize = 19;
            roundLabel = Label(round.Rect, new Vector2(0, 1), new Vector2(22 + 140, -60), new Vector2(280, 50), "", 46, Paper, TextAnchor.MiddleLeft, 0, display);
            matchHints = Hints(t, new Vector2(1, 0), new Vector2(-28, 36), 20, Paper, 1, true);
            tipHints = Hints(t, new Vector2(.5f, 1), new Vector2(0, -54), 26, Paper, plate: true);
            tipHints.Group = tipHints.Rect.gameObject.AddComponent<CanvasGroup>();
            tags = new NameTag[4];
            for (int i = 0; i < 4; i++)
            {
                var tag = new NameTag();
                tag.Rect = Node("Etiqueta", t, new Vector2(.5f, .5f), Vector2.zero, new Vector2(84, 36));
                tag.Arrow = Icon(tag.Rect, new Vector2(.5f, 0), new Vector2(0, -8), 24, chevron, Color.white, "Punta");
                tag.Arrow.rectTransform.localRotation = Quaternion.Euler(0, 0, -90);
                Inked(tag.Arrow, 2, Vector2.zero);
                tag.Back = Stretch("Fondo", tag.Rect).gameObject.AddComponent<Image>();
                tag.Back.sprite = plain;
                tag.Back.type = Image.Type.Sliced;
                tag.Back.raycastTarget = false;
                Inked(tag.Back, 2.5f, new Vector2(3, -4));
                tag.Label = Label(tag.Rect, new Vector2(.5f, .5f), new Vector2(0, 1), new Vector2(84, 36), "", 25, Ink, TextAnchor.MiddleCenter, 0, display);
                tags[i] = tag;
            }

            // Countdown, ¡PELEA!, the round's winner and sudden death: a number or a band of ink across the screen.
            bannerRoot = Node("Anuncio", t, new Vector2(.5f, 1), new Vector2(0, -420), new Vector2(10, 10));
            bannerBand = Sheet(bannerRoot, new Vector2(.5f, .5f), Vector2.zero, new Vector2(2600, 196), Ink, plain, 0, 0, -4, "Franja");
            Stripes(bannerBand.Rect, new Color(1, 1, 1, .05f));
            bannerBurst = Icon(bannerRoot, new Vector2(.5f, .5f), Vector2.zero, 520, burst, Hot, "Estallido");
            Inked(bannerBurst, 5, new Vector2(8, -10));
            bannerFace = Medallion(bannerRoot, new Vector2(.5f, .5f), Vector2.zero, 150, out bannerDisc, 6, 8);
            bannerMedal = (RectTransform)bannerDisc.transform.parent;
            banner = Heading(bannerRoot, new Vector2(.5f, .5f), Vector2.zero, new Vector2(1900, 320), "", 110, Paper, 18);
            banner.horizontalOverflow = HorizontalWrapMode.Overflow;

            pauseLayer = Stretch("Pausa", t).gameObject;
            pauseLayer.AddComponent<Image>().color = Scrim;
            // A sign that drops in on two strings and swings. Laid out to leave room above the player cards for the pad
            // prompts and the disconnected-pad notice.
            pauseSign = Node("Letrero", pauseLayer.transform, new Vector2(.5f, 1), Vector2.zero, new Vector2(10, 10));
            Box(pauseSign, new Vector2(.5f, .5f), new Vector2(-200, -60), new Vector2(5, 120), Ink, plain, "Cuerda");
            Box(pauseSign, new Vector2(.5f, .5f), new Vector2(200, -60), new Vector2(5, 120), Ink, plain, "Cuerda");
            Piece board = Sheet(pauseSign, new Vector2(.5f, .5f), new Vector2(0, -176), new Vector2(540, 150), Paper, plain, 4, 11, 0, "Tablero");
            Heading(board.Rect, new Vector2(.5f, .5f), new Vector2(-4, 8), new Vector2(520, 150), "PAUSA", 120, Ink, 9, block: Hot);
            Icon(board.Rect, new Vector2(0, 1), new Vector2(26, -24), 22, bigDisc, Hot, "Clavo");
            Icon(board.Rect, new Vector2(1, 1), new Vector2(-26, -24), 22, bigDisc, Hot, "Clavo");
            RectTransform options = Node("Opciones", pauseLayer.transform, new Vector2(.5f, 1), Vector2.zero, new Vector2(10, 10));
            pauseButtons = new Piece[PauseItems.Length];
            for (int i = 0; i < PauseItems.Length; i++)
            {
                int index = i;
                pauseButtons[i] = Ticket(options, new Vector2(.5f, .5f), new Vector2(0, -314 - i * 76), new Vector2(480, 64), PauseItems[i], 34, () =>
                {
                    pauseChoice = index;
                    ActivatePause();
                }, i % 2 == 0 ? -.8f : .8f);
            }
            pauseHints = Hints(pauseLayer.transform, new Vector2(.5f, 0), new Vector2(0, 182), 24, Paper, plate: true);
            // Shown while a fighter's pad is disconnected.
            Piece missing = Sheet(pauseLayer.transform, new Vector2(.5f, 1), new Vector2(0, -800), new Vector2(1180, 108), Hot, plain, 3, 9, -1, "Sin mando");
            missingLayer = missing.Rect.gameObject;
            missingTitle = Label(missing.Rect, new Vector2(.5f, 1), new Vector2(0, -32), new Vector2(1160, 44), "", 36, Paper, TextAnchor.MiddleCenter, 0, display);
            missingHints = Hints(missing.Rect, new Vector2(.5f, 1), new Vector2(0, -76), 22, Paper);
            missingLayer.SetActive(false);
            Enter(pauseSign, pauseLayer, new Vector2(0, 340), 0);
            Enter(options, pauseLayer, new Vector2(0, -700), .06f);

            resultsLayer = Stretch("Resultados", t).gameObject;
            resultsLayer.AddComponent<Image>().color = new Color(Scrim.r, Scrim.g, Scrim.b, .5f);
            resultsRays = Icon(resultsLayer.transform, new Vector2(.5f, 1), new Vector2(0, -380), 1600, rays, new Color(Sun.r, Sun.g, Sun.b, .22f), "Rayos");
            championTitle = Heading(resultsLayer.transform, new Vector2(.5f, 1), new Vector2(0, -150), new Vector2(1200, 170), "¡CAMPEÓN!", 130, Sun, 20);
            Piece champion = Sheet(resultsLayer.transform, new Vector2(.5f, 1), new Vector2(0, -385), new Vector2(800, 250), Paper, plain, 4, 12, 1.5f, "Campeón");
            Transform h = champion.Rect;
            Icon(h, new Vector2(0, .5f), new Vector2(150, 0), 300, rays, new Color(Sun.r, Sun.g, Sun.b, .55f), "Rayos");
            championFace = Medallion(h, new Vector2(0, .5f), new Vector2(150, 0), 206, out championDisc, 6, 0);
            championName = Label(h, new Vector2(0, .5f), new Vector2(292 + 240, 34), new Vector2(480, 110), "", 96, Ink, TextAnchor.MiddleLeft, 0, display);
            championName.resizeTextForBestFit = true;
            championName.resizeTextMinSize = 40;
            championName.resizeTextMaxSize = 96;
            championWho = Label(h, new Vector2(0, .5f), new Vector2(292 + 240, -36), new Vector2(480, 34), "", 26, InkSoft, TextAnchor.MiddleLeft);
            championStars = Stars(h, new Vector2(0, .5f), new Vector2(306, -84), 28, 31);
            chips = new ScoreChip[4];
            for (int i = 0; i < chips.Length; i++)
            {
                var chip = new ScoreChip();
                chip.Sheet = Sheet(resultsLayer.transform, new Vector2(.5f, 1), new Vector2((i - 1.5f) * 330, -655), new Vector2(300, 150), Paper, plain, 3, 8,
                    i % 2 == 0 ? -1 : 1, "Marcador");
                chip.Band = Box(chip.Sheet.Rect, new Vector2(.5f, 1), new Vector2(0, -28), new Vector2(284, 44), Paper, plain, "Banda");
                chip.Name = Label(chip.Sheet.Rect, new Vector2(.5f, 1), new Vector2(0, -28), new Vector2(270, 44), "", 30, Ink, TextAnchor.MiddleCenter, 0, display);
                for (int row = 0; row < ScoreRows.Length; row++)
                {
                    float y = -70 - row * 28;
                    Label(chip.Sheet.Rect, new Vector2(0, 1), new Vector2(22 + 90, y), new Vector2(180, 28), ScoreRows[row], 21, InkSoft, TextAnchor.MiddleLeft);
                    chip.Values[row] = Label(chip.Sheet.Rect, new Vector2(1, 1), new Vector2(-22 - 40, y), new Vector2(80, 30), "0", 28, Ink,
                        TextAnchor.MiddleRight, 0, display);
                }
                chips[i] = chip;
            }
            resultButtons = new Piece[ResultItems.Length];
            for (int i = 0; i < ResultItems.Length; i++)
            {
                int index = i;
                resultButtons[i] = Ticket(resultsLayer.transform, new Vector2(.5f, 1), new Vector2(-250 + i * 500, -862), new Vector2(440, 84), ResultItems[i], 42, () =>
                {
                    resultChoice = index;
                    ActivateResult();
                }, i == 0 ? -1 : 1);
            }
            Enter((RectTransform)championTitle.transform, resultsLayer, new Vector2(0, 400), 0);
            Enter(champion.Rect, resultsLayer, new Vector2(0, 700), .12f);
        }

        private void BuildCards(int count)
        {
            if (cards != null)
                foreach (PlayerCard old in cards)
                    Destroy(old.Rect.gameObject);
            builtCards = count;
            cards = new PlayerCard[count];
            const float width = 360, gap = 24;
            for (int slot = 0; slot < count; slot++)
            {
                var playerCard = new PlayerCard();
                Piece sheet = Sheet(matchScreen.transform, new Vector2(.5f, 0), new Vector2((slot - (count - 1) / 2f) * (width + gap), 88),
                    new Vector2(width, 118), Paper, plain, 3, 9, 0, "Ficha");
                sheet.Rect.SetSiblingIndex(0);
                playerCard.Rect = sheet.Rect;
                playerCard.Home = sheet.Home;
                playerCard.Back = sheet.Face;
                Transform c = sheet.Rect;
                Color tint = director.ColorOf(slot);
                playerCard.Band = Box(c, new Vector2(0, .5f), new Vector2(9, 0), new Vector2(12, 108), tint, plain, "Banda");
                // The stun ring around the portrait fills with hits and drains while knocked out.
                playerCard.Track = Icon(c, new Vector2(0, .5f), new Vector2(82, 0), 124, meter, new Color(Ink.r, Ink.g, Ink.b, .14f), "Pista");
                playerCard.Meter = Icon(c, new Vector2(0, .5f), new Vector2(82, 0), 124, meter, Sun, "Aturdimiento");
                playerCard.Meter.type = Image.Type.Filled;
                playerCard.Meter.fillMethod = Image.FillMethod.Radial360;
                playerCard.Meter.fillOrigin = (int)Image.Origin360.Top;
                playerCard.Meter.fillClockwise = true;
                playerCard.Face = Medallion(c, new Vector2(0, .5f), new Vector2(82, 0), 90, out playerCard.Disc, 4, 0);
                playerCard.Disc.color = tint;
                playerCard.Name = Label(c, new Vector2(0, 1), new Vector2(156 + 92, -36), new Vector2(184, 46), "", 38, Ink, TextAnchor.MiddleLeft, 0, display);
                // Long names like CEMPASÚCHIL shrink to fit instead of being cut.
                playerCard.Name.resizeTextForBestFit = true;
                playerCard.Name.resizeTextMinSize = 20;
                playerCard.Name.resizeTextMaxSize = 38;
                playerCard.Controller = Label(c, new Vector2(0, 1), new Vector2(156 + 92, -68), new Vector2(184, 26), "", 20, InkSoft, TextAnchor.MiddleLeft);
                playerCard.Controller.resizeTextForBestFit = true;
                playerCard.Controller.resizeTextMinSize = 13;
                playerCard.Controller.resizeTextMaxSize = 20;
                playerCard.Pips = Stars(c, new Vector2(0, 0), new Vector2(168, 24), 22, 22.5f);
                // The state sticker sits on the card's top edge so it never covers the name.
                playerCard.Badge = Sheet(c, new Vector2(1, 1), new Vector2(-64, 4), new Vector2(120, 38), Sun, plain, 2.5f, 4, 5, "Estado");
                playerCard.Badge.Label = Label(playerCard.Badge.Rect, new Vector2(.5f, .5f), new Vector2(0, 1), new Vector2(200, 38), "", 25, Ink,
                    TextAnchor.MiddleCenter, 0, display);
                playerCard.Badge.Label.horizontalOverflow = HorizontalWrapMode.Overflow;
                playerCard.Out = Stamp(c, new Vector2(46, 2), new Vector2(200, 66), "FUERA", 50, HotDeep, -9).gameObject;
                playerCard.Out.SetActive(false);
                cards[slot] = playerCard;
            }
        }

        // ---------- Refresh ----------
        private void LateUpdate()
        {
            if (director == null)
                return;
            MatchDirector.Phase phase = director.State;
            bool inMatch = !director.InMenu;
            Show(titleScreen, phase == MatchDirector.Phase.Title);
            Show(setupScreen, phase == MatchDirector.Phase.Setup);
            Show(controlsScreen, phase == MatchDirector.Phase.Controls);
            Show(networkScreen, phase == MatchDirector.Phase.Network);
            Show(matchScreen, inMatch);
            if (phase != MatchDirector.Phase.Network)
                director.TypingAddress = false;
            if (phase != MatchDirector.Phase.Setup)
                dressing = -1;
            Scheme scheme = MenuInput.Scheme;
            if (phase == MatchDirector.Phase.Title)
            {
                RefreshTitle();
                SetHints(titleHints, TitleSpec(scheme), scheme.Family);
            }
            else if (phase == MatchDirector.Phase.Setup)
            {
                RefreshSetup(scheme);
                SetHints(setupHints, SetupSpec(scheme), scheme.Family);
            }
            else if (phase == MatchDirector.Phase.Controls)
                RefreshControls(scheme);
            else if (phase == MatchDirector.Phase.Network)
                RefreshNetwork(scheme);
            else if (inMatch)
                RefreshMatch(scheme);
            AnimateEntrances();
            UpdateCurtain();
        }

        private int padsShown = -1;

        private void RefreshControls(Scheme scheme)
        {
            SetHints(controlsHints, ControlsSpec(scheme), scheme.Family);
            // The column for the device in use stands out: the keyboard, or the pad family that was touched last.
            int active = !scheme.Pad ? 0 : scheme.Family == PadFamily.PlayStation ? 4 : scheme.Family == PadFamily.Nintendo ? -1 : 3;
            for (int c = 0; c < controlsTabs.Length; c++)
                Tint(controlsTabs[c], c == active ? Hot : Ink);
            // Which pads the game sees, so a pad that does not show up here is a connection problem, not a game one.
            if (padsShown != Gamepad.all.Count)
            {
                padsShown = Gamepad.all.Count;
                string list = "";
                foreach (Gamepad pad in Gamepad.all)
                    list += (list.Length > 0 ? ", " : "") + Pads.NameOf(pad);
                padsLine.text = padsShown == 0 ? "Ningún mando conectado · conecta uno por USB o Bluetooth"
                    : $"Mandos conectados: {list}";
            }
        }

        // Opens or closes a screen or layer; an opening one slides in (see Enter).
        private void Show(GameObject target, bool visible)
        {
            if (target.activeSelf == visible)
                return;
            target.SetActive(visible);
            if (visible)
                shownAt[target] = Time.unscaledTime;
        }

        private void RefreshTitle()
        {
            for (int i = 0; i < titleButtons.Length; i++)
                Style(titleButtons[i], i == titleChoice);
        }

        private void RefreshSetup(Scheme scheme)
        {
            float now = Time.unscaledTime;
            bool stagePicked = setupRow == 0 && dressing < 0;
            Mark(stagePiece, stagePicked);
            Settle(stagePiece, stagePicked, 4, 1.012f, -.5f);
            if (shownStage != director.StageIndex)
            {
                // A new stage name lands with a little squash.
                if (shownStage >= 0)
                    stagePop.Value = .82f;
                shownStage = director.StageIndex;
                stageName.text = StageTitles[director.StageIndex];
                stageBlurb.text = Stage.BlurbOf(director.StageId);
                stageNumber.text = Number(director.StageIndex + 1);
            }
            float pop = stagePop.Step(1, 320, 15);
            stageName.rectTransform.localScale = new Vector3(2 - pop, pop, 1);
            foreach (Image arrow in stageArrows)
                Tint(arrow, stagePicked ? Hot : Ink);

            // The seat a pad would take if one pressed A now shows how to join.
            Gamepad free = FreePad();
            int joinSeat = free != null ? director.JoinSeat : -1;
            for (int i = 0; i < 4; i++)
                RefreshSeat(i, scheme, now, free, joinSeat);
            bool seatPicked = setupRow >= 1 && setupRow <= 4 && dressing < 0;
            Show(seatPointer.gameObject, seatPicked);
            if (seatPicked)
            {
                SeatCard card = seats[setupRow - 1];
                seatPointer.rectTransform.anchoredPosition = new Vector2(card.Sheet.Home.x,
                    card.Sheet.Rect.anchoredPosition.y + card.Sheet.Rect.sizeDelta.y / 2 + 28 + Mathf.Sin(now * 6) * 5);
            }
            LobbyTags();

            bool roundsPicked = setupRow == 5 && dressing < 0;
            Mark(roundsPiece, roundsPicked);
            Settle(roundsPiece, roundsPicked, 5, 1.03f, -1);
            Write(roundsValue, Number(director.RoundsToWin));
            FillStars(roundStars, director.RoundsToWin, director.RoundsToWin);
            string problem = director.SetupProblem;
            Write(startButton.Label, problem ?? "¡A PELEAR!");
            if (problem == null)
                Style(startButton, setupRow == 6 && dressing < 0, Sun, Ink);
            else
                Style(startButton, setupRow == 6 && dressing < 0, PaperDim, InkSoft);
            if (startStripes.enabled != (problem != null))
                startStripes.enabled = problem != null;
            RefreshSetupNetwork();
        }

        private void RefreshSeat(int i, Scheme scheme, float now, Gamepad free, int joinSeat)
        {
            MatchDirector.Seat seat = director.Seats[i];
            SeatCard card = seats[i];
            bool picked = setupRow == i + 1;
            bool empty = seat.Kind == MatchDirector.SeatKind.Empty;
            bool dressed = dressing == i && !empty;
            Palette look = Palette.All[seat.Look];
            if (card.WasEmpty != empty)
            {
                card.WasEmpty = empty;
                card.FlipAt = now;
            }
            if (card.Look != seat.Look)
            {
                if (card.Look >= 0)
                    card.Pop.Value = .74f;
                card.Look = seat.Look;
            }
            Mark(card.Sheet, picked || dressed);
            // The card grows upward into the dressing room: its foot stays put.
            float height = Mathf.Lerp(SeatHeight, DressHeight, card.Grow.Step(dressed ? 1 : 0, 300, 24));
            card.Sheet.Rect.sizeDelta = new Vector2(300, height);
            card.Sheet.Home = new Vector2(card.Sheet.Home.x, SeatBottom + height / 2);
            Settle(card.Sheet, picked && !dressed, 14, 1.035f, -1.4f);
            if (card.Front.activeSelf == dressed)
                card.Front.SetActive(!dressed);
            if (card.Dress.activeSelf != dressed)
                card.Dress.SetActive(dressed);
            // A seat that fills or empties turns over like a card.
            float flip = Mathf.Clamp01((now - card.FlipAt) / .32f);
            if (flip < 1)
            {
                Vector3 scale = card.Sheet.Rect.localScale;
                scale.x *= Mathf.Abs(Mathf.Cos(flip * Mathf.PI));
                card.Sheet.Rect.localScale = scale;
            }
            Tint(card.Sheet.Face, empty ? PaperDim : Paper);
            if (card.Stripes.enabled != empty)
                card.Stripes.enabled = empty;
            Tint(card.Band, empty ? new Color(.74f, .69f, .6f) : look.Suit);
            Color bandInk = empty ? InkSoft : InkOn(look.Suit);
            Tint(card.Number, bandInk);
            Tint(card.Name, bandInk);
            Write(card.Name, empty ? "" : UpperNames[seat.Look]);
            float bounce = card.Pop.Step(1, 340, 13);
            card.Name.rectTransform.localScale = new Vector3(2 - bounce, bounce, 1);
            if (dressed)
            {
                for (int row = 0; row < card.DressMarks.Length; row++)
                {
                    bool on = row == dressRow;
                    Tint(card.DressMarks[row], on ? new Color(Hot.r, Hot.g, Hot.b, .2f) : new Color(0, 0, 0, 0));
                }
                Write(card.DressValues[0], UpperNames[seat.Look]);
                Write(card.DressValues[1], seat.Color == 0 ? "ORIGINAL" : $"{seat.Color + 1} / {MatchDirector.CostumeColors}");
                Write(card.DressValues[2], seat.Skin == 0 ? "ORIGINAL" : $"{seat.Skin + 1} / {MatchDirector.CostumeSkins}");
                Tint(card.DressOutfit, OutfitSwatch(seat.Look, seat.Color));
                Tint(card.DressDough, DoughSwatch(seat.Look, seat.Skin));
                SetHints(dressHints[i], KeyOrPad(scheme, "[Flechas] cambiar   [Enter] listo", "{Dpad} cambiar   {South} listo"), scheme.Family);
                return;
            }
            Write(card.Kind, KindText(seat));
            bool padGone = seat.Kind == MatchDirector.SeatKind.Gamepad && (seat.Device == null || !seat.Device.added);
            Tint(card.Kind, empty ? InkSoft : padGone ? HotDeep : Ink);
            bool dots = !empty;
            if (card.Outfit.enabled != dots)
                card.Outfit.enabled = card.Dough.enabled = dots;
            if (dots)
            {
                Tint(card.Outfit, OutfitSwatch(seat.Look, seat.Color));
                Tint(card.Dough, DoughSwatch(seat.Look, seat.Skin));
            }
            string spec = SeatSpec(seat, picked, scheme) ?? (i == joinSeat ? $"Pulsa {{South@{Pads.FamilyOf(free)}}} para entrar" : seat.Kind switch
            {
                // With two people on one keyboard a full-keyboard seat plays with the half left to it.
                MatchDirector.SeatKind.Keyboard => director.LayoutOf(i) switch
                {
                    KeyboardLayout.Left => "WASD · Q E R F C X · Espacio",
                    KeyboardLayout.Right => "Flechas · J L I K , . · Shift",
                    _ => "WASD · J L I K , E · Espacio"
                },
                MatchDirector.SeatKind.KeyboardLeft => "WASD · Q E R F C X · Espacio",
                MatchDirector.SeatKind.KeyboardRight => "Flechas · J L I K , . · Shift",
                MatchDirector.SeatKind.Remote => RemoteHint(seat),
                MatchDirector.SeatKind.Cpu when seat.Role != null && FighterAgent.IsModelRole(seat.Role) => MatchDirector.ModelHint(seat.Role),
                MatchDirector.SeatKind.Cpu when MatchDirector.MiniZeroName(seat.Role) != null => "Duelo 1 vs 1 en la plataforma",
                MatchDirector.SeatKind.Cpu when MatchDirector.GeneticHint(seat.Role) is { } genetic => genetic,
                MatchDirector.SeatKind.Cpu => "Controlado por la máquina",
                _ => "Nadie en este lugar"
            });
            SetHints(seatHints[i], spec, scheme.Family);
        }

        // "J1 · CHILE" over each luchador standing in the lobby.
        private void LobbyTags()
        {
            Arena arena = director.Arena;
            Camera view = director.View;
            for (int slot = 0; slot < lobbyTags.Length; slot++)
            {
                NameTag tag = lobbyTags[slot];
                bool visible = director.LobbyShown && view && arena != null && slot < arena.Count && !arena.Get(slot).Eliminated &&
                    director.SeatOfSlot[slot] >= 0;
                if (visible)
                {
                    Vector3 point = view.WorldToScreenPoint(arena.Get(slot).BodyAt(1).position + Vector3.up * .72f);
                    bool inside = RectTransformUtility.ScreenPointToLocalPointInRectangle(root, point,
                        canvas.renderMode == RenderMode.ScreenSpaceOverlay ? null : view, out Vector2 local);
                    visible = point.z > 0 && inside;
                    if (visible)
                        tag.Rect.anchoredPosition = local + new Vector2(0, 30);
                }
                if (tag.Rect.gameObject.activeSelf != visible)
                    tag.Rect.gameObject.SetActive(visible);
                if (!visible)
                    continue;
                int seat = director.SeatOfSlot[slot], look = arena.PaletteOf(slot);
                if (lobbyTagKeys[slot] != seat * 16 + look)
                {
                    lobbyTagKeys[slot] = seat * 16 + look;
                    lobbyTexts[slot] = $"J{seat + 1} · {UpperNames[look]}";
                    tag.Label.text = lobbyTexts[slot];
                    float width = Mathf.Ceil(tag.Label.preferredWidth) + 28;
                    tag.Rect.sizeDelta = new Vector2(width, tag.Rect.sizeDelta.y);
                }
                Color tint = Palette.All[look].Suit;
                Tint(tag.Back, tint);
                Tint(tag.Arrow, tint);
                Tint(tag.Label, InkOn(tint));
            }
        }

        private void RefreshMatch(Scheme scheme)
        {
            Arena arena = director.Arena;
            if (arena == null)
                return;
            float now = Time.unscaledTime;
            if (textArena != arena)
            {
                // A new arena may have a different cast: rebuild the cards in its colors.
                BuildCards(arena.Count);
                textArena = arena;
                bannerWinner = -9;
                stageLabel.text = StageTitles[director.StageIndex];
                for (int slot = 0; slot < arena.Count; slot++)
                {
                    names[slot] = UpperNames[arena.PaletteOf(slot)];
                    controllers[slot] = director.ControllerOf(slot);
                    tagTexts[slot] = controllers[slot].StartsWith("CPU", StringComparison.Ordinal) ? "CPU" : controllers[slot].Split(' ')[0];
                    padless[slot] = $"{tagTexts[slot]} · SIN MANDO";
                    cardPads[slot] = director.PadOfSlot(slot);
                    koTenths[slot] = -1;
                }
            }
            if (textRound != director.MatchRound)
            {
                textRound = director.MatchRound;
                roundLabel.text = $"RONDA {director.MatchRound}";
            }
            bool showHint = !director.Paused && director.State != MatchDirector.Phase.Results;
            Show(matchHints.Rect.gameObject, showHint);
            if (showHint)
                SetHints(matchHints, MatchSpec(scheme, director.Mirroring), scheme.Family);
            // A rotating tip during the first round of a match, with the buttons of the first human player.
            bool showTip = director.MatchRound == 1 && director.State == MatchDirector.Phase.Fight && director.Timer > 1 && director.Timer < 26 &&
                !director.Paused;
            Show(tipHints.Rect.gameObject, showTip);
            if (showTip)
            {
                int index = Mathf.FloorToInt((director.Timer - 1) / 5) % TipCount;
                float phase = Mathf.Repeat(director.Timer - 1, 5);
                Scheme tipScheme = director.TipScheme;
                SetHints(tipHints, TipSpec(index, tipScheme), tipScheme.Family);
                tipHints.Group.alpha = Mathf.Clamp01(Mathf.Min(phase * 3, (5 - phase) * 3));
            }

            for (int slot = 0; slot < arena.Count; slot++)
                RefreshCard(arena, slot, now);
            NameTags(arena);
            Banner(arena, now);
            bool paused = director.Paused;
            if (paused && !wasPaused)
                pauseOpenedAt = now;
            wasPaused = paused;
            Show(pauseLayer, paused);
            if (paused)
            {
                // The sign swings after it drops, then sways a little.
                float since = now - pauseOpenedAt;
                pauseSign.localRotation = Quaternion.Euler(0, 0, 7 * Mathf.Exp(-2.6f * since) * Mathf.Sin(9 * since) + Mathf.Sin(now * 1.3f) * .6f);
                Write(pauseButtons[2].Label, director.MusicOn ? "MÚSICA: SÍ" : "MÚSICA: NO");
                Write(pauseButtons[3].Label, UnityEngine.Screen.fullScreen ? "VENTANA" : "PANTALLA COMPLETA");
                for (int i = 0; i < pauseButtons.Length; i++)
                    Style(pauseButtons[i], i == pauseChoice);
                SetHints(pauseHints, PauseSpec(scheme), scheme.Family);
                RefreshMissingPads(scheme);
            }
            Show(resultsLayer, director.State == MatchDirector.Phase.Results);
            if (director.State == MatchDirector.Phase.Results)
                RefreshResults(arena, now);
            RefreshMatchNetwork();
        }

        private void RefreshCard(Arena arena, int slot, float now)
        {
            Fighter fighter = arena.Get(slot);
            PlayerCard card = cards[slot];
            bool out_ = fighter.Eliminated;
            bool won = arena.Finished && arena.Winner == slot;
            int look = arena.PaletteOf(slot);
            Tint(card.Back, out_ ? PaperDim : Paper);
            Expression face = out_ ? Expression.Blink : fighter.KoTime > 0 ? Expression.Knockout :
                fighter.HitFlashTime > .25f ? Expression.Hurt : won ? Expression.Happy : Expression.Normal;
            ShowPortrait(card.Face, look, face);
            Tint(card.Face, out_ ? new Color(1, 1, 1, .45f) : Color.white);
            Write(card.Name, names[slot]);
            Tint(card.Name, out_ ? InkSoft : Ink);
            Gamepad pad = director.PadOfSlot(slot);
            if (pad != cardPads[slot])
            {
                // Another pad took over this fighter: relabel the card with its name.
                cardPads[slot] = pad;
                controllers[slot] = director.ControllerOf(slot);
            }
            bool noPad = director.PadMissing(slot);
            Write(card.Controller, noPad ? padless[slot] : controllers[slot]);
            Tint(card.Controller, noPad ? HotDeep : InkSoft);

            string status;
            Color sticker = Sun, stickerInk = Ink;
            if (won) status = "¡GANÓ!";
            else if (out_) status = "";
            else if (fighter.KoTime > 0)
            {
                int tenths = Mathf.CeilToInt(fighter.KoTime * 10);
                status = tenths == koTenths[slot] ? card.Badge.Label.text : $"KO {tenths / 10f:F1}";
                koTenths[slot] = tenths;
                sticker = Hot;
                stickerInk = Paper;
            }
            else if (fighter.Hanging)
            {
                status = "¡COLGADO!";
                sticker = Cobalt;
                stickerInk = Paper;
            }
            else status = "";
            if (card.Badge.Label.text != status)
            {
                card.Badge.Label.text = status;
                card.Badge.Rect.sizeDelta = new Vector2(Mathf.Ceil(card.Badge.Label.preferredWidth) + 30, 38);
            }
            bool badge = status.Length > 0;
            if (card.Badge.Rect.gameObject.activeSelf != badge)
                card.Badge.Rect.gameObject.SetActive(badge);
            Tint(card.Badge.Face, sticker);
            Tint(card.Badge.Label, stickerInk);
            if (card.Out.activeSelf != out_)
                card.Out.SetActive(out_);

            // The ring fills with stun; while knocked out it turns pink and drains until the fighter wakes.
            float fill = out_ ? 0 : fighter.KoTime > 0 ? fighter.KoFraction : fighter.Stagger;
            card.Meter.fillAmount = fill;
            bool filling = fill > .01f;
            if (card.Meter.enabled != filling)
                card.Meter.enabled = filling;
            Tint(card.Meter, fighter.KoTime > 0 ? Hot : Color.Lerp(Sun, Hot, Mathf.Clamp01((fill - .4f) / .5f)));

            // Every new hit pops the card; near a knockout it trembles.
            float flash = fighter.HitFlashTime;
            if (flash > card.LastFlash + .01f)
                card.Pop.Value = 1.12f;
            card.LastFlash = flash;
            float pop = card.Pop.Step(1, 320, 14);
            float danger = out_ ? 0 : fighter.KoTime > 0 ? .35f : Mathf.Clamp01((fighter.Stagger - .6f) / .4f);
            Vector2 shake = danger > 0 ? new Vector2(Mathf.Sin(now * 51 + slot * 1.7f), Mathf.Sin(now * 43 + slot * 2.9f)) * (danger * 4) : Vector2.zero;
            card.Rect.anchoredPosition = card.Home + shake + new Vector2(0, won ? Mathf.Abs(Mathf.Sin(now * 7)) * 10 : 0);
            card.Rect.localScale = new Vector3(pop, pop, 1);
            int wins = director.Scores.Length > slot ? director.Scores[slot] : 0;
            FillStars(card.Pips, director.RoundsToWin, wins);
        }

        private void NameTags(Arena arena)
        {
            Camera view = director.View;
            for (int slot = 0; slot < tags.Length; slot++)
            {
                NameTag tag = tags[slot];
                bool visible = view && slot < arena.Count && !arena.Get(slot).Eliminated && director.State != MatchDirector.Phase.Results &&
                    !director.Paused;
                if (visible)
                {
                    Vector3 point = view.WorldToScreenPoint(arena.Get(slot).BodyAt(1).position + Vector3.up * .68f);
                    bool inside = RectTransformUtility.ScreenPointToLocalPointInRectangle(root, point,
                        canvas.renderMode == RenderMode.ScreenSpaceOverlay ? null : view, out Vector2 local);
                    visible = point.z > 0 && inside;
                    if (visible)
                        tag.Rect.anchoredPosition = local + new Vector2(0, 26);
                }
                if (tag.Rect.gameObject.activeSelf != visible)
                    tag.Rect.gameObject.SetActive(visible);
                if (!visible)
                    continue;
                Write(tag.Label, tagTexts[slot]);
                Color tint = director.ColorOf(slot);
                Tint(tag.Back, tint);
                Tint(tag.Arrow, tint);
                Tint(tag.Label, InkOn(tint));
            }
        }

        private void Banner(Arena arena, float now)
        {
            string text = "";
            Color color = Paper, burstColor = Hot;
            int size = 110, medal = -1;
            float scale = 1, alpha = 1, burstScale = 0, bandIn = -1;
            Color bandColor = Ink;
            switch (director.State)
            {
                case MatchDirector.Phase.Countdown:
                {
                    // 3, 2, 1: each number lands with a bounce on a burst of its own color.
                    int number = Mathf.Clamp(3 - Mathf.FloorToInt(director.Timer / .8f), 1, 3);
                    float local = Mathf.Repeat(director.Timer, .8f) / .8f;
                    text = Numbers[number];
                    size = 250;
                    scale = Mathf.LerpUnclamped(1.6f, 1, EaseOutBack(Mathf.Clamp01(local * 3.5f)));
                    burstColor = number == 3 ? Hot : number == 2 ? Sun : Cobalt;
                    burstScale = EaseOutBack(Mathf.Clamp01(local * 4)) * .9f;
                    break;
                }
                case MatchDirector.Phase.Fight when director.Timer >= MatchDirector.SuddenDeathAt && director.Timer < MatchDirector.SuddenDeathAt + 2.2f:
                {
                    float t = (director.Timer - MatchDirector.SuddenDeathAt) / 2.2f;
                    alpha = 1 - Mathf.Pow(t, 4);
                    text = "¡MUERTE SÚBITA!";
                    size = 100;
                    bandColor = Hot;
                    bandIn = EaseOutBack(Mathf.Clamp01(t * 6));
                    scale = Mathf.LerpUnclamped(1.3f, 1, EaseOutBack(Mathf.Clamp01(t * 5)));
                    break;
                }
                case MatchDirector.Phase.Fight when director.Timer < .9f:
                {
                    float t = director.Timer / .9f;
                    scale = Mathf.LerpUnclamped(1.5f, 1, EaseOutBack(Mathf.Clamp01(t * 3)));
                    alpha = 1 - Mathf.Pow(t, 3);
                    text = "¡PELEA!";
                    size = 210;
                    color = Sun;
                    burstScale = 1.1f + t * .6f;
                    break;
                }
                case MatchDirector.Phase.RoundOver:
                {
                    int winner = director.RoundWinner;
                    if (bannerWinner != winner)
                    {
                        bannerWinner = winner;
                        bannerWinText = winner < 0 ? "¡EMPATE!" : $"¡{director.NameOf(winner).ToUpperInvariant()} GANA LA RONDA!";
                    }
                    text = bannerWinText;
                    size = 92;
                    color = winner < 0 ? Paper : Color.Lerp(director.AccentOf(winner), Color.white, .15f);
                    float t = Mathf.Clamp01(director.Timer / .35f);
                    bandIn = EaseOutBack(t);
                    scale = Mathf.LerpUnclamped(1.4f, 1, EaseOutBack(Mathf.Clamp01(director.Timer / .3f)));
                    medal = winner;
                    break;
                }
            }
            if (bannerSize != size)
            {
                bannerSize = size;
                banner.fontSize = size;
            }
            Write(banner, text);
            Tint(banner, new Color(color.r, color.g, color.b, alpha));
            banner.rectTransform.localScale = new Vector3(scale, scale, 1);
            bool band = bandIn >= 0 && text.Length > 0;
            Show(bannerBand.Rect.gameObject, band);
            if (band)
            {
                Tint(bannerBand.Face, new Color(bandColor.r, bandColor.g, bandColor.b, alpha));
                bannerBand.Rect.anchoredPosition = new Vector2((bandIn - 1) * 2600, 0);
            }
            bool burstShown = burstScale > 0 && text.Length > 0;
            Show(bannerBurst.gameObject, burstShown);
            if (burstShown)
            {
                Tint(bannerBurst, new Color(burstColor.r, burstColor.g, burstColor.b, alpha));
                bannerBurst.rectTransform.localScale = new Vector3(burstScale, burstScale, 1);
                bannerBurst.rectTransform.localRotation = Quaternion.Euler(0, 0, now * 25);
            }
            bool medalShown = medal >= 0 && medal < arena.Count;
            Show(bannerMedal.gameObject, medalShown);
            // The winner's portrait sits left of the words, and the two together stay centered.
            float shift = medalShown ? 90 : 0;
            banner.rectTransform.anchoredPosition = new Vector2(shift, 0);
            if (medalShown)
            {
                int look = arena.PaletteOf(medal);
                ShowPortrait(bannerFace, look, Expression.Happy);
                Tint(bannerDisc, Palette.All[look].Suit);
                float pop = EaseOutBack(Mathf.Clamp01((director.Timer - .15f) / .3f));
                bannerMedal.localScale = new Vector3(pop, pop, 1);
                bannerMedal.anchoredPosition = new Vector2(shift - banner.preferredWidth / 2 * scale - 110, 6);
                bannerMedal.localRotation = Quaternion.Euler(0, 0, Mathf.Sin(now * 4) * 6);
            }
        }

        private void RefreshResults(Arena arena, float now)
        {
            int champion = director.Champion;
            resultsRays.rectTransform.localRotation = Quaternion.Euler(0, 0, now * 6);
            championTitle.rectTransform.localRotation = Quaternion.Euler(0, 0, -3 + Mathf.Sin(now * 2.2f) * 1.5f);
            float beat = 1 + Mathf.Sin(now * 4.4f) * .03f;
            championTitle.rectTransform.localScale = new Vector3(2 - beat, beat, 1);
            if (champion >= 0 && champion < arena.Count)
            {
                int look = arena.PaletteOf(champion);
                ShowPortrait(championFace, look, Expression.Happy);
                Tint(championDisc, Palette.All[look].Suit);
                Write(championName, UpperNames[look]);
                Write(championWho, controllers[champion]);
                FillStars(championStars, director.RoundsToWin, director.Scores[champion]);
            }
            for (int i = 0; i < chips.Length; i++)
            {
                ScoreChip chip = chips[i];
                bool shown = i < arena.Count;
                if (chip.Sheet.Rect.gameObject.activeSelf != shown)
                    chip.Sheet.Rect.gameObject.SetActive(shown);
                if (!shown)
                    continue;
                // Only as many columns as fighters, centered; they rise in one after another.
                float rise = 1 - Arrival(resultsLayer, .3f + i * .07f);
                chip.Sheet.Rect.anchoredPosition = new Vector2((i - (arena.Count - 1) / 2f) * 330, -655 - rise * 600);
                Color suit = Palette.All[arena.PaletteOf(i)].Suit;
                Tint(chip.Band, suit);
                Tint(chip.Name, InkOn(suit));
                Write(chip.Name, names[i]);
                Write(chip.Values[0], Number(director.Scores[i]));
                Write(chip.Values[1], Number(director.Knockouts[i]));
                Write(chip.Values[2], Number(director.Ejections[i]));
                Mark(chip.Sheet, i == champion);
            }
            for (int i = 0; i < resultButtons.Length; i++)
                Style(resultButtons[i], i == resultChoice);
        }
    }
}
