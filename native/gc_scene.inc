// Composition only. GX state, cache layout, VI presentation and counters live in Helengine.
using P=r::Point;
using namespace stepsProbe;
namespace op=r::opening;
constexpr uint32_t paper=0xf4efe7ff, warm=0xffbd87ff;
uint32_t gray(int value){return uint32_t(clamp(value,0,255))*0x01010100u+255;}
uint8_t font[896];
char profile[80];
int phase=0;
bool live=false;
gc::GameCubeDiscBank walk;
unsigned peak=0;
unsigned missed=0;
unsigned marker=0;

void text(const char* str,float x,float y,uint32_t tint=paper,float scale=1.f){
    for(;*str;++str,x+=6*scale){
        auto* glyph=font+7*(*str&127);
        for(int row=0;row<7;row++)for(int i=0;i<5;i++){
            if(!(glyph[row]&(16>>i)))continue;
            int first=i;
            while(i<4 && (glyph[row]&(8>>i)))++i;
            screen.Rect(x+first*scale,y+row*scale,(i-first+1)*scale,scale,tint);
        }
    }
}
void middle(const char* label,int y,uint32_t tint=paper){
    text(label,160-int(strlen(label))*3,y,tint);
}
void overlay(){screen.BeginUi(320,240);}
bool ui(){
    if(!screen.Begin(1.f,4.f/3,1.f,4096.f))return false;
    overlay();
    return true;
}

void present(){
    overlay();
    unsigned bytes=screen.UsedBytes();
    if(bytes>peak)peak=bytes;
    char line[56];
    const int fps=screen.Fps10;
    if(fps<0)snprintf(line,sizeof(line),"FPS --.-  %u KIB",bytes/1024);
    else snprintf(line,sizeof(line),"FPS %d.%d  %u KIB",fps/10,fps%10,bytes/1024);
    screen.Rect(1,1,81,15,0x050608ed);
    // The panel stripe toggles on each clock anchor. Its first visible field
    // identifies scanout independently of SSH, FFmpeg startup and log buffering.
    screen.Rect(1,1,2,15,marker&1?0x64cfdeff:0xff7850ff);
    text(line,4,3,paper,.65f);
    snprintf(line,sizeof(line),"TRIS %d  DROP %u",screen.AverageTriangles,missed);
    text(line,4,10,0x9bdee4ff,.65f);
    float width=strlen(profile)*3.9f+5;
    screen.Rect(319-width,1,width,8,0x050608ed);
    text(profile,322-width,3,0xffffffff,.65f);
    if(screen.Present()){
        SYS_Report("ENG_STATS phase=%d fps10=%d ram=%u tris=%d drop=%u draw_us=%d\n",
                   phase,screen.Fps10,bytes,screen.AverageTriangles,missed,screen.DrawUs);
    }
}

namespace cinema {
using namespace r::opening;
using Point=op::Point;
void project(op::Point& p){
    p.x=160+p.x*op::lens/p.z;
    p.y=120+p.y*op::lens/p.z;
}
void rect(int x,int y,int w,int h,unsigned rgb,int layer,int u=0,int v=0,int sw=0,int sh=0){
    if(layer==1){
        if(screen.Bind(media.Get(3),media.Size(3),128,128))
            screen.Sprite(x,y,w,h,0xffffffff,u/128.f,(v-128)/128.f,(u+sw)/128.f,(v+sh-128)/128.f);
    }else screen.Rect(x,y,w,h,((rgb&255)<<24)|((rgb&65280)<<8)|((rgb>>16&255)<<8)|255);
}
#include "intro_overlay.inc"
struct Poses {
    bool read(unsigned offset,void* out,unsigned size){
        if(offset>media.Size(1) || size>media.Size(1)-offset)return false;
        memcpy(out,media.Get(1)+offset,size);
        return true;
    }
};
}

struct Scene {
    unsigned patches[3]={};
    unsigned vista=0;
    bool active(int sector,unsigned i)const{
        // Walk owns this transition. The return view would occlude the dialogue from S01.
        if(sector<2)return !motion.HallTicks;
        return motion.HallTicks?i>=vista:i<vista;
    }
    float offset=0;
    bool index(){
        unsigned base=16;
        for(int i=0;i<3;i++){
            const auto* n=walk.Get(base,8);
            if(!n || *reinterpret_cast<const uint32_t*>(n)!=*reinterpret_cast<const uint16_t*>(r::rooms[i]))return false;
            if(i==2)vista=reinterpret_cast<const uint32_t*>(n)[1];
            patches[i]=++base;
            base+=*reinterpret_cast<const uint32_t*>(n);
        }
        return vista && vista<base-patches[2] && walk.Get(base-1)!=nullptr;
    }
    bool start(){
        offset=float(yard::centre-120)/yard::lens;
        return screen.Begin(2.f*std::atan(120.f/yard::lens),4.f/3,phase==3?op::nearZ/16.f:24.f,4096);
    }
    bool triangle(P a,P b,P c,float u,float v,float s,float t,float h,float k,uint32_t tint){
        constexpr float unit=1.f/64;
        float vertices[]={
            a.x*unit,-(a.y+offset*a.z)*unit,-a.z*unit,u,v,
            b.x*unit,-(b.y+offset*b.z)*unit,-b.z*unit,s,t,
            c.x*unit,-(c.y+offset*c.z)*unit,-c.z*unit,h,k};
        return screen.Triangle(vertices,tint);
    }
    bool mapped(P a,P b,P c,const uint8_t* uv,int height,uint32_t tint){
        return triangle(a,b,c,(uv[0]+.5f)/256,(uv[1]+.5f)/height,(uv[2]+.5f)/256,(uv[3]+.5f)/height,
                        (uv[4]+.5f)/256,(uv[5]+.5f)/height,tint);
    }
    bool facet(int i,int j,P a,P b,P c,int light){
        unsigned id=4+2*i;
        auto* uv=media.Get(id+1,6*(j+1));
        return uv && screen.Bind(media.Get(id),media.Size(id),256,240) &&
               mapped(a,b,c,uv+6*j,240,gray(light*2));
    }
    bool skin(bool other,int i,P a,P b,P c){
        int id=other?14:12,height=other?120:256;
        const auto* uv=walk.Get(id,7*(i+1));
        if(!uv)return false;
        uv+=7*i;
        unsigned bytes=height*256*2;
        auto* page=walk.Get(id+1,bytes*(uv[6]+1));
        return page && screen.Bind(page+bytes*uv[6],bytes,256,height) && mapped(a,b,c,uv,height,0xffffffff);
    }
    bool patch(int sector,int i,P a,P b,P c,P d){
        const unsigned id=patches[sector]+i;
        const auto* p=walk.Get(id,32);
        if(!p)return false;
        const auto* head=reinterpret_cast<const uint32_t*>(p);
        auto tint=gray(head[2]*2);
        return screen.Bind(p+32,walk.Size(id)-32,head[0],head[1]) &&
               triangle(a,b,c,0,0,1,0,0,1,tint) && triangle(b,d,c,1,0,1,1,0,1,tint);
    }
    void overlay(){screen.BeginUi(320,240);}
    bool box(int x,int y,int w,int h,const uint8_t* tint){
        screen.Rect(x,y,w,h,(uint32_t(tint[0])<<24)|(tint[1]<<16)|(tint[2]<<8)|255);
        return true;
    }
    bool finish(){
        if(phase==3){
            overlay();
            cinema::letterbox();
            cinema::subtitles(op::cursor);
        }
        present();
        return true;
    }
} scene;
