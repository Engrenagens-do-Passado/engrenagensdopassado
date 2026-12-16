using helengine;

namespace Engrenagens {
    /// <summary>Maps the first Helengine GameCube pad to the actions used by Siege.</summary>
    public static class GameCubePad {
        /// <summary>Map the digital click and the analog travel of each trigger to the same action.</summary>
        public static int Actions(InputGamepadState state) {
            int actions = (int)state.Buttons & (Siege.X | Siege.Circle | Siege.Square | Siege.Triangle | Siege.Start);
            if (state.IsButtonDown(InputGamepadButton.Select)) actions |= Siege.L3;
            if (state.IsButtonDown(InputGamepadButton.DPadUp)) actions |= Siege.L1;
            // libogc's unsigned trigger byte occupies the high byte of a signed short.
            if (state.IsButtonDown(InputGamepadButton.LeftShoulder) || (state.LeftTrigger & 65535) >= 64 * 256) actions |= Siege.L2;
            if (state.IsButtonDown(InputGamepadButton.RightShoulder) || (state.RightTrigger & 65535) >= 64 * 256) actions |= Siege.R2;
            return actions;
        }

        /// <summary>Expand the travel of the main stick and C-stick before the shared radial dead zone.</summary>
        public static int Axis(int value, int range) {
            return Siege.Clamp(value * 127 / (range * 256), -127, 127);
        }
    }
}
