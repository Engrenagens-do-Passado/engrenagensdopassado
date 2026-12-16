// Front end for the 8 MiB development build. Coordinates are 320x240 NTSC.
namespace menu {
enum Page { Title, Main, Campaign, Awards, Options, Game, Video, Audio, Control, Credits, Playing,
            Single, Difficulty, Loading };
enum Setting { None, Hints, Shoulder, Light, Fps, Effects, Clicks, Speed, Invert, Swap };
struct Preferences {
    int hints=1, right=1, light=5, fps=1, clicks=1, speed=5, invert=0, swap=0;
} settings;
struct Row {
    const char* name;
    const char* hint;
    Setting setting=None;
};
constexpr Row mainRows[]={
    {"CAMPAIGN","PLAY STORY MODE"},
    {"VERSUS","MULTIPLAYER UNAVAILABLE"},
    {"ACHIEVEMENTS","VIEW SESSION PROGRESS"},
    {"OPTIONS","CHANGE YOUR SETTINGS"}
};
constexpr Row campaignRows[]={
    {"SINGLE PLAYER","PLAY ON YOUR OWN"},
    {"SPLIT SCREEN","UNAVAILABLE IN THIS BUILD"},
    {"JOIN COOP GAME","UNAVAILABLE IN THIS BUILD"},
    {"HOST COOP GAME","UNAVAILABLE IN THIS BUILD"}
};
constexpr Row singleRows[]={
    {"NEW GAME","START A NEW CAMPAIGN"},
    {"CONTINUE CAMPAIGN","NO SAVED CAMPAIGN"},
    {"LOAD PREVIOUS CHAPTER","NO SAVED CHAPTERS"}
};
constexpr Row difficultyRows[]={
    {"CASUAL","FOR OCCASIONAL PLAYERS"},
    {"HARDCORE","FOR EXPERIENCED PLAYERS"},
    {"INSANE","THE TOUGHEST CHALLENGE"}
};
constexpr Row awardRows[]={
    {"TAKE COVER","USE X NEAR A BARRIER"},
    {"PEEK","HOLD L2 WHILE IN COVER"},
    {"SWAP SHOULDER","PRESS R3 TO SWITCH SIDES"},
    {"SPRINT","MOVE FORWARD AND HOLD L3"}
};
constexpr Row optionRows[]={
    {"GAME SETTINGS","CHOOSE HINTS AND SHOULDER"},
    {"VIDEO SETTINGS","ADJUST MENU AND FPS DISPLAY"},
    {"AUDIO SETTINGS","ADJUST SOUND EFFECTS"},
    {"VERSUS SETTINGS","MULTIPLAYER UNAVAILABLE"},
    {"CONTROL SETTINGS","TUNE THE ANALOG STICKS"},
    {"CREDITS","VIEW CREDITS"}
};
constexpr Row gameRows[]={
    {"SHOW HINTS","SHOW GAMEPLAY PROMPTS",Hints},
    {"SHOULDER","STARTING CAMERA SIDE",Shoulder},
    {"RESET ALL","RESTORE ALL DEFAULTS"}
};
constexpr Row videoRows[]={
    {"MENU LIGHT","ADJUST BACKGROUND LIGHT",Light},
    {"SHOW FPS","SHOW THE FRAME COUNTER",Fps}
};
constexpr Row audioRows[]={
    {"EFFECTS","ADJUST EFFECTS VOLUME",Effects},
    {"MENU SOUNDS","PLAY NAVIGATION SOUNDS",Clicks}
};
constexpr Row controlRows[]={
    {"SENSITIVITY","ADJUST CAMERA SPEED",Speed},
    {"INVERT Y","REVERSE VERTICAL LOOK",Invert},
    {"SWAP STICKS","EXCHANGE MOVE AND LOOK",Swap}
};
struct Screen { const char* name; const Row* rows; int count; };
template<int N> constexpr Screen screen(const char* name,const Row (&rows)[N]) {
    return {name,rows,N};
}
constexpr Screen screens[]={
    {"",nullptr,0},screen("MAIN MENU",mainRows),screen("CAMPAIGN",campaignRows),
    screen("ACHIEVEMENTS",awardRows),screen("OPTIONS",optionRows),
    screen("GAME SETTINGS",gameRows),screen("VIDEO SETTINGS",videoRows),
    screen("AUDIO SETTINGS",audioRows),screen("CONTROL SETTINGS",controlRows),
    {"CREDITS",nullptr,0},{"",nullptr,0},screen("SINGLE PLAYER",singleRows),
    screen("SELECT DIFFICULTY",difficultyRows),{"LOADING",nullptr,0}
};
static_assert(sizeof(screens)/sizeof(screens[0])==Loading+1);
Page page=Title;
unsigned age=0, clockTicks=0;
int selected=0, held=0, delay=0, sweep=0;
int difficulty=0, previousCard=0;
// A confirmation can span the outgoing page and its replacement.
enum Transition { Still, Streak, Omen };
Transition effect=Still;
Page destination=Title;
int phase=0;
constexpr unsigned loadTicks=276; // 9.2 s at 30 Hz, skippable development placeholder.
bool active(){return page!=Playing;}
bool ready=false;
bool disabled(int i){
    return (page==Main && i==1) || ((page==Campaign || page==Single) && i!=0) || (page==Options && i==3);
}
void load(psyqo::GPU& gpu){
    Ps1EmbeddedAsset block{};
    check(archive.TryFind("menu.bin",block) && block.Length>16);
    if(block.Data[0]!='G' || block.Data[1]!='O' || block.Data[2]!='W' || block.Data[3]!='1'){
        ramsyscall_printf("ENG_MENU ready=0 missing=GearsPC\n");
        return;
    }
    unsigned cursor=16;
    // Both framebuffers end at x=319. The gameplay atlas starts at x=640.
    auto upload=[&](int16_t x,int16_t y,int16_t w,int16_t h){
        check(cursor+unsigned(w*h*2)<=block.Length);
        gpu.uploadToVRAM(reinterpret_cast<const uint16_t*>(block.Data+cursor),psyqo::Rect{x,y,w,h});
        cursor+=unsigned(w*h*2);
    };
    upload(320,0,320,240);
    upload(320,256,320,240);
    upload(768,0,256,256);
    upload(640,256,128,240);
    upload(768,256,256,256);
    check(cursor==block.Length);
    ready=true;
    ramsyscall_printf("ENG_MENU ready=1 page=0\n");
}
void open(Page next,int row=0){
    effect=Still;
    page=next; age=0; selected=row; held=0; delay=0; sweep=0;
    ramsyscall_printf("ENG_MENU page=%d row=%d seq=%u\n",int(page),row,seq);
}
void transition(Page next,Transition kind){
    destination=next;
    phase=0;
    effect=kind;
}
int& value(Setting s){
    switch(s){
        case Hints:return settings.hints;
        case Shoulder:return settings.right;
        case Light:return settings.light;
        case Fps:return settings.fps;
        case Effects:return soundLevel;
        case Clicks:return settings.clicks;
        case Speed:return settings.speed;
        case Invert:return settings.invert;
        default:return settings.swap;
    }
}
bool slider(Setting s){return s==Speed || s==Effects || s==Light;}
void adjust(Setting s,int dir){
    int& level=value(s);
    if(slider(s)) level=clamp(level+dir,0,10);
    else level=1-level;
    ramsyscall_printf("ENG_MENU option=%d value=%d\n",int(s),level);
}
Sample controls(Sample s){
    if(settings.swap){
        int x=s.lx,y=s.ly;
        s.lx=s.rx; s.ly=s.ry; s.rx=x; s.ry=y;
    }
    const int scale=5+settings.speed;
    s.rx=clamp(s.rx*scale/10,-127,127);
    s.ry=clamp(s.ry*scale/10,-127,127)*(settings.invert?-1:1);
    return s;
}
void beep(int id=1){ if(settings.clicks && soundLevel) sound(id); }
void back(){
    switch(page){
        case Title:break;
        case Main:open(Title);break;
        case Campaign:open(Main);break;
        case Single:open(Campaign);break;
        case Difficulty:open(Single);break;
        case Loading:open(Difficulty,difficulty);break;
        case Awards:open(Main,2);break;
        case Options:open(Main,3);break;
        case Game:open(Options);break;
        case Video:open(Options,1);break;
        case Audio:open(Options,2);break;
        case Control:open(Options,4);break;
        case Credits:open(Options,5);break;
        case Playing:open(Main);break;
    }
}
void enter(){
    if(disabled(selected))return;
    switch(page){
        case Title:clockTicks=0;open(Main);transition(Main,Omen);break;
        case Main:transition(selected==0?Campaign:selected==2?Awards:Options,Streak);break;
        case Campaign:transition(Single,Streak);break;
        case Single:transition(Difficulty,Omen);break;
        case Difficulty:
            difficulty=selected;
            open(Loading);
            ramsyscall_printf("ENG_MENU loading difficulty=%d seq=%u\n",difficulty,seq);
            break;
        case Loading:
            if(!analog)return;
            reset();
            sim.Side=settings.right?1:-1;
            sim.Shoulder=84*sim.Side;
            sim.Camera();
            open(Playing);
            break;
        case Options:{
            constexpr Page actions[]={Game,Video,Audio,Options,Control,Credits};
            open(actions[selected]);break;
        }
        case Awards:case Credits:back();break;
        case Game:case Video:case Audio:case Control:{
            Setting s=screens[page].rows[selected].setting;
            if(s!=None) adjust(s,slider(s) && value(s)==10?-10:1);
            else {settings=Preferences{};soundLevel=8;sweep=6;}
            break;
        }
        default:break;
    }
}
void tick(int buttons,int press,const Sample& s){
    if(!ready)return;
    ++clockTicks; ++age;
    if(sweep>0)--sweep;
    if(press&Siege::Circle){
        if(effect!=Still && page!=destination)effect=Still;
        else back();
        beep();return;
    }
    if(page==Loading){
        if(analog && (age>=loadTicks || (age>=8 && (press&(Siege::X|Siege::Start)))))enter();
        return;
    }
    if(effect!=Still){
        ++phase;
        if(page!=destination){
            if(phase<6)return;
            const auto running=effect;
            open(destination);
            effect=running;
        }
        if(phase>=(effect==Streak?14:18))effect=Still;
    }
    if(press&(Siege::X|Siege::Start)){
        if(!disabled(selected)){enter();beep(7);}
        return;
    }
    const Screen& view=screens[page];
    if(!view.count)return;
    int dir=(buttons&1024 || s.ly>62)?-1:(buttons&2048 || s.ly<-62)?1:
            (buttons&4096 || s.lx<-62)?-2:(buttons&8192 || s.lx>62)?2:0;
    if(!dir){held=0;return;}
    if(dir==held && --delay>0)return;
    delay=dir==held?5:12;
    held=dir;
    if(ab(dir)==1){
        previousCard=selected;
        selected=(selected+view.count+dir)%view.count;
        if(page==Difficulty)ramsyscall_printf("ENG_MENU card=%d seq=%u\n",selected,seq);
        sweep=6; beep();
    }else{
        Setting opt=view.rows[selected].setting;
        if(opt!=None){adjust(opt,dir/2);beep();}
    }
}

void sprite(int x,int y,int w,int h,int u,int v,int du,int dv,int rgb,int layer){
    quad({x,y,0,u,v},{x+w,y,0,u+du,v},{x,y+h,0,u,v+dv},
         {x+w,y+h,0,u+du,v+dv},rgb,layer,12,0);
}
constexpr int normal=0x808080, paper=0x797773, dim=0x4b4745;
int glyph(char c){return c>='A' && c<='Z'?c-'A':c>='0' && c<='9'?c-'0'+26:-1;}
void text(int x,int y,const char* s,int tint=paper,int advance=7,bool small=false){
    const int w=small?5:6, h=small?6:8;
    for(;*s;++s,x+=advance){
        int n=glyph(*s);
        if(n>=0)sprite(x,y,w,h,n%16*9,(small?154:120)+n/16*11,w,h,tint,4);
    }
}
int len(const char* s){int n=0;while(s[n])++n;return n;}
void middle(int y,const char* s,int color,int spacing=7,bool small=false){
    text(160-len(s)*spacing/2,y,s,color,spacing,small);
}
int gray(int v){return clamp(v,0,255)*0x010101;}
void fx(int x,int y,int w,int h,int u,int v,int du,int dv,int color,int layer){
    quad({x,y,0,u,v},{x+w,y,0,u+du,v},{x,y+h,0,u,v+dv},
         {x+w,y+h,0,u+du,v+dv},color,layer,12,1,Mix::Add);
}
void omen(){
    // Zoom through the supplied skull, then pull back through its outer ring.
    // Crop the UVs so the montage stays within the letterbox.
    const int zoom=phase<9?phase:17-phase;
    const int u=zoom*6, v=128+zoom*4;
    const int strength=phase<3?30+32*phase:phase>13?(18-phase)*21:100;
    const int tint=(phase>=4 && phase<7) || (phase>=12 && phase<15)
        ?strength*0x010202/2+strength*0x010000:gray(strength);
    fx(0,28,320,184,u,v,168-2*u,120-zoom*8,tint,28);
}
void streak(){
    const int t=phase;
    const int y=111-screens[page].count*7+selected*14+6;
    // A horizontal flare at the selection, followed by diagonal lines going
    // up to the next heading. The page switches under the flare at tick six.
    if(t<10){
        const int i=t*8/10;
        int x=160-t*5;
        fx(x-19,y-10,155,20,0,96,128,24,(10-t)*0x0c0704,3);
        fx(x-20,y-12,121,24,(i%2)*128,(i/2)*24,124,24,0xa46d50,2);
    }
    if(t>=5){
        const int x=35+(13-t)*15;
        const int dy=(y-34)*(x-35)/120;
        const int len=clamp(x-26,12,98);
        const int h=dy*len/(x-26);
        const int u=t%2*128, v=t%4*24;
        quad({x-len,29+dy-h,0,u,v},{x,29+dy,0,u+124,v},
             {x-len,40+dy-h,0,u,v+24},{x,40+dy,0,u+124,v+24},
             0xb47152,2,12,1,Mix::Add);
        if(t>=10)fx(18,26,109,22,0,96,128,24,(14-t)*0x180e0a,2);
    }
}
void background(){
    const bool title=page==Title || page==Loading;
    int light=clamp(108+(settings.light-5)*12+sn(clockTicks*2)/86,45,200);
    if(effect==Omen)light/=3;
    for(int i=0;i<2;++i){
        int x=i*160,u=i*32;
        quad({x,0,0,u,0},{x+160,0,0,u+160,0},{x,240,0,u,240},{x+160,240,0,u+160,240},
             gray(light),65,5+2*i,title?0:1);
    }
    for(int i=0;i<4;++i){
        const int t=clockTicks+i*73;
        const int x=i*94-66+sn(t*2)/40;
        const int h=96+sn(t*3)/27;
        const int r=72+sn(t*2)/16;
        fx(x,216-h,157,h,176,176,76,76,(r<<16)|(r/6<<8)|3,59);
    }
    for(int i=0;i<23;++i){
        const int phase=(clockTicks*(2+i%3)+i*83)%328;
        int x=8+(i*113+sn(clockTicks+i*17)/96+302)%302;
        int y=203-phase/2;
        int v=clamp((sn(phase+i*35)+1024)/10,10,205);
        rect(x,y,1,1+i%2,(v<<16)|((v/3)<<8)|8,50);
    }
    if(effect==Omen)omen();
}
void meter(Setting opt,int y){
    const int n=value(opt);
    sprite(192,y,7,8,140,36,8,8,paper,5);
    sprite(257,y,7,8,150,36,8,8,paper,5);
    if(slider(opt)){
        sprite(201,y+1,54,6,140,48,76,6,paper,6);
        sprite(199+n*5,y,8,8,160,36,8,8,normal,4);
    }else{
        const char* s=opt==Shoulder?(n?"RIGHT":"LEFT"):(n?"ON":"OFF");
        text(228-len(s)*3,y+1,s,paper,6,true);
    }
}
void button(int x,int y,int w,bool on){
    // The highlight pulses continuously across selection changes. Two half
    // blends leave 25% of the background visible on inactive rows.
    int pulse=120-sn(int(clockTicks%45)*256/45+64)*55/1024;
    if(effect==Streak && phase<6) pulse=(phase&1)?22:226;
    const int v=on?0:14;
    const int tint=on?gray(pulse):normal;
    auto pass=[&](int order){
        quad({x,y,0,140,v},{x+w,y,0,252,v},{x,y+12,0,140,v+12},
             {x+w,y+12,0,252,v+12},tint,order,12,0,Mix::Half);
    };
    pass(14);
    if(!on)pass(13);
}
void list(){
    const Screen& view=screens[page];
    const bool settingsPage=page>=Game && page<=Control;
    const bool wide=settingsPage || page==Awards;
    const int w=wide?218:page==Options || page==Single?154:116;
    const int left=wide?51:page==Options || page==Single?74:page==Difficulty?102:93;
    const int y=page==Difficulty?127:111-view.count*7;
    int right=left+w, rowY=y;
    sprite(left-9,y-6,w+20,view.count*14+10,0,58,240,60,normal,12);
    for(int i=0;i<view.count;++i,rowY+=14){
        bool on=i==selected;
        int color=disabled(i)?0x343131:on?normal:0x656060;
        button(left,rowY,w,on);
        const char* name=view.rows[i].name;
        int tracking=wide || len(name)>13?7:8;
        text(wide?left+6:right-6-len(name)*tracking,rowY+2,name,color,tracking);
        if(settingsPage && view.rows[i].setting!=None)meter(view.rows[i].setting,rowY+2);
        if(page==Awards){
            unsigned done[]={contacts,peeks,swaps,sprints};
            text(right-55,rowY+3,done[i]?"EARNED":"LOCKED",done[i]?normal:dim,6,true);
        }
    }
    const char* tip=view.rows[selected].hint;
    middle(page==Difficulty?180:175,tip,0x716967,6,true);
}
void card(int index,int brightness,int layer,bool blend){
    const int v=index*80;
    quad({92,44,0,0,v},{228,44,0,128,v},{92,123,0,0,v+80},{228,123,0,128,v+80},
         gray(brightness),layer,10,1,blend?Mix::Add:Mix::Opaque);
}
void loading(){
    sprite(94,80,132,42,0,0,132,42,0x747270,8);
    const int angle=int(age%120)*256/120;
    const int c=sn(angle+64)*11, s=sn(angle)*11;
    auto corner=[&](int x,int y){
        return Point{160+(x*c-y*s)/1024,150+(x*s+y*c)/1024,0,196+20*x,148+20*y};
    };
    quad(corner(-1,-1),corner(1,-1),corner(-1,1),corner(1,1),normal,5,12,1);
    middle(166,"LOADING",gray(118+sn(clockTicks*4)/49),6,true);
    middle(186,analog?"TIP  USE BOTH ANALOG STICKS":"ENABLE ANALOG TO PLAY",0x655f59,6,true);
}
void render(){
    if(!ready){
        rect(0,0,320,240,0x120909,65);
        label(78,108,"GEARS PC REQUIRED",ivory);
        label(62,124,"USE PROJECT LAUNCHER",ivory);
        return;
    }
    background();
    if(page==Loading)loading();
    else if(page==Title){
        sprite(94,83,132,42,0,0,132,42,0x747270,8);
        middle(135,"PRESS START",gray(100+sn(clockTicks*4)/36),8);
        middle(192,"2006 EPIC GAMES",dim,6,true);
    }else{
        text(29,32,screens[page].name,normal,9);
        sprite(28,41,160,6,140,28,112,6,dim,15);
        if(page==Credits){
            sprite(120,78,79,24,160,180,79,24,normal,10);
            middle(113,"EPIC GAMES",normal);
            middle(131,"PLAYSTATION DEVELOPMENT BUILD",paper,6,true);
            middle(143,"HELENGINE",paper,6,true);
        }else{
            if(page==Difficulty){
                const int mix=clamp((sweep-1)*21,0,105);
                if(mix)card(previousCard,mix,17,false);
                card(selected,128-mix,16,mix!=0);
            }
            list();
        }
        if(effect==Streak)streak();
        sprite(51,page==Difficulty?170:164,225,10,0,216,180,10,dim,15);
        if(page!=Awards && page!=Credits && !disabled(selected)){
            text(29,196,"X",0x4c6cff,6,true);
            text(38,196,"ACCEPT",paper,6,true);
        }
        text(85,196,"O",0xef4934,6,true);
        text(94,196,"BACK",paper,6,true);
        text(235,196,"PROFILE 1",dim,6,true);
    }
    if(settings.fps){
        label(22,222,"PS1   CPU 400%   8 MB",0xa7a4a0);
        number(258,222,(rate10+5)/10,0xb5b2ae);
        label(275,222,"FPS",0xb5b2ae);
    }
}
}
