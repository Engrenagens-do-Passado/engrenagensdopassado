#include "platform/ps1/Ps1Video.hpp"
#include "platform/ps1/Ps1EmbeddedArchive.hpp"
#include "platform/ps1/Ps1GamepadButtonMapping.hpp"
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
#endif
#if defined(ENG_HALL_STREAM)
#include "platform/ps1/modules/Ps1DiscStream.hpp"
#include "stream_pages.inc"
#elif defined(ENG_MENU) || (defined(ENG_STEPS) && !defined(ENG_HALL))
#include "platform/ps1/video/Ps1HvidAudio.hpp"
#endif
#define public
#define sealed
#define class struct
#define const static constexpr
#include "../codebase/Siege.cs"
#if defined(ENG_MARCUS)
#include "../codebase/Walk.cs"
#endif
#undef const
#undef class
#undef sealed
#undef public
using namespace helengine::ps1;
using Engrenagens::Siege;
#if defined(ENG_HALL)
// RAM-backed launcher slot. Only the direct tour reuses it after its uploads.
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
bool analog=false;
struct Sample {int buttons,lx,ly,rx,ry;};
Ps1FrameContext buffers[2];
Ps1PacketOverflowBudget packetBudget;
Ps1FrameContext* ctx;
Ps1EmbeddedArchive archive;
struct Part {int16_t x,y,z,w,h,d; uint32_t rgb;};
const Part* parts;
[[maybe_unused]] int count;
void check(bool ok){psyqo::Kernel::assert(ok,"Bastiao: invalid frame or asset");}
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
#ifdef ENG_HALL
void uploadTourFont(psyqo::GPU& gpu){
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
#else
    psyqo::Rect region;
    region.pos={{.x=640,.y=0}};region.size={{.w=128,.h=128}};
    gpu.uploadToVRAM(reinterpret_cast<const uint16_t*>(asset("atlas.bin")),region);
#endif
    psyqo::SPU::initialize();
#if !defined(ENG_HALL)
    psyqo::SPU::dmaWrite(0x2000,asset("audio.bin"),40960);
#endif
}
int soundLevel=8;
void sound(int cue){
    if(!cue && sim.Mode==Siege::Battle && (sim.Vx||sim.Vz) && sim.Step<14 && sim.Cover<0)cue=2;
    if(cue<1 || cue>10)return;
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
void label(int x,int y,const char* str,int color,int size=1){
    while(*str){
        int ch=*str++-32;
        if(ch>0)rect(x,y,5*size,7*size,color,1,(ch%16)*8,64+(ch/16)*8,5,7);
        x+=6*size;
    }
}
void center(int y,const char* str,int color,int size=1){
    int n=0;while(str[n])n++;
    label(160-3*n*size,y,str,color,size);
}
void number(int x,int y,int n,int color,int digits=2){
    char buf[6]={};
    for(int j=digits;j>0;){buf[--j]='0'+n%10;n/=10;}
    label(x,y,buf,color);
}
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
void present(psyqo::GPU& gpu){
    const unsigned parity=gpu.getParity();
    if(dirty[parity]){
        Overlay::paint(panel[parity].primitive,gpu);
        dirty[parity]=false;
    }
    gpu.chain(panel[parity]);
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
void finish(uint64_t frameStart,uint64_t updateEnd){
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
    ramsyscall_printf("ENG_STATS fps10=%u ram_kib=%u resident=%u extra=%u update_us=%u draw_us=%u replay_tick=%u\n",
        rate10,kib,resident,packetBudget.Bytes(),unsigned(updateUs/frames),unsigned(drawUs/frames),replayTick);
    ramsyscall_printf("ENG_MEMORY spu_bytes=%u vram_bytes=%u cpu_only=%u\n",spuBytes,vramBytes(),cpuOnlyBytes);
    startUs=end;
    updateUs=drawUs=frames=0;
}
}
void clockface(int x,int y,int sec){
    number(x,y,sec/60,ivory);label(x+12,y,":",gold);number(x+18,y,sec%60,ivory);
}
int cx,cy,cz,snY,csY,focus,horizon,tilt,csP;
Point view(int x,int y,int z){
    int dx=x-cx,dz=z-cz;
    int depth=(dz*csY+dx*snY)>>10,down=cy-y;
    return {(dx*csY-dz*snY)>>10,(down*csP+depth*tilt)>>12,
            (depth*csP-down*tilt)>>12,0,0};
}
void project(Point& p){
    p.x=clamp(160+p.x*focus/p.z,-300,620);
    p.y=clamp(horizon+p.y*focus/p.z,-125,365);
}
int shade(int rgb,int light,int depth){
    int fog=clamp((depth-510)/11,0,202);
    int out=0;
    for(int i=0;i<24;i+=8){
        int c=((rgb>>i)&255)*light/128;
        int mist=(0x826c5d>>i)&255;
        out|=clamp(c+((mist-c)*fog>>8),0,255)<<i;
    }
    return out;
}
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
void box(int x,int y,int z,int w,int h,int d,int rgb,int tile=4,int angle=0,int bias=0){
    Point mid=view(x,y,z);
    int radius=(w+d)/2;
    if(mid.z+radius<32 || ab(mid.x)>mid.z+radius*2)return;
    int s=sn(angle),c=sn(angle+64);
    int eyeX=((cx-x)*c-(cz-z)*s)>>10,eyeZ=((cz-z)*c+(cx-x)*s)>>10;
    Point v[8];
    for(int j=0;j<4;j++){
        int dx=(j&1)?w/2:-w/2,dz=(j&2)?d/2:-d/2;
        v[j]=view(x+((dx*c+dz*s)>>10),y+h/2,z+((dz*c-dx*s)>>10));
        v[j+4]=v[j];v[j+4].y+=h;
    }
    if(eyeZ<-d/2)face(v[0],v[1],v[5],v[4],rgb,tile,119,bias);
    if(eyeZ>d/2)face(v[3],v[2],v[6],v[7],rgb,tile,104,bias);
    if(eyeX<-w/2)face(v[2],v[0],v[4],v[6],rgb,tile,83,bias);
    if(eyeX>w/2)face(v[1],v[3],v[7],v[5],rgb,tile,146,bias);
    if(cy>y+h/2)face(v[2],v[3],v[1],v[0],rgb,tile,167,bias);
    if(cy<y-h/2)face(v[0+4],v[5],v[7],v[6],rgb,tile,68,bias);
}
void rig(int id,int x,int y,int z,int a,int tile=4,int offset=0){
    const auto& p=parts[id-1];
    box(sim.Px+((x*csY+z*snY)>>10),y,sim.Pz+((z*csY-x*snY)>>10),p.w,p.h,p.d,p.rgb,tile,a,offset);
}
// Eight facets with tapered waist and a bevel above the seam.
void shell(int x,int y,int z,int w,int h,int d,int rgb,int tile,int bias){
    int px=sim.Px+((x*csY+z*snY)>>10),pz=sim.Pz+((z*csY-x*snY)>>10);
    Point ring[3][8];
    for(int j=0;j<8;j++){
        int lx=sn(16+j*32)*w/1900,lz=sn(80+j*32)*d/1900;
        int dx=(csY*lx+snY*lz)>>10,dz=(csY*lz-snY*lx)>>10;
        ring[0][j]=view(px+dx*4/5,y-h/2,pz+dz*4/5);
        ring[1][j]=view(px+dx,y+h/5,pz+dz);
        ring[2][j]=view(px+dx*2/3,y+h/2,pz+dz*2/3);
    }
    for(int j=0;j<8;j++){
        int k=(j+1)&7;
        int light=clamp(119+sn(32*j+24)/24,70,166);
        for(int r=0;r<2;r++){
            Point a=ring[r+1][j],b=ring[r+1][k],d0=ring[r][j];
            if(a.z>0 && b.z>0 && (b.x*a.z-a.x*b.z)>-8)continue;
            face(a,b,ring[r][k],d0,rgb,r?0:tile,light+r*32,bias);
        }
    }
    if(cy>y+h/2){
        auto* t=ring[2];
        face(t[0],t[1],t[2],t[3],rgb,0,144,bias);
        face(t[0],t[3],t[4],t[7],rgb,0,144,bias);
        face(t[4],t[5],t[6],t[7],rgb,0,144,bias);
    }
}
void gear(int x,int y,int z,int w,int h,int d,int color,int tile=0,int bias=-9){
    box(sim.Px+((x*csY+z*snY)>>10),y,sim.Pz+((z*csY-x*snY)>>10),w,h,d,color,tile,sim.Yaw,bias);
}
void hero(){
    int a=sim.Yaw;
    int stride=(ab(sim.Vx)+ab(sim.Vz)>0)?sn(sim.Step*2)*21/1024:0;
    int crouch=sim.Cover>=0&&!sim.Peek?46:(sim.Sprint>0?29:0);
    int y=116-crouch+ab(stride)/5;
    if(Siege::Length(cx-sim.Px,cz-sim.Pz)<92||sim.Mode==Siege::Title)return;
    int lean=sim.Peek?sim.Side*6:0;
    int neck=sim.Sprint>0?23:9;
    // Charcoal undersuit, brass collar, reinforced blue-steel pauldrons.
    shell(lean,y,0,81,83,51,0x37414b,1,-7);
    shell(lean,y+34,4,63,19,58,0x84372a,0,-8);
    shell(lean,y+55,neck,38,39,43,0x394653,4,-8);
    shell(lean,y+63,neck,44,30,46,0x4a5a66,1,-9);
    gear(lean,y+54,neck-21,31,6,5,0x1c232b,0,-12);
    gear(lean,y+66,neck-21,8,16,5,0x323a42,0,-12);
    for(int j=0;j<2;j++){
        int side=j*2-1;
        gear(lean+side*20,y+53,neck,8,19,20,0x282d32,1);
        int arm=side==sim.Side?5:side*stride/2;
        shell(lean+side*44,y-13,arm,31,47,35,0x332e2b,1,-6);
        shell(lean+side*43,y+13,arm,44,44,55,0x475c6d,4,-9);
        gear(lean+side*43,y+10,arm-26,28,6,5,0xd59953,0,-10);
        gear(lean+side*43,y+2,arm-25,29,6,5,0x252b32,0,-10);
        rig(7+j*3,side*19,48-crouch/3,side*stride,a,4,-5);
        rig(8+j*3,side*19,17+(side*stride>0?6:0),side*stride,a,1,-5);
        gear(lean+side*22,y+3,-33,10,57,20,0x626e76,4,-10);
        gear(lean+side*16,y+25,-34,7,16,16,0xbf874a,0,-11);
    }
    gear(lean,y,-29,41,60,24,0x25292d,1,-9);
    gear(lean,y+6,-43,32,24,6,0x12191e,0,-12);
    for(int i=0;i<4;i++)gear(lean,y+14-i*5,-47,23-i*3,3,2,i*25<sim.Health?ice:0x3e3739,0,-14);
    gear(lean,y-20,-41,25,16,9,0x56616a,1,-12);
    int hand=sim.Side*61+lean,raise=sim.Peek?14:-5;
    gear(hand,y+raise,46,24,28,98,0x33353d,1,-6);
    gear(hand,y+raise+16,52,17,8,78,0x75848a,4,-7);
    gear(hand,y+raise+16,11,8,5,5,sim.Hot?gold:ice,0,-8);
    gear(hand,y+raise,103,17,17,28,0x141d26,4,-5);
    if(sim.Flash) {
        gear(hand,y+raise,123,9+sim.Flash*6,25,30,ice,7,-5);
        gear(hand,y+raise,153,5,5,62,ivory,0,-4);
    }
    box(sim.Px,2,sim.Pz,103,2,74,0x191818,0,a,2);
}
void turbine(){
    int angle=clamp(sim.Phase-118,0,32);
    for(int j=0;j<16;j++){
        int a=j*16-angle,b=a+16;
        int x1=sn(a)*270/1024,z1=sn(a+64)*270/1024;
        int x2=sn(b)*270/1024,z2=sn(b+64)*270/1024;
        if(x1*cx+z1*cz<0)continue;
        int lit=116+sn(a+48)/23;
        face(view(x1,375,z1),view(x2,375,z2),view(x2,0,z2),view(x1,0,z1),0x38444a,1,lit);
        face(view(x1,329,z1),view(x2,329,z2),view(x2,305,z2),view(x1,305,z1),sim.Flags==3?ice:0xff893d,7,lit,-3);
        face(view(x1,408,z1),view(x2,408,z2),view(x2,375,z2),view(x1,375,z1),0xb89265,4,lit);
        if(!(j&1)){
            box(x1,428,z1,76,66,67,0x595e5c,4,a);
            box(x1,190,z1,40,243,40,0x6a7271,4,a,-2);
        }
        int mx=sn(a)*605/1024,mz=sn(a+64)*605/1024;
        int nx=sn(b)*605/1024,nz=sn(b+64)*605/1024;
        face(view(mx,4,mz),view(nx,4,nz),view(nx*3/4,4,nz*3/4),view(mx*3/4,4,mz*3/4),0xb47947,6,128,56);
    }
}
void arena(){
    turbine();
    // The deck stays behind the actors in the ordering table. Subdivision limits affine stretch.
    for(int z=-1600;z<1600;z+=400)for(int x=-1600;x<1600;x+=400){
        face(view(x,0,z+400),view(x+400,0,z+400),view(x+400,0,z),view(x,0,z),
            ((x+z)/400)&1?0x635c53:0x72685b,3,128,246);
    }
    for(int i=0;i<16;i++){
        const auto& p=parts[13+i];
        int x=sim.Bx[i],z=sim.Bz[i],y=p.y;
        if(i==9)continue;
        if(i==15)y+=sim.Drain*4;
        box(x,y,z,p.w,p.h,p.d,p.rgb,i==9?1:2);
        if(i<8){
            int a=i*32;
            face(view(x-92,138,z+20),view(x+92,138,z+20),view(x+92,138,z-20),view(x-92,138,z-20),sim.Phase>=93?0xff7633:0xb9a57e,6,140,-1);
            int tx=sn(a)*815/1024,tz=sn(a+64)*815/1024;
            face(view(tx-76,2,tz+23),view(tx+76,2,tz+23),view(tx+76,2,tz-23),view(tx-76,2,tz-23),sim.Phase>=93?0xff833c:0xc7b691,6,128,12);
        }
    }
    for(int side=-1;side<=1;side+=2){
        bool on=sim.Flags&(side<0?1:2);
        int color=on?ice:gold;
        box(side*1310,70,0,56,140,55,0x373736,1);
        box(side*1310,149,0,61,24,62,color,7);
        box(side*1310,187,on?19:-19,12,64,12,ivory,0);
        box(side*1310,216,on?19:-19,59,15,15,color,0);
        for(int k=0;k<6;k++){
            int x=side*1310,z=-1200+k*170;
            face(view(x-9,2,z+48),view(x+9,2,z+48),view(x+9,2,z-48),view(x-9,2,z-48),0xd7aa69,0,128,12);
        }
    }
    for(int i=0;i<4;i++){
        int x=sim.Ex[i],z=sim.Ez[i];
        if(sim.Life[i]>0){
            bool ram=i%2;
            int y=ram?84:115+sn(sim.Time*3)*10/1024;
            int alert=sim.Wind[i]<18;
            box(x,2,z,101,2,84,0x211e1b,0);
            box(x,y,z,ram?68:92,ram?111:78,67,alert?0xf07b34:0xa93826,1);
            box(x,y+38,z,ram?72:99,alert?26:15,73,alert?0xffe4a1:0xf66c30,7,0,-2);
            box(x,y+63,z,48,29,46,0x352928,4);
            for(int sign=-1;sign<=1;sign+=2){
                box(x+sign*47,y+alert*25,z,27,ram?77:49,48,0x4d3736,4);
                if(ram)box(x+sign*21,23,z+sign*sn(sim.Time*6)/70,29,46,39,0x302a27,1);
            }
        }
        if(sim.Flight[i])box(sim.Ax[i],121,sim.Az[i],65,23,35,0xff7b39,7,sim.Time*4,-3);
    }
}
void skyline(){
    for(int i=60;i<=74;i++){
        auto p=parts[i-1];
        if(i==65||i==71||i==66||i==72)continue;
        if(i==60||i==61){
            int z=i==60?1600:-1600;
            for(int x=-1600;x<1600;x+=400)
                face(view(x,p.h,z),view(x+400,p.h,z),view(x+400,0,z),view(x,0,z),0x474143,5,128,8);
        }else if(i==62||i==68){
            int x=i==62?-1600:1600;
            for(int z=-1600;z<1600;z+=400)
                face(view(x,p.h,z),view(x,p.h,z+400),view(x,0,z+400),view(x,0,z),0x463d39,5,112,8);
        }else box(p.x,p.y,p.z,p.w,p.h,p.d,p.rgb,2);
    }
    // Distant foundry stacks use a single silhouette plane each.
    for(int i=-4;i<=4;i++)for(int k=-1;k<=1;k+=2){
        int h=520+((i*i*137+k*113+439)%620),x=i*495-148,z=k*1930;
        face(view(x,h,z),view(x+303,h,z),view(x+303,0,z),view(x,0,z),0x393533,5,104,34);
        face(view(z,h,x),view(z,h,x+300),view(z,0,x+300),view(z,0,x),0x453d3b,5,98,34);
        if(i%2==0)face(view(x+25,h+235,z),view(x+92,h+235,z),view(x+92,h,z),view(x+25,h,z),0x3a3937,1,92,34);
    }
}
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
    rect(217,15,87,45,dark);
    label(221,40,"+",ivory);rect(231,41,sim.Health*68/100,5,sim.Health<33?0xec4733:ivory,3);
    label(221,49,">",gold);rect(231,50,sim.Heat*68/100,4,gold,3);
    label(223,19,"A",sim.Flags&1?ice:ivory);label(239,19,"B",sim.Flags&2?ice:ivory);
    if(sim.Flags&1)rect(222,28,8,3,ice,3);
    if(sim.Flags&2)rect(238,28,8,3,ice,3);
    clockface(268,20,(Siege::Limit-sim.Time)/30);
    rect(132,16,56,4,dark);rect(132,16,sim.Phase*56/150,4,sim.Phase>=93?gold:ice,3);
    if(sim.Phase>=93){rect(128,24,64,13,dark);center(27,sim.Phase>=118?"GIRO >>":"! SINO !",gold);}
    // Bearing rail and attack direction cues stay inside the 4:3 safe area.
    for(int j=0;j<3;j++){
        if(j<2 && (sim.Flags&(1<<j)))continue;
        if(sim.Lock || (j==2 && sim.Flags!=3))continue;
        Point goal=view(j==2?0:(j==0?-1310:1310),245,j==2?1510:0);
        int dir=goal.x<0?-1:1;
        int x=goal.z<50?160+dir*133:clamp(160+goal.x*focus/goal.z,27,293);
        int y=66;
        rect(x-9,y-2,19,12,dark,3);
        label(x-2,y,j==0?"A":j==1?"B":">",gold);
        if(x==27||x==293)label(x+dir*6-2,y,dir<0?"<":">",ice);
    }
    for(int j=0;j<4;j++){
        if(!sim.Life[j] || sim.Wave==0)continue;
        Point threat=view(sim.Ex[j],175,sim.Ez[j]);
        if(threat.z>60 && ab(threat.x)*focus<threat.z*150){
            int depth=threat.z;
            project(threat);
            if(depth<1450 && threat.y>55 && threat.y<185 && sim.Clear(sim.Px,sim.Pz,sim.Ex[j],sim.Ez[j],sim.Cover)){
                rect(threat.x-11,threat.y-7,22,5,dark,3);
                rect(threat.x-10,threat.y-6,sim.Life[j]*4,3,sim.Wind[j]<17?ivory:0xf14f32,2);
            }
        }else if(sim.Wind[j]<=20 || Siege::Length(threat.x,threat.z)<480){
            int x=threat.x<0?21:293;
            label(x,threat.z<0?173:111,threat.x<0?"<":">",0xff613a,2);
        }
    }
    if(sim.Lock>0){
        rect(93,181,134,14,dark,3);label(99,185,"ONDA",gold);
        number(129,185,sim.Beat+1,ivory,1);label(136,185,"/3",ivory);
        label(158,185,"FIM",gold);clockface(185,185,(sim.Lock+29)/30);
    }
    if(sim.Hurt>10){rect(8,42,4,148,0xd83426);rect(308,42,4,148,0xd83426);}
    int tx=160,ty=horizon+22;
    if(sim.Target>=0){
        Point p=view(sim.Ex[sim.Target],122,sim.Ez[sim.Target]);
        if(p.z>35){project(p);tx=clamp(p.x,20,300);ty=clamp(p.y,43,197);}
    }
    int color=sim.Target>=0?gold:ivory;
    if(sim.Flash>0 && sim.Target>=0){
        for(int i=0;i<7;i++)rect(143+(tx-143)*i/7,142+(ty-142)*i/7,3,2,ice);
        rect(tx-3,ty-3,6,6,ice);
    }
    if(sim.Peek || sim.Cover<0){
        rect(tx-8,ty,5,2,color);rect(tx+4,ty,5,2,color);rect(tx,ty-7,2,5,color);rect(tx,ty+3,2,5,color);
    }
    const char* hint=sim.Flags==3?"NORTE   /   EXTRAIR NO PORTAO":sim.Flags==2?"OESTE   /   LACRE A":sim.Flags==1?"LESTE   /   LACRE B":"LACRES A E B   /   PELOS FLANCOS";
    if(sim.Time<180)hint="L3 CORRER  /  X JUNTO AO MURO";
    if(sim.Near(sim.Px,sim.Pz,122)>=0)hint="X  COBERTURA";
    if(sim.Cover>=0)hint=sim.Cover<8?"VIAJAR NO DENTE   /   O SOLTAR":"L2 ESPIAR   R2 PULSO   O SOLTAR";
    if(sim.Lock>0 && sim.Cover<0)hint="RESISTA   /   R3 TROCAR OMBRO";
    if(sim.Hot)hint="CALOR !   /   RECOLHA-SE";
    if(!sim.Hot && !sim.Lock && Siege::Length(ab(sim.Px)-1310,sim.Pz)<185)hint=(sim.Flags&(sim.Px<0?1:2))?"LACRE ABERTO":"TRIANGULO   /   ABRIR LACRE";
    if(sim.Flags==3&&!sim.Lock&&sim.Drain<90)hint="PORTAO EM MOVIMENTO";
    if(sim.Drain>=90&&sim.Pz>1230&&ab(sim.Px)<200)hint="TRIANGULO   /   EXTRAIR";
    rect(55,204,210,17,dark);center(209,hint,ivory);
}
#if defined(ENG_DEV8)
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
#if defined(ENG_HALL_STREAM)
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
        if(!ready)uploadTourFont(gpu());
