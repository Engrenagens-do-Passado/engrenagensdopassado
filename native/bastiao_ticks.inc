// Preserve button taps on video frames shorter than a simulation step.
struct BastiaoTicks {
    int pending=0;
    unsigned fraction=0;
    bool reconnect=false;

    template<class Pad, class Sound>
    void update(Siege& game,unsigned elapsed,bool connected,const Pad& pad,Sound sound) {
        if(!connected) {
            if(game.Mode==Siege::Battle) game.Mode=Siege::Pause;
            pending=0;
            fraction=0;
            reconnect=true;
            return;
        }
        if(reconnect) {
            game.Previous=pad.buttons;
            reconnect=false;
        }
        pending|=pad.buttons;
        fraction+=elapsed*30;
        while(fraction>=1000000) {
            fraction-=1000000;
            game.Tick(pending|pad.buttons,pad.x,pad.y,pad.lookX,pad.lookY);
            pending=0;
            if(game.Mode==Siege::Battle) {
                int cue=game.Event;
                if(!cue && (game.Vx||game.Vz) && game.Step<14 && game.Cover<0) cue=2;
                if(cue) sound(cue);
            }
        }
    }
};
