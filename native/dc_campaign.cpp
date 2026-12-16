#include <kos.h>
#include <kos/mm.h>
#include <cmath>
#include <cstdio>
#include "platform/dreamcast/DreamcastVideo.hpp"
#include "platform/dreamcast/DreamcastCameraBatch.hpp"
#include "platform/dreamcast/DreamcastRasterRenderer.hpp"
#include "platform/dreamcast/DreamcastRuntimeTexture.hpp"
#include "platform/dreamcast/DreamcastInputBackend.hpp"
#include "platform/dreamcast/DreamcastSoundEffects.hpp"
#include "platform/dreamcast/DreamcastPcmStream.hpp"
#define ENG_CAMPAIGN_PAD
#include "campaign_replay.inc"
#include "dc_campaign_pad.inc"

extern const uint8_t session[] asm("campaign_session");
asm(".section .rodata\n.balign 32\ncampaign_session:\n.incbin \"/out/campaign.bin\"\n.text\n");
extern "C" { volatile uint32_t dc_trace[48]{}; }

namespace dc {
auto& status=dc_trace;
#include "dc_campaign_view.inc"
#include "dc_campaign_scene.inc"
DreamcastPcmStream sound;
DreamcastSoundEffects<1> cues[16];
unsigned steps=0;

bool loadAudio(){
    const auto* p=data[14];
    const auto* end=p+data.parts[14].length;
    for(auto& cue:cues){
        if(end-p<8)return false;
        auto* h=reinterpret_cast<const unsigned*>(p);
        if(h[0]>unsigned(end-p-8)/2 ||
           !cue.load(reinterpret_cast<const int16_t*>(p+8),h[0],h[1]))return false;
        p+=8+h[0]*2;
    }
    return p==end;
}
bool gameAudio(int oldPhase){
    auto& scene=r::path::timeline;
    if(scene.ChoiceSound() && !cues[11].play(0,190))return false;
    const int voice=scene.VoiceCue();
    if(voice>=0 && !cues[6+voice].play(0,255))return false;
    if(Engrenagens::CampaignTimeline::Footstep(motion.Speed,oldPhase,motion.Phase) &&
       !cues[12+(steps++%4)].play(0,202))return false;
    return true;
}
bool wait(unsigned target){
    const auto start=timer_ns_gettime64();
    do{
        if(!sound.poll())return false;
        if(sound.played()>=target)return true;
        if(timer_ns_gettime64()-start>2000000000ull)return false;
        thd_sleep(1);
    }while(true);
}
bool movie(const DreamcastHvid& clip,int index){
    if(!sound.play(&clip,clip.frames()*2940,2,DreamcastHvid::audio))return false;
    view.phaseBegin(index+1);
    unsigned frame=0;
    while(frame<clip.frames()){
        if(!wait(frame*1470))return false;
        unsigned next=std::min(clip.frames()-1,sound.played()/1470);
        view.skipped+=next-frame;frame=next;
        auto& page=pages[frame%2];
        page.release();
        if(!clip.texture(frame,reinterpret_cast<uint8_t*>(&tile),sizeof(tile)))return false;
        page.image.load("movie",reinterpret_cast<uint8_t*>(&tile),18448);
        view.begin();
        view.quad(page,0,30,320,180,0,0,256,128,tint(0xffffff));
        if(!view.present())return false;
        view.report(frame++,sound.played());
    }
    if(!wait(frame*1470))return false;
    sound.stop();
    view.report(frame,sound.played());
    clearPages();
    return true;
}

bool front(bool live,r::Controller& controller){
    prepareMenu();
    if(!loadAudio() || !sound.play(data[12],data.parts[12].length,1))return false;
    view.phaseBegin(3);
    unsigned tick=0;
    while(menu.page!=Rules::Loading || menu.age<30){
        if(!wait(tick*735))return false;
        auto target=sound.played()/735;
        view.skipped+=target-tick;
        for(;tick<=target;++tick){
            auto old=menu.page;
            unsigned command=tick<496?data[3][tick]:0;
            if(live)controller.choose(campaignPad());
            else menu.Tick(command==1,false,command==2,false);
            if(old!=menu.page && menu.page==Rules::Loading && !flow.SelectDifficulty(menu.difficulty))return false;
            if(menu.cue && menu.clicks && !cues[menu.cue-1].play(0,200))return false;
            if(command)status[16]=tick*10+command;
        }
        view.begin();menuFrame();
        if(!view.present())return false;
        status[15]=menu.page;
        status[17]=menu.selected;
        view.report(tick-1,sound.played());
    }
    status[18]=menu.difficulty;
    sound.stop();
    clearPages();
    return live || menu.difficulty==1;
}
void camera(int tick){
    status[20]=r::controls;status[21]=r::states;status[22]=r::hudHash;
    status[23]=r::visible;status[24]=motion.DoorTicks;status[25]=r::path::route;
    status[26]=r::cameraYaw;status[27]=yard::tiltSin;status[28]=yard::tiltCos;
    status[29]=yard::lens;status[30]=r::path::impactMask;status[31]=motion.LookTicks;
    status[32]=steps;status[33]=r::scene->commands[tick].keys;
}
bool campaign(){
    constexpr uint8_t authorized[16]={'G','O','W','2',0,8};
    if(std::memcmp(session,authorized,16) || !(session[16]||session[17]) ||
       std::memcmp(data.tag,"DCC1",4) || data.size>11648*1024)return false;
    unsigned end=128;
    for(auto extent:data.parts){
        if(extent.offset<end || extent.offset>data.size || extent.length>data.size-extent.offset ||
           !extent.length || extent.offset%32)return false;
        end=extent.offset+extent.length;
    }
    const bool live=!std::memcmp(data[9],"PLY3",4);
    DreamcastVideo video;
    VideoState mode{};
    RendererConfig config{};
    config.disableCulling=true;
    config.punchThroughGeometry=true;
    status[34]=1;
    if(!video.initialize({},mode) || !view.renderer.initialize(mode,config) || !sound.initialize())return false;
    prepareFont();
    DreamcastHvid clips[2];
    status[34]=2;
    for(int i=0;i<2;i++)if(!clips[i].open(data[i],data.parts[i].length))return false;
    view.begin();
    if(!view.present())return false;
    status[34]=3;
    thd_sleep(2500);
    if(!movie(clips[0],0) || !movie(clips[1],1))return false;
    r::Controller controller;
    status[34]=4;
    if(!front(live,controller))return false;
    status[34]=5;
    if(!loadOpening() || !prepareWalk() || !flow.OpeningReady() || !sound.play(data[13],data.parts[13].length,1))return false;
    view.phaseBegin(4);
    const unsigned limit=Opening::Ticks;
    unsigned tick=0,upload=0;
    while(tick<limit){
        if(!wait(tick*735))return false;
        auto next=std::min(limit-1,sound.played()/735);
        view.skipped+=next-tick;tick=next;
        if(!flow.CanAdvance(tick,limit) || !drawOpening(tick))return false;
        if(upload<18 && tick>=30+upload*20)walkTexture(upload++);
        view.report(tick++,sound.played());
    }
    if(!wait(limit*735))return false;
    status[34]=6;
    if(upload!=18)return false;
    for(int i=18;i<30;i++)pages[i].release();
    if(!flow.GameplayReady() || !flow.GiveControl(tick,limit))return false;
    r::begin(&r::scene->track);
    motion.RecordedPassage=!live;
    status[19]=tick;
    status[34]=7;
    view.phaseBegin(5);
    if(live)controller.previous=campaignPad().buttons;
    tick=0;
    while(live || tick<r::count){
        if(!wait((limit+tick)*735))return false;
        auto next=sound.played()/735-limit;
        if(!live)next=std::min(unsigned(r::count-1),next);
        // Keep both requested pictures and the return to free camera even
        // when a previous render crossed a simulation deadline.
        for(unsigned mark:{1096u,1171u,1208u,1219u})
            if(tick<=mark && next>mark)next=mark;
        view.skipped+=next-tick;
        for(;tick<=next;tick++){
            int oldPhase=motion.Phase;
            if(live){
                if(!controller.tick(campaignPad()))continue;
            }else r::advance(r::scene->commands[tick]);
            if(!gameAudio(oldPhase))return false;
        }
        if(!drawWalk(next))return false;
        if(!live)camera(next);
        view.report(next,sound.played());
    }
    if(!wait((limit+tick)*735))return false;
    sound.stop();
    status[35]=Engrenagens::verifyActions();
    status[36]=flow.stage;
    view.report(tick,sound.played());
    return status[35]==31 && r::hudHash==317213414u && r::controls==3346998816u &&
           r::states==4244293899u && r::path::route==r::path::Combat &&
           motion.DoorTask && motion.DoorTicks==74 && r::visible==31 && intro::seenCaptions==2047;
}
}

int main(){
    helengine::dreamcast::renderer_detail::resetDiagnosticSnapshot();
    bool ok=false;
    try {ok=dc::campaign();}
    catch(const std::exception& e){std::printf("ENG_DC_ERROR %s\n",e.what());}
    dc_trace[0]=ok?1:2;
    for(;;)thd_sleep(100);
}
