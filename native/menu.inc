// Front end for the 8 MiB development build. Coordinates are 320x240 NTSC.
namespace menu {
constexpr Ps1UiAtlas16 backdrops[2][2]={{{320,0},{448,0}},{{320,256},{448,256}}};
constexpr Ps1UiAtlas16 sheet{768,0}, effects{768,256}, cards{640,256};
constexpr char alphabet[]="ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789";
constexpr Ps1UiGridFont regular(sheet,alphabet,16,0,120,9,11,6,8);
constexpr Ps1UiGridFont smallFont(sheet,alphabet,16,0,154,9,11,5,6);
// Keep the same batch for both display parities. Only layout belongs here.
Ps1UiBatch<160> ui;

enum Page { Title, Main, Campaign, Awards, Options, Game, Video, Audio, Control, Credits, Playing,
            Single, Difficulty, Loading };
enum Setting { None, Hints, Shoulder, Light, Fps, Effects, Clicks, Speed, Invert, Swap, Music };
struct Preferences {
    int hints=1, right=1, light=5, fps=1, clicks=1, speed=5, invert=0, swap=0;
    int music=8;
} settings;
#include "menu_audio.inc"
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
    {"AUDIO SETTINGS","ADJUST MUSIC AND EFFECTS"},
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
    {"SHOW STATS","SHOW FPS RAM SPU AND VRAM",Fps}
};
constexpr Row audioRows[]={
    {"EFFECTS","ADJUST EFFECTS VOLUME",Effects},
    {"MENU SOUNDS","PLAY NAVIGATION SOUNDS",Clicks},
    {"MUSIC","ADJUST MENU MUSIC VOLUME",Music}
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
#if defined(ENG_CAMPAIGN)
bool loadCommitted=false;
#endif
bool active(){return page!=Playing;}
bool disabled(int i){
    return (page==Main && i==1) || ((page==Campaign || page==Single) && i!=0) || (page==Options && i==3);
}
void load(psyqo::GPU& gpu,const Ps1EmbeddedAsset& block,unsigned cursor){
    // Both framebuffers end at x=319. The gameplay atlas starts at x=640.
    const unsigned start=cursor;
    auto upload=[&](Ps1UiAtlas16 atlas,int16_t w,int16_t h){
        const unsigned bytes=unsigned(w*h*2);
        check(cursor<=block.Length && bytes<=block.Length-cursor);
        check(atlas.Upload(gpu,block.Data+cursor,bytes,w,h));
        cursor+=bytes;
    };
    upload(backdrops[0][0],320,240);
    upload(backdrops[1][0],320,240);
    upload(sheet,256,256);
    upload(cards,128,240);
    upload(effects,256,256);
    metrics::sceneVram=cursor-start;
    constexpr unsigned effectBytes=134368;
    check(block.Length-cursor>=effectBytes);
    cues::load(block.Data+cursor,effectBytes);
    cursor+=effectBytes;
    music::start(block.Data+cursor,block.Length-cursor,settings.music);
    ramsyscall_printf("ENG_MENU ready=1 page=0\n");
}
void open(Page next,int row=0){
#if !defined(ENG_CAMPAIGN)
    if(page!=Playing && next==Playing)music::pause();
    if(page==Playing && next!=Playing)music::resume();
#endif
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
        case Music:return settings.music;
        case Clicks:return settings.clicks;
        case Speed:return settings.speed;
        case Invert:return settings.invert;
        default:return settings.swap;
    }
}
bool slider(Setting s){return s==Speed || s==Effects || s==Light || s==Music;}
void adjust(Setting s,int dir){
    int& level=value(s);
    if(slider(s)) level=clamp(level+dir,0,10);
    else level=1-level;
    if(s==Music)music::volume(level);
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
            else {settings=Preferences{};soundLevel=8;music::volume(settings.music);sweep=6;}
            break;
        }
        default:break;
    }
}
void tick(int buttons,int press,const Sample& s){
    if(active())music::tick();
    ++clockTicks; ++age;
#if defined(ENG_CAMPAIGN)
    if(loadCommitted)return;
#endif
    if(sweep>0)--sweep;
    if(press&Siege::Circle){
        if(page==Title)return;
        if(effect!=Still && page!=destination)effect=Still;
        else back();
        cues::play(cues::Closed);return;
    }
    if(page==Loading){
#if defined(ENG_CAMPAIGN)
        // Allow Circle to cancel before the CD takes over the music buffer.
        if(age>=45 || (age>=8 && (press&(Siege::X|Siege::Start))))loadCommitted=true;
#else
        if(analog && (age>=loadTicks || (age>=8 && (press&(Siege::X|Siege::Start)))))enter();
#endif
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
        if(!disabled(selected)){enter();cues::play(cues::Clicked);}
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
        sweep=6;
        cues::play(dir<0?cues::Up:cues::Down);
    }else{
        Setting opt=view.rows[selected].setting;
        if(opt!=None){
            const int before=value(opt);
            adjust(opt,dir/2);
            if(before!=value(opt))
                cues::play(!slider(opt)?cues::Clicked:dir<0?cues::Decrement:cues::Increment);
        }
    }
}

