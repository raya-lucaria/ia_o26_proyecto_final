using UnityEngine;

namespace GangFight
{
    internal readonly struct Palette
    {
        public readonly string Name;
        public readonly Color Suit, Trim, Mask, Accent, Skin, Boots;
        public readonly int Style;

        public Palette(string name, string suit, string trim, string mask, string accent, string skin, string boots, int style)
        {
            Name = name;
            Suit = Visuals.Hex(suit);
            Trim = Visuals.Hex(trim);
            Mask = Visuals.Hex(mask);
            Accent = Visuals.Hex(accent);
            Skin = Visuals.Hex(skin);
            Boots = Visuals.Hex(boots);
            Style = style;
        }

        public static readonly Palette[] All =
        {
            new("Chile", "E8452C", "FFC93C", "E8452C", "FFF3D6", "C98B5E", "F4EFE6", 0),
            new("Marea", "13B5B8", "F1F3F8", "0F8C96", "FFD23F", "8D5A3B", "1D2B44", 1),
            new("Elote", "F6B93B", "6C3FB5", "F6B93B", "E8452C", "E3AE86", "6C3FB5", 2),
            new("Jacaranda", "9B6CF2", "FF7EB6", "2A2342", "FFFFFF", "6B4630", "FF7EB6", 3),
            new("Nopal", "2E9E4F", "F2E14C", "2E9E4F", "FFFFFF", "A86B47", "1F3A2A", 1),
            new("Pitaya", "FF4F8B", "1EC8A5", "FF4F8B", "FFE15C", "D79A73", "1EC8A5", 3),
            new("Obsidiana", "3A3A4E", "C9CED8", "1A1A26", "FF5A3C", "7A4B33", "C9CED8", 2),
            new("Cempasúchil", "FF8C1A", "7A2E8E", "FF8C1A", "FFF0B3", "C68A5C", "7A2E8E", 0)
        };
    }

    // The visible luchador. Meshes follow the physical bodies through Smoothing; the face changes with the
    // fighter's state.
    internal sealed class FighterLook
    {
        private static readonly Texture2D[][] masks = new Texture2D[8][];
        private readonly Arena arena;
        private readonly Fighter fighter;
        private readonly int slot, palette;
        private readonly Material suit, mask;
        private readonly Transform head, stars;
        private Expression shown = (Expression)(-1);
        private float blinkTimer, blinkLeft, flash, lastHitFlash, starsAngle;
        // Gummy body: a damped spring squashes the trunk on landings and hits and stretches it on jumps.
        private readonly Transform body;
        private readonly Transform[] gloves = new Transform[2];
        private float squash, squashSpeed, dustTimer, lastVertical;
        private bool wasGrounded = true;
        private readonly System.Random random;

        public Palette Palette { get; }
        public Texture2D Portrait => Masks(palette)[(int)Expression.Normal];

        // Builds every luchador's mask a frame at a time so the menus never hitch.
        public static System.Collections.IEnumerator Prewarm()
        {
            for (int i = 0; i < Palette.All.Length; i++)
            {
                Masks(i);
                yield return null;
            }
        }

        public static Texture2D[] Masks(int palette)
        {
            int index = Mathf.Abs(palette) % Palette.All.Length;
            if (masks[index] == null)
            {
                Palette p = Palette.All[index];
                masks[index] = TextureKit.MaskSet(p.Style, p.Mask, p.Trim, p.Accent, p.Skin);
            }
            return masks[index];
        }

