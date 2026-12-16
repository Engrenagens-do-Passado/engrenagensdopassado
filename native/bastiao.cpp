#include "platform/ps1/Ps1Video.hpp"
#ifdef ENG_COMPACT_INTRO
#include "platform/ps1/animation/Ps1Delta16.hpp"
#include "stream_pages.inc"
#endif
#ifdef ENG_PACKED_PLAYER
#include "platform/ps1/rendering/Ps1Indexed16.hpp"
#endif
#ifdef ENG_STEPS_LOAD
#include "platform/ps1/memory/Ps1RecordPool.hpp"
#endif
#include "platform/ps1/Ps1EmbeddedArchive.hpp"
#include "platform/ps1/Ps1GamepadButtonMapping.hpp"
#if defined(ENG_STEPS) && !defined(ENG_HALL)
#include "platform/ps1/Ps1DualShock.hpp"
#endif
#include "platform/ps1/rendering/Ps1FrameContext.hpp"
#include "platform/ps1/rendering/Ps1UiBatch.hpp"
#if __has_include("platform/ps1/rendering/Ps1PerformancePanel.hpp")
#define ENG_DEMO_PANEL 1
#include "platform/ps1/rendering/Ps1PerformancePanel.hpp"
#include "psyqo/primitives/control.hh"
#include "psyqo/primitives/rectangles.hh"
#include "psyqo/primitives/sprites.hh"
#endif
#include "platform/ps1/Ps1RuntimeClock.hpp"
#include "common/hardware/counters.h"
#include "psyqo/application.hh"
#include "psyqo/alloc.h"
#include "psyqo/advancedpad.hh"
#include "psyqo/scene.hh"
#include "psyqo/kernel.hh"
#include "common/syscalls/syscalls.h"
#include "psyqo/spu.hh"
#if defined(ENG_MENU)
#include "platform/ps1/audio/Ps1SpuStereoBank.hpp"
#endif
#if defined(ENG_CAMPAIGN)
#include "platform/ps1/video/Ps1HvidPlayer.hpp"
#ifdef ENG_RETAIL_CAMPAIGN
#include "platform/ps1/rendering/Ps1FrozenFrame.hpp"
#endif
#endif
#if defined(ENG_HALL_STREAM) || defined(ENG_STEPS_STREAM)
#include "platform/ps1/modules/Ps1DiscStream.hpp"
#include "stream_pages.inc"
#endif
#if defined(ENG_MENU) || (defined(ENG_STEPS) && !defined(ENG_HALL))
#include "platform/ps1/video/Ps1HvidAudio.hpp"
#endif
#define public
#define sealed
#define class struct
#define const static constexpr
#include "../codebase/Siege.cs"
#if defined(ENG_MENU)
#include "../codebase/CampaignMenu.cs"
#include "../codebase/CampaignFlow.cs"
#endif
#if defined(ENG_MARCUS)
#include "../codebase/Walk.cs"
#endif
#undef const
#undef class
#undef sealed
#undef public
#if defined(ENG_MARCUS)
#include "campaign_actions.inc"
#endif
using namespace helengine::ps1;
using Engrenagens::Siege;
#if defined(ENG_HALL) || defined(ENG_STEPS)
// This launcher slot lives in RAM. Reuse begins only after its last transfer.
extern "C" uint8_t he_ps1_authored_archive[];
extern "C" const uint8_t he_ps1_authored_archive_end[];
#else
extern "C" const uint8_t he_ps1_authored_archive[], he_ps1_authored_archive_end[];
#endif
extern "C" char __heap_start, __ram_top;
namespace {
Siege sim{};
using Pad=psyqo::AdvancedPad;
Pad pad;
#if defined(ENG_STEPS) && !defined(ENG_HALL)
Ps1DualShock controller;
#endif
bool analog=false;
struct Sample {int buttons,lx,ly,rx,ry;};
Ps1FrameContext buffers[2];
Ps1PacketOverflowBudget packetBudget;
Ps1FrameContext* ctx;
Ps1EmbeddedArchive archive;
struct Part {int16_t x,y,z,w,h,d; uint32_t rgb;};
const Part* parts;
[[maybe_unused]] int count;
#ifdef ENG_TRACE_CAMERA
inline void check(bool ok,std::source_location where=std::source_location::current()){
    psyqo::Kernel::assert(ok,"Bastiao: invalid frame or asset",where);
}
#else
void check(bool ok){psyqo::Kernel::assert(ok,"Bastiao: invalid frame or asset");}
#endif
const uint8_t* asset(const char* name){
    Ps1EmbeddedAsset item;
    check(archive.TryFind(name,item));
    return item.Data;
}
unsigned seq=0,previous=0,acc=0,peak=0,slow=0;
unsigned replayTick=0;
int pending=0;
unsigned rate10=0,worst=0,spike=0,maxPackets=0;
Sample input(){
    constexpr auto port=Pad::Pad::Pad1a;
    int type=pad.getPadType(port);
    analog=pad.isPadConnected(port) && (type==Pad::AnalogPad || type==Pad::AnalogStick);
#if defined(ENG_MENU)
    if(!analog && pad.isPadConnected(port) && type==Pad::DigitalPad){
        auto keys=Ps1GamepadButtonMapping::ToCoreButtonMask(static_cast<uint16_t>(~pad.getHalfword(port,1)));
        return {int(keys),0,0,0,0};
    }
#endif
    if(!analog) return {};
    auto buttons=Ps1GamepadButtonMapping::ToCoreButtonMask(static_cast<uint16_t>(~pad.getHalfword(port,1)));
    return {int(buttons),pad.getAdc(port,2)-128,128-pad.getAdc(port,3),
            pad.getAdc(port,0)-128,128-pad.getAdc(port,1)};
}
#if defined(ENG_HALL) || (defined(ENG_COMPACT_INTRO) && (!defined(ENG_CAMPAIGN) || defined(ENG_RETAIL_CAMPAIGN)))
void uploadCompactFont(psyqo::GPU& gpu){
    const auto* mask=asset("atlas.bin");
    uint16_t row[128];
    for(int y=0;y<32;++y){
        for(unsigned x=0;x<128;++x)
            row[x]=(mask[16*y+x/8]&(1u<<(x%8)))?0xc210:0;
        gpu.uploadToVRAM(row,psyqo::Rect{640,int16_t(64+y),128,1});
    }
}
#endif
void init(psyqo::GPU& gpu){
#if defined(ENG_HALL)
    (void)gpu;
#elif (defined(ENG_COMPACT_INTRO) && (!defined(ENG_CAMPAIGN) || defined(ENG_RETAIL_CAMPAIGN)))
    uploadCompactFont(gpu);
#else
    psyqo::Rect region;
    region.pos={{.x=640,.y=0}};region.size={{.w=128,.h=128}};
    gpu.uploadToVRAM(reinterpret_cast<const uint16_t*>(asset("atlas.bin")),region);
#endif
    psyqo::SPU::initialize();
#if (defined(ENG_COMPACT_INTRO) && (!defined(ENG_CAMPAIGN) || defined(ENG_RETAIL_CAMPAIGN)))
    // Keep Marcus's one effect at the same SPU address as in the full bank.
    psyqo::SPU::dmaWrite(0x4000,asset("audio.bin"),4096);
#elif !defined(ENG_HALL)
    psyqo::SPU::dmaWrite(0x2000,asset("audio.bin"),40960);
#endif
}
int soundLevel=8;
void sound(int cue){
#if (defined(ENG_COMPACT_INTRO) && (!defined(ENG_CAMPAIGN) || defined(ENG_RETAIL_CAMPAIGN)))
    check(cue==3);
#else
    if(!cue && sim.Mode==Siege::Battle && (sim.Vx||sim.Vz) && sim.Step<14 && sim.Cover<0)cue=2;
    if(cue<1 || cue>10)return;
#endif
    psyqo::SPU::ChannelPlaybackConfig cfg{};
    cfg.sampleRate.value=1024;cfg.volumeLeft=cfg.volumeRight=0x440*soundLevel;cfg.adsr=0x1fc080ff;
    if(cue==10) psyqo::SPU::silenceChannels(0xffff);
    psyqo::SPU::playADPCM(cue,0x2000+(cue-1)*4096,cfg,true);
}
using SiegeMath=Siege;
constexpr int ivory=0xffeed3, gold=0xf79b55, ice=0x67dfea, dark=0x161c22;
int clamp(int v,int l,int r){return Siege::Clamp(v,l,r);}
int ab(int n){return Siege::Abs(n);}
int sn(int n){return Siege::Sin(n);}
struct Point{int x,y,z,u,v;};
psyqo::Vertex vertex(Point p){return {{.x=(int16_t)p.x,.y=(int16_t)p.y}};}
int used=0;
using Mix=Ps1UiBlend;
// Legacy projected faces share the engine's UI encoder. Their screen-space
// coordinates change every draw, so these submissions use no retained data.
void quad(Point a,Point b,Point c,Point d,int color,int order,int pageX=10,int pageY=0,Mix mix=Mix::Opaque){
    if(used>=510)return;
    const Ps1UiAtlas16 atlas{uint16_t(pageX*64),uint16_t(pageY*256)};
    const auto corner=[](Point p){return Ps1UiCorner(p.x,p.y,p.u,p.v);};
    if(Ps1UiBatch<1>::ImmediateQuad(*ctx,atlas,corner(a),corner(b),corner(c),corner(d),color,order,mix))
        ++used;
}
void rect(int x,int y,int w,int h,int color,int layer=4,int u=0,int v=0,int du=1,int dv=1){
    if(w<=0 || h<=0)return;
    if(!u && !v && du==1 && dv==1){
        Ps1UiBatch<1>::ImmediateRect(*ctx,x,y,w,h,color,layer);
        return;
    }
    quad({x,y,0,u,v},{x+w,y,0,u+du,v},{x,y+h,0,u,v+dv},{x+w,y+h,0,u+du,v+dv},color,layer);
}
#include "bastiao_font.inc"
// Same HSync time base, sample format and cached packets as Ps1AuthoredScene.
namespace metrics {
[[maybe_unused]] unsigned sceneVram=0;
unsigned reusableBytes=0, cpuOnlyBytes=0;
constexpr unsigned fbBytes=2*320*240*2;
#if defined(ENG_HALL)
constexpr unsigned atlasBytes=32*32*2 // cover tile, glyphs only in the fallback HUD
#if !defined(ENG_DEMO_PANEL)
    +128*32*2
#endif
    ;
#else
constexpr unsigned atlasBytes=128*128*2;
#endif
unsigned spuBytes=0xc000;
unsigned vramBytes(){
    // The small cover tile, Dom's texture and the title atlas alias one page.
    return fbBytes+atlasBytes+sceneVram
#if defined(ENG_DEMO_PANEL)
        +576
#endif
        ;
}
Ps1RuntimeClock clock;
#if defined(ENG_DEMO_PANEL)
Ps1FrameOverlayText text;
// Support both the image panel and the Demo Disc's 4-bit sprite panel.
template<class Panel> struct PanelRenderer {
    using Packet=Panel;
    static void init(psyqo::GPU&){}
    static void paint(Packet& packet,psyqo::GPU& gpu){
        psyqo::Prim::FastFill clear;
        gpu.getNextClear(clear);
        packet.Paint(text,clear.rect.pos.y);
        packet.destination=(packet.destination&0xffff0000u)|13u;
    }
};
template<class Panel> requires requires { typename Panel::Atlas; }
struct PanelRenderer<Panel> {
    // Below both 320x240 buffers, outside the textures of both scenes.
    static constexpr int y=512-Panel::AtlasRows;
    struct Packet {
        psyqo::Prim::Rectangle background,stripe;
        psyqo::Prim::TPage page;
        psyqo::Prim::Sprite cells[Panel::Cells+24];
        uint32_t nop=0;
    };
    static_assert(sizeof(Packet)%64==0);
    static void init(psyqo::GPU& gpu){
        typename Panel::Atlas atlas{};
        Panel::BuildAtlas(atlas,0);
        // U and V fit in the two spare cells at the right of the atlas.
        static_assert(sizeof(Panel::Alphabet)==27 && Panel::AtlasWords>=35);
        static constexpr unsigned extra[2][7]={{17,17,17,17,17,17,14},{17,17,17,17,17,10,4}};
        for(unsigned k=0;k<2;++k)for(unsigned row=0;row<7;++row)
            for(unsigned bit=0;bit<5;++bit)if(extra[k][row]&(16>>bit)){
                unsigned u=130+5*k+bit;
                atlas.words[row][u/4]|=1u<<(4*(u%4));
            }
        gpu.uploadToVRAM(&atlas.words[0][0],psyqo::Rect{0,y,Panel::AtlasWords,Panel::AtlasRows});
    }
    static void paint(Packet& p,psyqo::GPU&){
        p.background.setColor(psyqo::Color{{.r=0x10,.g=0x17,.b=0x1e}});
        p.stripe.setColor(psyqo::Color{{.r=0x88,.g=0xc6,.b=0xce}});
        p.background.position=p.stripe.position={{.x=13,.y=Panel::Top}};
        p.background.size={{.w=Panel::Width,.h=Panel::Height+20}};
        p.stripe.size={{.w=2,.h=Panel::Height+20}};
        p.page.attr.setPageX(0).setPageY(1).set(psyqo::Prim::TPageAttr::Tex4Bits);
        const psyqo::PrimPieces::ClutIndex clut(0,y+7);
        unsigned i=0;
        auto put=[&](unsigned px,unsigned py,unsigned u){
            auto& cell=p.cells[i++];
            cell.position={{.x=int16_t(px-Panel::Left+13),.y=int16_t(py)}};
            cell.size={{.w=5,.h=7}};
            cell.texInfo={uint8_t(u),uint8_t(y-256),clut};
        };
        Panel::Layout(text,[&](unsigned px,unsigned py,unsigned u){
            put(px,py+(py==Panel::Top+25?20:0),u);
        });
        auto line=[&](unsigned dy,const char* label,unsigned value){
            for(unsigned k=0;k<4;++k){
                char c=label[k];
                unsigned j=0;
                while(j<25 && Panel::Alphabet[j]!=c)++j;
                put(Panel::Left+8+6*k,Panel::Top+dy,5*(c=='U'?26:c=='V'?27:j));
            }
            for(unsigned k=0;k<4;++k){
                put(Panel::Left+68-6*k,Panel::Top+dy,5*((value || !k)?value%10:25));
                value/=10;
            }
            for(unsigned k=0;k<4;++k)
                put(Panel::Left+74+6*k,Panel::Top+dy,5*(k?15+k:25));
        };
        line(25,"SPU ",(spuBytes+1023)/1024);
        line(35,"VRAM",(vramBytes()+1023)/1024);
    }
};
using Overlay=PanelRenderer<Ps1PerformancePanel>;
psyqo::Fragments::SimpleFragment<Overlay::Packet> panel[2];
bool dirty[2]={true,true};
#endif
uint64_t startUs=0,updateUs=0,drawUs=0;
unsigned frames=0;
uint64_t now(){return clock.Advance(COUNTERS[1].value);}
#if defined(ENG_DEMO_PANEL)
void present(psyqo::GPU& gpu,bool immediate=false){
    const unsigned parity=gpu.getParity();
    if(dirty[parity]){
        Overlay::paint(panel[parity].primitive,gpu);
        dirty[parity]=false;
    }
    // HVID copies into this back buffer now. The regular scene submits its
    // commands for the next flip, so chain only in that path.
    if(immediate)gpu.sendFragment(panel[parity]);
    else gpu.chain(panel[parity]);
}
#else
// Older platform checkouts can draw the same sample through the game font.
unsigned memoryKiB=0,update10=0,draw10=0;
void decimal(int x,int y,unsigned value){
    number(x,y,value/10,ivory);
    label(x+12,y,".",ivory);
    number(x+18,y,value%10,ivory,1);
}
void present(){
    rect(13,9,104,57,0x10171e,2);
    rect(13,9,2,57,0x88c6ce,1);
    label(21,14,"FPS",0x9fc3d1);decimal(85,14,rate10);
    label(21,24,"RAM",0x9fc3d1);number(65,24,memoryKiB,ivory,4);label(91,24,"KIB",ivory);
    label(21,34,"SPU",0x9fc3d1);number(65,34,(spuBytes+1023)/1024,ivory,4);label(91,34,"KIB",ivory);
    label(21,44,"VRAM",0x9fc3d1);number(65,44,(vramBytes()+1023)/1024,ivory,4);label(91,44,"KIB",ivory);
    decimal(21,54,update10);label(46,54,"MS /",ivory);
    decimal(73,54,draw10);label(98,54,"MS",ivory);
}
#endif
void finish(uint64_t frameStart,uint64_t updateEnd,bool video=false){
    const auto end=now();
    updateUs+=updateEnd-frameStart;
    drawUs+=end-updateEnd;
    ++frames;
    const auto elapsed=end-startUs;
    if(elapsed<500000u)return;
    unsigned sp;
    asm volatile("move %0, $sp" : "=r"(sp));
    unsigned heap=reinterpret_cast<unsigned>(psyqo_heap_end());
    if(!heap)heap=reinterpret_cast<unsigned>(&__heap_start);
    const unsigned resident=heap-0x80010000u-reusableBytes+cpuOnlyBytes;
    const unsigned kib=(resident+(reinterpret_cast<unsigned>(&__ram_top)-sp)+1023)/1024;
#if defined(ENG_DEMO_PANEL)
    check(TryFormatFrameOverlayText({frames,elapsed,updateUs,drawUs,kib>9999?9999:kib},text));
    if(kib>9999){
        frame_overlay_detail::Digits(text.ram+5,kib);
        text.ram[5]='K';text.ram[6]='I';text.ram[7]='B';
    }
#else
    memoryKiB=kib;
    update10=(updateUs/frames+50)/100;
    draw10=(drawUs/frames+50)/100;
#endif
    rate10=(frames*10000000ull+elapsed/2)/elapsed;
    worst=spike;spike=0;
#if defined(ENG_DEMO_PANEL)
    dirty[0]=dirty[1]=true;
#endif
    // Serial formatting during a movie competes with the MDEC deadline.
    if(!video){
        ramsyscall_printf("ENG_STATS fps10=%u ram_kib=%u resident=%u extra=%u update_us=%u draw_us=%u replay_tick=%u\n",
            rate10,kib,resident,packetBudget.Bytes(),unsigned(updateUs/frames),unsigned(drawUs/frames),replayTick);
        ramsyscall_printf("ENG_MEMORY spu_bytes=%u vram_bytes=%u cpu_only=%u\n",spuBytes,vramBytes(),cpuOnlyBytes);
    }
    startUs=end;
    updateUs=drawUs=frames=0;
}
}
void clockface(int x,int y,int sec){
    number(x,y,sec/60,ivory);label(x+12,y,":",gold);number(x+18,y,sec%60,ivory);
}
#include "bastiao_camera.inc"
// Clip at 32 cm before perspective division. Interpolate UV along each crossing edge.
void face(Point a,Point b,Point c,Point d,int rgb,int tile,int light,int bias=0){
    if(used>505)return;
    int u=(tile&3)*32,v=(tile>>2)*32;
    a.u=d.u=u; b.u=c.u=u+31; a.v=b.v=v; c.v=d.v=v+31;
    Point src[4]={a,b,c,d},out[6];int n=0;
    Point p=d;
    for(auto q:src){
        if((p.z<32)!=(q.z<32)){
            int t=((32-p.z)*1024)/(q.z-p.z);
            out[n++]={p.x+((q.x-p.x)*t>>10),p.y+((q.y-p.y)*t>>10),32,p.u+((q.u-p.u)*t>>10),p.v+((q.v-p.v)*t>>10)};
        }
        if(q.z>=32)out[n++]=q;
        p=q;
    }
    if(n<3)return;
    int z=0,mask=15;
    for(int j=0;j<n;j++){
        Point& q=out[j];z+=q.z;project(q);
        mask&=(q.x<0?1:0)|(q.x>320?2:0)|(q.y<0?4:0)|(q.y>240?8:0);
    }
    if(mask)return;
    z/=n;
    int order=clamp(12+(z<800?z/6:133+(z-800)/24)+bias,9,247);
    int color=shade(rgb,light,z);
    if(n==4)quad(out[0],out[1],out[3],out[2],color,order);
    else for(int j=1;j<n-1;j++)quad(out[0],out[j],out[j+1],out[j+1],color,order);
}
#include "bastiao_world.inc"
#include "bastiao_status.inc"
void hud(){
    int mode=sim.Mode;
    if(!analog){
        rect(18,77,284,85,dark);rect(18,77,284,3,gold,3);
        center(93,"DUALSHOCK",ivory,2);
        center(121,"ATIVE O MODO ANALOGICO",gold);
        center(139,pad.getPadType(Pad::Pad::Pad1a)==Pad::DigitalPad?
            "PORTA 1   /   MODO DIGITAL":"CONECTE NA PORTA 1",ice);
        return;
    }
    if(mode==Siege::Title){
        rect(0,0,320,31,dark);rect(0,180,320,60,dark);
        label(124,15,"07 / FRENTE DO NORTE",gold);
        label(260,15,"A  +  B",ivory);
        rect(16,120,221,53,dark);rect(16,120,5,53,gold,3);
        label(29,128,"BASTIAO",ivory,4);
        label(29,161,"ENGRENAGENS   /   DISTRITO 07",gold);
        center(194,"START   >   ENTRAR",ivory,2);
        center(217,"ESQ  MOVER    /    DIR  CAMERA",gold);
        return;
    }
    if(mode!=Siege::Battle){
        rect(24,66,272,110,dark);rect(24,65,272,3,gold);
        center(81,mode==Siege::Pause?"PAUSA":mode==Siege::Won?"PORTAO ABERTO":"QUEDA",ivory,2);
        if(mode==Siege::Pause){
            center(103,"ESQ MOVER  L3 CORRER   DIR CAMERA",ice);
            center(115,"X COBRIR   O SOLTAR   R3 OMBRO",ivory);
            center(127,"L2 MIRA  R2 PULSO  L1 NIVELAR",ivory);
            center(149,"START   >   VOLTAR",gold);
        }else{
            label(72,115,"TEMPO",ivory);clockface(108,115,sim.Time/30);
            label(153,115,"TENTATIVA",ivory);number(218,115,sim.Attempts,gold);
            center(147,"X   >   REINICIAR",ice);
        }
        return;
    }
    battleHud(psHints);
}
#if defined(ENG_RETAIL_CAMPAIGN)
namespace development {
#include "menu.inc"
void tick(int buttons,const Sample& sample){
    menu::tick(buttons,buttons&~sim.Previous,sample);
    sim.Previous=buttons;
}
}
#elif defined(ENG_DEV8)
#include "dev8.inc"
#endif
#if defined(ENG_MARCUS)
#if defined(ENG_HALL)
#include "hall_tour.inc"
#elif defined(ENG_STEPS)
#include "steps.inc"
#elif defined(ENG_INTRO)
#include "intro.inc"
#else
#include "marcus.inc"
#endif
#endif
#if defined(ENG_CAMPAIGN)
#include "campaign.inc"
#endif
void draw(){
    used=0;
#if defined(ENG_CAMPAIGN)
    if(!campaign::inGame()){development::menu::render(*ctx);return;}
#endif
#if defined(ENG_MARCUS)
    marcus::render();
    return;
#endif
#if defined(ENG_DEV8)
#if defined(ENG_MENU)
    if(development::menu::active()){
        development::menu::render(*ctx);
        return;
    }
#endif
    if(development::preview){
        development::drawPreview();
        return;
    }
#endif
    if(sim.Previous&32768){
        rect(16,60,191,29,dark,2);
        label(20,64,"FPS X10     MAX VB    PK QUADS",ice);
        number(21,76,rate10,ivory,3);number(104,76,worst,ivory);
        number(164,76,maxPackets,ivory,3);
        // Show both stick samples on the diagnostic overlay.
        for(int j=0;j<2;j++) {
            int x=226+34*j;
            int dx=pad.getAdc(Pad::Pad::Pad1a,2-j*2)-128;
            int dy=pad.getAdc(Pad::Pad::Pad1a,3-j*2)-128;
            rect(x-13,60,27,29,dark,4);
            rect(x-10,74,21,1,0x4b5157,3);rect(x,64,1,21,0x4b5157,3);
            rect(x-2+dx/12,72+dy/12,5,5,j?gold:ice,2);
        }
    }
    cx=sim.CamX;cz=sim.CamZ;cy=sim.EyeHeight();
    tilt=sim.Pitch;csP=4096-(tilt*tilt>>13);
    snY=sim.Heading(0);csY=sim.Heading(64);
    horizon=sim.Peek?78:84;focus=sim.Peek?199:193;
#if defined(ENG_DEV8)
    development::render();
    return;
#endif
    if(sim.Mode==Siege::Title){cx=460;cz=-1450;cy=495;horizon=71;focus=162;snY=-315;csY=974;}
    hud();hero();arena();skyline();
    for(int j=0;j<12;j++)rect(0,j*9,320,9,0x81625a+j*0x0a0805,254);
    int sun=224-snY/5,skyY=tilt*focus/4096;
    if(csY>0){
        rect(sun,18+skyY,26,23,0xffdc91,250);
        rect(sun-5,23+skyY,36,14,0xffdc91,250);
    }
}
class Level final: public psyqo::Scene {
    bool ready=false;
#if defined(ENG_STEPS) && !defined(ENG_HALL)
    void teardown(TearDownReason) override {controller.Stop();}
#endif
#if defined(ENG_HALL_STREAM) || defined(ENG_STEPS_STREAM)
    bool failedDisc=false;
#endif
    void start(StartReason) override {
        check(archive.Open(he_ps1_authored_archive,he_ps1_authored_archive_end-he_ps1_authored_archive));
        init(gpu());
#if defined(ENG_DEMO_PANEL)
        metrics::Overlay::init(gpu());
#endif
        Ps1EmbeddedAsset block{};
        constexpr unsigned tileBytes=32*32*2;
        ready=archive.TryFind("gears.bin",block) && block.Length>=16+tileBytes
            && block.Data[0]=='G' && block.Data[1]=='O' && block.Data[2]=='W' && block.Data[3]=='2'
            && *reinterpret_cast<const uint32_t*>(block.Data+4)==block.Length-16
            && *reinterpret_cast<const uint16_t*>(block.Data+16)!=0;
        ramsyscall_printf("ENG_GEARS ready=%u\n",ready ? 1u : 0u);
#if defined(ENG_HALL) && defined(ENG_DEMO_PANEL)
        if(!ready)uploadCompactFont(gpu());
#elif defined(ENG_HALL)
        uploadCompactFont(gpu());
#endif
        if(!ready)return;
        gpu().uploadToVRAM(reinterpret_cast<const uint16_t*>(block.Data+16),psyqo::Rect{704,0,32,32});
#if defined(ENG_RETAIL_CAMPAIGN)
        check(reinterpret_cast<unsigned>(&__ram_top)==0x80200000u);
        ramsyscall_printf("ENG_RETAIL ram_bytes=%u heap_start=%u\n",
                          2u*1024*1024,reinterpret_cast<unsigned>(&__heap_start));
        campaign::start(gpu());
#elif !defined(ENG_DEV8)
        const auto* data=asset("stage.bin");
        count=*reinterpret_cast<const int*>(data);
        parts=reinterpret_cast<const Part*>(data+4);
#endif
#if defined(ENG_DEV8)
        development::ramReady = development::independentBanks();
#ifdef ENG_DEV32
        ramsyscall_printf("ENG_DEV32 ram_banks=%u bank_mib=2 dma_mib=8 cpu_mib=24\n",development::ramReady ? 16u : 0u);
#else
        ramsyscall_printf("ENG_DEV8 ram_banks=%u bank_mib=2\n",development::ramReady ? 4u : 0u);
#endif
        check(development::ramReady);
        development::reset();
        development::loadPreview(gpu());
#if defined(ENG_HALL)
        if(!marcus::load(gpu(),block,16+tileBytes)){
            ready=false;
#ifdef ENG_HALL_STREAM
            failedDisc=true;
            uploadCompactFont(gpu());
            ramsyscall_printf("ENG_STREAM blocked=1\n");
#endif
            return;
        }
#elif defined(ENG_CAMPAIGN)
        campaign::start(gpu());
#elif defined(ENG_MARCUS)
        marcus::load(gpu(),block,16+tileBytes);
#endif
#if defined(ENG_MENU) && !defined(ENG_CAMPAIGN)
        development::menu::load(gpu(),block,16+tileBytes);
#endif
#elif !defined(ENG_RETAIL_CAMPAIGN)
        sim.Begin(); sim.Mode=Siege::Title; sim.Attempts=0;
#endif
        metrics::clock.Bind(COUNTERS[1].value);
        previous=gpu().getFrameCount();
    }
    void frame() override {
#ifdef ENG_STEPS_VERIFY
        // A submitted list is dispatched by the next flip and shown by the
        // one after it. Label the displayed image before waiting on any DMA.
        static unsigned lastSubmission;
        *reinterpret_cast<volatile uint32_t*>(0x81fffff8u)=lastSubmission;
        lastSubmission=replayTick;
#endif
#ifdef ENG_STEPS_STREAM
        if(marcus::sceneCd::failed){
            marcus::sceneCd::drain();
            if(!failedDisc){
                gpu().waitChainIdle();
                controller.Stop();
                marcus::stepsAudio::bed.Close();
                // Room tone, dialogue, prompt and both footstep voices are
                // owned by this replay. Stop them along with the score.
                psyqo::SPU::silenceChannels(0x3fu<<11);
                uploadCompactFont(gpu());
                failedDisc=true;
                ready=false;
            }
        }
#endif
        if(!ready){
            ctx=&buffers[gpu().getParity()&1];
            check(ctx->Begin(++seq));
            used=0;
#if defined(ENG_HALL_STREAM) || defined(ENG_STEPS_STREAM)
            center(108,failedDisc?"CD READ ERROR":"GEARS PC REQUIRED",ivory);
#else
            center(108,"GEARS PC REQUIRED",ivory);
#endif
            center(124,"USE PROJECT LAUNCHER",ivory);
            check(ctx->Submit(gpu(),{{.r=18,.g=9,.b=9}}));
            return;
        }
        // As in the platform renderer, fence DMA before returning overflow
        // chunks to the allocator, including the previous display parity.
        for(auto& frame:buffers)check(frame.ReclaimCompletedPackets(gpu()));
        check(packetBudget.Bytes()==0);
        const auto frameStart=metrics::now();
#if defined(ENG_CAMPAIGN)
        const bool video=campaign::phase==campaign::Logos || campaign::phase==campaign::Drain;
        if(campaign::frame(gpu())){
            // HVID and the CD loading screen bypass the regular scene draw.
            // Append the same panel after the video blit, on both parities.
            const auto updateEnd=metrics::now();
            campaign::memory();
            if(development::menu::settings.fps && !campaign::frozen())metrics::present(gpu(),video);
            metrics::finish(frameStart,updateEnd,video);
            return;
        }
#endif
        unsigned now=gpu().getFrameCount();
        unsigned elapsed=now-previous; previous=now;
        if(elapsed>slow)slow=elapsed;
        if(elapsed>spike)spike=elapsed;
        Sample stick=input();
#ifdef ENG_DEV32
        // This private headless profile runs either the recorded pad file
        // or the automated camera. Neither waits on the host analog pad.
        analog=true;
#if !defined(ENG_HALL)
        if(marcus::movie::cursor==-9 && !marcus::playingNow)stick.buttons=Siege::Triangle;
#endif
#endif
#if defined(ENG_CAMPAIGN)
        // Neither the cinematic clock, the SPU nor the CD may wait for a
        // DualShock. Disconnected sticks produce neutral samples.
        if(!analog)controller.Stop();
        {
#else
        if(!analog
#if defined(ENG_MENU)
           && !development::menu::active()
#endif
        ){
#if defined(ENG_STEPS) && !defined(ENG_HALL)
            controller.Stop();
#endif
            pending=0; acc=0; sim.Previous=0;
            // During boot the pad has not answered its first poll yet.
            if(sim.Mode==Siege::Battle && sim.Time>0) sim.Mode=Siege::Pause;
        }else{
#endif
            pending|=stick.buttons;
            // Some shots of the opening take more than six VBlanks on a
            // stock CPU. Keep the 30 Hz clock running through those shots.
#if defined(ENG_STEPS)
            constexpr unsigned catchUpLimit=12;
#else
            constexpr unsigned catchUpLimit=6;
#endif
#if defined(ENG_HALL_VERIFY) || defined(ENG_STEPS_VERIFY)
            // Diagnostic-only cadence. One camera position per submission.
            acc=2;
            (void)catchUpLimit;
#else
            acc+=elapsed>catchUpLimit?catchUpLimit:elapsed;
#endif
            while(acc>=2){
#if defined(ENG_CAMPAIGN)
                if(campaign::inGame() && !campaign::canTick()){acc=0;pending=0;break;}
                if(campaign::inGame())marcus::tick(pending|stick.buttons,stick);
                else development::tick(pending|stick.buttons,stick);
#elif defined(ENG_MARCUS)
                marcus::tick(pending|stick.buttons,stick);
#elif defined(ENG_DEV8)
                development::tick(pending|stick.buttons,stick);
#else
                sim.Tick(pending|stick.buttons,stick.lx,stick.ly,stick.rx,stick.ry);
                sound(sim.Event);
#endif
                pending=0; acc-=2;
            }
        }
        const auto updateEnd=metrics::now();
        ctx=&buffers[gpu().getParity()&1];
        check(ctx->Begin(++seq,Ps1FrameContext::TriangleCapacity,&packetBudget));
#if defined(ENG_OBS) || defined(ENG_INTRO)
#if defined(ENG_CAMPAIGN)
        if(campaign::inGame())
#endif
        marcus::yard::room::begin(gpu());
#endif
        draw();
#if defined(ENG_OBS) || defined(ENG_INTRO)
#if defined(ENG_CAMPAIGN)
        if(campaign::inGame())
#endif
        marcus::yard::room::submit(gpu());
#endif
        if((unsigned)used>maxPackets)maxPackets=used;
        if(ctx->HighWaterBytes()>peak) peak=ctx->HighWaterBytes();
#if defined(ENG_DEMO_PANEL)
        // The Demo Disc packet chains after submission. The font path
        // appends to the frame's ordering table before submission.
        check(ctx->Submit(gpu(),{{.r=120,.g=128,.b=124}}));
#endif
#if defined(ENG_HALL_VERIFY) || defined(ENG_STEPS_VERIFY)
        if(false) // disable varying FPS and RAM for the full-frame hash
#elif defined(ENG_CAMPAIGN)
        if(campaign::inGame()?(marcus::info && !marcus::pulse):development::menu::settings.fps)
#elif defined(ENG_MARCUS)
        // The raw replay sync marker occupies the same top-left pixels.
        if(marcus::info && !marcus::pulse)
#elif defined(ENG_MENU)
        if(development::menu::settings.fps)
#endif
#if defined(ENG_DEMO_PANEL)
        metrics::present(gpu());
#else
        metrics::present();
        check(ctx->Submit(gpu(),{{.r=120,.g=128,.b=124}}));
#endif
#ifdef ENG_CAMPAIGN
        campaign::memory();
#endif
        metrics::finish(frameStart,updateEnd);
#if defined(ENG_RETAIL_CAMPAIGN)
        // Campaign residency and frame timing are reported above.
#elif defined(ENG_DEV8)
        if(seq%180==0) {
            ramsyscall_printf("ENG_DEV8 seq=%u vb=%u fps10=%u cover=%u peek=%u swap=%u sprint=%u mode=%d tick=%d analog=%d x=%d z=%d\n",
                seq,now,rate10,development::contacts,development::peeks,development::swaps,development::sprints,sim.Mode,sim.Time,static_cast<int>(analog),sim.Px,sim.Pz);
        }
#else
        if(seq%600==0) {
            ramsyscall_printf("BASTIAO seq=%u vb=%u max=%u dma=%u tick=%d x=%d z=%d\n",seq,now,slow,peak,sim.Time,sim.Px,sim.Pz);
            slow=0;
        }
#endif
    }
};
Level level;
class App final:public psyqo::Application {
    void prepare() override {
        Ps1Video::Initialize(gpu());
#if defined(ENG_STEPS) && !defined(ENG_HALL)
#ifdef ENG_RETAIL_CAMPAIGN
        controller.Attach(pad,0,Ps1DualShock::Mode::PreferAnalog);
#else
        controller.Attach(pad);
#endif
#endif
        pad.initialize(Pad::PollingMode::Fast);
    }
    void start() override {}
    void createScene() override {pushScene(&level);}
};
}
int main(){static App app;return app.run();}
