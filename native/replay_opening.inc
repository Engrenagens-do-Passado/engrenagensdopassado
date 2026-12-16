// Hardware conformance path. The platform owns the storage and decides when
// buffers can be reused. Menu pages and actor clocks come from the game.
namespace title {
using Rules=Engrenagens::CampaignMenu;
#include "menu_rows.inc"
template<class Sink>
bool text(Sink& out,const uint8_t* font,const char* label,int x,int y,const uint8_t* tint){
    for(;*label;++label,x+=6){
        const auto* glyph=font+7*(unsigned(*label)&127);
        for(int row=0;row<7;++row){
            for(int bit=0;bit<5;++bit){
                if(!(glyph[row]&(16>>bit)))continue;
                int left=x+bit-160,top=y+row-120;
                while(bit<4 && (glyph[row]&(8>>bit)))++bit;
                int right=x+bit-159;
                Point a{64*left,64*top,64*206},b{64*right,a.y,a.z};
                Point c{a.x,a.y+64,a.z},d{b.x,c.y,a.z};
                if(!out.triangle(a,b,c,tint) || !out.triangle(b,d,c,tint))return false;
            }
        }
    }
    return true;
}
template<class Sink>
bool draw(Sink& out,const uint8_t* font){
    static const uint8_t selected[]={255,174,119},white[]={236,232,215},dim[]={112,116,126};
    const auto& page=screens[menu.page];
    yard::centre=120; yard::lens=206;
    if(!out.start() || !text(out,font,menu.page==Rules::Title?"ENGRENAGENS":page.name,48,48,white))return false;
    for(int i=0;i<page.count;i++){
        if(!text(out,font,page.rows[i].name,48,80+i*16,
                 menu.Disabled(i)?dim:i==menu.selected?selected:white))return false;
    }
    return out.finish();
}
template<class Sink>
bool choose(Sink& out,const uint8_t* font){
    if(!draw(out,font))return false;
    for(int i=0;i<4;++i){
        menu.Tick(true,false,0,false);
        for(int wait=0;wait<6;++wait)menu.Tick(false,false,0,false);
        if(!draw(out,font))return false;
#if defined(ENG_CAMPAIGN_PAD) || defined(ENG_REPLAY_VIDEO)
        if(capturing){
            const int frames[]={463,630,710,830};
            const int holds[]={120,40,60,30};
            out.mark(frames[i]);
            for(int j=0;j<holds[i];j++){
                out.waitTick();
                menu.Tick(false,false,0,false);
                if(!draw(out,font))return false;
            }
        }
#endif
    }
    if(menu.page!=Rules::Difficulty)return false;
    menu.Tick(false,false,1,false);
    if(!draw(out,font))return false;
#if defined(ENG_CAMPAIGN_PAD) || defined(ENG_REPLAY_VIDEO)
    if(capturing)for(int i=0;i<45;i++){
        out.waitTick();
        if(!draw(out,font))return false;
    }
#endif
    menu.Tick(true,false,0,false);
    return menu.page==Rules::Loading && menu.difficulty==1 &&
           flow.SelectDifficulty(menu.difficulty) && draw(out,font);
}
}