        public FighterLook(Arena arena, Fighter fighter, int slot, int palette)
        {
            this.arena = arena;
            this.fighter = fighter;
            this.slot = slot;
            this.palette = palette = Mathf.Abs(palette) % Palette.All.Length;
            random = new System.Random(slot * 31 + 7);
            Palette = Palette.All[palette];
            Palette p = Palette;

            suit = Visuals.Textured(Texture2D.whiteTexture, p.Suit, .42f, 0, null, Texture2D.whiteTexture, Color.black, unique: true);
            Material trunks = Visuals.Paint(p.Trim, .45f);
            Material skin = Visuals.Paint(p.Skin, .35f);
            Material tights = Visuals.Paint(Color.Lerp(p.Suit, Color.black, .22f), .4f);
            Material gloves = Visuals.Paint(p.Trim, .5f);
            Material boots = Visuals.Paint(p.Boots, .55f);
            Material sole = Visuals.Paint(Visuals.Hex("1A1822"), .3f);
            Material gold = Visuals.Paint(Visuals.Hex("FFC93C"), .62f, .35f);
            mask = Visuals.Textured(Masks(palette)[0], Color.white, .38f, 0, null, Texture2D.whiteTexture, Color.black, unique: true);

            Transform container = arena.VisualRoot;
            // Trunk: one smooth bean from hips to collar, with trunks and a championship belt.
            Transform trunk = Smoothing.Follow(fighter.BodyAt(0), container, $"Cuerpo {slot + 1}");
            float coreHeight = Fighter.UpperBodyPoint(0, 1.04f, 0).y;
            // Everything on the trunk hangs from a pivot at foot level so squashing keeps the feet planted.
            body = new GameObject("Gomita").transform;
            body.SetParent(trunk, false);
            body.localPosition = Vector3.down * coreHeight;
            Vector2[] profile = MeshKit.SmoothProfile(new[]
            {
                new Vector2(.33f, 0), new Vector2(.345f, .1f), new Vector2(.40f, .19f), new Vector2(.5f, .245f),
                new Vector2(.64f, .268f), new Vector2(.82f, .262f), new Vector2(1.0f, .268f), new Vector2(1.16f, .28f),
                new Vector2(1.3f, .262f), new Vector2(1.4f, .2f), new Vector2(1.46f, .1f), new Vector2(1.48f, 0)
            }, 3);
            Visuals.Mesh("Tronco", MeshKit.Lathe("tronco", profile, 40, .9f), this.body, Vector3.zero, Vector3.one, suit);
            Vector2[] shorts = MeshKit.SmoothProfile(new[]
            {
                new Vector2(.34f, .1f), new Vector2(.40f, .197f), new Vector2(.5f, .252f), new Vector2(.64f, .27f),
                new Vector2(.8f, .261f)
            }, 3);
            Visuals.Mesh("Calzón", MeshKit.Lathe("calzon", shorts, 40, .9f), this.body, Vector3.zero, Vector3.one, trunks);
            const float beltY = .80f;
            Visuals.Mesh("Cinturón", MeshKit.Torus(.262f, .048f, 40, 10), this.body, new Vector3(0, beltY, 0), Quaternion.identity,
                new Vector3(1, 1, .9f), gold);
            Visuals.Mesh("Hebilla", MeshKit.RoundedBox(new Vector3(.19f, .14f, .05f), .03f), this.body,
                new Vector3(0, beltY, .262f * .9f + .03f), Vector3.one, gold);
            Visuals.Mesh("Estrella", MeshKit.Star(5, .45f, .25f), this.body, new Vector3(0, beltY, .262f * .9f + .06f),
                Quaternion.identity, Vector3.one * .045f, Visuals.Paint(p.Trim, .6f));

            // Head with the luchador mask and the stars shown while knocked out.
            head = Smoothing.Follow(fighter.BodyAt(1), container, $"Cabeza {slot + 1}");
            Visuals.Mesh("Máscara", MeshKit.Sphere(48, 28), head, new Vector3(0, .03f, .01f), new Vector3(.68f, .66f, .66f), mask);
            stars = new GameObject("Estrellas KO").transform;
            stars.SetParent(head, false);
            stars.localPosition = new Vector3(0, .42f, 0);
            Material starGlow = Visuals.Glow(Visuals.Hex("FFE066"), 3.2f);
            for (int i = 0; i < 3; i++)
            {
                float angle = i * Mathf.PI * 2 / 3;
                Visuals.Mesh("Estrella", MeshKit.Star(5, .45f, .35f), stars, new Vector3(Mathf.Sin(angle) * .3f, 0, Mathf.Cos(angle) * .3f),
                    Quaternion.identity, Vector3.one * .075f, starGlow, false);
            }
            stars.gameObject.SetActive(false);

            for (int side = 0; side < 2; side++)
            {
                float sign = side == 0 ? -1 : 1;
                // Arms: shoulder ball, sleeve and glove.
                Transform arm = Smoothing.Follow(fighter.BodyAt(side == 0 ? 2 : 4), container, $"Brazo {slot + 1}.{side}");
                Vector3 armRest = Fighter.UpperBodyPoint(sign * .413f, 1.22f, .025f);
                Vector3 shoulder = Fighter.UpperBodyPoint(sign * .374f, 1.56f, .02f) - armRest;
                Vector3 fist = Fighter.UpperBodyPoint(sign * .428f, .94f, .05f) - armRest;
                Vector3 a = Vector3.Lerp(shoulder, fist, .06f), b = Vector3.Lerp(shoulder, fist, .78f);
                Visuals.Mesh("Hombro", MeshKit.Sphere(20, 12), arm, shoulder + Vector3.down * .03f, Vector3.one * .27f, suit);
                Visuals.Mesh("Brazo", MeshKit.Capsule(.115f, (b - a).magnitude), arm, (a + b) / 2,
                    Quaternion.FromToRotation(Vector3.up, b - a), Vector3.one, skin);
                Visuals.Mesh("Muñequera", MeshKit.Cylinder(20), arm, Vector3.Lerp(shoulder, fist, .8f),
                    Quaternion.FromToRotation(Vector3.up, b - a), new Vector3(.245f, .07f, .245f), trunks);
                this.gloves[side] = Visuals.Mesh("Guante", MeshKit.Sphere(24, 14), arm, fist, Quaternion.identity, new Vector3(.31f, .3f, .33f), gloves).transform;

                // Legs: tights, tall boots and soles.
                Transform leg = Smoothing.Follow(fighter.BodyAt(side == 0 ? 3 : 5), container, $"Pierna {slot + 1}.{side}");
                Vector3 legRest = Fighter.LegPoint(sign * .188f, .55f, -.01f);
                Vector3 hip = Fighter.LegPoint(sign * .185f, .97f, 0) - legRest;
                Vector3 boot = Fighter.LegPoint(sign * .191f, .155f, .066f) - legRest;
                Visuals.Mesh("Muslo", MeshKit.Capsule(.125f, .36f), leg, new Vector3(0, (hip.y + boot.y) * .5f + .06f, 0), Vector3.one, tights);
                Visuals.Mesh("Caña", MeshKit.Cylinder(24, true, .92f), leg, new Vector3(boot.x, boot.y + .14f, .01f),
                    new Vector3(.28f, .22f, .28f), boots);
                Visuals.Mesh("Bota", MeshKit.RoundedBox(new Vector3(.27f, .15f, .37f), .065f), leg,
                    new Vector3(boot.x, boot.y - .005f, boot.z), Vector3.one, boots);
                Visuals.Mesh("Suela", MeshKit.RoundedBox(new Vector3(.28f, .045f, .38f), .02f), leg,
                    new Vector3(boot.x, boot.y - .075f, boot.z), Vector3.one, sole);
                Visuals.Mesh("Agujeta", MeshKit.RoundedBox(new Vector3(.12f, .12f, .03f), .015f), leg,
                    new Vector3(boot.x, boot.y + .1f, boot.z + .1f), Quaternion.Euler(-12, 0, 0), Vector3.one, trunks);
            }
            blinkTimer = 1.5f + (float)random.NextDouble() * 2.5f;
        }

