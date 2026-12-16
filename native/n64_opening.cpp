// Campaign opening. All scene, timing and pose inputs belong to the shared harness.
#include "platform/n64/Nintendo64Renderer.hpp"
#include "platform/n64/Nintendo64RomData.hpp"
#include "platform/n64/Nintendo64Video.hpp"
#include "platform/n64/Nintendo64Ui.hpp"
#include "platform/n64/Nintendo64SoundBank.hpp"
#include "platform/n64/Nintendo64FrameStats.hpp"
#include "platform/n64/Nintendo64Hvid.hpp"
#include "platform/n64/Nintendo64Controllers.hpp"
#include "platform/n64/Nintendo64VertexPacking.hpp"
#include <cmath>
#include <cstring>
#include "CampaignOpening.cpp"
#include "CampaignPanel.cpp"
#include "CampaignMenu.cpp"
#include "CampaignFlow.cpp"

#define ENG_TEXTURED_REPLAY
#include "campaign_replay.inc"

using namespace helengine::n64;
namespace r=campaignReplay;
namespace {
using SoundBank=Nintendo64SoundBank<12>;
Nintendo64Video video;
Nintendo64Renderer renderer;
Nintendo64FrameStats stats;
Nintendo64Hvid hvid;
alignas(16) uint8_t numbers[48*48];
Nintendo64FrameLights lights{};
T3DMat4 identity;
alignas(16) uint8_t labels[6][320*16],slot[16+2048];
// Never keep the menu textures and the prison mesh in RDRAM together.
static union {
    alignas(16) uint8_t stage[896*1024];
    alignas(16) uint8_t playData[r::capacity];
    alignas(16) uint8_t menuData[512+2*(2*320*240+2*256*256+128*240)];
};

int triangles,cursor;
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
alignas(16) uint32_t offsets[CampaignOpening::Ticks+1];
alignas(16) uint8_t packet[64*1024];

bool load(){
    const auto* h=reinterpret_cast<const uint32_t*>(stage);
    if(h[0]!=0x454e4731 || h[1]!=unsigned(playbackTicks()) || h[2]!=11 || h[3]!=captionCount)return false;
    cameras=reinterpret_cast<const Pose*>(stage+16);
    captions=reinterpret_cast<const Caption*>(cameras+playbackTicks());
    const unsigned afterCaptions=16+playbackTicks()*sizeof(Pose)+captionCount*sizeof(Caption);
    font=stage+((afterCaptions+7)&~7);
    auto* data=font+128*128;
    poses=dfs_open("poses.bin");
    if(poses<0 || dfs_read(offsets,1,sizeof(offsets),poses)!=int(sizeof(offsets)) ||
       offsets[0]!=sizeof(offsets) || offsets[playbackTicks()]>unsigned(dfs_size(poses)))return false;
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

#include "n64_menu.inc"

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

// The track contains only indexed 3D geometry. The camera, palette, texture
// windows, depth, subtitles, effects and performance overlay stay on device.
bool drawPose(SoundBank& sound){
    unsigned begin=offsets[cursor],size=offsets[cursor+1]-begin;
    if(size>sizeof(packet) || (size&7) || dfs_seek(poses,begin,SEEK_SET)<0 ||
       dfs_read(packet,1,size,poses)!=int(size))return false;
    static Nintendo64Renderer::MeshPart parts[128];
    static surface_t images[128];
    unsigned last=11,partsUsed=0;
    auto flush=[&](){
        if(!partsUsed)return;
        renderer.DrawAuthoredParts(parts,partsUsed,identity,true,false,lights);
        partsUsed=0;
        sound.Update();
    };
    const auto* src=packet;
    const auto* end=packet+size;
    while(src<end){
        auto* info=reinterpret_cast<const uint16_t*>(src);
        unsigned id=src[0],offset=(unsigned(src[1])<<16)|info[1],count=info[2],n=info[3];
        src+=8;
        unsigned bytes=(count*16+n*2+7)&~7u;
        if(id>=11 || offset>sizeof(stage)-sizeof(Tile) || offset%8 ||
           !count || count>4096 || (count&1) || !n || n>3072 || n%3 ||
           bytes>unsigned(end-src))return false;
        const auto& tile=*reinterpret_cast<const Tile*>(stage+offset);
        unsigned area=unsigned(tile.width)*tile.height;
        if(!area || area>2048 || offset+sizeof(Tile)+area>sizeof(stage))return false;
        if(last!=id || partsUsed==128)flush();
        if(last!=id){
            rdpq_mode_tlut(TLUT_RGBA16);
            rdpq_tex_upload_tlut(const_cast<uint16_t*>(scene[id]->palette),0,256);
            last=id;
        }
        auto* batch=reinterpret_cast<const T3DVertPacked*>(src);
        const auto* indices=reinterpret_cast<const uint16_t*>(src+count*16);
        images[partsUsed]=surface_make_linear(stage+offset+sizeof(Tile),FMT_CI8,tile.width,tile.height);
        parts[partsUsed]={batch,count,indices,n,&images[partsUsed]};
        ++partsUsed;
        triangles+=n/3;
        src+=bytes;
    }
    flush();
    return true;
}

bool render(int shown,SoundBank& sound){
    if(!video.BeginFrame())return false;
    const auto drawStart=get_ticks_us();
    video.Clear();
    triangles=0;
    frameCamera();
    renderer.SetAuthoredCamera(identity,2*atanf(120.f/lens),4.f/3,40,8192);
    renderer.BeginScene();
    if(!drawPose(sound))return false;
    sound.Update();
    Nintendo64Ui::Begin();
    letterbox();
    subtitles(cursor);
    int light=CampaignOpening::Chapter(cursor);
    if(light>3){
        blit(labels[3],320,16,0,159,light);
        blit(labels[4],320,16,0,172,light*7/8);
    }
    blit(labels[0],320,16,0,0);
    if(front::settings.fps)panel();
    if(!video.EndFrame())return false;
    if(stats.Presented(drawStart,triangles)){
        panelValues(cursor-shown);
        debugf("ENG_STATS fps10=%u ram_kib=%u tris=%u dropped=%d draw_us=%u tick=%d\n",
               unsigned(stats.FpsTenths),unsigned(stats.UsedKiB),unsigned(stats.AverageTriangles),
               cursor-shown,unsigned(stats.AverageDrawUs),cursor);
    }
    return true;
}
#include "n64_play.inc"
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
    SoundBank sound;
    if(!playStudios())return 5;
    if(!Nintendo64RomData::Load("menu.bin",menuData)){debugf("ENG_FAIL menu data\n");return 6;}
    if(!std::memcmp(menuData,"HVID",4))while(true)sound.Update();
    Nintendo64Controllers pads;
    if(!front::run(sound,pads)){debugf("ENG_FAIL menu\n");return 6;}
    if(!Nintendo64RomData::Load("stage.bin",stage)){debugf("ENG_FAIL stage\n");return 3;}
    if(!load() || !sound.Load(0,"rom:/opening.wav64") || !renderer.InitializeAuthored() ||
       !front::flow.OpeningReady()){
        front::flow.Fail();
        debugf("ENG_FAIL load\n");
        return 3;
    }
    t3d_mat4_identity(&identity);
    int shown=0,next=0;
    sound.BeginTimeline();
    if(!sound.Play(0,1.f)){debugf("ENG_FAIL soundtrack\n");return 4;}
    do {sound.Update();} while(!sound.PlaybackUs());
    debugf("ENG_SEGMENT start=opening ram=%u\n",get_memory_size());
    stats.Begin();
    panelValues(0);
    uint64_t start=get_ticks_us();
    int last=-1,late=0;
    for(;;){
        sound.Update();
        const auto position=sound.PlaybackUs()*CampaignOpening::Rate;
        cursor=int(position/1000000);
        // A buffer boundary can push a frame past its deadline. Keep one
        // late frame, then catch up against the same DAC epoch. A longer
        // stall must skip to the live tick, never accumulate a backlog.
        if(cursor==last+2){--cursor;++late;}
        if(cursor>=playbackTicks())break;
        if(cursor<=last)continue;
        if(!render(shown,sound)){debugf("ENG_FAIL render tick=%d\n",cursor);return 4;}
        if(cursor>=next){
            debugf("ENG_SHOT tick=%d faces=%d shown=%d\n",cursor,triangles,shown+1);
            next+=30;
        }
        last=cursor;
        ++shown;
    }
    debugf("ENG_PACING late=%d\n",late);
    debugf("ENG_AV elapsed_us=%u played_us=%u\n",unsigned(get_ticks_us()-start),unsigned(sound.PlaybackUs()));
    debugf("ENG_SEGMENT end=opening ticks=%d presented=%d dropped=%d captions=%u\n",
           playbackTicks(),shown,playbackTicks()-shown,seenCaptions);
    if(!play(sound,pads)){
        front::flow.Fail();
        debugf("ENG_FAIL gameplay\n");
        return 7;
    }
    return 0;
}
