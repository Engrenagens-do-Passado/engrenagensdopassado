// CIN2 lives directly in the launch slot in PS1 RAM. The GPU receives copies
// of transformed vertices, never pointers into an actor or its animation.
namespace marcus {
struct Vec {int16_t x,y,z;};
struct Pose {int16_t r[9]; Vec t;};
struct Skin {Vec a,b; uint8_t first,second,mix; int8_t nx,ny,nz; uint8_t pad[2];};
struct Face {uint16_t a,b,c; uint8_t u,v,s,t,h,k;};
struct Actor {
    uint32_t size;
    uint16_t first,end,vertices,faces,joints,frames;
    uint8_t page,kind,image,step;
};
struct Header {uint32_t magic,size; uint16_t ticks,count;};
struct Glyph {uint16_t x; uint8_t y,cell;};
struct Caption {uint16_t first,end; Glyph text[64];};
static_assert(sizeof(Caption)==260);
constexpr unsigned captionCount=11,fontBytes=128*128*2;
const Caption* captions;
unsigned seenCaptions=0;
static_assert(sizeof(Actor)==20 && sizeof(Skin)==20 && sizeof(Face)==12 && sizeof(Pose)==24);
constexpr unsigned textureBytes=512+256*240;
constexpr int16_t pageX[]={320,448,768,896,320,448,576,704,832};
Header metadata;
const Header* header=&metadata;
const Pose* cameras;
const Actor* actors[16];
unsigned count=0,maximum=0,dropped=0,drawn=0;
int cursor=-9,previous=0;
bool info=true,pulse=false;
psyqo::GPU* device;

struct Point {int x,y,z,light;};
struct Scratch {Point view[768]; Pose interpolated[128];};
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

void upload(const Actor& a){
    metrics::sceneVram+=textureBytes;
    const auto* source=reinterpret_cast<const uint16_t*>(&a+1);
    device->uploadToVRAM(source,psyqo::Rect{320,a.page,256,1});
    device->uploadToVRAM(source+256,psyqo::Rect{pageX[a.page],int16_t(a.page<4?16:256),128,240});
}

void load(psyqo::GPU& gpu,const Ps1EmbeddedAsset& block,unsigned offset){
    device=&gpu;
    metrics::sceneVram=fontBytes;
    metadata=*reinterpret_cast<const Header*>(block.Data+offset);
    check(header->magic==0x324e4943 && header->count==11 && header->ticks==1724);
    cameras=reinterpret_cast<const Pose*>(block.Data+offset+sizeof(Header));
    pool={const_cast<uint8_t*>(block.Data+offset),unsigned(sizeof(Header)+header->ticks*sizeof(Pose)),block.Length-offset};
    check(pool.used+captionCount*sizeof(Caption)<header->size && header->size+fontBytes<=pool.capacity);
    captions=static_cast<const Caption*>(pool.take(captionCount*sizeof(Caption)));
    for(unsigned i=0;i<captionCount;++i){
        const auto& c=captions[i];
        check(c.first<c.end && c.end<=header->ticks && (!i || c.first>=captions[i-1].end));
    }
    // This region sits immediately below the title atlas in the same page.
    gpu.uploadToVRAM(reinterpret_cast<const uint16_t*>(pool.base+pool.capacity-fontBytes),
                     psyqo::Rect{640,128,128,128});
    unsigned end=header->ticks;
    for(unsigned i=0;i<header->count;++i){
        check(sizeof(Actor)<=header->size-pool.used);
        const auto* a=reinterpret_cast<const Actor*>(pool.base+pool.used);
        check(a->size==sizeof(Actor)+a->vertices*sizeof(Skin)+a->faces*sizeof(Face)
              +a->frames*a->joints*sizeof(Pose)+a->image*textureBytes && a->size<=header->size-pool.used);
        check(a->first<a->end && a->end<=end && a->page<9 && a->vertices<=768 &&
              a->joints && a->joints<=128 && a->image<=1 && (a->step==0 || a->step==2) &&
              a->frames==(a->step?(a->end-a->first+1)/2:1));
        pool.take(a->size);
        actors[count++]=a;
        if(a->image && a->kind!=2)upload(*a);
        end=a->end;
    }
    check(pool.used==header->size);
    pool.beginWork();
    ramsyscall_printf("ENG_INTRO ready=1 bytes=%u available=%u\n",header->size,metrics::reusableBytes);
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
    psyqo::Fragments::SimpleFragment<psyqo::Prim::GouraudTexturedTriangle> faces[capacity];
};
Frame frames[2];
Frame* frame;
void begin(psyqo::GPU& gpu){
    frame=&frames[gpu.getParity()&1];
    frame->table.clear();
    gpu.getNextClear(frame->clear.primitive,psyqo::Color{{.r=12,.g=16,.b=19}});
    check(ctx->BeginCamera(false,{}));
}
void submit(psyqo::GPU& gpu){
    gpu.chain(frame->clear);
    gpu.chain(frame->table);
}
}

