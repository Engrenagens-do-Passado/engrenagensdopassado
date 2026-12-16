namespace Engrenagens {
    // The view chooses its glyphs, layout and assets. These IDs refer to path_ui.
    public sealed class CampaignHud {
        public const int Hidden=-1, Leave=0, Inspect=14, Door=15, Reminder=16, Action=17, Opened=18;
        public int objective=Hidden, notice=Hidden, action=Hidden, caption=Hidden, light;
        public bool choice;

        public static bool Reticle(int aimWeight,int actionTicks) {
            return aimWeight>=128 || actionTicks>0;
        }
        public static bool ShowAmmo(int hudTicks) { return hudTicks>0; }
        public static int Segments(int gauge) {
            return gauge<=0?0:gauge>=66?24:(24*gauge+65)/66;
        }

        public void Update(int elapsed,int age,bool waiting,bool done,int line,int hallTicks,int doorTicks,
                           bool objectives,bool doorTask,bool nearDoor,bool eventActive,int lookTicks) {
            caption=line;
            objective=notice=action=Hidden;
            light=128;
            choice=waiting;
            if(!done) {
                if(elapsed>0 && elapsed<133 && age<0) {
                    objective=Leave;
                    light=(133-elapsed)*6;
                    if(light>116) light=116;
                }
                return;
            }
            if(doorTicks>0) {
                if(doorTicks>=24 && (doorTicks<90 || objectives)) objective=Opened;
                return;
            }
            bool update=hallTicks>=930 && hallTicks<1080;
            if(objectives || nearDoor || update) {
                objective=doorTask?Door:Leave;
                if(update) notice=Reminder;
            } else if(!doorTask && eventActive && lookTicks==0) {
                objective=Inspect;
            }
            if(nearDoor) action=Action;
        }
    };
}
