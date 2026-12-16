#include "platform/gamecube/GameCubeTexturedFrame.hpp"
#include "platform/gamecube/GameCubeDiscBank.hpp"
#include "platform/gamecube/GameCubeHvid.hpp"
#include "platform/gamecube/audio/GameCubePcmBank.hpp"
#include "platform/gamecube/GameCubePadScan.hpp"
#include "platform/gamecube/GameCubePadConnection.hpp"
#include <cstdio>
#define ENG_CAMPAIGN_PAD
#define ENG_TEXTURED_REPLAY
#include "campaign_replay.inc"

namespace r=campaignReplay;
namespace gc=helengine::gamecube;
namespace {
#include "gc_pad.inc"
gc::GameCubeTexturedFrame screen;
gc::GameCubeDiscBank media;
gc::GameCubePcmBank audio;
#include "gc_scene.inc"
#include "gc_front.inc"

uint64_t start=0;
unsigned worstDrift=0;
bool syncStep(unsigned tick){
    // ASND is the master clock while the score is resident. Do not wait on
    // an ended voice in an open-ended interactive session.
    unsigned target=tick*1000/30;
    if(live || target>=walk.Size(1)*1000ull/44100){
        waitUntil(start,tick);
        return true;
    }
    for(int i=0;i<8;i++){
        unsigned played=audio.Milliseconds(0);
        if(played+7>=target){
            unsigned drift=played>target?played-target:target-played;
            if(drift>worstDrift)worstDrift=drift;
            return true;
        }
        VIDEO_WaitVSync();
    }
    return false;
}
bool opening(){
    phase=3;
    if(!media.Load("dvd:/opening.bin","OPN1",6<<20) ||
       !walk.Load("dvd:/walk.bin",live?"PLY1":"RPL1",13<<20) ||
       !media.Get(0,r::stageCapacity) || !op::loadStage(media.Get(0)) ||
       !walk.Get(0,r::capacity) || !r::flow.OpeningReady())return false;
    op::captions=reinterpret_cast<const op::Caption*>(media.Get(2,11*sizeof(op::Caption)));
    if(!op::captions)return false;
    cinema::Poses motionData;
    screen.ResetMeasurements();
    start=gettime();
    mark(1575);
    if(!play(walk,1,0,224))return false;
    for(op::cursor=0;op::cursor<op::playbackTicks();op::cursor++){
        if(op::cursor%120==0 && op::cursor)mark(1575+2*op::cursor);
        if(!r::flow.CanAdvance(op::cursor,op::playbackTicks()) || !op::draw(scene,motionData))return false;
        if(!syncStep(op::cursor+1))return false;
    }
    SYS_Report("ENG_OPENING end=%d captions=%u audio_ms=%u\n",op::cursor,op::seenCaptions,audio.Milliseconds(0));
    if(op::seenCaptions!=2047)return false;
    media.Close();
    if(!r::load(walk.Get(0),live) || !scene.index() || !r::flow.GameplayReady() ||
       !r::flow.GiveControl(op::cursor,op::playbackTicks()))return false;
    return true;
}

unsigned heard=0,feet=0;
bool effects(int oldPhase){
    if(path::timeline.ChoiceSound() && !play(walk,2,3,220))return false;
    const int line=path::timeline.Caption();
    if(line>=6 && line<=13){
        const int id=line<10?0:line-9;
        if(!(heard&(1u<<id))){
            if(!play(walk,3+id,4+(id&1),230))return false;
            heard|=1u<<id;
        }
    }
    if(Engrenagens::CampaignTimeline::Footstep(motion.Speed,oldPhase,motion.Phase)){
        if(!play(walk,8+feet%4,6+feet%2,155))return false;
        feet++;
    }
    return true;
}

bool gameplay(){
    phase=4;
    screen.ResetMeasurements();
    int last=-1;
    controller.previous=readPad().buttons;
    mark(4985);
    for(int i=0;live || i<r::count;){
        const int before=motion.Phase;
        if(live){
            auto pad=readPad();
            bool paused=controller.paused;
            if(!controller.tick(pad)){
                if(!paused){
                    audio.Pause(true);
                    if(!ui())return false;
                    middle("PAUSED",116);
                    present();
                }
                VIDEO_WaitVSync();
                continue;
            }
            if(paused){
                audio.Pause(false);
                screen.ResetMeasurements();
                start=gettime()-microsecs_to_ticks(uint64_t(op::cursor+i)*1000000/30);
            }
            int keys=pad.sample().keys;
            if(keys!=last){
                SYS_Report("ENG_PAD phase=3 actions=%d tick=%d\n",keys,op::cursor);
                last=keys;
            }
        }else{
            advance(r::scene->commands[i]);
            if(i && (i%120==0 || i==1096 || i==1171 || i==1208 || i==1219))mark(4985+2*i);
            if(i==1096 || i==1171 || i==1208 || i==1219)
                SYS_Report("ENG_POI tick=%d yaw=%d tilt=%d mask=%u look=%d\n",
                    i,cameraYaw,yard::tiltSin,path::impactMask,motion.LookTicks);
        }
        if(!effects(before) || !r::drawScene(scene,i))return false;
        ++r::executed;
        if(!syncStep(op::cursor+(++i)))return false;
    }
    mark(9113);
    if(!ui())return false;
    present();
    missed=r::executed-r::rendered;
    SYS_Report("ENG_AUDIO worst_ms=%u\n",worstDrift);
    SYS_Report("ENG_SCENE ticks=%d presented=%d dropped=%u door=%d peak=%u feet=%u voices=%u audio_ms=%u us=%u\n",
        r::executed,r::rendered,missed,motion.DoorTicks,peak,feet,heard,audio.Milliseconds(0),
        unsigned(ticks_to_microsecs(gettime()-start)));
    r::actionChecks=Engrenagens::verifyActions();
    return path::route==path::Combat && motion.DoorTask && motion.DoorTicks==74 && heard==7 && feet>0;
}
}
int main(){
    if(!screen.Initialize())SYS_Report("ENG_FAIL video\n");
    else if(!media.Load("dvd:/films.bin","FIL1",16<<20))SYS_Report("ENG_LOCKED\n");
    else{
        PAD_Init();
        audio.Initialize();
        bool ok=studios() && front() && opening() && gameplay();
        if(!ok)SYS_Report("ENG_FAIL phase=%d opening=%d walk=%d\n",phase,op::cursor,r::executed);
        SYS_Report("ENG_FLOW opening=%d stage=%d\n",op::cursor,r::flow.stage);
        SYS_Report("ENG_ACTIONS mask=%u hud=%u\n",r::actionChecks,r::hudHash);
        SYS_Report("ENG_PROBE end ticks=%d controls=%u state=%u frames=%d seen=%u tris=%u ok=%d\n",
            r::executed,r::controls,r::states,r::rendered,r::visible,r::submitted,int(ok));
    }
    for(;;)VIDEO_WaitVSync();
}
