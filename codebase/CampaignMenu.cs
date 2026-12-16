namespace Engrenagens {
    // Input is sampled at 30 Hz. Ports supply confirm/back edges and a held direction.
    public sealed class CampaignMenu {
        public const int Title=0, Main=1, Campaign=2, Awards=3, Options=4, Game=5, Video=6,
            Audio=7, Control=8, Credits=9, Playing=10, Single=11, Difficulty=12, Loading=13;
        public const int None=0, Hints=1, Shoulder=2, Light=3, Fps=4, Effects=5, Clicks=6,
            Speed=7, Invert=8, Swap=9, Music=10, Vibration=11;
        public const int Still=0, Streak=1, Omen=2;
        public const int Silent=0, Clicked=1, Closed=2, Up=3, Down=4, Decrement=5, Increment=6;
        public int page, selected, difficulty, previousCard, age, clockTicks, held, delay, sweep;
        public int effect, destination, phase, cue, changed;
        public int hints=1, right=1, light=5, fps=1, effects=8, clicks=1, speed=5, invert, swap;
        public int music=8, vibration=1;

        public int RowCount(bool rumble) {
            if(page==Options) return 6;
            if(page==Control) return rumble?4:3;
            if(page==Main || page==Campaign || page==Awards) return 4;
            if(page==Game || page==Audio || page==Single || page==Difficulty) return 3;
            if(page==Video) return 2;
            return 0;
        }
        public bool Disabled(int row) {
            return (page==Main && row==1) || ((page==Campaign || page==Single) && row!=0)
                || (page==Options && row==3);
        }
        public int SettingAt(int row) {
            if(page==Game) return row==0?Hints:row==1?Shoulder:None;
            if(page==Video) return row==0?Light:Fps;
            if(page==Audio) return row==0?Effects:row==1?Clicks:Music;
            if(page==Control) return row==0?Speed:row==1?Invert:row==2?Swap:Vibration;
            return None;
        }
        public static bool Slider(int key) {
            return key==Speed || key==Effects || key==Light || key==Music;
        }
        public int Value(int key) {
            if(key==Hints) return hints;
            if(key==Shoulder) return right;
            if(key==Light) return light;
            if(key==Fps) return fps;
            if(key==Effects) return effects;
            if(key==Clicks) return clicks;
            if(key==Speed) return speed;
            if(key==Invert) return invert;
            if(key==Swap) return swap;
            if(key==Music) return music;
            if(key==Vibration) return vibration;
            return 0;
        }
        public int LookAxis(int axis, bool vertical) {
            int value=axis*(5+speed)/10;
            value=value < -127 ? -127 : value>127 ? 127 : value;
            return vertical && invert!=0 ? -value : value;
        }
        public static int Direction(bool up, bool down, bool left, bool rightward, int x, int y) {
            return up || y>62 ? -1 : down || y< -62 ? 1 : left || x< -62 ? -2 : rightward || x>62 ? 2 : 0;
        }
        public void Adjust(int key, int delta) {
            int next=Value(key);
            if(Slider(key)) {
                next+=delta;
                next=next<0?0:next>10?10:next;
            } else next=1-next;
            if(key==Hints) hints=next;
            if(key==Shoulder) right=next;
            if(key==Light) light=next;
            if(key==Fps) fps=next;
            if(key==Effects) effects=next;
            if(key==Clicks) clicks=next;
            if(key==Speed) speed=next;
            if(key==Invert) invert=next;
            if(key==Swap) swap=next;
            if(key==Music) music=next;
            if(key==Vibration) vibration=next;
            changed=key;
        }
        public void Defaults() {
            hints=1; right=1; light=5; fps=1; effects=8; clicks=1;
            speed=5; invert=0; swap=0; music=8; vibration=1; sweep=6;
        }
        public void Open(int next,int row) {
            page=next; selected=row; age=0; held=0; delay=0; sweep=0; effect=Still;
        }
        public void Transition(int next,int animation) {
            destination=next; phase=0; effect=animation;
        }
        public void Back() {
            if(page==Main) Open(Title,0);
            else if(page==Campaign || page==Playing) Open(Main,0);
            else if(page==Single) Open(Campaign,0);
            else if(page==Difficulty) Open(Single,0);
            else if(page==Awards) Open(Main,2);
            else if(page==Options) Open(Main,3);
            else if(page==Game) Open(Options,0);
            else if(page==Video) Open(Options,1);
            else if(page==Audio) Open(Options,2);
            else if(page==Control) Open(Options,4);
            else if(page==Credits) Open(Options,5);
        }
        public void Confirm() {
            if(page==Title) { clockTicks=0; Open(Main,0); Transition(Main,Omen); }
            else if(page==Main) Transition(selected==0?Campaign:selected==2?Awards:Options,Streak);
            else if(page==Campaign) Transition(Single,Streak);
            else if(page==Single) Transition(Difficulty,Omen);
            else if(page==Difficulty) { difficulty=selected; Open(Loading,0); }
            else if(page==Options) Open(selected==0?Game:selected==1?Video:selected==2?Audio:selected==4?Control:Credits,0);
            else if(page==Awards || page==Credits) Back();
            else if(page==Game || page==Video || page==Audio || page==Control) {
                int key=SettingAt(selected);
                if(key==None) Defaults();
                else Adjust(key, Slider(key) && Value(key)==10 ? -10 : 1);
            }
        }
        public void Tick(bool confirm,bool cancel,int direction,bool rumble) {
            cue=Silent; changed=None; clockTicks++; age++;
            if(page==Loading) return;
            if(sweep>0) sweep--;
            if(cancel) {
                if(page==Title) return;
                if(effect!=Still && page!=destination) effect=Still;
                else Back();
                cue=Closed; return;
            }
            if(effect!=Still) {
                phase++;
                if(page!=destination) {
                    if(phase<6) return;
                    int animation=effect;
                    Open(destination,0);
                    effect=animation;
                }
                if(phase>=(effect==Streak?14:18)) effect=Still;
            }
            if(confirm) {
                if(!Disabled(selected)) { Confirm(); cue=Clicked; }
                return;
            }
            int count=RowCount(rumble);
            if(count==0) return;
            if(direction==0) { held=0; return; }
            if(direction==held) { delay--; if(delay>0) return; }
            delay=direction==held?5:12;
            held=direction;
            if(direction==1 || direction== -1) {
                previousCard=selected; selected=(selected+count+direction)%count;
                sweep=6; cue=direction<0?Up:Down;
            } else {
                int key=SettingAt(selected);
                if(key==None) return;
                int before=Value(key);
                Adjust(key,direction/2);
                if(before!=Value(key)) cue=!Slider(key)?Clicked:direction<0?Decrement:Increment;
            }
        }
    };
}
