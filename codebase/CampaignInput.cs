namespace Engrenagens {
    // One action byte follows the four signed axes in the 30 Hz recording.
    // Bit 2 is reserved in the input log and has no gameplay effect.
    public sealed class CampaignInput {
        public const int Run=1, Interact=2, WalkOnly=8, Fire=16, Aim=32, Inspect=64, Objectives=128;
        public const int Triggers=Fire|Aim;

        public static int Actions(bool run,bool interact,bool walk,bool aim,bool fire,bool inspect,bool objectives) {
            return (run?Run:0) | (interact?Interact:0) | (walk?WalkOnly:0) |
                   (aim?Aim:0) | (fire?Fire:0) | (inspect?Inspect:0) | (objectives?Objectives:0);
        }

        // The PC dialog uses the left mouse button for the left choice.
        // A controller uses its left trigger there. Never swap the combat actions.
        public static int Choice(int actions,bool recorded) {
            int held=actions&Triggers;
            if(held==0 || held==Triggers) return 0;
            return held==(recorded?Fire:Aim)?1:2;
        }
    };
}
