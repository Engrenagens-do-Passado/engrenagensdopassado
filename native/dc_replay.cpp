#include "platform/dreamcast/DreamcastVideo.hpp"
#include "platform/dreamcast/DreamcastRasterRenderer.hpp"
#include <cmath>
#include <kos.h>
#include "platform/dreamcast/DreamcastInputBackend.hpp"
#define ENG_CAMPAIGN_PAD
#include "campaign_replay.inc"
#include "dc_campaign_pad.inc"

using namespace helengine::dreamcast;
namespace r=campaignReplay;
extern const uint8_t replay[] asm("replay_data");
asm(".section .rodata\n.balign 32\nreplay_data:\n.incbin \"/out/replay.bin\"\n.text\n");
extern "C" { volatile uint32_t campaign_dc[13]{}; }
namespace {
struct Frame : r::hud::Plane<Frame> {
    DreamcastRasterRenderer renderer;
    GeometryFrame geometry{};
    GeometryConfig config{};
    Matrix4x4 model{{{1,0,0,0},{0,1,0,0},{0,0,1,0},{0,0,0,1}}};
    SourceVertex vertices[63];
    TriangleIndex indices[21];
    uint16_t count;
    uint64_t nextTick=0;
    void initializePad(){nextTick=timer_ns_gettime64();}
    void waitTick(){
        nextTick+=1000000000u/30;
        uint64_t now=timer_ns_gettime64();
        if(now<nextTick)thd_sleep((nextTick-now+999999)/1000000);
        else if(now-nextTick>1000000000u/30)nextTick=now;
    }
    void mark(unsigned frame){campaign_dc[12]=frame;}
    void padStatus(int phase,int actions,int tick){
        campaign_dc[1]=actions;
        campaign_dc[2]=tick;
        campaign_dc[0]=10+phase;
    }
    r::Pad readPad(){
        return campaignPad();
    }
    bool start(){
        count=0;
        resetGeometryFrame(geometry);
        config={640,480,2.f*std::atan(120.f/r::yard::lens),8,4096};
        // appendGeometry takes positive camera depth, unlike the authored world transform.
        model.m[1][2]=float(120-r::yard::centre)/r::yard::lens;
        return true;
    }
    bool flush(){
        if(!count)return true;
        MeshView batch{vertices,uint16_t(3*count),indices,count,false};
        count=0;
        auto status=appendGeometry(batch,model,config,geometry);
        return status==GeometryStatus::Ok;
    }
    bool triangle(r::Point a,r::Point b,r::Point c,const uint8_t* rgb){
        if(count==21 && !flush())return false;
        const ColorRgba color{rgb[0]/255.f,rgb[1]/255.f,rgb[2]/255.f,1.f};
        uint16_t i=count*3;
        indices[count++]={i,uint16_t(i+1),uint16_t(i+2)};
        for(auto p:{a,b,c})
            vertices[i++]={{p.x/64.f,-p.y/64.f,p.z/64.f},color,{}};
        return true;
    }
    bool finish(){
        if(r::capturing && !r::hud::counter(*this,timer_ns_gettime64()/1000000))return false;
        if(!flush() || !geometry.triangleCount)return false;
        return renderer.renderFrame(geometry,ColorRgba{.07f,.09f,.12f,1.f});
    }
} frame;
}
int main(){
    renderer_detail::resetDiagnosticSnapshot();
    DreamcastVideo video;
    VideoState mode{};
    RendererConfig config{};
    config.disableCulling=true;
    r::Resident media{replay};
    bool ok=video.initialize({},mode) && frame.renderer.initialize(mode,config) &&
            r::campaign(frame,media,replay);
    campaign_dc[1]=r::executed;
    campaign_dc[2]=r::controls;
    campaign_dc[3]=r::states;
    campaign_dc[4]=r::rendered;
    campaign_dc[5]=r::visible;
    campaign_dc[6]=r::submitted;
    campaign_dc[7]=ok;
    campaign_dc[8]=r::opening::cursor;
    campaign_dc[9]=r::actionChecks;
    campaign_dc[10]=r::hudHash;
    campaign_dc[11]=r::flow.stage;
    campaign_dc[0]=1;
    for(;;)thd_sleep(100);
}
