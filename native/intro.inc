// The opening lives directly in the launch slot in PS1 RAM. The GPU receives copies
// of transformed vertices, never pointers into an actor or its animation.
namespace marcus {
// Same C# compatibility path as Walk.cs in the existing PS1 build.
#define public
#define sealed
#define class struct
#define const static constexpr
#include "../codebase/CampaignOpening.cs"
#undef const
#undef class
#undef sealed
#undef public
using Engrenagens::CampaignOpening;
#include "intro_layout.inc"
constexpr unsigned textureBytes=512+256*240;
constexpr int16_t pageX[]={320,448,768,896,320,448,576,704,832};
Header metadata;
const Header* header=&metadata;
const Pose* cameras;
const Actor* actors[16];
#ifdef ENG_COMPACT_INTRO
constexpr unsigned openingMagic=0x334e4943;
Ps1Delta16 tracks[11];
#ifdef ENG_STREAM_MOTION
int16_t* trackRows[11];
#endif
#else
constexpr unsigned openingMagic=0x324e4943;
#endif
unsigned count=0,maximum=0,dropped=0,drawn=0;
int cursor=-9,previous=0;
bool info=true,pulse=false;
psyqo::GPU* device;

struct Point {int x,y,z,light;};
struct Scratch {
    Point view[768];
#ifdef ENG_COMPACT_INTRO
    // CIN3 stores at most 64 joints. Keep camera-space coordinates intact
    // when the near plane intersects a face.
    Point projected[768];
    Pose interpolated[64];
#else
    Pose interpolated[128];
#endif
};
#ifdef ENG_COMPACT_INTRO
static_assert(sizeof(Scratch)==26112);
#endif
Scratch* scratch;

// A single LIFO allocator owns the block suffix and the work area. The
// capacities below remain usable by subsequent scene loads until reboot.
struct ScenePool {
    uint8_t* base;
    unsigned used,capacity;
    void* take(unsigned bytes){
        check(bytes<=capacity-used);
        auto* p=base+used;
        used+=bytes;
        return p;
    }
    void pop(const void* ptr,unsigned bytes){
        check(bytes<=used && ptr==base+used-bytes);
        used-=bytes;
    }
    void beginWork(){
        scratch=new(take(sizeof(Scratch))) Scratch;
        metrics::reusableBytes=capacity-used;
    }
} pool;

#ifdef ENG_COMPACT_INTRO
#include "intro_upload.inc"
#endif
constexpr unsigned inlineImage(const Actor& a){
#ifdef ENG_COMPACT_INTRO
    if(a.kind!=2)return 0;
#endif
    return a.image*textureBytes;
}

void upload(const Actor& a){
    metrics::sceneVram+=textureBytes;
    const auto* source=reinterpret_cast<const uint16_t*>(&a+1);
    device->uploadToVRAM(source,psyqo::Rect{320,a.page,256,1});
    device->uploadToVRAM(source+256,psyqo::Rect{pageX[a.page],int16_t(a.page<4?16:256),128,240});
}

void load(psyqo::GPU& gpu,const Ps1EmbeddedAsset& block,unsigned offset){
    device=&gpu;
    metrics::sceneVram=fontBytes;
    check(offset<=block.Length && sizeof(Header)<=block.Length-offset);
    metadata=*reinterpret_cast<const Header*>(block.Data+offset);
    check(header->magic==openingMagic && header->count==11 && header->ticks==1724);
    cameras=reinterpret_cast<const Pose*>(block.Data+offset+sizeof(Header));
    pool={const_cast<uint8_t*>(block.Data+offset),unsigned(sizeof(Header)+header->ticks*sizeof(Pose)),block.Length-offset};
    check(pool.capacity>=fontBytes && !(header->size&3) && pool.used+captionCount*sizeof(Caption)<header->size &&
          header->size<=pool.capacity-fontBytes);
    captions=static_cast<const Caption*>(pool.take(captionCount*sizeof(Caption)));
    for(unsigned i=0;i<captionCount;++i){
        const auto& c=captions[i];
        check(c.first<c.end && c.end<=header->ticks && (!i || c.first>=captions[i-1].end));
    }
    // This region sits immediately below the title atlas in the same page.
    gpu.uploadToVRAM(reinterpret_cast<const uint16_t*>(pool.base+pool.capacity-fontBytes),
                     psyqo::Rect{640,128,128,128});
    unsigned end=header->ticks,top=header->size;
    for(unsigned i=0;i<header->count;++i){
        check(sizeof(Actor)<=top-pool.used);
        const auto* a=reinterpret_cast<const Actor*>(pool.base+pool.used);
        check(a->first<a->end && a->end<=end && a->page<9 && a->vertices<=768 &&
              a->joints && a->joints<=sizeof(Scratch::interpolated)/sizeof(Pose) && a->image<=1 && (a->step==0 || a->step==2) &&
              !(a->size&3) && a->size<=top-pool.used);
        const unsigned offset=sizeof(Actor)+a->vertices*sizeof(Skin)+a->faces*sizeof(Face)+inlineImage(*a);
        const unsigned samples=a->step?(a->end-a->first+1)/2:1;
#ifdef ENG_COMPACT_INTRO
        if(a->step){
            // The font is already in VRAM. Grow two rows per animated actor
            // down from the end of that upload, in reverse retirement order.
            check(a->first<handoffTick);
#ifdef ENG_STREAM_MOTION
            check(a->size==offset);
#else
            check(a->size>offset);
#endif
            const unsigned needed=(handoffTick-a->first)/2+1;
            check(a->frames==(needed<samples?needed:samples));
            const unsigned words=12*a->joints;
            const unsigned bytes=Ps1Delta16::ScratchWords(words)*sizeof(int16_t);
            check(pool.capacity-header->size>=tileBytes+bytes);
            pool.capacity-=bytes;
            auto* cache=reinterpret_cast<int16_t*>(pool.base+pool.capacity);
#ifdef ENG_STREAM_MOTION
            trackRows[i]=cache;
#else
            check(tracks[i].Open(pool.base+pool.used+offset,a->size-offset,words,a->frames,
                                 cache,Ps1Delta16::ScratchWords(words)));
#endif
        }else
#endif
        {
            check(a->frames==samples && a->size==offset+samples*a->joints*sizeof(Pose));
        }
        pool.take(a->size);
        actors[count++]=a;
        if(a->image && a->kind!=2){
#ifdef ENG_COMPACT_INTRO
            uploadTiles(*a,top,pool.used);
#else
            upload(*a);
#endif
        }
        end=a->end;
    }
    check(pool.used==top);
#ifdef ENG_COMPACT_INTRO
    ramsyscall_printf("ENG_ARENA uploads=%u body=%u cache=%u scratch=%u\n",
        header->size-top,top,unsigned(block.Length-offset-pool.capacity),unsigned(sizeof(Scratch)));
#endif
    pool.beginWork();
    ramsyscall_printf("ENG_INTRO ready=1 bytes=%u available=%u\n",header->size,metrics::reusableBytes);
}

void closeTrack(unsigned index,const Actor& actor){
#ifdef ENG_COMPACT_INTRO
    if(actor.step){
        tracks[index].Close();
#ifdef ENG_STREAM_MOTION
        trackRows[index]=nullptr;
#endif
        pool.capacity+=2*actor.joints*sizeof(Pose);
    }
#else
    (void)index;
    (void)actor;
#endif
}
void retire(){
    while(count && cursor>=actors[count-1]->end){
        const Actor* a=actors[--count];
        const auto size=a->size;
        const unsigned kind=a->kind;
        const unsigned vram=a->image*textureBytes;
        metrics::sceneVram-=vram;
        actors[count]=nullptr;
        pool.pop(scratch,sizeof(Scratch));
        closeTrack(count,*a);
        pool.pop(a,size);
        pool.beginWork();
        ramsyscall_printf("ENG_RELEASE model=%s tick=%d freed=%u vram=%u scratch=%u available=%u\n",
            kind==4?"Marcus_NoArmor":kind==5?"Jack":"Wretch",cursor,size,vram,sizeof(Scratch),metrics::reusableBytes);
    }
}
int playbackTicks(){
#if defined(ENG_STEPS)
    return handoffTick;
#else
    return header->ticks;
#endif
}
void tick(int buttons,const Sample&){
    int edge=buttons&~previous;
    previous=buttons;
    if(edge&Siege::Square)info=!info;
    if(cursor==-9 && !(edge&Siege::Triangle))return;
    if(cursor>=playbackTicks()+8)return;
    ++cursor;
    pulse=cursor<0 || cursor>=playbackTicks();
    if(cursor>=0 && cursor<playbackTicks()){
        retire();
        // The two actors never share a frame. Their VRAM lifetimes have
        // an 82-tick gap, much longer than the in-flight display parity.
        for(unsigned i=0;i<count;++i){
            const auto& a=*actors[i];
            if(a.kind==2 && cursor==a.first){
                device->waitChainIdle();
                upload(a);
                ramsyscall_printf("ENG_REUSE page=1 model=Marcus tick=%d vram=%u\n",cursor,textureBytes);
            }
        }
    }
    if(cursor==playbackTicks()){
        // The next level can reuse the entire slot, including the cameras.
        // Wait for the last table to finish before returning the VRAM pages.
        device->waitChainIdle();
        pool.pop(scratch,sizeof(Scratch));
        scratch=nullptr;
        while(count){
            auto* a=actors[--count];
            closeTrack(count,*a);
            pool.pop(a,a->size);
            actors[count]=nullptr;
        }
        cameras=nullptr;
        pool.pop(captions,captionCount*sizeof(Caption));
        captions=nullptr;
        pool.pop(pool.base,sizeof(Header)+header->ticks*sizeof(Pose));
        metrics::reusableBytes=pool.capacity;
        metrics::sceneVram=0;
        ramsyscall_printf("ENG_INTRO closed available=%u captions=%u\n",metrics::reusableBytes,seenCaptions);
    }
    if(cursor==playbackTicks()+8){
        pulse=false;
        ramsyscall_printf("ENG_INTRO end hud=%d ticks=%d peak=%u dropped=%u\n",int(info),header->ticks,maximum,dropped);
    }
}

namespace yard::room {
struct Frame {
    static constexpr unsigned capacity=2250;
    Ps1FrameContext::ClearFragment clear;
    psyqo::OrderingTable<1024> table;
    using Fragment=psyqo::Fragments::SimpleFragment<psyqo::Prim::GouraudTexturedTriangle>;
#ifdef ENG_STREAM_MOTION
    Ps1InlineFramePages<Fragment,ENG_STEPS_FACE_BASE,128,capacity> faces;
#else
    Fragment faces[capacity];
#endif
};
#ifdef ENG_RECYCLE_PACKETS
struct FramePair { Frame slots[2]; };
FramePair* packets;
#else
Frame frames[2];
#endif
Frame* frame;
void begin(psyqo::GPU& gpu){
#ifdef ENG_RECYCLE_PACKETS
    auto& frames=packets->slots;
#endif
    frame=&frames[gpu.getParity()&1];
#ifdef ENG_STREAM_MOTION
    check(frame->faces.Begin(gpu));
#endif
    frame->table.clear();
    gpu.getNextClear(frame->clear.primitive,psyqo::Color{{.r=12,.g=16,.b=19}});
    check(ctx->BeginCamera(false,{}));
}
void submit(psyqo::GPU& gpu){
    gpu.chain(frame->clear);
    gpu.chain(frame->table);
}
}

#include "intro_motion.inc"
struct Corner {Point p; int u,v;};
Corner intersect(const Corner& a,const Corner& b){
    int t=((nearZ-a.p.z)*4096)/(b.p.z-a.p.z);
    auto mix=[t](int x,int y){return x+(((y-x)*t)>>12);};
    return {{mix(a.p.x,b.p.x),mix(a.p.y,b.p.y),nearZ,mix(a.p.light,b.p.light)},
            mix(a.u,b.u),mix(a.v,b.v)};
}
void project(Point& p){
    p.x=160+p.x*lens/p.z;
    p.y=120+p.y*lens/p.z;
}
psyqo::Color shade(int light){
#ifdef ENG_STREAM_MOTION
    const unsigned value=unsigned(light);
    return psyqo::Color{.packed=(value<<16)|(value<<8)|(value*15>>4)};
#else
    return psyqo::Color{{.r=uint8_t(light*15/16),.g=uint8_t(light),.b=uint8_t(light)}};
#endif
}
#ifdef ENG_STREAM_MOTION
psyqo::PrimPieces::ClutIndex actorPalette;
psyqo::PrimPieces::TPageAttr actorPage;
#endif
#ifdef ENG_COMPACT_INTRO
[[gnu::noinline]]
void emitProjected(const Actor& actor,const Point& a,const Point& b,const Point& c,const Face& uv){
    using namespace yard::room;
#else
void emit(const Actor& actor,Corner A,Corner B,Corner C){
    using namespace yard::room;
    auto& a=A.p;auto& b=B.p;auto& c=C.p;
    project(a);project(b);project(c);
#endif
    if(!CampaignOpening::Visible(actor.kind,a.x,a.y,b.x,b.y,c.x,c.y))return;
#ifdef ENG_STREAM_MOTION
    auto* packet=frame->faces.Reserve(drawn);
    if(!packet){++dropped;return;}
    ++drawn;
    auto& frag=*packet;
#else
    if(drawn>=Frame::capacity){++dropped;return;}
    auto& frag=frame->faces[drawn++];
#endif
    auto& p=frag.primitive;
#ifdef ENG_STREAM_MOTION
    p.setColorA(shade(a.light));
#else
    p=psyqo::Prim::GouraudTexturedTriangle(shade(a.light));
#endif
    p.setColorB(shade(b.light)).setColorC(shade(c.light)).setOpaque();
    p.pointA=vertex({clamp(a.x,-320,640),clamp(a.y,-120,360)});
    p.pointB=vertex({clamp(b.x,-320,640),clamp(b.y,-120,360)});
    p.pointC=vertex({clamp(c.x,-320,640),clamp(c.y,-120,360)});
    int dv=actor.page<4?16:0;
#ifdef ENG_COMPACT_INTRO
    p.uvA={uv.u,uint8_t(uv.v+dv)};
    p.uvB={uv.s,uint8_t(uv.t+dv)};
    p.uvC={uv.h,uint8_t(uv.k+dv),0};
#else
    p.uvA={uint8_t(A.u),uint8_t(A.v+dv)};
    p.uvB={uint8_t(B.u),uint8_t(B.v+dv)};
    p.uvC={uint8_t(C.u),uint8_t(C.v+dv),0};
#endif
#ifdef ENG_STREAM_MOTION
    p.clutIndex=actorPalette;
    p.tpage=actorPage;
#else
    p.clutIndex=psyqo::PrimPieces::ClutIndex(20,actor.page);
    p.tpage.setPageX(pageX[actor.page]>>6);p.tpage.setPageY(actor.page<4?0:1);
    p.tpage.set(psyqo::Prim::TPageAttr::Tex8Bits);
#endif
    int z=(a.z+b.z+c.z)/24;
    if(!actor.kind)z+=12;
    frame->table.insert(frag,z);
}
#ifdef ENG_COMPACT_INTRO
void emit(const Actor& actor,const Corner& a,const Corner& b,const Corner& c){
    const Face uv{0,0,0,uint8_t(a.u),uint8_t(a.v),uint8_t(b.u),uint8_t(b.v),uint8_t(c.u),uint8_t(c.v)};
    emitProjected(actor,a.p,b.p,c.p,uv);
}
#endif
void drawActor(unsigned actorIndex){
    const Actor& a=*actors[actorIndex];
#ifdef ENG_STREAM_MOTION
    // Every face in an opening actor uses the same page and palette.
    actorPalette=psyqo::PrimPieces::ClutIndex(20,a.page);
    actorPage.setPageX(pageX[a.page]>>6);
    actorPage.setPageY(a.page<4?0:1);
    actorPage.set(psyqo::Prim::TPageAttr::Tex8Bits);
#endif
    auto* base=reinterpret_cast<const uint8_t*>(&a+1);
    auto* v=reinterpret_cast<const Skin*>(base+inlineImage(a));
    auto* f=reinterpret_cast<const Face*>(v+a.vertices);
    transform(actorIndex,a,v,reinterpret_cast<const Pose*>(f+a.faces));
    auto* points=scratch->view;
#ifdef ENG_COMPACT_INTRO
    auto* screen=scratch->projected;
    for(unsigned j=0;j<a.vertices;++j){
        if(points[j].z<nearZ)continue;
        screen[j]=points[j];
        project(screen[j]);
    }
#endif
    for(int j=0;j<a.faces;++j,++f){
        // The Kismet event starts a one-second phase-out. Stable thresholds
        // keep the missing facets from flickering back as Jack disappears.
        if(!CampaignOpening::DrawFacet(cursor,a.kind,a.end,j))continue;
        const Point& x=points[f->a];const Point& y=points[f->b];const Point& z=points[f->c];
        if(x.z<nearZ && y.z<nearZ && z.z<nearZ)continue;
#ifdef ENG_COMPACT_INTRO
        if(x.z>=nearZ && y.z>=nearZ && z.z>=nearZ){
            emitProjected(a,screen[f->a],screen[f->b],screen[f->c],*f);
            continue;
        }
#endif
        Corner src[]={{x,f->u,f->v},{y,f->s,f->t},{z,f->h,f->k}};
#ifndef ENG_COMPACT_INTRO
        if(x.z>=nearZ && y.z>=nearZ && z.z>=nearZ){emit(a,src[0],src[1],src[2]);continue;}
#endif
        Corner dst[4];
        int n=0;
        for(int i=0,k=2;i<3;k=i++){
            if((src[i].p.z<nearZ)!=(src[k].p.z<nearZ))dst[n++]=intersect(src[k],src[i]);
            if(src[i].p.z>=nearZ)dst[n++]=src[i];
        }
#ifdef ENG_COMPACT_INTRO
        for(int k=0;k<n;++k)project(dst[k].p);
#endif
        emit(a,dst[0],dst[1],dst[2]);
        if(n==4)emit(a,dst[0],dst[2],dst[3]);
    }
}
void chapter(){
    // Match the envelope of the two lines in the PC opening. An additive
    // glyph returns to the background at zero intensity, even over a grate.
    const int light=CampaignOpening::Chapter(cursor);
    if(light<4)return;
    auto line=[&](const char* text,int y,int spacing,int brightness){
        int count=0;
        while(text[count])++count;
        int x=(320-count*spacing)/2;
        for(int i=0;i<count;++i,x+=spacing){
            int c=text[i]-32;
            if(!c)continue;
            int u=(c%16)*8,v=64+(c/16)*8;
            auto glyph=[&](int a,int b,int w,int h,int tx,int ty){
                quad({a,b,0,tx,ty},{a+w,b,0,tx+w,ty},{a,b+h,0,tx,ty+h},
                     {a+w,b+h,0,tx+w,ty+h},brightness*0x010101,1,10,0,Mix::Add);
            };
            glyph(x,y,5,7,u,v);
            if(text[i]=='O' && i && text[i-1]=='P'){
                // Acute accent in APÓS.
                glyph(x+2,y-2,2,2,(('/'-32)%16)*8+2,64+3);
            }
        }
    };
    line("CINZAS",163,9,light);
    line("14 ANOS APOS O DIA E",175,6,light*7/8);
    // One opaque texel from the I glyph also fades the rules additively.
    auto rule=[](int x,int y,int width,int value){
        constexpr int u=(('I'-32)%16)*8,v=64+(('I'-32)/16)*8;
        quad({x,y,0,u,v},{x+width,y,0,u,v},{x,y+1,0,u,v},{x+width,y+1,0,u,v},
             value*0x010101,2,10,0,Mix::Add);
    };
    rule(53,166,72,light/4);
    rule(195,166,72,light/4);
    rule(63,185,194,light/6);
}
#include "intro_overlay.inc"
void render(int captionTick=-1){
    drawn=0;
    if(cursor>=0 && cursor<playbackTicks()){
        frameCamera();
        for(unsigned i=0;i<count;++i){
            const auto& a=*actors[i];
            if(cursor>=a.first)drawActor(i);
        }
        if(drawn>maximum)maximum=drawn;
        letterbox();
        subtitles(captionTick<0?cursor:captionTick);
        chapter();
    }
    if(pulse)rect(16,24,24,24,0x00ffff,1);
}
} // namespace marcus
