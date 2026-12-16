#include "platform/gamecube/GameCubeDiagnosticFrame.hpp"
#include <cmath>
#include <ogc/lwp_watchdog.h>
#include "platform/gamecube/GameCubePadScan.hpp"
#include "platform/gamecube/GameCubePadConnection.hpp"
#define ENG_CAMPAIGN_PAD
#include "campaign_replay.inc"

namespace r=campaignReplay;
extern const uint8_t replay[] asm("replay_data");
asm(".section .rodata\n.balign 32\nreplay_data:\n.incbin \"/out/replay.bin\"\n.text\n");
namespace {
struct Frame : r::hud::Plane<Frame> {
    helengine::gamecube::GameCubeDiagnosticFrame display;
    struct Vertex { r::Point p; uint32_t rgba; };
    Vertex vertices[3*8192];
    unsigned used;
    uint64_t lastTick=0;
    void initializePad(){
        PAD_Init();
        lastTick=gettime();
    }
    void waitTick(){
        // VI presents at ~60 Hz. Allow for the time already spent drawing.
        while(ticks_to_millisecs(gettime()-lastTick)<30)VIDEO_WaitVSync();
        lastTick=gettime();
    }
    void mark(unsigned frame){SYS_Report("ENG_CLIP frame=%u\n",frame);}
    void padStatus(int phase,int actions,int tick){
        SYS_Report("ENG_PAD phase=%d actions=%d tick=%d\n",phase,actions,tick);
    }
#include "gc_pad.inc"
    bool start(){used=0;return true;}
    bool triangle(r::Point a,r::Point b,r::Point c,const uint8_t* rgb){
        if(used+3>3*8192)return false;
        unsigned color=(unsigned(rgb[0])<<24)|(rgb[1]<<16)|(rgb[2]<<8)|255;
        for(auto p:{a,b,c})vertices[used++]={p,color};
        return true;
    }
    bool finish(){
        if(r::capturing && !r::hud::counter(*this,ticks_to_millisecs(gettime())))return false;
        if(!display.Begin(used/3,2.f*std::atan(120.f/r::yard::lens),4.f/3,8,4096))return false;
        float offset=float(r::yard::centre-120)/r::yard::lens;
        for(unsigned i=0;i<used;i++){
            const auto& p=vertices[i].p;
            if(!display.Vertex(p.x/64.f,-(p.y+offset*p.z)/64.f,-p.z/64.f,vertices[i].rgba))return false;
        }
        return display.Present();
    }
} frame;
}
int main(){
    r::Resident media{replay};
    // Exercise the backend's lifecycle guards before opening the first list.
    bool ok=!frame.display.Present() && frame.display.Initialize({18,24,30,255}) &&
            !frame.display.Begin(0,1,1,8,4096) && !frame.display.Present() &&
            !frame.display.Vertex(0,0,0,0) && r::campaign(frame,media,replay);
    SYS_Report("ENG_FLOW opening=%d stage=%d\n",r::opening::cursor,r::flow.stage);
    SYS_Report("ENG_ACTIONS mask=%u hud=%u\n",r::actionChecks,r::hudHash);
    SYS_Report("ENG_PROBE end ticks=%d controls=%u state=%u frames=%d seen=%u tris=%u ok=%d\n",
        r::executed,r::controls,r::states,r::rendered,r::visible,r::submitted,int(ok));
    for(;;)VIDEO_WaitVSync();
}