const Pose* camera;
int fade;
int dot(const int16_t* m,int x,int y,int z){return m[0]*x+m[1]*y+m[2]*z;}
Vec apply(const Pose& p,Vec v,int shift){
    return {int16_t(p.t.x+(dot(p.r,v.x,v.y,v.z)>>shift)),
            int16_t(p.t.y+(dot(p.r+3,v.x,v.y,v.z)>>shift)),
            int16_t(p.t.z+(dot(p.r+6,v.x,v.y,v.z)>>shift))};
}
Point view(Vec p,int light){
    const auto* r=camera->r;
    int x=p.x-camera->t.x,y=p.y-camera->t.y,z=p.z-camera->t.z;
    return {dot(r+3,x,y,z)>>12,-(dot(r+6,x,y,z)>>12),dot(r,x,y,z)>>12,light*fade>>8};
}
void transform(const Actor& a,const Skin* vertices,const Pose* frames){
    int at=cursor-a.first;
    int index=a.step?at/2:0;
    const Pose* joints=frames+index*a.joints;
    if(a.step && (at&1) && index+1<a.frames){
        for(int j=0;j<a.joints;++j){
            const Pose& l=joints[j];
            const Pose& r=joints[j+a.joints];
            Pose& d=scratch->interpolated[j];
            for(int i=0;i<9;++i)d.r[i]=(l.r[i]+r.r[i])>>1;
            d.t={int16_t((l.t.x+r.t.x)>>1),int16_t((l.t.y+r.t.y)>>1),int16_t((l.t.z+r.t.z)>>1)};
        }
        joints=scratch->interpolated;
    }
    for(int i=0;i<a.vertices;++i){
        const auto& v=vertices[i];
        if(!a.kind || a.kind==8){
            Vec p=a.kind?apply(joints[v.first],v.a,12):v.a;
            int light=v.second;
            if(a.kind==8)light=light*(72+clamp(cursor-726,0,34)*4)>>8;
            else if(a.page==5)light=light*(139+clamp(cursor-726,0,44)-clamp(cursor-1040,0,46))>>8;
            else if(a.page==6)light=light*3/4;
            scratch->view[i]=view(p,light);
            continue;
        }
        const Pose& bone=joints[v.first];
        Vec p=apply(bone,v.a,14);
        if(v.mix){
            Vec b=apply(joints[v.second],v.b,14);
            p.x+=((b.x-p.x)*v.mix)>>8;
            p.y+=((b.y-p.y)*v.mix)>>8;
            p.z+=((b.z-p.z)*v.mix)>>8;
        }
        int nz=dot(bone.r+6,v.nx,v.ny,v.nz)>>12;
        int ny=dot(bone.r+3,v.nx,v.ny,v.nz)>>12;
        int nx=dot(bone.r,v.nx,v.ny,v.nz)>>12;
        int light=clamp(139+((nz*3-ny*2-nx)>>2),78,244);
        if(a.kind==2)light=light*(65+clamp(cursor-1505,0,97)*2)>>8;
        if(a.kind==4)light=clamp(21+((nz+ny)>>2),12,61);
        if(a.kind==5){
            if(v.pad[0])light=228;
            else if(a.end-cursor<30)light=clamp(light+60,0,255);
        }
        scratch->view[i]=view(p,light);
    }
}

