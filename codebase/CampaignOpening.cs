namespace Engrenagens {
    /// <summary>Timeline of the prison sequence up to the first movement input.</summary>
    public sealed class CampaignOpening {
        public const int StudioCount = 2;
        public const int MovieRate = 24;
        // Epic Games, then Microsoft Game Studios. Use whole frames at the movie rate.
        public static int StudioFrames(int index) {
            if (index == 0) return 143;
            if (index == 1) return 212;
            return 0;
        }

        public const int Ticks = 1643;
        public const int Rate = 30;
        public const int Near = 160;
        public const int SparkCount = 22;
        public const int SparkX = 206 * 16, SparkY = 745 * 16, SparkZ = 223 * 16;

        public static bool Sparks(int tick) {
            return tick >= 646 && tick < 703;
        }

        public static int SparkAge(int tick, int index) {
            return (tick + index * 73) % 11;
        }

        public static int SparkLeft(int age, int index) {
            return age * ((index * 43) % 13 - 6);
        }

        public static int SparkTop(int age, int index) {
            return age * age / 2 - age * (index % 6);
        }

        public static int SparkColor(int age) {
            return age < 3 ? 0xffedca : 0xfa9925;
        }

        public static int Blend(int a, int b, int weight) {
            return a + (((b - a) * weight) >> 8);
        }

        public static int SkinShift(int kind) {
            return kind == 8 ? 12 : 14;
        }

        public static bool Prelit(int kind) {
            return kind == 0 || kind == 8;
        }

        public static int Limit(int x, int min, int max) {
            return x < min ? min : x > max ? max : x;
        }

        public static int Lens(int tick) {
            return 190 - Limit(tick - 1020, 0, 90) / 3 + Limit(tick - 1320, 0, 180) / 4;
        }

        public static int Fade(int tick, int ticks) {
            int end = ticks < 1656 ? ticks : 1656;
            return Limit(tick * 6, 0, 256) * Limit(end - tick, 0, 12) / 12;
        }

        public static int Chapter(int tick) {
            return Limit((tick - 48) * 3, 0, 208) * Limit(236 - tick, 0, 60) / 60;
        }

        public static bool Active(int tick, int first, int end) {
            return tick >= first && tick < end;
        }

        public static int Sample(int tick, int first, int step) {
            return step == 0 ? 0 : (tick - first) / step;
        }

        public static bool Interpolate(int tick, int first, int step, int frames) {
            return step == 2 && ((tick - first) & 1) != 0 && Sample(tick, first, step) + 1 < frames;
        }

        public static bool DrawFacet(int tick, int kind, int end, int facet) {
            return kind != 5 || (facet * 17) % 30 < end - tick;
        }

        /// <summary>Reject faces outside the letterbox or facing away in the authored camera.</summary>
        public static bool Visible(int kind, int ax, int ay, int bx, int by, int cx, int cy) {
            if ((ax < 0 && bx < 0 && cx < 0) || (ax > 320 && bx > 320 && cx > 320) ||
                (ay < 30 && by < 30 && cy < 30) || (ay > 210 && by > 210 && cy > 210)) return false;
            int area = (bx - ax) * (cy - ay) - (by - ay) * (cx - ax);
            return area > 0 || (area < 0 && Prelit(kind));
        }

        public static int Light(int tick, int kind, int page, int end, int baseLight, int nx, int ny, int nz, bool emissive) {
            if (kind == 8) return baseLight * (72 + Limit(tick - 726, 0, 34) * 4) >> 8;
            if (kind == 0) {
                if (page == 5) return baseLight * (139 + Limit(tick - 726, 0, 44) - Limit(tick - 1040, 0, 46)) >> 8;
                return page == 6 ? baseLight * 3 / 4 : baseLight;
            }
            int light = Limit(139 + ((nz * 3 - ny * 2 - nx) >> 2), 78, 244);
            if (kind == 2) return light * (65 + Limit(tick - 1505, 0, 97) * 2) >> 8;
            if (kind == 4) return Limit(21 + ((nz + ny) >> 2), 12, 61);
            if (kind == 5) {
                if (emissive) return 228;
                if (end - tick < 30) return Limit(light + 60, 0, 255);
            }
            return light;
        }
    };
}
