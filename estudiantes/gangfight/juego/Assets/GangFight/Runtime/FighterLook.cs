using UnityEngine;

namespace GangFight
{
    internal readonly struct Palette
    {
        public readonly string Name;
        // Suit is the color of the gummy candy itself; Glow is the deeper light that scatters through it.
        public readonly Color Suit, Trim, Mask, Accent, Skin, Boots, Glow;
        public readonly int Style;

        public Palette(string name, string suit, string trim, string mask, string accent, string skin, string boots, int style, string glow)
        {
            Name = name;
            Suit = Visuals.Hex(suit);
            Trim = Visuals.Hex(trim);
            Mask = Visuals.Hex(mask);
            Accent = Visuals.Hex(accent);
            Skin = Visuals.Hex(skin);
            Boots = Visuals.Hex(boots);
            Style = style;
            Glow = Visuals.Hex(glow);
        }

        public static readonly Palette[] All =
        {
            new("Chile", "E8452C", "FFC93C", "E8452C", "FFF3D6", "C98B5E", "F4EFE6", 0, "FF4A2E"),
            new("Marea", "13B5B8", "F1F3F8", "0F8C96", "FFD23F", "8D5A3B", "1D2B44", 1, "2EE6E0"),
            new("Elote", "F6B93B", "6C3FB5", "F6B93B", "E8452C", "E3AE86", "6C3FB5", 2, "FFC21A"),
            new("Jacaranda", "9B6CF2", "FF7EB6", "2A2342", "FFFFFF", "6B4630", "FF7EB6", 3, "B07CFF"),
            new("Nopal", "2E9E4F", "F2E14C", "2E9E4F", "FFFFFF", "A86B47", "1F3A2A", 1, "47D964"),
            new("Pitaya", "FF4F8B", "1EC8A5", "FF4F8B", "FFE15C", "D79A73", "1EC8A5", 3, "FF3D7A"),
            // Volcanic glass: a smoky candy with embers glowing inside when the light comes from behind.
            new("Obsidiana", "3A3A4E", "C9CED8", "1A1A26", "FF5A3C", "7A4B33", "C9CED8", 2, "FF5A2C"),
            new("Cempasúchil", "FF8C1A", "7A2E8E", "FF8C1A", "FFF0B3", "C68A5C", "7A2E8E", 0, "FF9A14")
        };
    }

    // The visible luchador: a gummy candy wearing a satin mask, trunks, a championship belt and boots. Meshes
    // follow the physical bodies through Smoothing; the face changes with the fighter's state and the jelly
    // squashes, wobbles and jiggles on its own springs.
    internal sealed class FighterLook
    {
        private static readonly TextureKit.MaskTextures[] masks = new TextureKit.MaskTextures[8];
        private readonly Arena arena;
        private readonly Fighter fighter;
        private readonly int slot, palette;
        private readonly Material jelly, mask;
        private readonly Transform head, face, crest, stars;
        private Expression shown = (Expression)(-1);
        private float blinkTimer, blinkLeft, flash, lastHitFlash, starsAngle;
        // Gummy body: a damped spring squashes the trunk on landings and hits and stretches it on jumps,
        // another sways it against the body's acceleration, and the head and its decoration lag a little.
        private readonly Transform body;
        private readonly Transform[] gloves = new Transform[2];
        private float squash, squashSpeed, dustTimer, lastVertical;
        private Vector3 sway, swaySpeed, jiggle, jiggleSpeed, crestJiggle, crestSpeed, lastBodyVelocity, lastHeadVelocity, lastHeadPosition;
        private bool wasGrounded = true, primed;
        private readonly System.Random random;

        public Palette Palette { get; }
        public Texture2D Portrait => Masks(palette)[(int)Expression.Normal];

        // Computes every luchador's mask pixels on worker threads, then uploads one texture per frame so the menus
        // never hitch.
        private static readonly System.Threading.Tasks.Task<TextureKit.MaskPixels>[] pending =
            new System.Threading.Tasks.Task<TextureKit.MaskPixels>[8];

