// Shared PS1 front end. Coordinates are 320x240 NTSC.
namespace menu {
constexpr Ps1UiAtlas16 backdrops[2][2]={{{320,0},{448,0}},{{320,256},{448,256}}};
constexpr Ps1UiAtlas16 sheet{768,0}, effects{768,256}, cards{640,256};
constexpr char alphabet[]="ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789";
constexpr Ps1UiGridFont regular(sheet,alphabet,16,0,120,9,11,6,8);
constexpr Ps1UiGridFont smallFont(sheet,alphabet,16,0,154,9,11,5,6);
// Keep the same batch for both display parities. Only layout belongs here.
using MenuBatch=Ps1UiBatch<160>;
#ifdef ENG_RETAIL_CAMPAIGN
MenuBatch* commands;
MenuBatch& batch(){return *commands;}
#else
MenuBatch commands;
MenuBatch& batch(){return commands;}
#endif

using Rules=Engrenagens::CampaignMenu;
using Flow=Engrenagens::CampaignFlow;
Rules settings{};
Flow flow{};
#include "menu_audio.inc"
#include "menu_rows.inc"
#if defined(ENG_CAMPAIGN)
constexpr bool rumble=true;
unsigned readWidth=0;
#else
constexpr bool rumble=false;
#endif
bool active(){return settings.page!=Rules::Playing;}
// On a stock console each synchronous transfer returns the same CPU buffer
// to the CD reader. The developer profile walks the same on-disc layout.
struct Layer {
    Ps1UiAtlas16 atlas;
    uint16_t w,h;
    constexpr unsigned bytes() const {return unsigned(w)*h*2;}
};
constexpr Layer layers[]={{backdrops[0][0],320,240},{backdrops[1][0],320,240},
                          {sheet,256,256},{cards,128,240},{effects,256,256}};
constexpr unsigned layerCount=sizeof(layers)/sizeof(*layers),effectBytes=134368;
constexpr unsigned layerBytes(unsigned index){
    return index<layerCount?layers[index].bytes():effectBytes;
}
constexpr unsigned largestLayer(){
    unsigned bytes=effectBytes;
    for(const auto& layer:layers)if(layer.bytes()>bytes)bytes=layer.bytes();
    return bytes;
}
constexpr unsigned frontBytes(){
    unsigned bytes=effectBytes;
    for(const auto& layer:layers)bytes+=layer.bytes();
    return bytes;
}
void uploadLayer(psyqo::GPU& gpu,unsigned index,const uint8_t* data){
    if(index==layerCount){
        cues::load(data,effectBytes);
        return;
    }
    const auto& layer=layers[index];
    check(layer.atlas.Upload(gpu,data,layer.bytes(),layer.w,layer.h));
    metrics::sceneVram+=layer.bytes();
}
#ifndef ENG_RETAIL_CAMPAIGN
unsigned uploadAssets(psyqo::GPU& gpu,const Ps1EmbeddedAsset& block,unsigned cursor){
    check(cursor<=block.Length && frontBytes()<=block.Length-cursor);
    metrics::sceneVram=0;
    for(unsigned i=0;i<=layerCount;++i){
        uploadLayer(gpu,i,block.Data+cursor);
        cursor+=layerBytes(i);
    }
    return cursor;
}
void load(psyqo::GPU& gpu,const Ps1EmbeddedAsset& block,unsigned cursor){
    cursor=uploadAssets(gpu,block,cursor);
    music::start(block.Data+cursor,block.Length-cursor,settings.music);
    ramsyscall_printf("ENG_MENU ready=1 page=0\n");
}
#endif
void reportPage(){
    ramsyscall_printf("ENG_MENU page=%d row=%d seq=%u\n",settings.page,settings.selected,seq);
}
void play(){
    settings.Open(Rules::Playing,0);
    reportPage();
}
Sample controls(Sample s){
    if(settings.swap){
        const int x=s.lx,y=s.ly;
        s.lx=s.rx; s.ly=s.ry; s.rx=x; s.ry=y;
    }
    s.rx=settings.LookAxis(s.rx,false);
    s.ry=settings.LookAxis(s.ry,true);
    return s;
}
void tick(int buttons,int press,const Sample& s){
    if(active())music::tick();
    const int old=settings.page;
    const int oldVolume=settings.music;
    const int dir=Rules::Direction(buttons&1024,buttons&2048,buttons&4096,buttons&8192,s.lx,s.ly);
    settings.Tick((press&(Siege::X|Siege::Start))!=0,(press&Siege::Circle)!=0,dir,rumble);
    if(old!=settings.page){
        reportPage();
        if(settings.page==Rules::Loading){
            check(flow.SelectDifficulty(settings.difficulty));
            ramsyscall_printf("ENG_MENU loading difficulty=%d seq=%u\n",settings.difficulty,seq);
        }
#if !defined(ENG_CAMPAIGN)
        if(old==Rules::Playing){flow=Flow{};music::resume();}
#endif
    }
#if !defined(ENG_CAMPAIGN)
    // The isolated arena is resident and has no cinematic or CD request.
    if(old==Rules::Loading && analog){
        reset();
        sim.Side=settings.right?1:-1;
        sim.Shoulder=84*sim.Side;
        sim.Camera();
        music::pause();
        play();
        return;
    }
#endif
    check(settings.RowCount(rumble)==screens[settings.page].count);
    soundLevel=settings.effects;
    if(settings.music!=oldVolume)music::volume(settings.music);
    if(settings.changed!=Rules::None)
        ramsyscall_printf("ENG_MENU option=%d value=%d\n",settings.changed,settings.Value(settings.changed));
    if(settings.page==Rules::Difficulty && (settings.cue==Rules::Up || settings.cue==Rules::Down))
        ramsyscall_printf("ENG_MENU card=%d seq=%u\n",settings.selected,seq);
    constexpr cues::Cue sound[]={cues::Clicked,cues::Closed,cues::Up,cues::Down,cues::Decrement,cues::Increment};
    if(settings.cue!=Rules::Silent)cues::play(sound[settings.cue-1]);
}

constexpr int normal=0x808080, paper=0x797773, dim=0x4b4745;
void text(int x,int y,const char* s,int tint=paper,int advance=7,bool small=false){
    batch().Text(small?smallFont:regular,x,y,s,advance,tint,4);
}
void middle(int y,const char* s,int color,int spacing=7,bool small=false){
    batch().Text(small?smallFont:regular,160,y,s,spacing,color,4,Ps1TextAlignment::Center);
}
int gray(int v){return clamp(v,0,255)*0x010101;}
void fx(int x,int y,int w,int h,int u,int v,int du,int dv,int color,int layer){
    batch().Sprite(effects,x,y,w,h,u,v,du,dv,color,layer,Ps1UiBlend::Add);
}
void omen(){
    // Zoom through the supplied skull, then pull back through its outer ring.
    // Crop the UVs so the montage stays within the letterbox.
    const int zoom=settings.phase<9?settings.phase:17-settings.phase;
    const int u=zoom*6, v=128+zoom*4;
    const int strength=settings.phase<3?30+32*settings.phase:settings.phase>13?(18-settings.phase)*21:100;
    const int tint=(settings.phase>=4 && settings.phase<7) || (settings.phase>=12 && settings.phase<15)
        ?strength*0x010202/2+strength*0x010000:gray(strength);
    fx(0,28,320,184,u,v,168-2*u,120-zoom*8,tint,28);
}
int listTop(){
    if(settings.page==Rules::Difficulty)return 127;
    return 111-screens[settings.page].count*7+(settings.fps && settings.page==Rules::Options?10:0);
}
void streak(){
    const int t=settings.phase;
    const int y=listTop()+settings.selected*14+6;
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
        batch().Quad(effects,Ps1UiCorner(x-len,29+dy-h,u,v),Ps1UiCorner(x,29+dy,u+124,v),
                Ps1UiCorner(x-len,40+dy-h,u,v+24),Ps1UiCorner(x,40+dy,u+124,v+24),
                0xb47152,2,Ps1UiBlend::Add);
        if(t>=10)fx(18,26,109,22,0,96,128,24,(14-t)*0x180e0a,2);
    }
}
void background(){
    const bool title=settings.page==Rules::Title || settings.page==Rules::Loading;
    int light=clamp(108+(settings.light-5)*12+sn(settings.clockTicks*2)/86,45,200);
    if(settings.effect==Rules::Omen)light/=3;
    for(int i=0;i<2;++i){
        int x=i*160,u=i*32;
        batch().Sprite(backdrops[title?0:1][i],x,0,160,240,u,0,160,240,gray(light),65);
    }
    for(int i=0;i<4;++i){
        const int t=settings.clockTicks+i*73;
        const int x=i*94-66+sn(t*2)/40;
        const int h=96+sn(t*3)/27;
        const int r=72+sn(t*2)/16;
        fx(x,216-h,157,h,176,176,76,76,(r<<16)|(r/6<<8)|3,59);
    }
    for(int i=0;i<23;++i){
        const int sparkPhase=(settings.clockTicks*(2+i%3)+i*83)%328;
        int x=8+(i*113+sn(settings.clockTicks+i*17)/96+302)%302;
        int y=203-sparkPhase/2;
        int v=clamp((sn(sparkPhase+i*35)+1024)/10,10,205);
        batch().FillRect(x,y,1,1+i%2,(v<<16)|((v/3)<<8)|8,50);
    }
    if(settings.effect==Rules::Omen)omen();
}
void meter(int opt,int y){
    const int n=settings.Value(opt);
    batch().Sprite(sheet,192,y,7,8,140,36,8,8,paper,5);
    batch().Sprite(sheet,257,y,7,8,150,36,8,8,paper,5);
    if(Rules::Slider(opt)){
        batch().Sprite(sheet,201,y+1,54,6,140,48,76,6,paper,6);
        batch().Sprite(sheet,199+n*5,y,8,8,160,36,8,8,normal,4);
    }else{
        const char* s=opt==Rules::Shoulder?(n?"RIGHT":"LEFT"):(n?"ON":"OFF");
        batch().Text(smallFont,228,y+1,s,6,paper,4,Ps1TextAlignment::Center);
    }
}
void button(int x,int y,int w,bool on){
    // The highlight pulses continuously across selection changes. Two half
    // blends leave 25% of the background visible on inactive rows.
    int pulse=120-sn(int(settings.clockTicks%45)*256/45+64)*55/1024;
    if(settings.effect==Rules::Streak && settings.phase<6) pulse=(settings.phase&1)?22:226;
    const int v=on?0:14;
    const int tint=on?gray(pulse):normal;
    auto pass=[&](int order){
        batch().Sprite(sheet,x,y,w,12,140,v,112,12,tint,order,Ps1UiBlend::Half);
    };
    pass(14);
    if(!on)pass(13);
}
// Keep the card and all three rows on the same axis beside the stats panel.
int cardLeft(){return settings.fps?122:92;}
void list(){
    const Screen& view=screens[settings.page];
    const bool settingsPage=settings.page>=Rules::Game && settings.page<=Rules::Control;
    const bool wide=settingsPage || settings.page==Rules::Awards;
    const int w=wide?218:settings.page==Rules::Options || settings.page==Rules::Single?154:116;
    const int left=wide?51:settings.page==Rules::Options || settings.page==Rules::Single?74:settings.page==Rules::Difficulty?cardLeft()+10:93;
    const int y=listTop();
    int right=left+w, rowY=y;
    batch().Sprite(sheet,left-9,y-6,w+20,view.count*14+10,0,58,240,60,normal,12);
    for(int i=0;i<view.count;++i,rowY+=14){
        bool on=i==settings.selected;
        int color=settings.Disabled(i)?0x343131:on?normal:0x656060;
        button(left,rowY,w,on);
        const char* name=view.rows[i].name;
        const int tracking=wide || __builtin_strlen(name)>13?7:8;
        batch().Text(regular,wide?left+6:right-6,rowY+2,name,tracking,color,4,
                wide?Ps1TextAlignment::Left:Ps1TextAlignment::Right);
        if(settingsPage && settings.SettingAt(i)!=Rules::None)meter(settings.SettingAt(i),rowY+2);
        if(settings.page==Rules::Awards){
#ifdef ENG_RETAIL_CAMPAIGN
            // A fresh session has no prior arena awards.
            constexpr unsigned done[4]{};
#else
            unsigned done[]={contacts,peeks,swaps,sprints};
#endif
            text(right-55,rowY+3,done[i]?"EARNED":"LOCKED",done[i]?normal:dim,6,true);
        }
    }
    const char* tip=view.rows[settings.selected].hint;
    middle(settings.page==Rules::Difficulty?180:175,tip,0x716967,6,true);
}
void card(int index,int brightness,int layer,bool blend){
    const int v=index*80;
    batch().Sprite(cards,cardLeft(),44,136,79,0,v,128,80,gray(brightness),layer,
              blend?Ps1UiBlend::Add:Ps1UiBlend::Opaque);
}
void loading(){
    batch().Sprite(sheet,94,80,132,42,0,0,132,42,0x747270,8);
    const int angle=int(settings.age%120)*256/120;
    const int c=sn(angle+64)*11, s=sn(angle)*11;
    auto corner=[&](int x,int y){
        return Ps1UiCorner(160+(x*c-y*s)/1024,150+(x*s+y*c)/1024,196+20*x,148+20*y);
    };
    batch().Quad(effects,corner(-1,-1),corner(1,-1),corner(-1,1),corner(1,1),normal,5);
    middle(166,"LOADING",gray(118+sn(settings.clockTicks*4)/49),6,true);
#if defined(ENG_CAMPAIGN)
    batch().FillRect(94,186,132,2,0x292421,7);
    if(readWidth)batch().FillRect(94,186,readWidth,2,0xbfae9e,6);
#else
    middle(186,analog?"TIP  USE BOTH ANALOG STICKS":"ENABLE ANALOG TO PLAY",0x655f59,6,true);
#endif
}
void render(Ps1FrameContext& frame){
    batch().Begin(frame);
    background();
    if(settings.page==Rules::Loading)loading();
    else if(settings.page==Rules::Title){
        batch().Sprite(sheet,94,83,132,42,0,0,132,42,0x747270,8);
        middle(135,"PRESS START",gray(100+sn(settings.clockTicks*4)/36),8);
        middle(192,"2006 EPIC GAMES",dim,6,true);
    }else{
        const int heading=settings.fps?128:29;
        text(heading,32,screens[settings.page].name,normal,9);
        batch().Sprite(sheet,heading-1,41,160,6,140,28,112,6,dim,15);
        if(settings.page==Rules::Credits){
            batch().Sprite(sheet,120,78,79,24,160,180,79,24,normal,10);
            middle(113,"EPIC GAMES",normal);
            middle(131,"PLAYSTATION DEVELOPMENT BUILD",paper,6,true);
            middle(143,"HELENGINE",paper,6,true);
        }else{
            if(settings.page==Rules::Difficulty){
                const int mix=clamp((settings.sweep-1)*21,0,105);
                if(mix)card(settings.previousCard,mix,17,false);
                card(settings.selected,128-mix,16,mix!=0);
            }
            list();
        }
        if(settings.effect==Rules::Streak)streak();
        batch().Sprite(sheet,51,settings.page==Rules::Difficulty?170:164,225,10,0,216,180,10,dim,15);
        if(settings.page!=Rules::Awards && settings.page!=Rules::Credits && !settings.Disabled(settings.selected)){
            text(29,196,"X",0x4c6cff,6,true);
            text(38,196,"ACCEPT",paper,6,true);
        }
        text(85,196,"O",0xef4934,6,true);
        text(94,196,"BACK",paper,6,true);
        text(235,196,"PROFILE 1",dim,6,true);
    }
    check(batch().End());
    used=batch().SpriteCount();
}
}
