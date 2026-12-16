using helengine;

namespace Engrenagens {
    /// <summary>Presentation of Bastião on the 640 by 480 GameCube canvas.</summary>
    public static class GameCubeView {
        /// <summary>The loader attaches a runtime ID before the authored components.</summary>
        public static T Required<T>(Entity node) where T : Component {
            for (int i = 0; i < node.Components.Count; i++) {
                if (node.Components[i] is T component) return component;
            }
            throw new System.InvalidOperationException("BastiaoGC: missing presentation component");
        }

        /// <summary>Each authored effect corresponds to one simulation event, starting at one.</summary>
        public static void Sound(Entity arena, int cue) {
            var effects = arena.Children[arena.Children.Count - 2];
            Required<AudioSourceComponent>(effects.Children[cue - 1]).Play();
        }

        /// <summary>Check the launcher header and all 32 by 32 luminance samples before accepting input.</summary>
        public static bool ValidTile(string data) {
            if (data == null || data.Length != 1038 || !data.StartsWith("GCS1:")) return false;
            int expected = 0;
            for (int i = 5; i < 14; i++) {
                int digit = data[i] - '0';
                if (digit < 0 || digit > 9) return false;
                expected = expected * 10 + digit;
            }
            int sum = 0;
            for (int i = 0; i < 1024; i++) {
                int pixel = data[14 + i];
                if (pixel < 65 || pixel > 96) return false;
                sum += (i + 1) * pixel;
            }
            return sum == expected;
        }

        /// <summary>Build the plaque with the same local tile used by the PS1 covers.</summary>
        public static RuntimeTexture Open(Entity arena, RenderManager2D renderer, string data) {
            if (!ValidTile(data)) return null;
            var pixels = new TextureAsset {
                Width = 32, Height = 32, ColorFormat = TextureAssetColorFormat.Rgba32,
                AlphaPrecision = TextureAssetAlphaPrecision.A8, Colors = new byte[4096]
            };
            for (int i = 0; i < 1024; i++) {
                byte level = (byte)((data[i + 14] - 65) * 255 / 31);
                pixels.Colors[i * 4] = level;
                pixels.Colors[i * 4 + 1] = level;
                pixels.Colors[i * 4 + 2] = level;
                pixels.Colors[i * 4 + 3] = 255;
            }
            var plaque = new SpriteComponent {
                Size = new int2(36, 36), Color = new byte4(255, 185, 79, 255),
                Texture = renderer.BuildTextureFromRaw(pixels)
            };
            pixels.Dispose();
            var canvas = arena.Children[arena.Children.Count - 1];
            var texture = plaque.Texture;
            canvas.Children[5].AddComponent(plaque);
            return texture;
        }

        /// <summary>Format the remaining time without culture-specific format strings.</summary>
        static string Clock(int seconds) {
            return (seconds / 60).ToString() + ":" + (seconds % 60 < 10 ? "0" : "") + (seconds % 60).ToString();
        }

        /// <summary>Highlight the next usable relay, the wheel advance and the escape window.</summary>
        static string Hint(Siege game) {
            if (game.Hot) return "CALOR MAXIMO   /   Recolha-se";
            if (game.Phase >= 93) return game.Phase < 118 ? "ATENCAO   /   A roda vai girar" : "RODA EM MOVIMENTO";
            if (game.Lock > 0) return "DEFENDA O LACRE   /   " + Clock((game.Lock + 29) / 30);
            if (game.Flags == 3) return "PORTAO NORTE   /   Y para sair";
            if ((game.Flags & (game.Px < 0 ? 1 : 2)) == 0 && Siege.Length(Siege.Abs(game.Px) - 1310, game.Pz) < 185)
                return "Y   /   Ativar lacre";
            if (game.Cover >= 0) return "L   Espiar      R   Pulso      B   Soltar";
            if (game.Time < 180) return "A   Cobertura      X   Ombro      Z   Correr";
            return game.Flags == 0 ? "ATIVE OS DOIS LACRES   /   Y" : (game.Flags == 1 ? "LACRE B   /   Leste" : "LACRE A   /   Oeste");
        }

        /// <summary>Update the text and shapes authored in GameCubeScene using Helengine's 2D renderer.</summary>
        public static void Draw(Entity arena, Siege game, bool connected) {
            var rotor = arena.Children[arena.Children.Count - 3];
            // Use the same tooth coordinates as the collision boxes, including the rolling interval.
            float4.CreateFromYawPitchRoll((float)System.Math.Atan2(game.Bx[0], -game.Bz[0]), 0f, 0f, out float4 rotation);
            rotor.LocalOrientation = rotation;
            rotor.Children[4].Enabled = game.Phase >= 93;
            arena.Children[46].Enabled = (game.Flags & 1) == 0;
            arena.Children[47].Enabled = (game.Flags & 2) == 0;
            var ui = arena.Children[arena.Children.Count - 1].Children;
            bool battle = connected && game.Mode == Siege.Battle;
            for (int i = 0; i < ui.Count; i++) ui[i].Enabled = i < 6 ? !battle : battle;
            if (!battle) {
                var title = Required<TextComponent>(ui[2]);
                var message = Required<TextComponent>(ui[3]);
                var action = Required<TextComponent>(ui[4]);
                title.Text = "ENGRENAGENS";
                message.Text = "BASTIÃO   /   Ative os lacres A e B";
                action.Text = "START   /   Iniciar";
                if (!connected) {
                    message.Text = "Conecte o controle na porta 1";
                    action.Text = "";
                } else if (game.Mode == Siege.Pause) {
                    title.Text = "PAUSA";
                    message.Text = "L  Mira      R  Pulso      Y  Interagir";
                    action.Text = "START   /   Continuar";
                } else if (game.Mode == Siege.Won || game.Mode == Siege.Lost) {
                    title.Text = game.Mode == Siege.Won ? "PORTÃO ABERTO" : "FIM DE JOGO";
                    message.Text = "Tempo  " + Clock(game.Time / 30) + "     Tentativas  " + game.Attempts.ToString();
                    action.Text = "A   /   Jogar de novo";
                }
                return;
            }
            var status = Required<TextComponent>(ui[7]);
            status.Text = "VIDA   " + game.Health.ToString() + "       " + ((game.Flags & 1) != 0 ? "[A]" : " A ") +
                "    " + Clock((Siege.Limit - game.Time + 29) / 30) + "    " + ((game.Flags & 2) != 0 ? "[B]" : " B ") +
                "       CALOR   " + game.Heat.ToString();
            Required<RoundedRectComponent>(ui[8]).Size = new int2(235 * game.Health / 100, 5);
            ui[9].Enabled = game.Heat > 0;
            if (game.Heat > 0) Required<RoundedRectComponent>(ui[9]).Size = new int2(235 * game.Heat / 100, 5);
            Required<TextComponent>(ui[10]).Text = game.Target < 0 ? "+" : "[+]";
            Required<TextComponent>(ui[11]).Text = Hint(game);
        }
    }
}