        private static System.Threading.Tasks.Task<TextureKit.MaskPixels> Pixels(int index)
        {
            if (pending[index] == null)
            {
                Palette p = Palette.All[index];
                pending[index] = System.Threading.Tasks.Task.Run(() => TextureKit.MaskData(p.Style, p.Mask, p.Trim, p.Accent, p.Suit));
            }
            return pending[index];
        }

        public static System.Collections.IEnumerator Prewarm()
        {
            for (int i = 0; i < Palette.All.Length; i++)
                Pixels(i);
            for (int i = 0; i < Palette.All.Length; i++)
            {
                while (!pending[i].IsCompleted)
                    yield return null;
                if (masks[i] != null)
                    continue;
                TextureKit.MaskPixels data = pending[i].Result;
                var faces = new Texture2D[data.Faces.Length];
                for (int e = 0; e < faces.Length; e++)
                {
                    faces[e] = TextureKit.UploadFace(data, e);
                    yield return null;
                }
                Texture2D normals = TextureKit.UploadNormals(data);
                if (masks[i] == null)
                    masks[i] = new TextureKit.MaskTextures { Faces = faces, Normals = normals };
                yield return null;
            }
        }

        private static TextureKit.MaskTextures MaskSet(int palette)
        {
            int index = Mathf.Abs(palette) % Palette.All.Length;
            if (masks[index] == null)
            {
                float started = Time.realtimeSinceStartup;
                TextureKit.MaskPixels data = Pixels(index).Result;
                var faces = new Texture2D[data.Faces.Length];
                for (int e = 0; e < faces.Length; e++)
                    faces[e] = TextureKit.UploadFace(data, e);
                masks[index] = new TextureKit.MaskTextures { Faces = faces, Normals = TextureKit.UploadNormals(data) };
                if (Surfaces.Profile)
                    Debug.Log($"GANGFIGHT_MASK {(Time.realtimeSinceStartup - started) * 1000:F0}ms {Palette.All[index].Name}");
            }
            return masks[index];
        }

        public static Texture2D[] Masks(int palette) => MaskSet(palette).Faces;