namespace opening {
using Engrenagens::CampaignOpening;
#include "intro_layout.inc"
const Pose* cameras;
int cursor;
int playbackTicks(){return CampaignOpening::Ticks;}
struct Point {int x,y,z,light;};
struct Scratch {Point view[768];Pose interpolated[128];} workspace;
Scratch* scratch=&workspace;
#include "intro_motion.inc"
struct Model { Actor actor;uint32_t offset; };
const Model* actors[11];
alignas(16) Pose samples[256];
bool loadStage(const uint8_t* data){
    cameras=reinterpret_cast<const Pose*>(data);
    unsigned pos=playbackTicks()*sizeof(Pose);
    for(auto& m:actors){
        if(pos>stageCapacity-sizeof(Model))return false;
        m=reinterpret_cast<const Model*>(data+pos);
        const auto& a=m->actor;
        if(!a.vertices || a.vertices>768 || !a.joints || a.joints>128 || !a.frames ||
           a.first>=a.end || (a.step!=0 && a.step!=2) ||
           a.frames!=(a.step?(a.end-a.first+1)/2:1) ||
           a.size!=sizeof(Model)+sizeof(Skin)*a.vertices+sizeof(ColorFace)*a.faces ||
           a.size>stageCapacity-pos || m->offset>motionCapacity ||
           a.frames*a.joints>(motionCapacity-m->offset)/sizeof(Pose))return false;
        auto* v=reinterpret_cast<const Skin*>(m+1);
        for(int i=0;i<a.vertices;i++){
            if((a.kind && v[i].first>=a.joints) ||
               (!CampaignOpening::Prelit(a.kind) && v[i].mix && v[i].second>=a.joints))return false;
        }
        auto* f=reinterpret_cast<const ColorFace*>(v+a.vertices);
        for(int i=0;i<a.faces;i++)
            if(f[i].a>=a.vertices || f[i].b>=a.vertices || f[i].c>=a.vertices)return false;
        pos=(pos+a.size+3)&~3u;
    }
    return true;
}
stepsProbe::Point toScene(Point p){return {p.x*4,p.y*4,p.z*4};}
template<class Sink,class Media>
bool draw(Sink& sink,Media& media){
    frameCamera();
    yard::lens=lens; yard::centre=120;
    if(!sink.start())return false;
    for(int i=0;i<11;i++){
        const auto& m=*actors[i];
        const auto& a=m.actor;
        if(!CampaignOpening::Active(cursor,a.first,a.end))continue;
        int first=CampaignOpening::Sample(cursor,a.first,a.step);
        int bytes=a.joints*sizeof(Pose);
        bool mix=CampaignOpening::Interpolate(cursor,a.first,a.step,a.frames);
        if(!media.read(m.offset+first*bytes,samples,mix?2*bytes:bytes))return false;
        const auto* skin=reinterpret_cast<const Skin*>(&m+1);
        transform(i,a,skin,samples,first);
        const auto* facets=reinterpret_cast<const ColorFace*>(skin+a.vertices);
        for(int j=0;j<a.faces;j++){
            const auto& f=facets[j];
            if(!CampaignOpening::DrawFacet(cursor,a.kind,a.end,j))continue;
            auto p=scratch->view[f.a],q=scratch->view[f.b],v=scratch->view[f.c];
            if(p.z<nearZ && q.z<nearZ && v.z<nearZ)continue;
            if(p.z>=nearZ && q.z>=nearZ && v.z>=nearZ &&
               !CampaignOpening::Visible(a.kind,160+p.x*lens/p.z,120+p.y*lens/p.z,
                    160+q.x*lens/q.z,120+q.y*lens/q.z,160+v.x*lens/v.z,120+v.y*lens/v.z))continue;
            int light=(p.light+q.light+v.light)/3;
#ifdef ENG_TEXTURED_REPLAY
            if(!sink.facet(i,j,toScene(p),toScene(q),toScene(v),light))return false;
#else
            uint8_t color[3];
            for(int k=0;k<3;k++)color[k]=uint8_t(clamp(f.rgb[k]*light/112,0,255));
            if(!sink.triangle(toScene(p),toScene(q),toScene(v),color))return false;
#endif
        }
    }
    return sink.finish();
}
} // namespace opening

// The disc-less test programs map their verified launch image directly.
// Each actor borrows only the two keys used by the current cinematic frame.
struct Resident {
    const uint8_t* data;
    const uint8_t* font(){return data+2064;}
    const uint8_t* start(){return font()+7*128;}
    bool read(unsigned offset,void* dest,unsigned size){
        if(offset>motionCapacity || size>motionCapacity-offset)return false;
        std::memcpy(dest,start()+stageCapacity+offset,size);
        return true;
    }
    const uint8_t* gameplay(){return start()+stageCapacity+motionCapacity;}
};
template<class Sink,class Media>
bool campaign(Sink& sink,Media& media,const uint8_t* cover){
    constexpr uint8_t authorized[16]={'G','O','W','2',0,8};
    if(std::memcmp(cover,authorized,16) || !(cover[16]||cover[17]))return false;
    const auto* font=hud::font=media.font();
    if(!font)return false;
    bool live=false;
#ifdef ENG_CAMPAIGN_PAD
    Controller controller;
    live=std::memcmp(media.gameplay(),"PLY3",4)==0;
    capturing=std::memcmp(media.gameplay(),"VID3",4)==0;
    if(capturing)sink.initializePad();
    if(live){
        sink.initializePad();
        sink.padStatus(1,0,0);
        do{
            if(!title::draw(sink,font))return false;
            sink.waitTick();
            controller.choose(sink.readPad());
        }while(menu.page!=title::Rules::Loading);
        if(!flow.SelectDifficulty(menu.difficulty) || !title::draw(sink,font))return false;
        sink.padStatus(2,0,0);
    }else
#endif
    if(!title::choose(sink,font))return false;
    auto* stage=media.start();
    if(!stage || !opening::loadStage(stage) || !flow.OpeningReady())return false;
    const int end=opening::playbackTicks();
    for(opening::cursor=0;opening::cursor<end;++opening::cursor){
#if defined(ENG_CAMPAIGN_PAD) || defined(ENG_REPLAY_VIDEO)
        if(capturing && opening::cursor%120==0)sink.mark(1567+3418*opening::cursor/end);
#endif
        if(!flow.CanAdvance(opening::cursor,end) || !opening::draw(sink,media))return false;
#if defined(ENG_CAMPAIGN_PAD) || defined(ENG_REPLAY_VIDEO)
        if(live || capturing)sink.waitTick();
#endif
    }
    // No borrowed pointers into the cutscene remain live from here onwards.
    const uint8_t* data=media.gameplay();
    if(!data || !load(data,live) || !flow.GameplayReady() || !flow.GiveControl(opening::cursor,end))return false;
#ifdef ENG_CAMPAIGN_PAD
    if(live){
        controller.previous=sink.readPad().buttons;
        int last=-1;
        for(;;){
            const Pad pad=sink.readPad();
            if(controller.tick(pad)){
                if(!drawScene(sink,executed++))return false;
                int keys=pad.sample().keys;
                if(keys!=last){
                    sink.padStatus(3,keys,opening::cursor);
                    last=keys;
                }
            }
            sink.waitTick();
        }
    }
#endif
    return run(sink);
}
