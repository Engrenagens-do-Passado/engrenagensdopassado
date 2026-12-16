// Device adapters supply signed axes and the Helengine button mask.
struct Pad {
    int buttons=0,x=0,y=0,rx=0,ry=0;
    bool directionUp() const {return (buttons&(1<<10)) || y>58;}
    bool directionDown() const {return (buttons&(1<<11)) || y< -58;}
    int direction() const {
        if(directionUp()!=directionDown())return directionUp()?-1:1;
        if((buttons&(1<<12)) || x< -58)return -2;
        if((buttons&(1<<13)) || x>58)return 2;
        return 0;
    }
    static int8_t axis(int v){return static_cast<int8_t>(clamp(v,-127,127));}
    obs::Input sample()const {
        int keys=Engrenagens::padActions(buttons);
        int horizontal=menu.swap?x:rx,vertical=menu.swap?y:ry;
        int gain=menu.speed+5;
        return {{axis(menu.swap?rx:x),axis(menu.swap?ry:y),
                 axis(horizontal*gain/10),axis((menu.invert?-vertical:vertical)*gain/10)},
                uint8_t(keys),{}};
    }
};
struct Controller {
    int previous=0;
    bool paused=false;
    int press(int buttons){
        int edge=buttons&~previous;
        previous=buttons;
        return edge;
    }
    void choose(const Pad& pad){
        const auto edge=press(pad.buttons);
        menu.Tick(edge&(Siege::X|Siege::Start),edge&Siege::Circle,pad.direction(),false);
    }
    bool tick(const Pad& pad){
        if(press(pad.buttons)&Siege::Start)paused=!paused;
        if(paused)return false;
        stepsProbe::advance(pad.sample(),false);
        return true;
    }
};