        public void Update(float dt)
        {
            if (fighter.Eliminated)
                return;
            blinkTimer -= dt;
            if (blinkTimer <= 0)
            {
                blinkLeft = .11f;
                blinkTimer = 1.8f + (float)random.NextDouble() * 3.2f;
            }
            blinkLeft = Mathf.Max(0, blinkLeft - dt);

            Expression expression;
            if (fighter.KoTime > 0)
                expression = Expression.Knockout;
            else if (arena.Finished && arena.Winner == slot)
                expression = Expression.Happy;
            else if (fighter.HitFlashTime > .28f)
                expression = Expression.Hurt;
            else if (fighter.Hanging || fighter.Stagger > .7f)
                expression = Expression.Scared;
            else if (fighter.Attacking || fighter.Gripping)
                expression = Expression.Angry;
            else
                expression = blinkLeft > 0 ? Expression.Blink : Expression.Normal;
            if (expression != shown)
            {
                shown = expression;
                mask.SetTexture("_BaseMap", Masks(palette)[(int)expression]);
            }

            if (fighter.HitFlashTime > lastHitFlash + .01f)
            {
                flash = .14f;
                squashSpeed -= 1.4f;
            }
            lastHitFlash = fighter.HitFlashTime;
            flash = Mathf.Max(0, flash - dt);
            Color glow = Color.white * (flash / .14f) * .9f;
            suit.SetColor("_EmissionColor", glow);
            mask.SetColor("_EmissionColor", glow * .6f);

            Gummy(dt);

            bool dazed = fighter.KoTime > 0;
            if (stars.gameObject.activeSelf != dazed)
                stars.gameObject.SetActive(dazed);
            if (dazed)
            {
                starsAngle += dt * 260;
                stars.rotation = Quaternion.Euler(0, starsAngle, 0);
                stars.position = head.position + Vector3.up * .42f;
                for (int i = 0; i < stars.childCount; i++)
                    stars.GetChild(i).localRotation = Quaternion.Euler(0, -starsAngle * 2, 0);
            }
        }

