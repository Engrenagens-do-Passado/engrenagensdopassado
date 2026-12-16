// Campaign opening. All scene, timing and pose inputs belong to the shared harness.
#include "platform/n64/Nintendo64Renderer.hpp"
#include "platform/n64/Nintendo64RomData.hpp"
#include "platform/n64/Nintendo64Video.hpp"
#include "platform/n64/Nintendo64Ui.hpp"
#include "platform/n64/Nintendo64SoundBank.hpp"
#include "platform/n64/Nintendo64FrameStats.hpp"
#include "platform/n64/Nintendo64Hvid.hpp"
#include <cmath>
#include <cstring>
#include "CampaignOpening.cpp"
#include "CampaignPanel.cpp"

using namespace helengine::n64;
namespace {
Nintendo64Video video;
Nintendo64Renderer renderer;
Nintendo64FrameStats stats;
Nintendo64Hvid hvid;
alignas(16) uint8_t numbers[48*48];
Nintendo64FrameLights lights{};
T3DMat4 identity;
alignas(16) uint8_t labels[6][320*16],slot[16+2048],stage[1280*1024];
alignas(16) T3DVertPacked vertices[8192];
uint16_t indices[3072];
int used,triangles,cursor;
int clamp(int x,int a,int b){return x<a?a:x>b?b:x;}
#include "intro_layout.inc"
const Pose* cameras;
struct Point { int x,y,z,light; };
struct Scratch { Point view[768],screen[768]; Pose interpolated[128]; } workspace;
Scratch* scratch=&workspace;
int playbackTicks(){return CampaignOpening::Ticks;}
#include "intro_motion.inc"
void project(Point& p){
    p.x=160+p.x*lens/p.z;
    p.y=120+p.y*lens/p.z;
}

struct Model {
    Actor actor;
    uint32_t track,tiles,reserved;
    uint16_t palette[256];
};
struct Tile { uint16_t width,height,count,reserved; };
struct Triangle { Face f; uint16_t source,pad; };
static_assert(sizeof(Model)==544 && sizeof(Triangle)==16);
const Model* scene[11];
uint8_t* font;
int poses;
alignas(16) Pose samples[256];

bool load(){
    const auto* h=reinterpret_cast<const uint32_t*>(stage);
    if(h[0]!=0x454e4731 || h[1]!=unsigned(playbackTicks()) || h[2]!=11 || h[3]!=captionCount)return false;
    cameras=reinterpret_cast<const Pose*>(stage+16);
    captions=reinterpret_cast<const Caption*>(cameras+playbackTicks());
    const unsigned afterCaptions=16+playbackTicks()*sizeof(Pose)+captionCount*sizeof(Caption);
    font=stage+((afterCaptions+7)&~7);
    auto* data=font+128*128;
    poses=dfs_open("poses.bin");
    if(poses<0)return false;
    for(auto& m:scene){
        if(data+sizeof(Model)>stage+sizeof(stage))return false;
        m=reinterpret_cast<const Model*>(data);
        const Actor& a=m->actor;
        if(!a.vertices || a.vertices>768 || a.joints>128 || !a.frames ||
           a.size<sizeof(Model) || a.size>unsigned(stage+sizeof(stage)-data))return false;
        data+=a.size;
    }
    return true;
}

void blit(uint8_t* pixels,int w,int h,int x,int y,uint8_t brightness=255){
    auto image=surface_make_linear(pixels,FMT_I8,w,h);
    auto quad=Nintendo64QuadBlitGeometry::Resolve(w,h,0,0,1,1,x,y,w,h);
    Nintendo64Ui::Blit(&image,quad,RGBA32(brightness,brightness,brightness,255));
}

// Update the texture only between frames, after Nintendo64Video has released it.
void panelValues(int skipped,bool movie=false){
    const bool ready=stats.FpsTenths!=0;
    const int values[]={ready?int(stats.FpsTenths):-1,int(stats.UsedKiB),
                        ready?int(stats.AverageTriangles):-1,skipped,
                        ready&&!movie?int((stats.AverageDrawUs+50)/100):-1};
    for(int row=0;row<CampaignPanel::Rows;row++){
        for(int col=0;col<CampaignPanel::Columns;col++){
            const int glyph=CampaignPanel::Glyph(row,col,values[row])-32;
            for(int y=0;y<7;y++)
                memcpy(numbers+48*(row*10+y)+col*6,labels[5]+64*glyph+y*8,6);
        }
    }
    data_cache_hit_writeback(numbers,sizeof(numbers));
}
void panel(){
    constexpr int x=CampaignPanel::Left,y=CampaignPanel::Top,h=CampaignPanel::Height;
    Nintendo64Ui::Fill(x,y,CampaignPanel::Width,h,RGBA32(16,23,30,255));
    Nintendo64Ui::Fill(x,y,2,h,RGBA32(136,198,206,255));
    auto image=surface_make_linear(labels[1],FMT_I8,32,48);
    auto quad=Nintendo64QuadBlitGeometry::Resolve(32,48,0,0,1,1,x+8,y+5,32,48);
    Nintendo64Ui::Blit(&image,quad,RGBA32(159,195,209,255));
    blit(numbers,48,48,x+40,y+5);
}
void movieOverlay(int frame,int missed){
    if(stats.Presented(get_ticks_us(),0)){
        rspq_wait();
        panelValues(missed,true);
        debugf("ENG_FMV frame=%d fps10=%u ram_kib=%u dropped=%d\n",frame,
            unsigned(stats.FpsTenths),unsigned(stats.UsedKiB),missed);
    }
    Nintendo64Ui::Begin();
    blit(labels[0],320,16,0,0);
    panel();
}

bool playStudios(){
    constexpr const char* films[]={"EPIC.HVD","MGS.HVD"};
    static_assert(sizeof(films)/sizeof(films[0])==CampaignOpening::StudioCount);
    debugf("ENG_STUDIOS start ram=%u hz=%d\n",get_memory_size(),Nintendo64Hvid::FrameRate);
    Nintendo64Movie movie;
    for(int i=0;i<CampaignOpening::StudioCount;i++){
        if(!hvid.Open(films[i])){
            debugf("ENG_FAIL HVID open=%s\n",films[i]);
            return false;
        }
        stats.Begin();
        panelValues(0,true);
        const int frames=hvid.FrameCount();
        debugf("ENG_HVID file=%s frames=%d\n",films[i],frames);
        debugf("ENG_MOVIE start=%d frames=%d\n",i,frames);
        const auto start=get_ticks_us();
        const bool played=hvid.Play(movie,movieOverlay);
        hvid.Close();
        if(!played){
            debugf("ENG_FAIL movie=%d last=%d\n",i,movie.LastFrame);
            return false;
        }
        debugf("ENG_MOVIE end=%d presented=%d dropped=%d us=%u\n",i,movie.Presented,
               movie.Missed(),unsigned(get_ticks_us()-start));
    }
    debugf("ENG_STUDIOS end\n");
    return true;
}
void rect(int x,int y,int w,int h,int rgb,int,int u=0,int v=0,int=0,int=0){
    if(v>=128){
        auto image=surface_make_linear(font,FMT_I8,128,128);
        auto quad=Nintendo64QuadBlitGeometry::Resolve(128,128,u/128.f,(v-128)/128.f,w/128.f,h/128.f,x,y,w,h);
        Nintendo64Ui::Blit(&image,quad,RGBA32(255,255,255,255));
    }else Nintendo64Ui::Fill(x,y,w,h,RGBA32(uint8_t(rgb>>16),uint8_t(rgb>>8),uint8_t(rgb),255));
}
#include "intro_overlay.inc"

void vertex(int index,const Point& p,int u,int v){
    // Camera-space positions change from Q4, down +Z to Q2, up -Z.
    auto* xyz=t3d_vertbuffer_get_pos(vertices,index);
    xyz[0]=p.x>>2; xyz[1]=-p.y>>2; xyz[2]=-p.z>>2;
    auto* uv=t3d_vertbuffer_get_uv(vertices,index);
    uv[0]=u*32+16; uv[1]=v*32+16;
    unsigned light=clamp(p.light*4/3,0,255);
    *t3d_vertbuffer_get_color(vertices,index)=(light*15/16<<24)|(light<<16)|(light<<8)|255;
}

bool drawActor(unsigned index){
    const Model& m=*scene[index];
    const Actor& a=m.actor;
    if(!CampaignOpening::Active(cursor,a.first,a.end))return true;
    int sample=CampaignOpening::Sample(cursor,a.first,a.step);
    int length=a.joints*sizeof(Pose);
    if(dfs_seek(poses,m.track+sample*length,SEEK_SET)<0)return false;
    if(CampaignOpening::Interpolate(cursor,a.first,a.step,a.frames))length*=2;
    if(dfs_read(samples,1,length,poses)!=length)return false;
    auto* skin=reinterpret_cast<const Skin*>(&m+1);
    transform(index,a,skin,samples,sample);
    for(unsigned i=0;i<a.vertices;++i){
        auto& p=scratch->screen[i];
        p=scratch->view[i];
        if(p.z>=nearZ)project(p);
    }
    auto* bytes=reinterpret_cast<const uint8_t*>(skin+a.vertices)+(a.vertices%2)*4;
    auto* end=reinterpret_cast<const uint8_t*>(&m)+a.size;
    bool bound=false;
    for(unsigned i=0;i<m.tiles;i++){
        if(bytes+sizeof(Tile)>end)return false;
        const auto& tile=*reinterpret_cast<const Tile*>(bytes);
        bytes+=sizeof(Tile);
        const int size=tile.width*tile.height;
        if(!size || size>2048 || tile.count>1024 || bytes+size+tile.count*sizeof(Triangle)>end)return false;
        auto image=surface_make_linear(const_cast<uint8_t*>(bytes),FMT_CI8,tile.width,tile.height);
        auto* faces=reinterpret_cast<const Triangle*>(bytes+size);
        bytes=reinterpret_cast<const uint8_t*>(faces+tile.count);
        int n=0,first=used;
        for(int j=0;j<tile.count;j++){
            if(!CampaignOpening::DrawFacet(cursor,a.kind,a.end,faces[j].source))continue;
            const auto& f=faces[j].f;
            const Point& x=scratch->view[f.a];
            const Point& y=scratch->view[f.b];
            const Point& z=scratch->view[f.c];
            if(x.z<nearZ && y.z<nearZ && z.z<nearZ)continue;
            if(x.z>=nearZ && y.z>=nearZ && z.z>=nearZ){
                const auto& p=scratch->screen[f.a];
                const auto& q=scratch->screen[f.b];
                const auto& r=scratch->screen[f.c];
                if(!CampaignOpening::Visible(a.kind,p.x,p.y,q.x,q.y,r.x,r.y))continue;
            }
            // Preserve the 64-vertex cache boundaries required by DrawAuthoredMesh.
            if((used-first)%64==63)++used;
            if(used+3>16384)return false;
            vertex(used++,x,f.u,f.v);
            vertex(used++,y,f.s,f.t);
            vertex(used++,z,f.h,f.k);
            n+=3;
        }
        if(!n)continue;
        if(!bound){
            rdpq_mode_tlut(TLUT_RGBA16);
            rdpq_tex_upload_tlut(const_cast<uint16_t*>(m.palette),0,256);
            bound=true;
        }
        used=(used+1)&~1;
        auto* batch=vertices+first/2;
        data_cache_hit_writeback(batch,(used-first)*16);
        // The campaign has already tested winding in screen space. Tiny3D clips near-plane crossings.
        renderer.DrawAuthoredMesh(batch,used-first,indices,n,identity,true,false,lights,&image);
        triangles+=n/3;
    }
    return bytes==end;
}

bool render(int shown){
    if(!video.BeginFrame())return false;
    const auto drawStart=get_ticks_us();
    video.Clear();
    used=triangles=0;
    frameCamera();
    renderer.SetAuthoredCamera(identity,2*atanf(120.f/lens),4.f/3,40,8192);
    renderer.BeginScene();
    for(unsigned i=0;i<11;i++)if(!drawActor(i))return false;
    Nintendo64Ui::Begin();
    letterbox();
    subtitles(cursor);
    int light=CampaignOpening::Chapter(cursor);
    if(light>3){
        blit(labels[3],320,16,0,159,light);
        blit(labels[4],320,16,0,172,light*7/8);
    }
    blit(labels[0],320,16,0,0);
    panel();
    if(!video.EndFrame())return false;
    if(stats.Presented(drawStart,triangles)){
        panelValues(cursor-shown);
        debugf("ENG_STATS fps10=%u ram_kib=%u tris=%u dropped=%d draw_us=%u tick=%d\n",
               unsigned(stats.FpsTenths),unsigned(stats.UsedKiB),unsigned(stats.AverageTriangles),
               cursor-shown,unsigned(stats.AverageDrawUs),cursor);
    }
    return true;
}
}

