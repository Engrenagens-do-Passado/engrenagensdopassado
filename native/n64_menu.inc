// The C# menu owns navigation and settings. This view uses the original
// texture coordinates from menu_assets and the native Helengine N64 UI.
namespace front {
using Rules=CampaignMenu;
Rules settings;
CampaignFlow flow;
#include "menu_rows.inc"

struct Page { int offset,w,h; };
constexpr Page title{512,320,240},back{title.offset+320*240*2,320,240},
    sheet{back.offset+320*240*2,256,256},cards{sheet.offset+256*256*2,128,240},
    fx{cards.offset+128*240*2,256,256};
static_assert(fx.offset+fx.w*fx.h*2==sizeof(menuData));
constexpr int white=0xffffff, paper=0xeae2db, dim=0x948986;
int gray(int value){return clamp(value,0,255)*0x010101;}
void draw(Page page,int x,int y,int w,int h,int u,int v,int sw,int sh,
          int rgb=white,int alpha=255,float rotation=0){
    auto image=surface_make_linear(menuData+page.offset,FMT_RGBA16,page.w,page.h);
    auto quad=Nintendo64QuadBlitGeometry::Resolve(page.w,page.h,float(u)/page.w,float(v)/page.h,
        float(sw)/page.w,float(sh)/page.h,x,y,w,h);
    Nintendo64Ui::Blit(&image,quad,RGBA32(uint8_t(rgb>>16),uint8_t(rgb>>8),uint8_t(rgb),uint8_t(alpha)),
                      rotation,Nintendo64Ui::Pivot::Center);
}
void text(int x,int y,const char* s,int tint=paper,int advance=7,bool small=false){
    for(;*s;++s,x+=advance){
        int index=(*s>='A' && *s<='Z')?*s-'A':(*s>='0' && *s<='9')?26+*s-'0':-1;
        if(index<0)continue;
        const int w=small?5:6,h=small?6:8;
        draw(sheet,x,y,w,h,index%16*9,(small?154:120)+index/16*11,w,h,tint);
    }
}
void middle(int x,int y,const char* s,int color=paper,int spacing=7,bool small=false){
    text(x-int(std::strlen(s))*spacing/2,y,s,color,spacing,small);
}
void meter(int key,int y){
    int value=settings.Value(key);
    draw(sheet,192,y,7,8,140,36,8,8);
    draw(sheet,257,y,7,8,150,36,8,8);
    if(Rules::Slider(key)){
        draw(sheet,201,y+1,54,6,140,48,76,6);
        draw(sheet,199+value*5,y,8,8,160,36,8,8);
    }else{
        const char* label=key==Rules::Shoulder?(value?"RIGHT":"LEFT"):(value?"ON":"OFF");
        middle(228,y+1,label,paper,6,true);
    }
}
void list(){
    const int page=settings.page;
    const auto& screen=screens[page];
    const bool difficulty=page==Rules::Difficulty,wide=page>=Rules::Game && page<=Rules::Control;
    const bool awards=page==Rules::Awards;
    int w=wide||awards?218:page==Rules::Options||page==Rules::Single?154:116;
    int x=(320-w)/2+(difficulty && settings.fps?30:0);
    int top=difficulty?127:111-screen.count*7+(settings.fps && page==Rules::Options?10:0);
    if(difficulty){
        int fade=clamp((settings.sweep-1)*42,0,210);
        if(fade)draw(cards,x-10,44,136,79,0,settings.previousCard*80,128,80);
        draw(cards,x-10,44,136,79,0,settings.selected*80,128,80,white,255-fade);
    }
    draw(sheet,x-9,top-6,w+20,screen.count*14+10,0,58,240,60,white,128);
    for(int i=0;i<screen.count;++i){
        int y=top+14*i;
        bool on=i==settings.selected;
        int pulse=218+int(36*sinf(settings.clockTicks*.14f));
        draw(sheet,x,y,w,12,140,on?0:14,112,12,on?gray(pulse):white,on?255:190);
        const char* name=screen.rows[i].name;
        int count=int(std::strlen(name)),advance=wide||awards||count>13?7:8;
        text(wide||awards?x+6:x+w-5-count*advance,y+2,name,
             settings.Disabled(i)?0x746763:on?white:0xbdb3ad,advance);
        int key=settings.SettingAt(i);
        if(wide && key!=Rules::None)meter(key,y+2);
        if(awards)text(x+w-52,y+3,"LOCKED",dim,6,true);
    }
    const char* hint=screen.rows[settings.selected].hint;
    if(awards)hint="VIEW SESSION PROGRESS";
    if(page==Rules::Video && settings.selected==1)hint="SHOW FPS AND SHARED RAM";
    middle(160,difficulty?180:175,hint,0xddd3ce,6,true);
    if(settings.effect==Rules::Streak && settings.phase<10){
        int frame=settings.phase*8/10;
        draw(fx,140-settings.phase*5,top+settings.selected*14-5,121,24,
             (frame%2)*128,(frame/2)*24,124,24,0xffc18c,175);
    }
}
bool frame(int dropped){
    if(!video.BeginFrame())return false;
    auto start=get_ticks_us();
    video.Clear();
    Nintendo64Ui::Begin();
    const int page=settings.page;
    bool cover=page==Rules::Title || page==Rules::Loading;
    int light=clamp(216+(settings.light-5)*20+int(12*sinf(settings.clockTicks*.05f)),80,255);
    draw(cover?title:back,0,0,320,240,0,0,320,240,gray(light));
    if(cover){
        draw(sheet,94,83,132,42,0,0,132,42,paper);
        if(page==Rules::Title){
            middle(160,135,"PRESS START",gray(200+int(54*sinf(settings.clockTicks*.1f))),8);
            middle(160,192,"2006 EPIC GAMES",dim,6,true);
        }else{
            draw(fx,149,139,22,22,176,128,40,40,paper,255,settings.age*.053f);
            middle(160,166,"LOADING",paper,6,true);
        }
    }else{
        int x=settings.fps?128:29;
        text(x,32,screens[page].name,white,9);
        draw(sheet,x-1,41,160,6,140,28,112,6,dim);
        if(page==Rules::Credits){
            draw(sheet,120,78,79,24,160,180,79,24);
            middle(160,113,"EPIC GAMES");
            middle(160,131,"NINTENDO 64 DEVELOPMENT BUILD",paper,6,true);
            middle(160,143,"HELENGINE",paper,6,true);
        }else list();
        draw(sheet,51,page==Rules::Difficulty?170:164,225,10,0,216,180,10,dim);
        if(page!=Rules::Awards && page!=Rules::Credits && !settings.Disabled(settings.selected)){
            text(29,196,"A",0x6d98ff,6,true);
            text(38,196,"ACCEPT",paper,6,true);
        }
        text(85,196,"B",0x69df89,6,true);
        text(94,196,"BACK",paper,6,true);
        text(235,196,"PROFILE 1",dim,6,true);
    }
    if(settings.effect==Rules::Omen){
        int zoom=clamp(settings.phase<9?settings.phase:17-settings.phase,0,8);
        draw(fx,0,28,320,184,zoom*6,128+zoom*4,168-12*zoom,120-8*zoom,0xffb490,zoom*24);
    }
    blit(labels[0],320,16,0,0);
    if(settings.fps)panel();
    if(!video.EndFrame())return false;
    if(stats.Presented(start,0)){
        panelValues(dropped);
        debugf("ENG_MENU_STATS fps10=%u ram_kib=%u dropped=%d\n",
               unsigned(stats.FpsTenths),unsigned(stats.UsedKiB),dropped);
    }
    return true;
}
bool run(Nintendo64SoundBank<8>& sound,const Nintendo64Controllers& pads){
    const auto* header=reinterpret_cast<const uint32_t*>(menuData);
    if(std::memcmp(menuData,"MNU1",4) || header[1]!=sizeof(menuData)-512 || header[2]!=512 || header[3]>1)
        return false;
    constexpr const char* clips[]={"rom:/score.wav64","rom:/cue1.wav64","rom:/cue2.wav64",
        "rom:/cue3.wav64","rom:/cue4.wav64","rom:/cue5.wav64","rom:/cue6.wav64"};
    for(int i=0;i<7;++i)if(!sound.Load(i,clips[i],i==0))return false;
    bool replay=header[3]!=0,confirm=false,backward=false;
    int tick=0,shown=0;
    if(!sound.Play(0,settings.music*.1f))return false;
    stats.Begin();
    panelValues(0);
    debugf("ENG_MENU ready=1 page=0 replay=%d\n",int(replay));
    const auto epoch=get_ticks_us();
    while(settings.page!=Rules::Loading || settings.age<30){
        sound.Update();
        const int now=int((get_ticks_us()-epoch)*30/1000000);
        if(tick>now)continue;
        pads.Poll();
        joypad_inputs_t pad{};
        pads.Read(JOYPAD_PORT_1,pad);
        bool ok=pad.btn.a || pad.btn.start, cancel=pad.btn.b;
        int dir=Rules::Direction(pad.btn.d_up,pad.btn.d_down,pad.btn.d_left,pad.btn.d_right,pad.stick_x,pad.stick_y);
        if(ok || cancel || dir)replay=false;
        for(;tick<=now;++tick){
            int command=replay && tick<496?menuData[16+tick]:0;
            if(command)debugf("ENG_MENU_CMD tick=%d key=%s\n",tick,command==1?"A":"DOWN");
            int last=settings.page;
            settings.Tick((ok && !confirm) || command==1,cancel && !backward,command==2?1:dir,false);
            confirm=ok;
            backward=cancel;
            if(settings.page!=last){
                debugf("ENG_MENU page=%d row=%d tick=%d\n",int(settings.page),int(settings.selected),tick);
                if(settings.page==Rules::Loading && !flow.SelectDifficulty(settings.difficulty))return false;
            }
            if(settings.RowCount(false)!=screens[settings.page].count)return false;
            if(settings.changed==Rules::Music && !sound.Volume(0,settings.music*.1f))return false;
            if(settings.cue!=Rules::Silent && settings.clicks &&
               !sound.Play(settings.cue,settings.effects*.1f))return false;
            if(settings.page==Rules::Difficulty && settings.cue==Rules::Down)
                debugf("ENG_MENU card=%d tick=%d\n",int(settings.selected),tick);
        }
        if(!frame(now-shown))return false;
        ++shown;
    }
    for(int i=0;i<7;++i)if(!sound.Unload(i))return false;
    debugf("ENG_MENU end difficulty=%d ticks=%d shown=%d\n",int(settings.difficulty),tick,shown);
    return true;
}
} // namespace front