        public FighterLook(Arena arena, Fighter fighter, int slot, int palette)
        {
            this.arena = arena;
            this.fighter = fighter;
            this.slot = slot;
            this.palette = palette = Mathf.Abs(palette) % Palette.All.Length;
            random = new System.Random(slot * 31 + 7);
            Palette = Palette.All[palette];
            Palette p = Palette;

            // The candy and its costume share one shader so everything is lit as one material family.
            jelly = Visuals.Gummy(p.Suit, .84f, p.Glow, p.Name == "Obsidiana" ? 1.8f : 1.1f, .58f, .5f, .26f, sparkle: 1);
            TextureKit.MaskTextures set = MaskSet(palette);
            mask = Visuals.Gummy(Color.white, 1, Color.Lerp(p.Mask, Color.white, .2f), .1f, .3f, .3f, .05f, set.Faces[0], set.Normals, .9f);
            Material trunks = Visuals.Gummy(p.Trim, .72f, p.Trim, .1f, .3f, .3f, .05f);
            Material boots = Visuals.Gummy(p.Boots, .74f, p.Boots, .08f, .3f, .3f, .04f);
            Material laces = Visuals.Gummy(Color.Lerp(p.Trim, Color.white, .55f), .5f, p.Trim, .05f, .3f, .2f, .04f);
            Material sole = Visuals.Paint(Visuals.Hex("1C1A22"), .35f);
            Material gold = Visuals.Paint(Visuals.Hex("E8B640"), .82f, 1);
            Material tape = Visuals.Gummy(Visuals.Hex("F4F1EA"), .45f, Visuals.Hex("F4F1EA"), .05f, .3f, .2f, .04f);

            Transform container = arena.VisualRoot;
            // Trunk: one plump gumdrop from the hips to under the head, with trunks and a championship belt.
            Transform trunk = Smoothing.Follow(fighter.BodyAt(0), container, $"Cuerpo {slot + 1}");
            float coreHeight = Fighter.UpperBodyPoint(0, 1.04f, 0).y;
            // Everything on the trunk hangs from a pivot at foot level so squashing keeps the feet planted.
            body = new GameObject("Gomita").transform;
            body.SetParent(trunk, false);
            body.localPosition = Vector3.down * coreHeight;
            Vector2[] profile = MeshKit.SmoothProfile(new[]
            {
                new Vector2(.34f, 0), new Vector2(.355f, .11f), new Vector2(.4f, .23f), new Vector2(.47f, .3f),
                new Vector2(.56f, .335f), new Vector2(.68f, .34f), new Vector2(.82f, .325f), new Vector2(.98f, .3f),
                new Vector2(1.12f, .27f), new Vector2(1.24f, .24f), new Vector2(1.34f, .205f), new Vector2(1.42f, .15f),
                new Vector2(1.48f, .07f), new Vector2(1.495f, 0)
            }, 4);
            Visuals.Mesh("Gomita", MeshKit.Lathe("gomita-pera", profile, 48, .9f), body, Vector3.zero, Vector3.one, jelly);
            Vector2[] shorts = MeshKit.SmoothProfile(new[]
            {
                new Vector2(.35f, .11f), new Vector2(.4f, .245f), new Vector2(.47f, .316f), new Vector2(.56f, .35f),
                new Vector2(.645f, .356f)
            }, 4);
            Visuals.Mesh("Calzón", MeshKit.Lathe("calzon-pera", shorts, 48, .9f), body, Vector3.zero, Vector3.one, trunks);
            const float beltY = .655f, beltRadius = .352f;
            Visuals.Mesh("Cinturón", MeshKit.Torus(beltRadius, .04f, 48, 10), body, new Vector3(0, beltY, 0), Quaternion.identity,
                new Vector3(1, 1, .9f), gold);
            Visuals.Mesh("Hebilla", MeshKit.RoundedBox(new Vector3(.21f, .15f, .05f), .035f), body,
                new Vector3(0, beltY, beltRadius * .9f + .03f), Vector3.one, gold);
            Visuals.Mesh("Estrella", MeshKit.Star(5, .45f, .25f), body, new Vector3(0, beltY, beltRadius * .9f + .062f),
                Quaternion.identity, Vector3.one * .05f, Visuals.Paint(p.Trim, .6f));

            // Head: a big round mask, a little wider than tall, with the decoration and the knockout stars.
            head = Smoothing.Follow(fighter.BodyAt(1), container, $"Cabeza {slot + 1}");
            face = new GameObject("Cara").transform;
            face.SetParent(head, false);
            Visuals.Mesh("Máscara", MeshKit.Sphere(64, 36), face, FighterKit.HeadCenter, FighterKit.HeadRadii * 2, mask);
            crest = new GameObject("Adorno").transform;
            crest.SetParent(face, false);
            FighterKit.Crest(palette, crest);
            stars = new GameObject("Estrellas KO").transform;
            stars.SetParent(head, false);
            stars.localPosition = new Vector3(0, .55f, 0);
            Material starGlow = Visuals.Glow(Visuals.Hex("FFE066"), 3.2f);
            for (int i = 0; i < 3; i++)
            {
                float angle = i * Mathf.PI * 2 / 3;
                Visuals.Mesh("Estrella", MeshKit.Star(5, .45f, .35f), stars, new Vector3(Mathf.Sin(angle) * .34f, 0, Mathf.Cos(angle) * .34f),
                    Quaternion.identity, Vector3.one * .075f, starGlow, false);
            }
            stars.gameObject.SetActive(false);

            for (int side = 0; side < 2; side++)
            {
                float sign = side == 0 ? -1 : 1;
                // Arms: chubby jelly from a round shoulder down to a mitten fist with a thumb and taped wrist.
                Transform arm = Smoothing.Follow(fighter.BodyAt(side == 0 ? 2 : 4), container, $"Brazo {slot + 1}.{side}");
                Vector3 armRest = Fighter.UpperBodyPoint(sign * .413f, 1.22f, .025f);
                Vector3 shoulder = Fighter.UpperBodyPoint(sign * .374f, 1.56f, .02f) - armRest;
                Vector3 fist = Fighter.UpperBodyPoint(sign * .428f, .94f, .05f) - armRest;
                Vector3 axis = fist - shoulder;
                Quaternion along = Quaternion.FromToRotation(Vector3.up, -axis);
                Visuals.Mesh("Hombro", MeshKit.Sphere(24, 16), arm, shoulder + Vector3.down * .02f, Vector3.one * .3f, jelly);
                Visuals.Mesh("Brazo", FighterKit.Limb(.096f, .14f, axis.magnitude * .8f), arm, shoulder + axis * .84f, along, Vector3.one, jelly);
                Vector3 wrist = Vector3.Lerp(shoulder, fist, .74f);
                Visuals.Mesh("Venda", MeshKit.Torus(.104f, .028f, 24, 8), arm, wrist, Quaternion.FromToRotation(Vector3.up, axis), Vector3.one, tape);
                gloves[side] = new GameObject("Mano").transform;
                gloves[side].SetParent(arm, false);
                gloves[side].localPosition = fist + axis.normalized * .02f;
                Visuals.Mesh("Puño", MeshKit.Sphere(28, 18), gloves[side], Vector3.zero, new Vector3(.34f, .32f, .36f), jelly);
                Visuals.Mesh("Pulgar", MeshKit.Sphere(16, 10), gloves[side], new Vector3(-sign * .13f, .045f, .085f),
                    Quaternion.Euler(0, 0, sign * 30), new Vector3(.12f, .155f, .12f), jelly);

                // Legs: stubby jelly in tall luchador boots with laces, a cuff and a thick sole.
                Transform leg = Smoothing.Follow(fighter.BodyAt(side == 0 ? 3 : 5), container, $"Pierna {slot + 1}.{side}");
                Vector3 legRest = Fighter.LegPoint(sign * .188f, .55f, -.01f);
                Vector3 hip = Fighter.LegPoint(sign * .185f, .97f, 0) - legRest;
                Vector3 boot = Fighter.LegPoint(sign * .191f, .155f, .066f) - legRest;
                Vector3 ankle = new(boot.x, boot.y + .08f, boot.z - .03f);
                Vector3 thigh = hip - ankle;
                Visuals.Mesh("Pierna", FighterKit.Limb(.13f, .158f, thigh.magnitude), leg, ankle,
                    Quaternion.FromToRotation(Vector3.up, thigh), Vector3.one, jelly);
                Vector2[] shaft = MeshKit.SmoothProfile(new[]
                {
                    new Vector2(0, .14f), new Vector2(.08f, .146f), new Vector2(.18f, .152f), new Vector2(.25f, .158f), new Vector2(.26f, 0)
                }, 3);
                Visuals.Mesh("Caña", MeshKit.Lathe("cana-bota", shaft, 32, .94f), leg, new Vector3(boot.x, boot.y - .02f, boot.z - .025f),
                    Vector3.one, boots);
                Visuals.Mesh("Puño de bota", MeshKit.Torus(.158f, .03f, 32, 8), leg, new Vector3(boot.x, boot.y + .235f, boot.z - .025f),
                    Quaternion.identity, new Vector3(1, 1, .94f), laces);
                Visuals.Mesh("Bota", MeshKit.RoundedBox(new Vector3(.27f, .17f, .38f), .08f), leg,
                    new Vector3(boot.x, boot.y - .012f, boot.z + .012f), Vector3.one, boots);
                Visuals.Mesh("Suela", MeshKit.RoundedBox(new Vector3(.29f, .05f, .4f), .024f), leg,
                    new Vector3(boot.x, boot.y - .09f, boot.z + .012f), Vector3.one, sole);
                Visuals.Mesh("Agujetas", MeshKit.RoundedBox(new Vector3(.075f, .22f, .03f), .015f), leg,
                    new Vector3(boot.x, boot.y + .1f, boot.z - .025f + .148f), Quaternion.Euler(-4, 0, 0), Vector3.one, laces);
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
            jelly.SetColor("_EmissionColor", glow);
            mask.SetColor("_EmissionColor", glow * .6f);

            Gummy(dt);

            bool dazed = fighter.KoTime > 0;
            if (stars.gameObject.activeSelf != dazed)
                stars.gameObject.SetActive(dazed);
            if (dazed)
            {
                starsAngle += dt * 260;
                stars.rotation = Quaternion.Euler(0, starsAngle, 0);
                stars.position = head.position + Vector3.up * .55f;
                for (int i = 0; i < stars.childCount; i++)
                    stars.GetChild(i).localRotation = Quaternion.Euler(0, -starsAngle * 2, 0);
            }
        }

        // One damped spring step per axis, in small substeps so stiff springs stay stable.
        private static void Spring(ref Vector3 value, ref Vector3 speed, Vector3 push, float stiffness, float damping, float dt, float limit)
        {
            speed += push;
            for (float left = dt; left > 0; left -= .01f)
            {
                float step = Mathf.Min(.01f, left);
                speed += (-stiffness * value - damping * speed) * step;
                value += speed * step;
            }
            value = Vector3.ClampMagnitude(value, limit);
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
            // A gentle breath keeps idle fighters alive.
            float breath = Mathf.Sin(Time.time * 2.4f + slot * 1.7f) * .012f;
            body.localScale = new Vector3(1 - (squash + breath) * .55f, 1 + squash + breath, 1 - (squash + breath) * .55f);

            // The jelly lags behind sudden changes of speed: the body leans, the face and its decoration wobble.
            Vector3 bodyVelocity = fighter.Velocity;
            Vector3 headPosition = head.position;
            Vector3 headVelocity = primed ? (headPosition - lastHeadPosition) / dt : Vector3.zero;
            if (!primed)
                lastBodyVelocity = bodyVelocity;
            Vector3 bodyKick = Vector3.ClampMagnitude(bodyVelocity - lastBodyVelocity, 6);
            Vector3 headKick = primed ? Vector3.ClampMagnitude(headVelocity - lastHeadVelocity, 6) : Vector3.zero;
            primed = true;
            lastBodyVelocity = bodyVelocity;
            lastHeadVelocity = headVelocity;
            lastHeadPosition = headPosition;
            Spring(ref sway, ref swaySpeed, -bodyKick * .9f, 160, 9, dt, .9f);
            Spring(ref jiggle, ref jiggleSpeed, -headKick * .6f, 260, 10, dt, .05f);
            Spring(ref crestJiggle, ref crestSpeed, -headKick * 1.4f, 150, 6, dt, .09f);
            Vector3 lean = Quaternion.Inverse(body.parent.rotation) * sway;
            body.localRotation = Quaternion.Euler(lean.z * 7, 0, -lean.x * 7);
            face.localPosition = Quaternion.Inverse(head.rotation) * jiggle;
            Vector3 wobble = Quaternion.Inverse(face.rotation) * crestJiggle;
            crest.localRotation = Quaternion.Euler(wobble.z * 160, 0, -wobble.x * 160);

            // Fists clench while gripping.
            for (int side = 0; side < 2; side++)
            {
                bool closed = fighter.Reaching(side);
                Vector3 target = closed ? new Vector3(.86f, .88f, .9f) : Vector3.one;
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