struct Corner {Point p; int u,v;};
constexpr int nearZ=160;
int lens;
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
    return psyqo::Color{{.r=uint8_t(light*15/16),.g=uint8_t(light),.b=uint8_t(light)}};
}
void emit(const Actor& actor,Corner A,Corner B,Corner C){
    using namespace yard::room;
    auto& a=A.p;auto& b=B.p;auto& c=C.p;
    project(a);project(b);project(c);
    if((a.x<0&&b.x<0&&c.x<0)||(a.x>320&&b.x>320&&c.x>320)||
       (a.y<30&&b.y<30&&c.y<30)||(a.y>210&&b.y>210&&c.y>210))return;
    int area=(b.x-a.x)*(c.y-a.y)-(b.y-a.y)*(c.x-a.x);
    if(!area || (actor.kind && actor.kind!=8 && area<0))return;
    if(drawn>=Frame::capacity){++dropped;return;}
    auto& frag=frame->faces[drawn++];
    auto& p=frag.primitive;
    p=psyqo::Prim::GouraudTexturedTriangle(shade(a.light));
    p.setColorB(shade(b.light)).setColorC(shade(c.light)).setOpaque();
    p.pointA=vertex({clamp(a.x,-320,640),clamp(a.y,-120,360)});
    p.pointB=vertex({clamp(b.x,-320,640),clamp(b.y,-120,360)});
    p.pointC=vertex({clamp(c.x,-320,640),clamp(c.y,-120,360)});
    int dv=actor.page<4?16:0;
    p.uvA={uint8_t(A.u),uint8_t(A.v+dv)};
    p.uvB={uint8_t(B.u),uint8_t(B.v+dv)};
    p.uvC={uint8_t(C.u),uint8_t(C.v+dv),0};
    p.clutIndex=psyqo::PrimPieces::ClutIndex(20,actor.page);
    p.tpage.setPageX(pageX[actor.page]>>6);p.tpage.setPageY(actor.page<4?0:1);
    p.tpage.set(psyqo::Prim::TPageAttr::Tex8Bits);
    int z=(a.z+b.z+c.z)/24;
    if(!actor.kind)z+=12;
    frame->table.insert(frag,z);
}
void drawActor(const Actor& a){
    auto* base=reinterpret_cast<const uint8_t*>(&a+1);
    auto* v=reinterpret_cast<const Skin*>(base+a.image*textureBytes);
    auto* f=reinterpret_cast<const Face*>(v+a.vertices);
    transform(a,v,reinterpret_cast<const Pose*>(f+a.faces));
    auto* points=scratch->view;
    for(int j=0;j<a.faces;++j,++f){
        // The Kismet event starts a one-second phase-out. Stable thresholds
        // keep the missing facets from flickering back as Jack disappears.
        if(a.kind==5 && (j*17)%30>=a.end-cursor)continue;
        const Point& x=points[f->a];const Point& y=points[f->b];const Point& z=points[f->c];
        if(x.z<nearZ && y.z<nearZ && z.z<nearZ)continue;
        Corner src[]={{x,f->u,f->v},{y,f->s,f->t},{z,f->h,f->k}};
        if(x.z>=nearZ && y.z>=nearZ && z.z>=nearZ){emit(a,src[0],src[1],src[2]);continue;}
        Corner dst[4];
        int n=0;
        for(int i=0,k=2;i<3;k=i++){
            if((src[i].p.z<nearZ)!=(src[k].p.z<nearZ))dst[n++]=intersect(src[k],src[i]);
            if(src[i].p.z>=nearZ)dst[n++]=src[i];
        }
        emit(a,dst[0],dst[1],dst[2]);
        if(n==4)emit(a,dst[0],dst[2],dst[3]);
    }
}
void chapter(){
    // Match the envelope of the two lines in the PC opening. An additive
    // glyph returns to the background at zero intensity, even over a grate.
    const int light=clamp((cursor-48)*3,0,208)*clamp(236-cursor,0,60)/60;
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
void subtitles(int tick){
    for(unsigned i=0;i<captionCount;++i){
        const Caption& c=captions[i];
        if(tick<c.first)return;
        if(tick>=c.end)continue;
        if(c.text[0].y<210)rect(0,200,320,10,0,2);
        for(const Glyph& g:c.text){
            if(!g.x)break;
            rect(g.x,g.y,12,14,0x808080,1,(g.cell%10)*12,128+(g.cell/10)*14,12,14);
        }
        seenCaptions|=1u<<i;
        return;
    }
}
void render(int captionTick=-1){
    drawn=0;
    if(cursor>=0 && cursor<playbackTicks()){
        camera=cameras+cursor;
        lens=190-clamp(cursor-1020,0,90)/3+clamp(cursor-1320,0,180)/4;
        const int fadeEnd=playbackTicks()<1656?playbackTicks():1656;
        fade=clamp(cursor*6,0,256)*clamp(fadeEnd-cursor,0,12)/12;
        for(unsigned i=0;i<count;++i){
            const auto& a=*actors[i];
            if(cursor>=a.first)drawActor(a);
        }
        if(drawn>maximum)maximum=drawn;
        if(cursor>=646 && cursor<703){
            Point p=view({206*16,745*16,223*16},128);
            if(p.z>=nearZ){
                project(p);
                for(int i=0;i<22;++i){
                    int age=(cursor+i*73)%11;
                    int x=p.x+age*((i*43)%13-6),y=p.y+age*age/2-age*(i%6);
                    rect(x,y,2,2,age<3?0xffedca:0xfa9925,3);
                }
                rect(p.x-2,p.y-3,5,7,0xd9fcff,3);
            }
        }
        rect(0,0,320,30,0,2);rect(0,210,320,30,0,2);
        subtitles(captionTick<0?cursor:captionTick);
        chapter();
    }
    if(pulse)rect(16,24,24,24,0x00ffff,1);
}
} // namespace marcus