constexpr int normal=0x808080, paper=0x797773, dim=0x4b4745;
void text(int x,int y,const char* s,int tint=paper,int advance=7,bool small=false){
    ui.Text(small?smallFont:regular,x,y,s,advance,tint,4);
}
void middle(int y,const char* s,int color,int spacing=7,bool small=false){
    ui.Text(small?smallFont:regular,160,y,s,spacing,color,4,Ps1TextAlignment::Center);
}
int gray(int v){return clamp(v,0,255)*0x010101;}
void fx(int x,int y,int w,int h,int u,int v,int du,int dv,int color,int layer){
    ui.Sprite(effects,x,y,w,h,u,v,du,dv,color,layer,Ps1UiBlend::Add);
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
int listTop(){
    if(page==Difficulty)return 127;
    return 111-screens[page].count*7+(settings.fps && page==Options?10:0);
}
void streak(){
    const int t=phase;
    const int y=listTop()+selected*14+6;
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
        ui.Quad(effects,Ps1UiCorner(x-len,29+dy-h,u,v),Ps1UiCorner(x,29+dy,u+124,v),
                Ps1UiCorner(x-len,40+dy-h,u,v+24),Ps1UiCorner(x,40+dy,u+124,v+24),
                0xb47152,2,Ps1UiBlend::Add);
        if(t>=10)fx(18,26,109,22,0,96,128,24,(14-t)*0x180e0a,2);
    }
}
void background(){
    const bool title=page==Title || page==Loading;
    int light=clamp(108+(settings.light-5)*12+sn(clockTicks*2)/86,45,200);
    if(effect==Omen)light/=3;
    for(int i=0;i<2;++i){
        int x=i*160,u=i*32;
        ui.Sprite(backdrops[title?0:1][i],x,0,160,240,u,0,160,240,gray(light),65);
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
        ui.FillRect(x,y,1,1+i%2,(v<<16)|((v/3)<<8)|8,50);
    }
    if(effect==Omen)omen();
}
void meter(Setting opt,int y){
    const int n=value(opt);
    ui.Sprite(sheet,192,y,7,8,140,36,8,8,paper,5);
    ui.Sprite(sheet,257,y,7,8,150,36,8,8,paper,5);
    if(slider(opt)){
        ui.Sprite(sheet,201,y+1,54,6,140,48,76,6,paper,6);
        ui.Sprite(sheet,199+n*5,y,8,8,160,36,8,8,normal,4);
    }else{
        const char* s=opt==Shoulder?(n?"RIGHT":"LEFT"):(n?"ON":"OFF");
        ui.Text(smallFont,228,y+1,s,6,paper,4,Ps1TextAlignment::Center);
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
        ui.Sprite(sheet,x,y,w,12,140,v,112,12,tint,order,Ps1UiBlend::Half);
    };
    pass(14);
    if(!on)pass(13);
}
// Keep the card and all three rows on the same axis beside the stats panel.
int cardLeft(){return settings.fps?122:92;}
void list(){
    const Screen& view=screens[page];
    const bool settingsPage=page>=Game && page<=Control;
    const bool wide=settingsPage || page==Awards;
    const int w=wide?218:page==Options || page==Single?154:116;
    const int left=wide?51:page==Options || page==Single?74:page==Difficulty?cardLeft()+10:93;
    const int y=listTop();
    int right=left+w, rowY=y;
    ui.Sprite(sheet,left-9,y-6,w+20,view.count*14+10,0,58,240,60,normal,12);
    for(int i=0;i<view.count;++i,rowY+=14){
        bool on=i==selected;
        int color=disabled(i)?0x343131:on?normal:0x656060;
        button(left,rowY,w,on);
        const char* name=view.rows[i].name;
        const int tracking=wide || __builtin_strlen(name)>13?7:8;
        ui.Text(regular,wide?left+6:right-6,rowY+2,name,tracking,color,4,
                wide?Ps1TextAlignment::Left:Ps1TextAlignment::Right);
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
    ui.Sprite(cards,cardLeft(),44,136,79,0,v,128,80,gray(brightness),layer,
              blend?Ps1UiBlend::Add:Ps1UiBlend::Opaque);
}
void loading(){
    ui.Sprite(sheet,94,80,132,42,0,0,132,42,0x747270,8);
    const int angle=int(age%120)*256/120;
    const int c=sn(angle+64)*11, s=sn(angle)*11;
    auto corner=[&](int x,int y){
        return Ps1UiCorner(160+(x*c-y*s)/1024,150+(x*s+y*c)/1024,196+20*x,148+20*y);
    };
    ui.Quad(effects,corner(-1,-1),corner(1,-1),corner(-1,1),corner(1,1),normal,5);
    middle(166,"LOADING",gray(118+sn(clockTicks*4)/49),6,true);
#if defined(ENG_CAMPAIGN)
    middle(186,loadCommitted?"STARTING CAMPAIGN":"O  BACK",0x655f59,6,true);
#else
    middle(186,analog?"TIP  USE BOTH ANALOG STICKS":"ENABLE ANALOG TO PLAY",0x655f59,6,true);
#endif
}
void render(Ps1FrameContext& frame){
    ui.Begin(frame);
    background();
    if(page==Loading)loading();
    else if(page==Title){
        ui.Sprite(sheet,94,83,132,42,0,0,132,42,0x747270,8);
        middle(135,"PRESS START",gray(100+sn(clockTicks*4)/36),8);
        middle(192,"2006 EPIC GAMES",dim,6,true);
    }else{
        const int heading=settings.fps?128:29;
        text(heading,32,screens[page].name,normal,9);
        ui.Sprite(sheet,heading-1,41,160,6,140,28,112,6,dim,15);
        if(page==Credits){
            ui.Sprite(sheet,120,78,79,24,160,180,79,24,normal,10);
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
        ui.Sprite(sheet,51,page==Difficulty?170:164,225,10,0,216,180,10,dim,15);
        if(page!=Awards && page!=Credits && !disabled(selected)){
            text(29,196,"X",0x4c6cff,6,true);
            text(38,196,"ACCEPT",paper,6,true);
        }
        text(85,196,"O",0xef4934,6,true);
        text(94,196,"BACK",paper,6,true);
        text(235,196,"PROFILE 1",dim,6,true);
    }
    check(ui.End());
    used=ui.SpriteCount();
}
}