#elif defined(ENG_HALL)
        uploadTourFont(gpu());
#endif
        if(!ready)return;
        gpu().uploadToVRAM(reinterpret_cast<const uint16_t*>(block.Data+16),psyqo::Rect{704,0,32,32});
#if !defined(ENG_DEV8)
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
            uploadTourFont(gpu());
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
#else
        sim.Begin(); sim.Mode=Siege::Title; sim.Attempts=0;
#endif
        metrics::clock.Bind(COUNTERS[1].value);
        previous=gpu().getFrameCount();
    }
    void frame() override {
        if(!ready){
            ctx=&buffers[gpu().getParity()&1];
            check(ctx->Begin(++seq));
            used=0;
#if defined(ENG_HALL_STREAM)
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
#if defined(ENG_CAMPAIGN)
        if(campaign::frame(gpu()))return;
#endif
        const auto frameStart=metrics::now();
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
        if(!analog
#if defined(ENG_MENU)
           && !development::menu::active()
#endif
        ){
            pending=0; acc=0; sim.Previous=0;
            // During boot the pad has not answered its first poll yet.
            if(sim.Mode==Siege::Battle && sim.Time>0) sim.Mode=Siege::Pause;
        }else{
            pending|=stick.buttons;
            // Some shots of the opening take more than six VBlanks on a
            // stock CPU. Keep the 30 Hz clock running through those shots.
#if defined(ENG_STEPS)
            constexpr unsigned catchUpLimit=12;
#else
            constexpr unsigned catchUpLimit=6;
#endif
#ifdef ENG_HALL_VERIFY
            // Diagnostic-only cadence. One camera position per submission.
            acc=2;
            (void)catchUpLimit;
#else
            acc+=elapsed>catchUpLimit?catchUpLimit:elapsed;
#endif
            while(acc>=2){
#if defined(ENG_CAMPAIGN)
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
#if defined(ENG_HALL_VERIFY)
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
        metrics::finish(frameStart,updateEnd);
#if defined(ENG_DEV8)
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
        pad.initialize(Pad::PollingMode::Fast);
    }
    void start() override {}
    void createScene() override {pushScene(&level);}
};
}
int main(){static App app;return app.run();}
