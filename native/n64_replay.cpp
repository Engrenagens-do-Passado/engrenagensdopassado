#include "platform/n64/Nintendo64Renderer.hpp"
#include "platform/n64/Nintendo64RomData.hpp"
#include "platform/n64/Nintendo64Video.hpp"
#include "platform/n64/Nintendo64Ui.hpp"
#include <cmath>
#define ENG_REPLAY_VIDEO
#include "campaign_replay.inc"

using namespace helengine::n64;
namespace r=campaignReplay;
namespace {
Nintendo64Video video;
Nintendo64Renderer renderer;
Nintendo64FrameLights lights{};
alignas(16) uint8_t cover[2064],glyphs[7*128];
union Memory {
    uint8_t opening[r::stageCapacity];
    uint8_t scene[r::capacity];
};
alignas(16) Memory memory;
struct Cartridge {
    int file=-1;
    const uint8_t* font(){return Nintendo64RomData::Load("font.bin",glyphs)?glyphs:nullptr;}
    const uint8_t* start(){
        file=dfs_open("motion.bin");
        if(file<0 || dfs_size(file)!=int(r::motionCapacity))return nullptr;
        return Nintendo64RomData::Load("stage.bin",memory.opening)?memory.opening:nullptr;
    }
    bool read(unsigned offset,void* dest,int size){
        return dfs_seek(file,offset,SEEK_SET)>=0 && dfs_read(dest,1,size,file)==size;
    }
    const uint8_t* gameplay(){
        if(dfs_close(file)!=DFS_ESUCCESS)return nullptr;
        return Nintendo64RomData::Load("replay.bin",memory.scene)?memory.scene:nullptr;
    }
};
T3DMat4 identity;
#include "n64_frame.inc"
}
int main(){
    debug_init_isviewer();
    video.SetClearColor(18,24,30);
    if(!video.Initialize() || !Nintendo64RomData::Mount() ||
       !Nintendo64RomData::Load("gears.bin",cover) || std::memcmp(cover,"GOW2",4)){
        debugf("ENG_N64 blocked\n");
        while(video.BeginFrame()){video.Clear();video.EndFrame();}
        return 1;
    }
    if(!renderer.InitializeAuthored()){debugf("ENG_FAIL renderer\n");return 2;}
    t3d_mat4_identity(&identity);
    for(int i=0;i<3072;i++)indices[i]=i+i/63;
    Frame frame{};
    debugf("ENG_PROBE ram=%u\n",get_memory_size());
    Cartridge media;
    int meta=dfs_open("replay.bin");
    alignas(16) uint8_t tag[16];
    if(meta<0 || dfs_read(tag,1,sizeof(tag),meta)!=int(sizeof(tag)) || dfs_close(meta)!=DFS_ESUCCESS)return 3;
    r::capturing=std::memcmp(tag,"VID3",4)==0;
    bool ok=get_memory_size()==4*1024*1024 && r::campaign(frame,media,cover);
    debugf("ENG_FLOW opening=%d stage=%d\n",r::opening::cursor,r::flow.stage);
    debugf("ENG_ACTIONS mask=%u hud=%u\n",r::actionChecks,r::hudHash);
    debugf("ENG_PROBE end ticks=%d controls=%u state=%u frames=%d seen=%u tris=%u ok=%d\n",
        r::executed,r::controls,r::states,r::rendered,r::visible,r::submitted,int(ok));
    while(video.BeginFrame()){video.Clear();video.EndFrame();}
    return 0;
}