        private void Gummy(float dt)
        {
            if (dt <= 0)
                return;
            bool grounded = fighter.Grounded;
            float vertical = fighter.Velocity.y;
            if (grounded && !wasGrounded && lastVertical < -2.5f)
                squashSpeed -= Mathf.Min(2.6f, -lastVertical * .32f);
            if (!grounded && wasGrounded && vertical > 2.5f)
                squashSpeed += 1.6f;
            wasGrounded = grounded;
            lastVertical = vertical;
            // Damped spring, a little bouncy, integrated in small steps for stability.
            for (float left = dt; left > 0; left -= .01f)
            {
                float step = Mathf.Min(.01f, left);
                squashSpeed += (-210 * squash - 11 * squashSpeed) * step;
                squash += squashSpeed * step;
            }
            squash = Mathf.Clamp(squash, -.24f, .2f);
            body.localScale = new Vector3(1 - squash * .55f, 1 + squash, 1 - squash * .55f);

            // Gloves clench while gripping.
            for (int side = 0; side < 2; side++)
            {
                bool closed = fighter.Reaching(side);
                Vector3 target = closed ? new Vector3(.27f, .27f, .3f) : new Vector3(.31f, .3f, .33f);
                gloves[side].localScale = Vector3.Lerp(gloves[side].localScale, target, 1 - Mathf.Exp(-dt * 18));
            }

            // Dust kicks up behind running feet.
            Vector3 planar = Vector3.ProjectOnPlane(fighter.Velocity, Vector3.up);
            dustTimer -= dt;
            if (grounded && planar.magnitude > 3.6f && dustTimer <= 0 && Effects.Current != null)
            {
                dustTimer = .16f;
                Effects.Current.Dust(fighter.Position + Vector3.down * .72f - planar.normalized * .2f, .05f);
            }
        }
    }
}