int main(){
    debug_init_isviewer();
    video.SetClearColor(0,0,0);
    if(!video.Initialize() || !Nintendo64RomData::Mount() ||
       !Nintendo64RomData::Load("labels.bin",labels))return 1;
    if(!Nintendo64RomData::Load("gears.bin",slot) || std::memcmp(slot,"GOW2",4) ||
       !(slot[16]||slot[17])){
        debugf("ENG_N64 blocked\n");
        while(video.BeginFrame()){
            video.Clear();
            Nintendo64Ui::Begin();
            blit(labels[0],320,16,0,0);
            blit(labels[2],320,16,0,112);
            video.EndFrame();
        }
        return 2;
    }
    Nintendo64SoundBank<1> sound;
    if(!playStudios())return 5;
    if(!Nintendo64RomData::Load("stage.bin",stage)){debugf("ENG_FAIL stage\n");return 3;}
    if(!std::memcmp(stage,"HVID",4))while(true)sound.Update();
    if(!load() || !sound.Load(0,"rom:/opening.wav64") || !renderer.InitializeAuthored()){
        debugf("ENG_FAIL load\n");
        return 3;
    }
    t3d_mat4_identity(&identity);
    for(int i=0;i<3072;i++)indices[i]=i+i/63;
    int shown=0,next=0;
    debugf("ENG_SEGMENT start=opening ram=%u\n",get_memory_size());
    sound.Play(0,1.f);
    stats.Begin();
    panelValues(0);
    uint64_t start=get_ticks();
    int last=-1;
    for(;;){
        sound.Update();
        cursor=int((get_ticks()-start)*CampaignOpening::Rate/TICKS_PER_SECOND);
        if(cursor>=playbackTicks())break;
        if(cursor==last)continue;
        if(!render(shown)){debugf("ENG_FAIL render tick=%d\n",cursor);return 4;}
        if(cursor>=next){
            debugf("ENG_SHOT tick=%d faces=%d shown=%d\n",cursor,triangles,shown+1);
            next+=90;
        }
        last=cursor;
        ++shown;
    }
    debugf("ENG_SEGMENT end=opening ticks=%d presented=%d dropped=%d captions=%u\n",
           playbackTicks(),shown,playbackTicks()-shown,seenCaptions);
    while(true)sound.Update();
}
