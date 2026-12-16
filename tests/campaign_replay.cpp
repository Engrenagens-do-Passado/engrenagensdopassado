#include <cstdio>
#ifdef _WIN32
#include <fcntl.h>
#include <io.h>
#endif
#include "../native/campaign_replay.inc"

struct Probe : campaignReplay::hud::Plane<Probe> {
    bool start(){return true;}
    bool triangle(stepsProbe::Point,stepsProbe::Point,stepsProbe::Point,const uint8_t*){return true;}
    bool finish(){return true;}
};
// Exercise the interactive path separately, after all replay counters are reported.
bool checkPad(Probe& sink){
    using namespace campaignReplay;
    using A=Engrenagens::CampaignInput;
    menu={};
    Controller controller;
    for(int i=0;i<5;i++){
        controller.choose({Siege::X});
        const int page=menu.page;
        controller.choose({Siege::X});
        if(page!=menu.page)return false;
        for(int k=0;k<16;k++)controller.choose({});
    }
    if(menu.page!=title::Rules::Loading)return false;
    Pad pad{Siege::R3|Siege::Select|Siege::Square|Siege::X,139,-140,-128,65};
    auto raw=pad.sample();
    if(raw.keys!=(A::Inspect|A::Objectives|A::Interact|A::Run) ||
       raw.sticks.lx!=127 || raw.sticks.ly!=-127 || raw.sticks.rx!=-127 || raw.sticks.ry!=65)return false;
    menu.swap=menu.invert=1;
    raw=pad.sample();
    if(raw.sticks.lx!=-127 || raw.sticks.ry!=127)return false;
    menu.swap=menu.invert=0;
    begin(&scene->track);
    motion.RecordedPassage=false;
    if(controller.tick({Siege::Start}) || controller.tick({Siege::Start}) ||
       controller.tick({}) || path::elapsed!=0)return false;
    if(!controller.tick({Siege::Start}) || path::elapsed!=1)return false;
    for(int i=0;i<230;i++)controller.tick({});
    if(path::age!=-1)return false; // the recording's cue cannot start a live dialog
    motion.X=motion.CameraX=540*64;
    motion.Z=motion.CameraZ=112*64;
    for(int i=0;i<=294;i++)controller.tick({});
    if(!path::waiting || !drawScene(sink,0))return false;
    for(int i=0;i<=205;i++)controller.tick({Siege::R2});
    if(!path::done || path::route!=path::Training || motion.Block || motion.Rounds!=306)return false;
    controller.tick({});
    controller.tick({Siege::R2});
    return motion.Shot && motion.Rounds==305 && drawScene(sink,1);
}

int main(){
    namespace r=campaignReplay;
#ifdef _WIN32
    _setmode(_fileno(stdin),_O_BINARY);
#endif
    alignas(32) static uint8_t packet[2064+7*128+r::stageCapacity+r::motionCapacity+r::capacity];
    if(std::fread(packet,1,sizeof(packet),stdin)!=sizeof(packet) || std::getchar()!=EOF)return 2;
    Probe sink;
    r::Resident media{packet};
    bool ok=r::campaign(sink,media,packet);
    std::printf("ENG_FLOW opening=%d stage=%d\n",r::opening::cursor,r::flow.stage);
    std::printf("ENG_ACTIONS mask=%u hud=%u\n",r::actionChecks,r::hudHash);
    std::printf("ENG_PROBE end ticks=%d controls=%u state=%u frames=%d seen=%u tris=%u ok=%d\n",
        r::executed,r::controls,r::states,r::rendered,r::visible,r::submitted,int(ok));
    if(!ok || !checkPad(sink))return 3;
    std::puts("ENG_PAD host menu pause axes training release ok");
    return 0;
}
