// Nintendo 64 diagnostic cartridge for the shared Steps harness.
// Deliberately separate from the playable scene and from review footage.
#include "platform/n64/Nintendo64RomData.hpp"
#include "platform/n64/Nintendo64Video.hpp"
#include "platform/n64/Nintendo64Ui.hpp"
#include <cstring>

#define public
#define sealed
#define class struct
#define const static constexpr
#include "../codebase/Siege.cs"
#include "../codebase/Walk.cs"
#undef const
#undef class
#undef sealed
#undef public
#include "steps_probe.inc"

using namespace helengine::n64;
namespace {
Nintendo64Video video;
alignas(16) uint8_t labels[6][320*16];
alignas(16) uint8_t slot[16+2048];
struct Track { uint32_t magic; stepsProbe::obs::Input input[stepsProbe::ticks]; };
alignas(16) Track track;
static_assert(sizeof(Track)==6724);

void label(int row,int y,color_t color){
    auto image=surface_make_linear(labels[row],FMT_I8,320,16);
    auto quad=Nintendo64QuadBlitGeometry::Resolve(320,16,0,0,1,1,0,y,320,16);
    Nintendo64Ui::Blit(&image,quad,color);
}
bool draw(int row,int progress){
    if(!video.BeginFrame())return false;
    video.Clear();
    Nintendo64Ui::Begin();
    auto white=RGBA32(255,255,255,255);
    auto cyan=RGBA32(117,220,208,255);
    Nintendo64Ui::Fill(0,0,320,17,RGBA32(0,0,0,255));
    label(0,0,white);
    label(1,72,cyan);
    label(row,105,white);
    Nintendo64Ui::Fill(38,137,244,4,RGBA32(46,58,72,255));
    if(progress)Nintendo64Ui::Fill(38,137,244*progress/stepsProbe::ticks,4,cyan);
    return video.EndFrame();
}
}

int main(){
    debug_init_isviewer();
    video.SetClearColor(11,17,25);
    if(!video.Initialize() || !Nintendo64RomData::Mount() ||
       !Nintendo64RomData::Load("labels.bin",labels))return 1;
    constexpr uint8_t expected[16]={'G','O','W','2',0,8};
    if(!Nintendo64RomData::Load("gears.bin",slot) ||
       std::memcmp(slot,expected,16) || !(slot[16]||slot[17]) ||
       !Nintendo64RomData::Load("steps.bin",track) || track.magic!=0x53545032){
        debugf("ENG_N64 blocked\n");
        while(draw(2,0)){}
        return 2;
    }
    using namespace stepsProbe;
    unsigned memory=get_memory_size();
    debugf("ENG_PROBE ram=%u\n",memory);
    begin();
    for(int i=0;i<ticks;i++){
        advance(track.input[i]);
        if(i%30==0 || i==202 || i==496 || i==542 || i==721 || i==745 || i==839){
            debugf("ENG_PROBE tick=%d x=%d z=%d yaw=%d pitch=%d camera=%d state=%u\n",
                   i,motion.X,motion.Z,motion.Yaw,motion.Pitch,cameraYaw,states);
            if(!draw(3,i+1))return 3;
        }
    }
    bool ok=memory==4*1024*1024 && motion.Block && path::route==path::Combat &&
            controls==2216468728u && states==3067241926u;
    if(!draw(ok?4:5,ticks))return 4;
    debugf("ENG_PROBE end ticks=%d controls=%u state=%u ok=%d\n",ticks,controls,states,int(ok));
    while(draw(ok?4:5,ticks)){}
    return 0;
}
